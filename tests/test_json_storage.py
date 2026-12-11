"""Lossless bounded evidence storage without changing historical API contents."""
import base64
import gzip
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app import config, db, jobs, json_storage as storage
from app.main import app
from tests.support import authenticate, package_bytes


@pytest.fixture
def compressed(monkeypatch):
    monkeypatch.setattr(storage, 'COMPRESSION_THRESHOLD_BYTES', 128)


def evidence():
    return {'schema': 'synthetic-evidence', 'facts': [
        {'value': 'Configured location /synthetic/área/' + str(i),
         'sources': [{'path': '/synthetic/config', 'line': i, 'sha256': 'a' * 64}]}
        for i in range(300)]}


def test_small_and_historical_json_remain_plain(tmp_path):
    value = {'value': 'área', 'missing': None}
    path = tmp_path / 'small.json'
    assert storage.write_json_artifact(path, value) == path
    assert not path.with_suffix('.json.gz').exists()
    assert storage.read_json_artifact(path) == value
    assert json.loads(storage.encode_database_json(value)) == value
    assert storage.decode_database_json(json.dumps(value)) == value
    with pytest.raises(FileExistsError):
        storage.write_json_artifact(path, {'replacement': True})
    assert storage.read_json_artifact(path) == value


def test_large_artifacts_compress_deterministically_and_preserve_all_evidence(tmp_path, compressed):
    value = evidence()
    first = storage.write_json_artifact(tmp_path / 'first.json', value)
    second = storage.write_json_artifact(tmp_path / 'second.json', value)
    assert first.suffix == '.gz' and not (tmp_path / 'first.json').exists()
    assert first.read_bytes() == second.read_bytes()
    assert first.stat().st_size < len(json.dumps(value).encode()) / 4
    assert storage.read_json_artifact(tmp_path / 'first.json') == value
    assert storage.read_json_artifact(first) == value
    assert first.stat().st_mode & 0o777 == 0o600


def test_versioned_database_encoding_retains_exact_unicode_and_provenance(compressed):
    value = evidence()
    encoded = storage.encode_database_json(value)
    envelope = json.loads(encoded)
    assert envelope[storage.ENCODING_KEY] == storage.ENCODING
    assert envelope['bytes'] > len(encoded)
    assert storage.decode_database_json(encoded) == value


@pytest.mark.parametrize('mutation', ['hash', 'size', 'encoding', 'base64', 'gzip',
                                     'null_hash', 'null_size', 'boolean_size', 'extra_key'])
def test_corrupted_database_encoding_is_rejected(compressed, mutation):
    envelope = json.loads(storage.encode_database_json(evidence()))
    if mutation == 'hash':
        envelope['sha256'] = '0' * 64
    elif mutation == 'size':
        envelope['bytes'] -= 1
    elif mutation == 'encoding':
        envelope[storage.ENCODING_KEY] = 'unsupported'
    elif mutation == 'base64':
        envelope['payload'] = 'not-base64!'
    elif mutation == 'null_hash':
        envelope['sha256'] = None
    elif mutation == 'null_size':
        envelope['bytes'] = None
    elif mutation == 'boolean_size':
        envelope['bytes'] = True
    elif mutation == 'extra_key':
        envelope['unexpected'] = 'cannot downgrade to legacy'
    else:
        raw = bytearray(base64.b64decode(envelope['payload']))
        raw[-5] ^= 0xff
        envelope['payload'] = base64.b64encode(raw).decode()
    with pytest.raises((ValueError, OSError, EOFError)):
        storage.decode_database_json(json.dumps(envelope))


def test_compressed_expansion_bound_and_failed_writer_cleanup(tmp_path, monkeypatch, compressed):
    value = evidence()
    encoded = storage.encode_database_json(value)
    path = storage.write_json_artifact(tmp_path / 'large.json', value)
    monkeypatch.setattr(config, 'MAX_EXPANDED_BYTES', 100)
    with pytest.raises(ValueError):
        storage.decode_database_json(encoded)
    with pytest.raises(ValueError):
        storage.read_json_artifact(path)
    with pytest.raises(ValueError):
        storage.write_json_artifact(tmp_path / 'rejected.json', value)
    assert not (tmp_path / 'rejected.json').exists()
    assert not (tmp_path / 'rejected.json.gz').exists()


def test_database_legacy_read_compressed_write_and_status_without_evidence_decode(isolated_data, compressed, monkeypatch):
    ident = db.create('synthetic', 'Synthetic storage', 'input.tgz')
    value = evidence()
    db.update(ident, extracted=value)
    assert db.get(ident)['extracted'] == value
    with db.connect() as conn:
        raw = conn.execute('SELECT extracted FROM installations WHERE id=?', (ident,)).fetchone()[0]
        assert json.loads(raw)[storage.ENCODING_KEY] == storage.ENCODING
        conn.execute('UPDATE installations SET extracted=? WHERE id=?', (json.dumps(value), ident))
    assert db.get(ident)['extracted'] == value
    current = db.get(ident)
    assert db.update_revision(ident, current['revision'], extracted=value)
    assert db.get(ident)['extracted'] == value
    monkeypatch.setattr(storage, 'decode_database_json', lambda value: pytest.fail('unnecessary large evidence decode'))
    assert db.get(ident, include_extracted=False)['extracted'] is None


@pytest.mark.parametrize('interrupted', [False, True])
def test_compressed_publication_keeps_authenticated_json_and_report_downloads(isolated_data, compressed, monkeypatch, interrupted):
    with db.connect() as conn:
        owner = conn.execute('SELECT id FROM users').fetchone()['id']
    ident = db.create('synthetic', 'Compressed publication', 'input.tgz', owner_id=owner,
        collections=[{'stored': 'input.tgz', 'name': 'input.tgz', 'active': True}])
    folder = isolated_data / ident / 'input'
    folder.mkdir(parents=True)
    (folder / 'input.tgz').write_bytes(package_bytes())
    db.update(ident, state='queued')
    if interrupted:
        original_publish = jobs._publish
        def stop_before_database_publication(*args, **kwargs):
            raise SystemExit(91)
        monkeypatch.setattr(jobs, '_publish', stop_before_database_publication)
        with pytest.raises(SystemExit):
            jobs.process(ident)
        monkeypatch.setattr(jobs, '_publish', original_publish)
        jobs.recover_publications()
    else:
        jobs.process(ident)
    ready = db.get(ident)
    assert ready['state'] == 'ready' and ready['generation'] == 1
    version = ready['versions'][0]
    report = isolated_data / ident / 'reports' / version['filename']
    provenance = report.parent / 'provenance.json.gz'
    assert provenance.is_file() and not (report.parent / 'provenance.json').exists()
    exact = storage.read_json_artifact(provenance)
    assert exact['extracted'] == ready['extracted']
    # Downloads and queue polling do not decode the complete DB evidence again.
    monkeypatch.setattr(storage, 'decode_database_json', lambda value: pytest.fail('download loaded whole evidence'))
    with TestClient(app) as client:
        authenticate(client)
        assert client.get(f'/installations/{ident}/status').json()['state'] == 'ready'
        response = client.get(f'/installations/{ident}/versions/1/provenance')
        assert response.status_code == 200 and response.headers['content-encoding'] == 'gzip'
        assert response.json() == exact
        assert client.get(f'/installations/{ident}/reports/1').content == report.read_bytes()
        client.cookies.clear()
        assert client.get(f'/installations/{ident}/versions/1/provenance', follow_redirects=False).status_code == 303

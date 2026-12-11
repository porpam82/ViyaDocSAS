"""Portable large normalized exports remain consumable without relaxing raw input limits."""
import argparse
from copy import deepcopy
import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from app import config, json_storage as storage
from app.platforms.sas94 import evidence
from app.platforms.sas94.cli import _json, configure_parser, execute


def bundle():
    result = evidence._adapt_collection({
        'schema': 'sas94-collection-v1', 'client': 'Synthetic example',
        'environment': 'TEST', 'hostname': 'synthetic', 'facts': [
            {'key': 'system.hostname', 'value': 'synthetic', 'host': 'synthetic',
             'status': 'confirmed', 'evidence_class': 'live_system',
             'source': {'file': '/synthetic/hostname.txt', 'sha256': 'a' * 64, 'line': 1}}]},
        {'path': 'synthetic.json', 'sha256': 'b' * 64})
    result['events'].extend({'kind': 'synthetic_diagnostic', 'id': hashlib.sha256(str(i).encode()).hexdigest()}
                            for i in range(400))
    assert evidence.validate_bundle(result)['passed']
    return result


@pytest.fixture
def small_limits(monkeypatch):
    monkeypatch.setattr(storage, 'COMPRESSION_THRESHOLD_BYTES', 256)
    monkeypatch.setattr(evidence, 'MAX_FILE_BYTES', 4096)


def assert_equivalent(original, loaded):
    for key in original.keys() - {'package_verification'}:
        assert loaded[key] == original[key]


@pytest.mark.parametrize('entry', ['directory', 'collection', 'zip', 'nested_zip', 'standalone'])
def test_large_export_reimports_through_all_existing_normalized_inputs(tmp_path, small_limits, entry):
    original = bundle()
    folder = evidence.write_bundle(original, tmp_path / 'package')
    stored = folder / 'collection.json'
    envelope = json.loads(stored.read_text())
    assert envelope[storage.ENCODING_KEY] == storage.ENCODING
    assert envelope['bytes'] > stored.stat().st_size > evidence.MAX_FILE_BYTES
    assert storage.read_json_artifact(stored) == original
    if entry in {'zip', 'nested_zip'}:
        path = tmp_path / 'package.zip'
        with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
            for item in folder.iterdir():
                archive.write(item, ('wrapper/' if entry == 'nested_zip' else '') + item.name)
    elif entry == 'standalone':
        path = tmp_path / 'renamed.json'
        path.write_bytes(stored.read_bytes())
    else:
        path = stored if entry == 'collection' else folder
    loaded = evidence.load_collection(path)
    assert_equivalent(original, loaded)
    assert loaded['package_verification']['verified'] is (entry != 'standalone')


def test_cli_consolidate_and_cli_collection_writer_roundtrip(tmp_path, small_limits):
    original = bundle()
    first = evidence.write_bundle(original, tmp_path / 'first')
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    output = tmp_path / 'consolidated'
    execute(parser.parse_args(['consolidate', str(output), str(first)]))
    assert_equivalent(original, evidence.load_collection(output))
    cli_path = tmp_path / 'collection.json'
    _json(cli_path, original)
    assert_equivalent(original, evidence.load_collection(cli_path))
    assert not (tmp_path / 'collection.json.gz').exists()


def test_large_sidecars_use_standard_gzip_and_manifest_hashes_stored_bytes(tmp_path, small_limits):
    original = bundle()
    folder = evidence.write_bundle(original, tmp_path / 'package')
    manifest = json.loads((folder / 'manifest.json').read_text())
    for row in manifest['files']:
        raw = (folder / row['path']).read_bytes()
        assert len(raw) == row['bytes']
        assert hashlib.sha256(raw).hexdigest() == row['sha256']
    assert storage.read_json_artifact(folder / 'sources.json') == original['sources']
    sidecar = _json(tmp_path / 'mapping.json', {'sources': original['sources'] * 20})
    assert sidecar.name == 'mapping.json.gz'
    assert storage.read_json_artifact(tmp_path / 'mapping.json') == {'sources': original['sources'] * 20}
    _json(tmp_path / 'manifest.json', {'schema': 'test', 'files': original['sources'] * 20})
    assert (tmp_path / 'manifest.json').is_file()


def test_small_plain_normalized_json_keeps_legacy_shape(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'COMPRESSION_THRESHOLD_BYTES', 1024 * 1024)
    original = bundle()
    folder = evidence.write_bundle(original, tmp_path / 'plain')
    assert json.loads((folder / 'collection.json').read_text()) == original
    assert_equivalent(original, evidence.load_collection(folder))
    assert not list(folder.glob('*.gz'))


@pytest.mark.parametrize('mutation', ['sha256', 'bytes', 'null_size', 'extra_key', 'version', 'payload'])
def test_tampered_standalone_envelope_never_passes_as_normalized_evidence(tmp_path, small_limits, mutation):
    encoded = json.loads(storage.encode_database_json(bundle()))
    if mutation == 'sha256':
        encoded['sha256'] = '0' * 64
    elif mutation == 'bytes':
        encoded['bytes'] -= 1
    elif mutation == 'null_size':
        encoded['bytes'] = None
    elif mutation == 'extra_key':
        encoded['untrusted'] = True
    elif mutation == 'version':
        encoded[storage.ENCODING_KEY] = 'unsupported'
    else:
        encoded['payload'] = encoded['payload'][:-10]
    path = tmp_path / 'untrusted.json'
    path.write_text(json.dumps(encoded, separators=(',', ':')))
    with pytest.raises((ValueError, OSError, EOFError)):
        evidence.load_collection(path)


def test_expansion_and_stored_size_caps_apply_to_export_and_import(tmp_path, small_limits, monkeypatch):
    original = bundle()
    path = evidence.write_collection_json(original, tmp_path / 'large.json')
    monkeypatch.setattr(config, 'MAX_EXPANDED_BYTES', 1024)
    with pytest.raises(ValueError, match='Invalid stored JSON envelope'):
        evidence.load_collection(path)
    with pytest.raises(ValueError, match='logical size'):
        evidence.write_collection_json(original, tmp_path / 'rejected.json')
    assert not (tmp_path / 'rejected.json').exists()
    monkeypatch.setattr(config, 'MAX_EXPANDED_BYTES', 1024 * 1024)
    monkeypatch.setattr(evidence, 'MAX_NORMALIZED_STORED_BYTES', path.stat().st_size - 1)
    with pytest.raises(ValueError, match='byte limit'):
        evidence.load_collection(path)
    with pytest.raises(ValueError, match='stored byte limit'):
        evidence.write_collection_json(original, tmp_path / 'rejected.json')
    assert not (tmp_path / 'rejected.json').exists()


@pytest.mark.parametrize('entry', ['plain_json', 'package_plain', 'other_member', 'nested_collection'])
def test_envelope_support_does_not_increase_untrusted_raw_member_cap(tmp_path, small_limits, entry):
    original = bundle()
    if entry == 'plain_json':
        path = tmp_path / 'plain.json'
        path.write_text(json.dumps(original))
    else:
        path = evidence.write_bundle(original, tmp_path / 'package')
        if entry == 'package_plain':
            (path / 'collection.json').write_text(json.dumps(original))
        elif entry == 'nested_collection':
            (path / 'other').mkdir()
            (path / 'other/collection.json').write_text(storage.encode_database_json(original))
        else:
            (path / 'arbitrary.json').write_text(storage.encode_database_json(original))
    with pytest.raises(ValueError, match='byte limit'):
        evidence.load_collection(path)


def test_compressed_encoding_only_accepts_normalized_collection_schema(tmp_path, small_limits):
    value = deepcopy(bundle())
    value['schema'] = 'sas94-collection-v1'
    path = tmp_path / 'untrusted.json'
    path.write_text(storage.encode_database_json(value))
    with pytest.raises(ValueError, match='must contain normalized evidence'):
        evidence.load_collection(path)


def test_modified_package_collection_fails_outer_manifest(tmp_path, small_limits):
    path = evidence.write_bundle(bundle(), tmp_path / 'package')
    collection = path / 'collection.json'
    collection.write_bytes(collection.read_bytes() + b' ')
    with pytest.raises(ValueError, match='manifest integrity mismatch'):
        evidence.load_collection(path)

"""The exact published/downloaded bytes must pass the deterministic gate."""
import hashlib
import json
from zipfile import ZipFile, ZIP_DEFLATED

import pytest
from fastapi.testclient import TestClient
from lxml import etree

from app import db, jobs
from app.main import app
from app.documents.integrity import W
from tests.support import authenticate, csrf, package_bytes, wait_ready
from tests.test_independent_output_queue import queued_job


def corrupt_settings(path):
    with ZipFile(path) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    settings = etree.fromstring(parts['word/settings.xml'])
    update = settings.find(W + 'updateFields')
    settings.remove(update)
    settings.append(update)
    parts['word/settings.xml'] = etree.tostring(settings)
    with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
        for name, raw in parts.items():
            archive.writestr(name, raw)


@pytest.mark.parametrize('mutation', ['settings', 'truncated', 'valid_changed_content'])
def test_download_checks_exact_publication_without_modifying_it(isolated_data, mutation):
    with TestClient(app) as client:
        authenticate(client)
        response = client.post('/installations', data={'csrf': csrf(client.get('/'))},
                               files={'archive': ('synthetic.tgz', package_bytes())})
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        job = db.get(ident)
        version = job['versions'][0]
        path = isolated_data / ident / 'reports' / version['filename']
        original = path.read_bytes()
        response = client.get(f'/installations/{ident}/reports/1')
        assert response.status_code == 200
        assert response.content == original
        assert response.headers['content-type'] == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        assert int(response.headers['content-length']) == len(original)
        assert '.docx' in response.headers['content-disposition']
        expected = next(item for item in version['manifest']['files'] if item['path'] == 'report.docx')
        assert hashlib.sha256(response.content).hexdigest() == expected['sha256']
        if mutation == 'settings':
            corrupt_settings(path)
        elif mutation == 'truncated':
            path.write_bytes(original[:100])
        else:
            with ZipFile(path) as archive:
                parts = {name: archive.read(name) for name in archive.namelist()}
            document = etree.fromstring(parts['word/document.xml'])
            document.find('.//' + W + 't').text = 'Synthetic altered publication'
            parts['word/document.xml'] = etree.tostring(document)
            with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
                for name, raw in parts.items():
                    archive.writestr(name, raw)
        changed = path.read_bytes()
        blocked = client.get(f'/installations/{ident}/reports/1')
        assert blocked.status_code == 409
        assert not blocked.content.startswith(b'PK')
        assert path.read_bytes() == changed
        assert db.get(ident)['generation'] == 1


def test_recovery_checks_structure_even_with_matching_file_hashes(queued_job, monkeypatch):
    data, ident, token = queued_job
    original_publish = jobs._publish
    def interrupted(*args, **kwargs):
        raise SystemExit(91)
    monkeypatch.setattr(jobs, '_publish', interrupted)
    with pytest.raises(SystemExit):
        jobs.process(ident, token)
    monkeypatch.setattr(jobs, '_publish', original_publish)
    report = next((data / ident / 'reports').glob('*/report.docx'))
    corrupt_settings(report)
    manifest_path = report.parent / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    entry = next(item for item in manifest['files'] if item['path'] == 'report.docx')
    entry.update(sha256=hashlib.sha256(report.read_bytes()).hexdigest(), size=report.stat().st_size)
    manifest_path.write_text(json.dumps(manifest))
    jobs.recover_publications()
    assert not db.get(ident)['versions']
    assert db.get(ident)['generation'] == 0


def test_failed_regeneration_preserves_previous_valid_report(queued_job, monkeypatch):
    data, ident, token = queued_job
    jobs.process(ident, token)
    previous = db.get(ident)['versions'][0]
    path = data / ident / 'reports' / previous['filename']
    original = path.read_bytes()
    renderer = jobs.render_installation
    def defective(job, extracted, output, number, **kwargs):
        result = renderer(job, extracted, output, number, **kwargs)
        corrupt_settings(output)
        return result
    monkeypatch.setattr(jobs, 'render_installation', defective)
    db.update(ident, state='queued')
    jobs.process(ident)
    job = db.get(ident)
    assert job['state'] == 'error'
    assert 'DOCX_SETTINGS_ORDER_INVALID' in job['error']
    assert job['generation'] == 1 and len(job['versions']) == 1
    assert path.read_bytes() == original


@pytest.fixture(scope='module')
def sas94_output(tmp_path_factory):
    from app.platforms.sas94.report import generate_report
    from tests.test_sas94_report_component_scope import bundle
    path = tmp_path_factory.mktemp('synthetic-publication') / 'source.docx'
    result = generate_report(bundle(), path)
    return path.read_bytes(), result['validation']


def change_core_time(path, stamp='2030-01-02T03:04:05.123456+00:00'):
    with ZipFile(path) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    core = etree.fromstring(parts['docProps/core.xml'])
    core.find('{http://purl.org/dc/terms/}modified').text = stamp
    parts['docProps/core.xml'] = etree.tostring(core)
    with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
        for name, raw in parts.items():
            archive.writestr(name, raw)


@pytest.fixture
def sas94_job(queued_job, sas94_output, monkeypatch):
    data, ident, token = queued_job
    db.update(ident, platform='sas94', customer='Synthetic')
    raw, validation = sas94_output

    def render(job, extracted, output, number, **kwargs):
        output.write_bytes(raw)
        return dict(validation=validation, extracted={}, artifacts={}, unresolved=0)

    monkeypatch.setattr(jobs, 'extract_installation', lambda *args: {})
    monkeypatch.setattr(jobs, 'render_installation', render)
    return data, ident, token


def test_sas94_bad_timestamp_before_publication_is_blocked(sas94_job, monkeypatch):
    data, ident, token = sas94_job
    render = jobs.render_installation

    def corrupt(job, extracted, output, number, **kwargs):
        result = render(job, extracted, output, number, **kwargs)
        change_core_time(output)
        return result

    monkeypatch.setattr(jobs, 'render_installation', corrupt)
    jobs.process(ident, token)
    job = db.get(ident)
    assert job['state'] == 'error' and not job['versions']
    assert 'DOCX_CORE_TIMESTAMP_INVALID' in job['error'] and '2030-' not in job['error']
    assert not (data / ident / 'reports').exists()


@pytest.mark.parametrize('stamp', ['2030-01-02T03:04:05+00:00', '2030-01-02T03:04:05Z'])
def test_sas94_changed_after_verification_cannot_publish_or_recover(sas94_job, monkeypatch, stamp):
    data, ident, token = sas94_job
    publish = jobs._publish

    def changed(ident, token, directory, manifest, **kwargs):
        change_core_time(directory / 'report.docx', stamp)
        return publish(ident, token, directory, manifest, **kwargs)

    monkeypatch.setattr(jobs, '_publish', changed)
    jobs.process(ident, token)
    assert not db.get(ident)['versions'] and db.get(ident)['state'] == 'error'
    assert 'DOCX_CHANGED_DURING_VALIDATION' in db.get(ident)['error']
    # Simulate a restart after rename but before the job recorded failure.
    db.update(ident, state='generating', job_token=token)
    # Even refreshed file checksums cannot authorize a different report.
    report = next((data / ident / 'reports').glob('*/report.docx'))
    manifest_path = report.parent / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    update_report_digest(manifest, report)
    manifest_path.write_text(json.dumps(manifest))
    calls = []

    def recovered(*args, **kwargs):
        calls.append(True)
        return publish(*args, **kwargs)

    monkeypatch.setattr(jobs, '_publish', recovered)
    jobs.recover_publications()
    assert bool(calls) == stamp.endswith('Z')
    assert not db.get(ident)['versions']


def update_report_digest(manifest, report):
    entry = next(item for item in manifest['files'] if item['path'] == 'report.docx')
    checksum = hashlib.sha256(report.read_bytes()).hexdigest()
    entry.update(sha256=checksum, size=report.stat().st_size)
    manifest['document_integrity']['document_sha256'] = checksum


def test_sas94_download_rechecks_timestamp_and_serves_validated_snapshot(sas94_job, monkeypatch):
    from fastapi import HTTPException
    from app.documents import integrity
    from app.web import routes
    data, ident, token = sas94_job
    jobs.process(ident, token)
    job = db.get(ident)
    version, = job['versions']
    path = data / ident / 'reports' / version['filename']
    original = path.read_bytes()
    monkeypatch.setattr(routes, 'own_job', lambda *args, **kwargs: job)
    validate = integrity.validate_docx_integrity

    def replace_after_validation(*args, **kwargs):
        result = validate(*args, **kwargs)
        change_core_time(path)
        return result

    monkeypatch.setattr(integrity, 'validate_docx_integrity', replace_after_validation)
    assert routes.download_report(None, ident, 1).body == original
    assert path.read_bytes() != original
    monkeypatch.setattr(integrity, 'validate_docx_integrity', validate)
    update_report_digest(version['manifest'], path)
    with pytest.raises(HTTPException) as error:
        routes.download_report(None, ident, 1)
    assert error.value.status_code == 409 and '2030-' not in error.value.detail


def test_sas94_cli_manifest_rejects_changed_document(tmp_path, sas94_output):
    from app.documents.integrity import DocxIntegrityError
    from app.platforms.sas94.cli import _manifest
    raw, validation = sas94_output
    report = tmp_path / 'report.docx'
    report.write_bytes(raw)
    change_core_time(report)
    with pytest.raises(DocxIntegrityError, match='DOCX_CHANGED_DURING_VALIDATION'):
        _manifest(tmp_path, validated_document=(report.name, validation['document_sha256']))
    assert not (tmp_path / 'manifest.json').exists()


def test_sas94_recovery_keeps_validated_report_bytes(sas94_job, sas94_output, monkeypatch):
    data, ident, token = sas94_job

    def interrupted(*args, **kwargs):
        raise SystemExit(91)

    with monkeypatch.context() as patch:
        patch.setattr(jobs, '_publish', interrupted)
        with pytest.raises(SystemExit):
            jobs.process(ident, token)
    assert not db.get(ident)['versions']
    jobs.recover_publications()
    version, = db.get(ident)['versions']
    assert (data / ident / 'reports' / version['filename']).read_bytes() == sas94_output[0]

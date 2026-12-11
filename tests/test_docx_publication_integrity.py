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

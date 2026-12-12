"""Independent output-policy and publication-recovery acceptance regressions."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import struct
import sys
from zipfile import ZipFile

from PIL import Image
from PIL.PngImagePlugin import PngInfo
import pytest

from app import config, db, jobs
from app.documents.confidentiality import sanitize_docx, validate_docx_confidentiality
from app.redaction import sanitize_source_text
from .support import package_bytes


SENTINEL = 'INDEPENDENT_CONFIDENTIAL_SENTINEL'


@pytest.mark.parametrize('property_name', ['Password', 'userPassword', 'db.password', 'api_key', 'metaPass'])
def test_custom_document_secret_property_projects_nested_value(property_name):
    parts = {'docProps/custom.xml': (
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        '<property name="' + property_name + '" pid="2" fmtid="id"><vt:lpwstr>' + SENTINEL +
        '</vt:lpwstr></property></Properties>').encode()}
    sanitize_docx(parts)
    assert SENTINEL.encode() not in b''.join(parts.values())
    assert validate_docx_confidentiality(parts)['passed']


@pytest.mark.parametrize('field', ['stringData', 'binaryData'])
def test_ambiguous_secret_fragment_without_kind_does_not_export_payload(field):
    safe = sanitize_source_text(field + ':\n  arbitrary: ' + SENTINEL + '\n')
    assert SENTINEL not in safe


def test_media_extension_does_not_authorize_an_opaque_payload():
    with pytest.raises(ValueError):
        validate_docx_confidentiality({'word/media/diagram.png': b'Not an image: ' + SENTINEL.encode()})


def test_png_secret_metadata_is_not_in_a_sanitized_package():
    output = BytesIO()
    metadata = PngInfo()
    metadata.add_text('Password', SENTINEL)
    Image.new('RGB', (2, 2), 'white').save(output, format='PNG', pnginfo=metadata)
    parts = {'word/media/diagram.png': output.getvalue()}
    sanitize_docx(parts)
    assert SENTINEL.encode() not in b''.join(parts.values())
    assert validate_docx_confidentiality(parts)['passed']


def test_unknown_jpeg_application_segment_is_not_in_a_sanitized_package():
    output = BytesIO()
    Image.new('RGB', (2, 2), 'white').save(output, format='JPEG')
    original = output.getvalue()
    opaque = SENTINEL.encode()
    # APP15 is a valid JPEG marker but Pillow does not expose it in image.info.
    image = original[:2] + b'\xff\xef' + struct.pack('>H', len(opaque) + 2) + opaque + original[2:]
    parts = {'word/media/image.jpg': image}
    sanitize_docx(parts)
    assert opaque not in b''.join(parts.values())
    assert validate_docx_confidentiality(parts)['passed']


def test_manual_structured_fragment_cannot_survive_new_word(tmp_path):
    from app.platforms.viya4.collector import extract
    from app.platforms.viya4.report import generate
    source = tmp_path / 'input.tgz'
    source.write_bytes(package_bytes())
    output = tmp_path / 'report.docx'
    generate(extract(source), {'engagement.issues_encountered':
        {'value': 'stringData:\n  arbitrary: ' + SENTINEL}}, output)
    with ZipFile(output) as archive:
        assert all(SENTINEL.encode() not in archive.read(name) for name in archive.namelist())
    assert validate_docx_confidentiality(output)['passed']


@pytest.fixture
def queued_job(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    for module in (config, db, jobs):
        monkeypatch.setattr(module, 'DATA_DIR', data)
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    db.init()
    ident = db.create('synthetic', 'Independent queue fixture', 'archive.tgz')
    source = data / ident / 'input' / 'archive.tgz'
    source.parent.mkdir(parents=True)
    source.write_bytes(package_bytes())
    token = 'independent-attempt-token'
    db.update(ident, state='extracting', job_token=token)
    return data, ident, token


def test_parent_reconciles_child_crash_after_atomic_directory_rename(queued_job, monkeypatch):
    data, ident, token = queued_job
    original_popen = subprocess.Popen

    def crash_after_rename(_argv, **kwargs):
        code = ('import os; from app import jobs; '
                'jobs._publish=lambda *a,**k: os._exit(91); '
                f'jobs.process({ident!r},{token!r})')
        return original_popen([sys.executable, '-c', code], **kwargs)

    monkeypatch.setattr(jobs.subprocess, 'Popen', crash_after_rename)
    jobs.Worker()._run_child(ident, token)
    assert len(list((data / ident / 'reports').glob('*/manifest.json'))) == 1
    jobs.recover_publications()
    result = db.get(ident)
    assert result['state'] == 'ready'
    assert len(result['versions']) == 1
    assert result['generation'] == 1
    jobs.recover_publications()
    assert len(db.get(ident)['versions']) == 1


def test_child_keeps_processing_policy_and_excludes_auth_secrets(queued_job, monkeypatch):
    _data, ident, token = queued_job
    captured = {}

    class CompletedChild:
        returncode = 0
        def poll(self):
            return 0

    def capture(_argv, **kwargs):
        captured.update(kwargs['env'])
        return CompletedChild()

    monkeypatch.setenv('MAX_EXPANDED_MB', '64')
    monkeypatch.setenv('MAX_JOB_DISK_MB', '7')
    monkeypatch.setenv('REPORT_TEMPLATE', '/synthetic/controlled-template.docx')
    monkeypatch.setenv('AUTH_BOOTSTRAP_PASSWORD', 'Synthetic secret must not reach child')
    monkeypatch.setenv('AUTH_RECOVERY_PASSWORD', 'Another synthetic secret')
    monkeypatch.setattr(jobs.subprocess, 'Popen', capture)
    jobs.Worker()._run_child(ident, token)
    assert captured.get('MAX_EXPANDED_MB') == '64'
    assert captured.get('MAX_JOB_DISK_MB') == '7'
    assert captured.get('REPORT_TEMPLATE') == '/synthetic/controlled-template.docx'
    assert 'AUTH_BOOTSTRAP_PASSWORD' not in captured
    assert 'AUTH_RECOVERY_PASSWORD' not in captured


def test_obsolete_answer_revision_cannot_publish(queued_job):
    data, ident, token = queued_job
    current = db.get(ident)
    assert db.update_revision(ident, current['revision'], answers={'field': {'value': 'newer answer'}})
    directory = data / ident / 'reports' / 'obsolete'
    directory.mkdir(parents=True)
    (directory / 'provenance.json').write_text(json.dumps({'answers': {}, 'extracted': {}}))
    manifest = {'source_revision': current['revision'], 'number': 1,
                'created_at': db.now(), 'unresolved': 0}
    assert not jobs._publish(ident, token, directory, manifest)
    assert db.get(ident)['answers']['field']['value'] == 'newer answer'
    assert not db.get(ident)['versions']


def test_timeout_preserves_original_and_previous_report(queued_job, monkeypatch):
    data, ident, token = queued_job
    original = (data / ident / 'input' / 'archive.tgz').read_bytes()
    historical = data / ident / 'reports' / 'historical.docx'
    historical.parent.mkdir(parents=True)
    historical.write_bytes(b'synthetic historical bytes remain unchanged')
    with db.connect() as conn:
        conn.execute('INSERT INTO versions (installation_id,number,created_at,filename,unresolved,answers) VALUES (?,?,?,?,?,?)',
                     (ident, 1, db.now(), historical.name, 0, '{}'))
    db.update(ident, generation=1)
    original_popen = subprocess.Popen

    def stalled_child(_argv, **kwargs):
        return original_popen([sys.executable, '-c', 'import time; time.sleep(60)'], **kwargs)

    monkeypatch.setattr(jobs.subprocess, 'Popen', stalled_child)
    monkeypatch.setenv('JOB_TIMEOUT_SECONDS', '0')
    worker = jobs.Worker()
    worker._run_child(ident, token)
    result = db.get(ident)
    assert result['state'] == 'error' and result['stage'] == 'timeout'
    assert '0 segundos (JOB_TIMEOUT_SECONDS)' in result['error']
    assert result['generation'] == 1 and len(result['versions']) == 1
    assert result['job_token'] is None and worker.child is None
    assert historical.read_bytes() == b'synthetic historical bytes remain unchanged'
    assert (data / ident / 'input' / 'archive.tgz').read_bytes() == original


def test_cpu_timeout_reports_configured_limit(queued_job, monkeypatch):
    _, ident, token = queued_job
    popen = subprocess.Popen

    def exhausted_child(_argv, **kwargs):
        return popen([sys.executable, '-c', 'import signal; signal.raise_signal(signal.SIGXCPU)'], **kwargs)

    monkeypatch.setattr(jobs.subprocess, 'Popen', exhausted_child)
    monkeypatch.setenv('JOB_TIMEOUT_SECONDS', '45')
    jobs.Worker()._run_child(ident, token)
    result = db.get(ident)
    assert result['stage'] == 'timeout'
    assert '45 segundos (JOB_TIMEOUT_SECONDS)' in result['error']


def test_recovery_rejects_tampered_finalized_report(queued_job, monkeypatch):
    data, ident, token = queued_job

    def interrupted_publication(*_args, **_kwargs):
        raise SystemExit(91)

    original_publish = jobs._publish
    monkeypatch.setattr(jobs, '_publish', interrupted_publication)
    with pytest.raises(SystemExit):
        jobs.process(ident, token)
    monkeypatch.setattr(jobs, '_publish', original_publish)
    report = next((data / ident / 'reports').glob('*/report.docx'))
    report.write_bytes(b'tampered after finalization')
    jobs.recover_publications()
    assert not db.get(ident)['versions']
    assert db.get(ident)['generation'] == 0


def test_already_reparented_runner_exits_before_touching_storage(tmp_path):
    absent_data = tmp_path / 'must-not-be-created'
    result = subprocess.run([sys.executable, '-m', 'app.job_runner', 'unused', 'unused', '-1'],
        cwd=config.ROOT, env={'DATA_DIR': str(absent_data), 'PYTHONDONTWRITEBYTECODE': '1'},
        capture_output=True, timeout=10)
    assert result.returncode == 1
    assert not absent_data.exists()


def test_runner_refuses_work_when_linux_parent_guard_fails(monkeypatch):
    from app import job_runner
    called = []

    class RejectedGuard:
        def prctl(self, *_args):
            return -1

    monkeypatch.setattr(job_runner.sys, 'argv', ['runner', 'unused', 'unused', '123'])
    monkeypatch.setattr(job_runner.os, 'getppid', lambda: 123)
    monkeypatch.setattr(job_runner.ctypes, 'CDLL', lambda *_args, **_kwargs: RejectedGuard())
    monkeypatch.setattr(jobs, 'process', lambda *_args: called.append(True))
    assert job_runner.main() == 1
    assert not called

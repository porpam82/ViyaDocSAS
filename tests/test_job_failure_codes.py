"""Durable typed failures must remain useful without exposing exception values."""
import errno
import json

import pytest

from app import config, db, jobs
from app.platforms.sas94.cover import CoverCapacityError
from app.platforms.sas94.document_validation import DocumentValidationError
from app.documents.integrity import DocxIntegrityError
from tests.support import package_bytes

SENTINEL = 'CONFIDENTIAL_SYNTHETIC_EXCEPTION_DETAIL'


@pytest.mark.parametrize('error,expected', [
    (MemoryError(SENTINEL), 'worker_memory_limit'),
    (TimeoutError(SENTINEL), 'worker_timeout'),
    (OSError(errno.ENOSPC, SENTINEL), 'worker_disk_space'),
    (OSError(errno.EDQUOT, SENTINEL), 'worker_disk_space'),
    (OSError(errno.EACCES, SENTINEL), 'validation_or_generation'),
    (ValueError('MemoryError ' + SENTINEL), 'validation_or_generation'),
    (RuntimeError(SENTINEL), 'validation_or_generation'),
    (CoverCapacityError(SENTINEL), 'cover_capacity'),
    (DocumentValidationError({'findings': [{'code': 'duplicate_technical_row', 'severity': 'critical'}]}),
     'document_validation'),
    (DocxIntegrityError([{'code': 'DOCX_SETTINGS_ORDER_INVALID'}]), 'document_integrity'),
])
@pytest.mark.parametrize('stage', ['extract', 'render'])
def test_failure_audit_distinguishes_known_types_without_exception_text(tmp_path, monkeypatch, error, expected, stage):
    folder = tmp_path / 'state'
    for module in (config, db, jobs):
        monkeypatch.setattr(module, 'DATA_DIR', folder)
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    db.init()
    ident = db.create('synthetic', 'Synthetic failure classification', 'archive.tgz')
    token = 'synthetic-failure-token'
    db.update(ident, state='extracting', job_token=token)
    def failed(*args, **kwargs):
        raise error
    monkeypatch.setattr(jobs, 'extract_installation', failed if stage == 'extract' else lambda *a: {})
    if stage == 'render':
        monkeypatch.setattr(jobs, 'render_installation', failed)
    jobs.process(ident, token)
    row = db.get(ident)
    assert row['state'] == 'error' and row['job_token'] is None and row['generation'] == 0
    assert not row['versions']
    with db.connect() as connection:
        entries = [dict(item) for item in connection.execute(
            "SELECT details FROM audit_events WHERE installation_id=? AND event='report.failed'", (ident,))]
    assert len(entries) == 1
    assert json.loads(entries[0]['details'])['reason_code'] == expected
    assert SENTINEL not in json.dumps({'row': row, 'audit': entries})
    if expected == 'cover_capacity':
        assert 'capa' in row['error'] and 'modelo aprovado' in row['error']
    elif expected == 'worker_memory_limit':
        assert 'limite de memória' in row['error']
    elif expected == 'worker_timeout':
        assert 'tempo permitido' in row['error']
    elif expected == 'worker_disk_space':
        assert 'quota de disco' in row['error']
    elif expected == 'document_validation':
        assert 'duplicate_technical_row' in row['error']
    elif expected == 'document_integrity':
        assert 'DOCX_SETTINGS_ORDER_INVALID' in row['error']


def test_exception_message_cannot_impersonate_a_document_validation_code(tmp_path, monkeypatch):
    code, message = jobs._failure_details(ValueError('duplicate_technical_row ' + SENTINEL))
    assert code == 'validation_or_generation'
    assert SENTINEL not in message and 'duplicate_technical_row' not in message


def test_successful_retry_clears_visible_failure_but_keeps_historical_audit(tmp_path, monkeypatch):
    folder = tmp_path / 'state'
    for module in (config, db, jobs):
        monkeypatch.setattr(module, 'DATA_DIR', folder)
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    db.init()
    ident = db.create('synthetic', 'Synthetic retry', 'archive.tgz')
    archive = folder / ident / 'input/archive.tgz'
    archive.parent.mkdir(parents=True)
    archive.write_bytes(package_bytes())
    db.update(ident, state='queued')
    original = jobs.extract_installation
    def failed(*args):
        raise MemoryError(SENTINEL)
    monkeypatch.setattr(jobs, 'extract_installation', failed)
    jobs.process(ident)
    assert db.get(ident)['state'] == 'error'
    monkeypatch.setattr(jobs, 'extract_installation', original)
    db.update(ident, state='queued')
    jobs.process(ident)
    row = db.get(ident)
    assert row['state'] == 'ready' and row['error'] is None
    assert row['generation'] == 1 and len(row['versions']) == 1
    with db.connect() as connection:
        entries = [dict(item) for item in connection.execute(
            'SELECT event,details FROM audit_events WHERE installation_id=? ORDER BY id', (ident,))]
    assert entries[-1]['event'] == 'report.published'
    assert any(item['event'] == 'report.failed' and json.loads(item['details'])['reason_code'] == 'worker_memory_limit'
               for item in entries)
    assert SENTINEL not in json.dumps({'row': row, 'audit': entries})

"""Progress reflects the current attempt, including across reloads and retries."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import db, jobs
from app.documents import confidentiality, integrity
from app.main import app
from tests.support import authenticate


def test_progress_follows_worker_operations(isolated_data, monkeypatch):
    ident = db.create('workspace', 'Progress', 'archive', customer='Synthetic')
    old = '2000-01-01T00:00:00+00:00'
    db.update(ident, state='regenerate', progress={'started_at': old})
    seen = []

    def observe():
        row = db.get(ident)
        assert row['progress']['started_at'] != old
        seen.append((row['state'], row['stage'], row['progress']['started_at']))

    def extract(*args):
        observe()
        return {}

    def render(job, extracted, output, number, **kwargs):
        observe()
        output.write_bytes(b'synthetic')
        return dict(extracted={}, validation={}, artifacts={}, unresolved=0)

    def verify(path):
        observe()
        return {}

    write_json = jobs._write_json
    publish = jobs._publish

    def write(path, *args, **kwargs):
        if path.name == 'provenance.json':
            observe()
        return write_json(path, *args, **kwargs)

    def publishing(*args, **kwargs):
        observe()
        return publish(*args, **kwargs)

    monkeypatch.setattr(jobs, 'extract_installation', extract)
    monkeypatch.setattr(jobs, 'render_installation', render)
    monkeypatch.setattr(confidentiality, 'validate_docx_confidentiality', verify)
    monkeypatch.setattr(integrity, 'validate_docx_integrity', verify)
    monkeypatch.setattr(jobs, '_write_json', write)
    monkeypatch.setattr(jobs, '_publish', publishing)
    jobs.process(ident)
    assert db.get(ident)['stage'] == 'complete'
    assert [stage for _, stage, _ in seen] == [
        'validation', 'word', 'verification', 'verification', 'evidence', 'publication']
    assert [state for state, _, _ in seen] == ['extracting'] + ['generating'] * 5
    assert len({start for _, _, start in seen}) == 1


def test_elapsed_and_stage_on_detail_and_status(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        with db.connect() as conn:
            owner = conn.execute('SELECT id FROM users LIMIT 1').fetchone()[0]
        ident = db.create('workspace', 'Progress', 'archive', owner_id=owner)
        url = '/installations/' + ident
        started = datetime.now(timezone.utc) - timedelta(minutes=3, seconds=10)
        db.update(ident, state='generating', stage='verification', progress={'started_at': started.isoformat()})
        status = client.get(url + '/status').json()
        assert 'verificar' in status['stage_label']
        assert status['elapsed'].startswith('3:1')
        detail = client.get(url)
        assert status['stage_label'] in detail.text and '<span>3:1' in detail.text
        db.update(ident, state='editing')
        assert client.get(url + '/status').json()['elapsed'] is None
        db.update(ident, state='extracting', stage='validation', progress={})
        status = client.get(url + '/status').json()
        assert 'recolhas' in status['stage_label'] and status['elapsed'] is None


@pytest.mark.parametrize('operation,expected', [
    ('extract_installation', 'extrair as recolhas'),
    ('render_installation', 'gerar o documento Word'),
])
def test_failure_reports_stage_without_exception_details(isolated_data, monkeypatch, operation, expected):
    ident = db.create('workspace', 'Progress', 'archive')
    db.update(ident, state='queued')

    def fail(*args, **kwargs):
        raise ValueError('/private/customer/input')

    monkeypatch.setattr(jobs, 'extract_installation', lambda *args: {})
    monkeypatch.setattr(jobs, operation, fail)
    jobs.process(ident)
    row = db.get(ident)
    assert row['state'] == 'error' and expected in row['error']
    assert 'private' not in row['error']

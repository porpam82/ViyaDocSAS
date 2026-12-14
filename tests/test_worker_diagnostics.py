"""Private diagnostics survive process boundaries without disclosing worker inputs."""
import json
import signal
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from app import db, jobs
from app.main import app
from tests.support import authenticate


def failure(ident):
    with db.connect() as conn:
        rows = conn.execute("SELECT details FROM audit_events WHERE installation_id=? AND event='report.failed'",
                            (ident,)).fetchall()
    assert len(rows) == 1
    return json.loads(rows[0][0])


@pytest.mark.parametrize('killed', [False, True])
def test_parent_retains_last_checkpoint_and_exit(isolated_data, monkeypatch, caplog, killed):
    with db.connect() as conn:
        owner = conn.execute('SELECT id FROM users LIMIT 1').fetchone()[0]
    ident = db.create('workspace', 'Synthetic', 'archive', owner_id=owner)
    db.update(ident, state='queued')
    token = 'private-test-token'
    with db.connect() as conn:
        assert jobs._claim(conn, ident, token)
    popen = subprocess.Popen
    script = """
import os, signal, subprocess, sys, time
from app import jobs
jobs.extract_installation = lambda *a: {}
def render(*args, checkpoint, **kwargs):
    checkpoint('pagination')
    time.sleep(.025)
    print('PRIVATE_INPUT', file=sys.stderr)
    if sys.argv[3] == 'kill':
        os.kill(os.getpid(), signal.SIGKILL)
    raise subprocess.CalledProcessError(17, 'PRIVATE_INPUT', stderr=b'PRIVATE_INPUT')
jobs.render_installation = render
jobs.process(sys.argv[1], sys.argv[2])
"""
    def launch(argv, **kwargs):
        return popen([sys.executable, '-c', script, ident, token, 'kill' if killed else 'fail'], **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(jobs.subprocess, 'Popen', launch)
        jobs.Worker()._run_child(ident, token)
    data = failure(ident)
    assert data['stage'] == 'word' and data['substage'] == 'pagination'
    assert data['elapsed_ms'] >= data['stage_elapsed_ms'] >= data['substage_elapsed_ms'] >= 20
    assert data['worker_exit_status'] == (-signal.SIGKILL if killed else 0)
    assert 'pagination' in caplog.text
    if killed:
        assert data['reason_code'] == 'unexpected_exit' and 'exception_class' not in data
    else:
        assert data['exception_class'] == 'CalledProcessError'
        assert data['exception_detail'] == 'subprocess_exit_17'
        assert data['traceback'].startswith('app/jobs.py:') and '<string>' not in data['traceback']
        assert 'Falha ao gerar o documento Word.' in db.get(ident)['error']
    for secret in ('PRIVATE_INPUT', token):
        assert secret not in json.dumps(data) + caplog.text
    with TestClient(app) as client:
        authenticate(client)
        for url in ('/settings', '/installations/' + ident, '/installations/' + ident + '/status'):
            response = client.get(url)
            assert response.status_code == 200
            for private in ('substage_elapsed_ms', 'worker_exit_status', 'app/jobs.py:', 'subprocess_exit_17'):
                assert private not in response.text


@pytest.mark.parametrize('step', ['report_data_preparation', 'docx_rendering',
                                  'internal_document_validation', 'publication_preparation', 'final_verification'])
def test_failure_phase_and_confidentiality(isolated_data, monkeypatch, step):
    from app.documents import confidentiality
    ident = db.create('workspace', 'Synthetic', 'archive')
    db.update(ident, state='queued')
    monkeypatch.setattr(jobs, 'extract_installation', lambda *args: {})

    def fail(*args):
        raise KeyError('PRIVATE_FIELD')

    def render(*args, checkpoint, **kwargs):
        if step in ('publication_preparation', 'final_verification'):
            return {}
        if step != 'report_data_preparation':
            checkpoint(step)
        fail()

    monkeypatch.setattr(jobs, 'render_installation', render)
    if step == 'publication_preparation':
        monkeypatch.setattr(jobs, '_publication_paths', fail)
    monkeypatch.setattr(confidentiality, 'validate_docx_confidentiality', fail)
    jobs.process(ident)
    data = failure(ident)
    assert data['substage'] == step
    assert data['stage'] == ('verification' if step == 'final_verification' else 'word')
    assert data['exception_class'] == 'KeyError' and data['exception_detail'] == 'missing_mapping_key'
    assert 'PRIVATE_FIELD' not in json.dumps(data) + db.get(ident)['error']


def test_sas94_adapter_reaches_real_render_checkpoint(isolated_data, monkeypatch):
    from app.platforms.sas94 import logo_acquisition, report

    def fail_contract():
        raise PermissionError(13, 'PRIVATE_INPUT', '/private/customer/template')

    ident = db.create('workspace', 'Synthetic', 'archive', platform='sas94')
    db.update(ident, state='queued')
    monkeypatch.setattr(jobs, 'extract_installation', lambda *args: {})
    monkeypatch.setattr(logo_acquisition, 'publication_branding', lambda bundle, *a, **kw: (bundle, None))
    monkeypatch.setattr(report, 'load_contract', fail_contract)
    jobs.process(ident)
    data = failure(ident)
    assert data['substage'] == 'docx_rendering'
    assert data['exception_class'] == 'PermissionError' and data['exception_detail'] == 'EACCES'
    assert 'app/platforms/sas94/report.py:' in data['traceback']
    assert 'PRIVATE_INPUT' not in json.dumps(data) and '/private/' not in json.dumps(data)


def test_format_rejection_retains_only_structural_details(isolated_data, monkeypatch):
    from copy import deepcopy
    from lxml import etree
    from app.platforms.sas94.remaining_sections import catalog, custom_column_widths
    from app.platforms.sas94.report import NS, W, _format_audit

    ident = db.create('workspace', 'Synthetic', 'archive')
    db.update(ident, state='queued')
    monkeypatch.setattr(jobs, 'extract_installation', lambda *args: {})

    def render(*args, checkpoint, **kwargs):
        checkpoint('internal_document_validation')
        table = etree.fromstring(catalog()['sections']['custom']['nodes'][-1].encode())
        changed = deepcopy(table)
        changed.find('w:tr[2]/w:tc[4]//w:t', NS).text = 'PRIVATE_CONTENT'*10
        custom_column_widths(changed)
        changed.find('w:tr[2]/w:tc[2]/w:tcPr/w:tcW', NS).set('{'+W+'}w', 'PRIVATE_ATTRIBUTE')
        _format_audit([table], [changed])

    monkeypatch.setattr(jobs, 'render_installation', render)
    jobs.process(ident)
    data = failure(ident)
    assert data['substage'] == 'internal_document_validation'
    assert data['exception_class'] == 'FormattingAuditError'
    assert data['exception_detail'] == (
        'formatting_mismatch property=tcPr/tcW element=tbl[1]/tr[2]/tc[2] '
        'prototype=custom.body[372]/tcPr rule=custom_column_widths')
    message = db.get(ident)['error']
    assert 'PRIVATE_' not in json.dumps(data) + message
    assert 'Falha ao gerar o documento Word.' in message and 'tcPr' not in message

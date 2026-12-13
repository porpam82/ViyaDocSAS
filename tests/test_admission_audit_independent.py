"""Independent quota admission and minimal-audit regressions."""
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import threading

from fastapi.testclient import TestClient
import pytest

from app import config, db, jobs
from app.main import app
from .support import authenticate, csrf, package_bytes, wait_ready


def new_ready(client, token, name):
    response = client.post('/installations', data={'csrf': token, 'name': name},
                           files={'archive': ('source.tgz', package_bytes())})
    assert response.status_code == 200, response.text
    ident = str(response.url).split('/')[-1]
    wait_ready(client, ident)
    return ident


@pytest.mark.parametrize('policy', ['queue', 'storage'])
def test_generation_without_upload_still_requires_resource_admission(isolated_data, monkeypatch, policy):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        ident = new_ready(client, token, 'Admission fixture')
        before = db.get(ident)
        old_report = client.get(f'/installations/{ident}/reports/1').content
        app.state.worker.close()
        if policy == 'queue':
            monkeypatch.setenv('MAX_QUEUED_JOBS', '0')
        else:
            monkeypatch.setattr(config, 'MAX_STORAGE_BYTES', 0)
        client.post(f'/installations/{ident}/generate',
                    data={'csrf': token, 'revision': before['revision']}, follow_redirects=False)
        after = db.get(ident)
        assert after['state'] == 'ready'
        assert after['revision'] == before['revision']
        assert after['generation'] == before['generation'] == 1
        assert client.get(f'/installations/{ident}/reports/1').content == old_report


def test_parallel_generations_cannot_exceed_admitted_queue_capacity(isolated_data, monkeypatch):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        identifiers = [new_ready(client, token, f'Concurrent fixture {i}') for i in range(2)]
        revisions = {ident: db.get(ident)['revision'] for ident in identifiers}
        app.state.worker.close()
        monkeypatch.setenv('MAX_QUEUED_JOBS', '1')
        gate = threading.Barrier(2)

        def generate(ident):
            gate.wait(timeout=5)
            return client.post(f'/installations/{ident}/generate',
                data={'csrf': token, 'revision': revisions[ident]}, follow_redirects=False)

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(generate, identifiers))
        jobs = [db.get(ident) for ident in identifiers]
        assert sum(job['state'] == 'queued' for job in jobs) == 1
        assert sum(job['revision'] != revisions[job['id']] for job in jobs) == 1
        assert sum(response.status_code == 303 for response in results) == 1
        assert all(job['generation'] == 1 for job in jobs)


def test_audit_rejects_arbitrary_sensitive_detail_fields(isolated_data):
    for details in ({'password': 'synthetic'}, {'filename': 'private/source.tgz'},
                    {'source_count': {'unexpected': 'nested'}}):
        with pytest.raises(ValueError, match='Unsupported audit detail'):
            db.audit('installation.saved', actor='synthetic', details=details)
    db.audit('installation.saved', actor='synthetic', details={'revision': 2, 'source_count': 1})
    with db.connect() as conn:
        rows = conn.execute("SELECT details FROM audit_events WHERE actor='synthetic'").fetchall()
    assert len(rows) == 1
    assert json.loads(rows[0][0]) == {'revision': 2, 'source_count': 1}


def test_runner_installs_real_os_memory_and_cpu_limits():
    code = '''
import json, os, resource, sys, types
fake = types.ModuleType('app.jobs')
def probe(*args):
    try:
        bytearray(128 * 1024 * 1024)
        blocked = False
    except MemoryError:
        blocked = True
    print(json.dumps({'memory': resource.getrlimit(resource.RLIMIT_AS),
                      'cpu': resource.getrlimit(resource.RLIMIT_CPU), 'blocked': blocked}))
fake.process = probe
sys.modules['app.jobs'] = fake
from app import job_runner
sys.argv = ['runner', 'unused', 'unused', str(os.getppid())]
raise SystemExit(job_runner.main())
'''
    result = subprocess.run([sys.executable, '-c', code], cwd=config.ROOT,
        env={'JOB_MEMORY_MB': '96', 'JOB_TIMEOUT_SECONDS': '3', 'PYTHONDONTWRITEBYTECODE': '1'},
        capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    limits = json.loads(result.stdout)
    assert limits['memory'] == [96 * 1024 * 1024] * 2
    assert limits['cpu'] == [3, 4]
    assert limits['blocked']


def test_disk_monitor_stops_attempt_without_erasing_original(isolated_data, monkeypatch):
    with db.connect() as conn:
        owner = conn.execute('SELECT id FROM users').fetchone()[0]
    ident = db.create('synthetic', 'Disk limit fixture', 'source.tgz', owner_id=owner)
    original = isolated_data / ident / 'input' / 'archive.tgz'
    original.parent.mkdir(parents=True)
    original.write_bytes(b'original synthetic bytes')
    token = 'synthetic-disk-attempt'
    db.update(ident, state='extracting', job_token=token)
    original_popen = subprocess.Popen

    def excessive_child(_argv, **kwargs):
        target = isolated_data / ident / 'attempts' / token / 'oversized.bin'
        code = (f'from pathlib import Path; import time; p=Path({str(target)!r}); '
                'p.parent.mkdir(parents=True); p.write_bytes(b"x" * 1024); time.sleep(60)')
        return original_popen([sys.executable, '-c', code], **kwargs)

    monkeypatch.setattr(jobs.subprocess, 'Popen', excessive_child)
    monkeypatch.setattr(config, 'MAX_JOB_DISK_BYTES', 512)
    worker = jobs.Worker()
    worker._run_child(ident, token)
    current = db.get(ident)
    assert current['state'] == 'error'
    assert current['stage'] == 'resource_limit'
    assert current['job_token'] is None and worker.child is None
    assert original.read_bytes() == b'original synthetic bytes'
    with db.connect() as conn:
        event = conn.execute("SELECT details FROM audit_events WHERE installation_id=? AND event='report.failed'", (ident,)).fetchone()
    assert json.loads(event[0])['reason_code'] == 'resource_limit'


def test_unexpected_child_exit_is_recorded_without_raw_diagnostics(isolated_data, monkeypatch):
    with db.connect() as conn:
        owner = conn.execute('SELECT id FROM users').fetchone()[0]
    ident = db.create('synthetic', 'Child failure fixture', 'source.tgz', owner_id=owner)
    token = 'synthetic-failed-attempt'
    db.update(ident, state='extracting', job_token=token)

    class FailedChild:
        returncode = 91
        def poll(self):
            return 91

    monkeypatch.setattr(jobs.subprocess, 'Popen', lambda *_args, **_kwargs: FailedChild())
    jobs.Worker()._run_child(ident, token)
    assert db.get(ident)['state'] == 'error'
    with db.connect() as conn:
        events = conn.execute("SELECT details FROM audit_events WHERE installation_id=? AND event='report.failed'", (ident,)).fetchall()
    assert len(events) == 1
    details = json.loads(events[0][0])
    assert details['reason_code'] == 'unexpected_exit'
    assert details['worker_exit_status'] == 91
    assert set(details) == {'reason_code', 'worker_exit_status', 'revision', 'stage', 'substage',
                            'stage_elapsed_ms', 'elapsed_ms', 'substage_elapsed_ms'}


def test_fast_publication_cannot_bypass_attempt_disk_budget(isolated_data, monkeypatch):
    ident = db.create('synthetic', 'Fast budget fixture', 'source.tgz')
    source = isolated_data / ident / 'input' / 'archive.tgz'
    source.parent.mkdir(parents=True)
    original = package_bytes()
    source.write_bytes(original)
    db.update(ident, state='queued')
    monkeypatch.setattr(config, 'MAX_JOB_DISK_BYTES', 1)
    # This deliberately calls the child entry directly: a publication boundary
    # must enforce its own budget even if a fast render evades parent polling.
    jobs.process(ident)
    result = db.get(ident)
    assert not result['versions'] and result['generation'] == 0
    assert result['state'] == 'error'
    assert source.read_bytes() == original

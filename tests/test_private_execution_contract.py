"""Real kernel-state checks without causing a crash or creating a core dump."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.skipif(sys.platform != 'linux', reason='Production worker uses Linux prctl')
def test_worker_disables_dumps_and_children_inherit_hard_core_limit(tmp_path):
    runner = tmp_path/'check_worker.py'
    runner.write_text('''import ctypes, json, os, resource, subprocess, sys
from app.job_runner import protect_private_worker
assert protect_private_worker(os.getppid())
libc=ctypes.CDLL(None)
assert libc.prctl(3,0,0,0,0)==0
assert resource.getrlimit(resource.RLIMIT_CORE)==(0,0)
child=subprocess.run([sys.executable,'-c',
    'import json,resource; print(json.dumps(resource.getrlimit(resource.RLIMIT_CORE)))'],
    check=True,capture_output=True,text=True)
print(json.dumps({'dumpable':libc.prctl(3,0,0,0,0),'core_limit':list(resource.getrlimit(resource.RLIMIT_CORE)),
    'child_core_limit':json.loads(child.stdout)}))
''')
    result = subprocess.run([sys.executable, str(runner)], check=True, capture_output=True,
        text=True, env={**os.environ, 'PYTHONPATH':str(Path(__file__).resolve().parents[1])})
    assert json.loads(result.stdout) == {'dumpable':0,'core_limit':[0,0],'child_core_limit':[0,0]}
    assert not list(tmp_path.glob('core*'))


def test_private_worker_refuses_processing_when_dump_protection_fails(monkeypatch):
    from app import job_runner
    calls=[]
    monkeypatch.setattr(job_runner.os,'getppid',lambda:123)
    monkeypatch.setattr(job_runner.sys,'argv',['runner','installation','token','123'])
    monkeypatch.setattr(job_runner,'protect_private_worker',lambda parent:False)
    from app import jobs
    monkeypatch.setattr(jobs,'process',lambda *args:calls.append(args))
    assert job_runner.main()==1
    assert calls==[]


def test_private_worker_refuses_unexpected_parent_before_loading_job(monkeypatch):
    from app import job_runner
    calls=[]
    monkeypatch.setattr(job_runner.os,'getppid',lambda:124)
    monkeypatch.setattr(job_runner.sys,'argv',['runner','installation','token','123'])
    monkeypatch.setattr(job_runner,'protect_private_worker',lambda parent:calls.append(parent))
    assert job_runner.main()==1
    assert calls==[]

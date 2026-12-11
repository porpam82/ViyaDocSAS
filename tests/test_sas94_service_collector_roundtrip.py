"""Actual Collector archives import stable selected Java identities in both modes."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest

from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('content',['extracts','original'])
def test_normal_collector_archive_roundtrip_preserves_selected_effective_identity(tmp_path,content):
    config=tmp_path/'config'
    instance=config/'Web/WebAppServer/SASServer8_3'
    (instance/'bin').mkdir(parents=True)
    script=instance/'bin/tcruntime-ctl.sh'
    script.write_text('#!/bin/sh\necho "Usage: tcruntime-ctl.sh {start|stop|status}"\n')
    script.chmod(0o700)
    (config/'sas.servers').write_text('start_servers()\n{\n'+str(script)+' start\n}\ncase "$1" in\nstart)\nstart_servers;\n;;\nesac\n')
    tools=tools_path(tmp_path,optional=('sha256sum','readlink'))
    actor=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)', '-Dcatalina.base='+str(instance)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        ps=tools/'ps';ps.unlink()
        ps.write_text('#!/bin/sh\ncase "$*" in\n'+
                      '  "-eo pid=,ppid=,user=,comm=") printf "%s 1 service-user java\\n" '+str(actor.pid)+';;\n'+
                      '  "-p '+str(actor.pid)+' -o euid=,euser:128=") printf "%s service-user\\n" '+str(os.geteuid())+';;\n'+
                      '  *) exit 1;;\nesac\n')
        ps.chmod(0o700)
        result,destination=run(tmp_path,'--roles','middle-tier','--config-root',config,'--skip-sas','--file-content',content,tools=tools,timeout=70)
        assert result.returncode==0,result.stdout+result.stderr
        directory,archives,bundle=package(destination)
        assert archives
        identities=bundle['inventories'].get('service_runtime_identities',[])
        identity,=[item for item in identities if item['binding_path']==str(instance)]
        assert identity['effective_user']=='service-user'
        assert identity['pid']==actor.pid and identity['identity_stable']
        assert identity['source']['path']=='collection/services/process-identities.tsv'
        raw=(directory/'collection/services/process-identities.tsv').read_text()
        assert len(raw.splitlines())==1 and len(raw.split('\t'))==7
        inventory=[json.loads(line) for line in (directory/'evidence/files.jsonl').read_text().splitlines()]
        assert next(row for row in inventory if row['path']==str(script))['executable_by_collector'] is True
    finally:
        actor.terminate();actor.wait(timeout=10)

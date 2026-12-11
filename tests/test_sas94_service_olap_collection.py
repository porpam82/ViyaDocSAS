"""Known controller-selected files must survive the normal archive workflow."""
import json

import pytest

from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('content', ['extracts', 'original'])
@pytest.mark.parametrize('relative,label', [('FinanceContext/OLAPServer/OLAPServer.sh','SAS OLAP Server'),
    ('ConnectSpawner/ConnectSpawner.sh','SAS/CONNECT Spawner'),
    ('Web/Applications/SASWIPSchedulingServices9.4/dip/DIPJobRunner.sh',
     'SAS Web Infrastructure Platform Scheduling Services - DIP Job Runner'),
    ('Nested/Lev9/Web/activemq/bin/activemq','SAS JMS Broker'),
    ('Nested/Lev9/Web/WebServer/bin/httpdctl','SAS Web Server Configuration')])
def test_normal_collection_preserves_control_source_and_membership(tmp_path, content, relative, label):
    root = tmp_path/'config'
    control = root/relative
    folder = control.parent
    folder.mkdir(parents=True)
    marker = tmp_path/'must-not-execute'
    control.write_text('#!/bin/sh\ntouch '+str(marker)+'\necho "Usage: '+control.name+' {start|stop|status}"\n')
    control.chmod(0o700)
    (folder/'OLAPServer_usermods.sh').write_text('CUSTOM_ENV=optional\n')
    (root/'sas.servers').write_text('SERVICE_DIR='+str(folder)+'\nstart_servers()\n{\n'
        'if [ -x "$SERVICE_DIR/'+control.name+'" ]; then\n'
        '"$SERVICE_DIR/'+control.name+'" start\nfi\n}\n'
        'case "$1" in\nstart)\nstart_servers;\n;;\nesac\n')
    local_tools = tools_path(tmp_path, optional=('sha256sum', 'readlink'))
    # A synthetic collection must not discover the test runner's real SAS
    # processes or use their installation roots in original-content mode.
    (local_tools/'ps').unlink()
    (local_tools/'ps').write_text('#!/bin/sh\nexit 0\n')
    (local_tools/'ps').chmod(0o700)
    sas_home = tmp_path/'empty-synthetic-home'
    sas_home.mkdir()
    result, destination = run(tmp_path, '--roles', 'compute,middle-tier', '--config-root', root,
                              '--sas-home', sas_home, '--skip-sas', '--file-content', content,
                              tools=local_tools, timeout=70)
    assert result.returncode == 0, result.stdout+result.stderr
    directory, archives, bundle = package(destination)
    assert archives and not marker.exists()
    observations = [json.loads(line) for line in (directory/'evidence/files.jsonl').read_text().splitlines()]
    observed, = [row for row in observations if row['path'] == str(control)]
    assert len(observed['sha256']) == 64 and observed['executable_by_collector'] is True
    data = RemainingData(Resolver(bundle, {}))
    host = bundle['hosts'][0]['hostname']
    row, = [row for row in data.services(host) if row['script'].get('value') == str(control)]
    assert row['type']['value'] == label
    assert row['script']['membership_established'] and not row['script']['highlight']
    assert 'start' in row['operands']['value'] and 'status' in row['operands']['value']
    assert not any('usermods' in (row['script'].get('value') or '') for row in data.services(host))

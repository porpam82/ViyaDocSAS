"""Isolated current-control fixtures. No SAS or Grid commands are executed."""
import json
import pytest

from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import NS, text_of
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('content', ['original','extracts'])
def test_current_controls(tmp_path,content):
    root=tmp_path/'config'
    home=tmp_path/'home'
    home.mkdir()
    marker=tmp_path/'never_execute'
    paths={
        'ConnectSpawner/ConnectSpawner_usermods.sh':'export CERT_HOME=/synthetic/certs\n',
        'Web/WebAppServer/SASServer83_4/conf/startup.prerequisites':'SharedServices=db.example:9876\n',
        'lsf/edition/etc/lsf_daemons':'#!/bin/sh\ntouch '+str(marker)+'\nSERVERUSER=control27\necho "Usage: lsf_daemons {start|stop|status}"\n'}
    for rel,value in paths.items():
        for prefix in ('Lev8','ORIGINAL','backup','history','Lev8.ORIGINAL','backup-2024'):
            p=root/prefix/rel
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(value)
            p.chmod(0o700)
    tools=tools_path(tmp_path,optional=('sha256sum','readlink'))
    (tools/'ps').unlink()
    (tools/'ps').write_text('#!/bin/sh\nexit 0\n')
    (tools/'ps').chmod(0o700)
    result,dest=run(tmp_path,'--roles','compute,middle-tier,grid','--config-root',root,
                    '--sas-home',home,'--skip-sas','--file-content',content,tools=tools,timeout=70)
    assert result.returncode==0,result.stdout+result.stderr
    directory,_,data=package(dest)
    assert not marker.exists()
    inventory=[json.loads(line) for line in (directory/'evidence/files.jsonl').read_text().splitlines()]
    for rel in paths:
        matched=[x for x in inventory if x['path'].endswith('/'+rel) and x.get('sha256')]
        assert [x['path'] for x in matched]==[str(root/'Lev8'/rel)]
        assert matched[0]['content_status']==('original' if content=='original' else 'sanitized_fields')
    actions=data['inventories']['service_actions']
    assert any('status' in a['actions'] and a['source']['path'].endswith('/lsf_daemons') for a in actions)
    assert any(a['key']=='sas.service.account' and a['value']['name']=='control27' for a in data['facts'])
    assert any(a['key']=='configuration.SharedServices' and a['value']=='db.example:9876' for a in data['facts'])


def test_scheduling_server_administration():
    from tests.test_sas94_service_configuration import model, startup_facts, controller
    path='/customer/Lev9/SchedulingServer/SchedulingServer.sh'
    installer=dict(key='sas.installer_account',value='admin78',host='node-a',status='confirmed',
                   evidence_class='installation_registry',source={'file':'registry.xml','line':7})
    data=model(startup_facts(controller(path))+[installer])
    nodes,_=render('services',data,'node-a')
    rows=next(n for n in nodes if n.tag.endswith('tbl')).findall('w:tr',NS)[1:]
    assert [text_of(r.findall('w:tc',NS)[3]) for r in rows if text_of(r.findall('w:tc',NS)[1])==path]==['admin78']


def test_lsf_script_account_and_operands():
    from tests.test_sas94_report_applicability import HOST, component, fact, model
    path = '/grid/bin/lsf_daemons'
    unit = fact('sas.services', dict(Id='lsfd.service', FragmentPath='/units/lsfd.service',
                ActiveState='active', executable=path, After='network.target'), 'unit', kind='live_system')
    data = model(unit, component('/grid/etc', 'lsf_cluster', 'lsf.conf'),
                 fact('sas.installer_account', 'other78', 'registry.xml', kind='installation_registry'),
                 fact('sas.service.account', dict(name='control27', variable='SERVERUSER'), path),
                 fact('sas.service.actions', dict(actions=['start','stop','status'],
                      scope='documented_public_usage'), path))
    nodes, _ = render('services', data, HOST)
    rows = next(n for n in nodes if n.tag.endswith('tbl')).findall('w:tr', NS)[1:]
    assert [[text_of(c) for c in r.findall('w:tc', NS)[2:]] for r in rows
            if text_of(r.findall('w:tc', NS)[1]) == path] == [['start, stop, status','control27','']]

"""Service source mapping and portable collection; no live SAS test."""
import json
from copy import deepcopy
import shutil
import pytest

from app.platforms.sas94.evidence import _adapt_collection, _Output, _finish, consolidate
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.service_configuration import service_label
from tests.test_sas94_key_configuration import sample
from tests.test_sas94_remaining_sections import fixture


def file_evidence(path, *, host='node-a', exists=True, status='confirmed'):
    return {'key':'inventory.configuration_file_references',
            'value':{'path':path,'directory':False,'existence_verified':exists},
            'host':host,'status':status,'evidence_class':'file_inventory',
            'source':{'file':'inventory.txt','sha256':'a'*64,'line':17}}


def model(facts, base=None):
    # These synthetic fixtures model a complete, hash-backed collection capture;
    # automatic service membership no longer trusts an isolated legacy claim.
    facts=deepcopy(facts)
    for fact in facts:
        fact.setdefault('source',{}).setdefault('collected_utc','2026-11-02T00:00:00Z')
        fact['source'].setdefault('sha256','a'*64)
        fact['source'].setdefault('line',1)
    imported=_adapt_collection({'schema':'sas94-collection-v1','hostname':'node-a',
        'client':'Example','environment':'TEST','facts':facts,
        'collected_utc':'2026-11-02T00:00:00Z','collection_id':'synthetic-service-capture'},
        {'path':'collection.json','sha256':'a'*64})
    imported['facts']=[f for f in imported['facts'] if f['key']!='inventory.configuration_file_references']
    # Offline path inventory uses the normalized row API, not a Shell fact key.
    for fact in facts:
        if fact['key']=='inventory.configuration_file_references':
            source=next(s for s in imported['sources'] if s['path']=='inventory.txt')
            _Output(imported,source,fact['host']).record('configuration_file_references',
                fact['value'],line=17,status=fact['status'],evidence_class='file_inventory')
    _finish(imported)
    return RemainingData(Resolver(consolidate([base or sample(),imported]),{}))


def startup_facts(script,source='/customer/Lev9/sas.servers',host='node-a'):
    from tests.test_sas94_shell_files import parse
    rows=parse(script,'startup',source=source,host=host)[0]
    observed={source,*[row['value']['script'] for row in rows if row['key']=='sas.startup.services']}
    for line,path in enumerate(sorted(observed),1):
        rows.append({'key':'inventory.collection_files','value':{'path':path,'bytes':500,'sha256':'a'*64,
                     'executable_by_collector':True,'status':'completed','rule':'service_startup',
                     'host':host,'collected_utc':'2026-11-02T00:00:00Z'},
                     'host':host,'status':'confirmed','evidence_class':'collection_inventory',
                     'source':{'file':'evidence/files.jsonl','sha256':'b'*64,'line':line,'collected_utc':'2026-11-02T00:00:00Z'}})
    return rows


def controller(path='/customer/Lev9/SASMeta/MetadataServer/MetadataServer.sh'):
    return ('LEVELDIR=/customer/Lev9\nSTARTCMD=start\n'
            'start_servers()\n{\n"'+path+'" $STARTCMD >/dev/null 2>&1\nreturn 0;\n}\n'
            'case "$1" in\nstart)\nstart_servers;\n;;\nesac\n')


@pytest.mark.parametrize('folder', ['ORIGINAL', 'history', 'backup-2024'])
def test_archived_controllers_and_launchers_are_not_current(folder):
    root = '/customer/Lev9/' + folder
    launcher = root + '/ObjectSpawner/ObjectSpawner.sh'
    assert service_label(launcher) is None
    for facts in (startup_facts(controller(), source=root+'/sas.servers'), startup_facts(controller(launcher))):
        assert not any(row['script']['value'] for row in model(facts).services('node-a'))


def test_inventory_and_metadata_launchers_are_not_startup_membership(tmp_path):
    base=fixture(tmp_path)
    paths=['/customer/Lev9/ObjectSpawner/ObjectSpawner.sh',
           '/customer/Lev9/SASApp/WorkspaceServer/WorkspaceServer.sh']
    rows=model([file_evidence(p) for p in paths],base).services('node-a')
    assert len(rows)==1 and all(v['value'] is None for v in rows[0].values())


def test_owner_assumption_restores_only_local_service_candidates_with_yellow_membership():
    spawner='/customer/Lev9/ObjectSpawner/ObjectSpawner.sh'
    workspace='/customer/Lev9/SASApp/WorkspaceServer/WorkspaceServer.sh'
    remote='/customer/Lev9/Web/WebAppServer/Remote/bin/tcruntime-ctl.sh'
    assumption={'key':'report.startup_candidate_review','value':'yes','host':'node-a',
                'status':'confirmed','evidence_class':'manual_user','method':'manual',
                'source':{'file':'owner.json','locator':'explicit provisional lab-reference authorization'}}
    evidence=[file_evidence(spawner),file_evidence(workspace),file_evidence(remote,host='other')]
    rows=model([*evidence,assumption]).services('node-a')
    assert len(rows)==1 and rows[0]['script']['value']==spawner
    assert rows[0]['type']['highlight'] and rows[0]['type']['membership_status']=='assumed'
    assert rows[0]['script']['status']=='confirmed' and not rows[0]['script'].get('highlight')
    assert any(s['path']=='owner.json' for s in rows[0]['type']['sources'])
    for invalid in ({**assumption,'host':'other'}, {**assumption,'evidence_class':'recorded_configuration'}):
        assert not any(r['script']['value'] for r in model([*evidence,invalid]).services('node-a'))
    # Actual controller evidence takes precedence over the provisional example.
    actual='/customer/Lev9/Web/WebAppServer/Blue/bin/tcruntime-ctl.sh'
    rows=model([*evidence,assumption,*startup_facts(controller(actual))]).services('node-a')
    assert {r['script']['value'] for r in rows if r['script']['value']}=={actual}


def test_direct_main_invocation_uses_source_lines_and_preserves_unknown_columns():
    path='/customer/Lev9/Web/WebAppServer/Blue/bin/tcruntime-ctl.sh'
    rows=model(startup_facts(controller(path))).services('node-a')
    r=next(r for r in rows if r['script']['value']==path)
    assert r['type']['value']=='SAS Web Application Server: Blue'
    assert r['operands']['value']=='start'
    assert r['run_as']['value'] is None and r['depends_on']['value'] is None
    assert any(source['path']=='/customer/Lev9/sas.servers' and source['line']==5 for source in r['script']['sources'])
    assert any(r['script']['value'] is None for r in rows)  # incomplete overall list
    assert not any(r['script']['value'] for r in model(startup_facts(controller(path),host='remote')).services('node-a'))


def test_dormant_functions_companions_and_conditional_branches_require_review():
    from tests.test_sas94_shell_files import values
    raw=controller()
    dormant=raw[:raw.index('case "$1"')]
    for source,text in [('/customer/Lev9/sas.servers',dormant),
                        ('/customer/Lev9/sas.servers.mid',raw),
                        ('/customer/Lev9/sas.servers',raw.replace('return 0;', 'if false; then\nreturn 0;\nfi')),
                        ('/customer/Lev9/sas.servers','. /outside/settings\n'+raw)]:
        facts=startup_facts(text,source)
        assert not values(facts,'sas.startup.services')
        assert values(facts,'sas.startup.assessment')[0]['complete'] is False


def test_secrets_multiline_text_and_unresolved_variables_cannot_create_members():
    from tests.test_sas94_shell_files import values
    raw=controller('$UNKNOWN/MetadataServer.sh')
    assert not values(startup_facts(raw),'sas.startup.services')
    for unsafe in ["cat <<'EOF'\n"+controller()+"EOF\n", "VALUE='\n"+controller()+"'\n"]:
        assert not values(startup_facts(unsafe),'sas.startup.services')
    facts=startup_facts('PASSWORD=SERVICE_PRIVATE_SENTINEL\n'+controller())
    assert 'SERVICE_PRIVATE_SENTINEL' not in json.dumps(facts)


@pytest.mark.parametrize('engine',['gawk','busybox'])
def test_startup_mode_on_posix_and_busybox_awk(engine):
    from tests.test_sas94_shell_files import parse,values
    if not shutil.which(engine):pytest.skip('Optional AWK test engine unavailable')
    command=['gawk','--posix'] if engine=='gawk' else ['busybox','awk']
    rows,_=parse(controller(),'startup',source='/customer/Lev9/sas.servers',executable=command)
    assert len(values(rows,'sas.startup.services'))==1


def test_original_lab_templates_are_reference_only_and_preserve_selected_calls():
    from pathlib import Path
    from tests.test_sas94_shell_files import values
    root=Path(__file__).resolve().parents[1]/'cases/sas94/Utilities/script_templates'
    if not root.exists():
        import pytest
        pytest.skip('Private laboratory reference is not included in source checkout')
    raw=(root/'sas.servers.mid.template').read_text()
    facts=startup_facts(raw,source='/reference/sas.servers.mid.template')
    assert not values(facts,'sas.startup.services')
    statements=values(facts,'sas.startup.statements')
    assert any(r['text']=='start_saswebappsrv;' for r in statements)
    assert any('tcruntime-ctl.sh' in r['text'] for r in statements)


def test_systemd_enriches_only_exact_startup_member_and_keeps_relation_labels():
    path='/customer/start'
    unit={'name':'sas-example.service','executable':path,'User':'service-account',
          'Requires':'network.target','Wants':'audit.service','After':'network.target'}
    facts=startup_facts(controller(path))+[
        {'key':'sas.services','value':unit,'host':'node-a','status':'confirmed',
         'evidence_class':'live_system','source':{'command':['systemctl','show','sas-example.service']}}]
    rows=model(facts).services('node-a');r=next(r for r in rows if r['script']['value']==path)
    assert r['run_as']['value']=='service-account'
    assert r['depends_on']['value']=='Requires: network.target\nWants: audit.service\nAfter: network.target'
    unit['executable']='/other/start'
    assert not any(r['script']['value']=='/other/start' for r in model(facts).services('node-a'))


def test_portable_collection_retains_control_paths_without_executing_scripts(tmp_path):
    from tests.test_sas94_shell_entry import run, package, tools_path
    config=tmp_path/'config/Lev9'
    home=tmp_path/'home'
    relative=['Web/SASEnvironmentManager/agent-5.8/bin/hq-agent.sh',
              'Web/SASEnvironmentManager/server-5.8/bin/hq-server.sh',
              'Web/geode/instances/ins_custom/geode-locator.sh',
              'Web/activemq/bin/activemq','Web/WebServer/bin/httpdctl',
              'Web/WebAppServer/Blue/bin/tcruntime-ctl.sh',
              'DeploymentTesterServer/DeploymentTesterServer.sh',
              'Applications/SASInformationRetrievalStudioforSAS/IRStudio.sh']
    paths=[config/p for p in relative]+[home/'SASDeploymentAgent/9.4/agent.sh']
    marker=tmp_path/'must-not-execute'
    for p in paths:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text('#!/bin/sh\ntouch '+str(marker)+'\nPASSWORD=SERVICE_PRIVATE_SENTINEL\n')
    control=config/'sas.servers'
    control.write_text(controller(str(paths[5])))
    (config/'sas.servers.pre').write_text('# Preamble\n'+controller(str(paths[0])))
    (config/'sas.servers.mid').write_text('# Midtier\n'+controller(str(paths[1])))
    result,destination=run(tmp_path,'--roles','auto','--config-root',config,
                           '--sas-home',home,'--skip-sas',tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=90)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(destination)
    assert not marker.exists()
    assert 'SERVICE_PRIVATE_SENTINEL' not in json.dumps(bundle)
    entries=[json.loads(l) for l in (directory/'evidence/files.jsonl').read_text().splitlines()]
    for p in paths:
        record=next(r for r in entries if r['path']==str(p))
        assert record['rule'].startswith('service_')
        assert record['sha256'] and record['bytes']==p.stat().st_size
    mapped=RemainingData(Resolver(bundle,{})).services(bundle['hosts'][0]['hostname'])
    assert {r['script']['value'] for r in mapped if r['script']['value']} == {str(paths[5]),str(paths[-1])}
    assert all(any(r['path']==str(config/name) and r['collected_content'] for r in entries) for name in ('sas.servers','sas.servers.pre','sas.servers.mid'))
    assert (directory/'collection/services/facts.jsonl').exists()
    assert archives and bundle['package_verification']['verified']

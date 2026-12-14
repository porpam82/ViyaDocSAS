"""Service actions and proposed report values keep their evidence strength."""
import json
import shutil
import pytest

from tests.test_sas94_shell_files import parse, values
from tests.test_sas94_service_configuration import model, file_evidence, startup_facts, controller


SCRIPT = '''JAVA_HOME=/runtime/java
ACTION="$1"
case "$ACTION" in
 start|stop)
   :
   ;;
 restart) : ;;
 status)
   case "$MODE" in
     internal_only) : ;;
   esac
   ;;
 *) : ;;
esac
'''


@pytest.mark.parametrize('engine', ['gawk', 'busybox'])
def test_literal_action_dispatch_and_environment_are_preserved(engine):
    if not shutil.which(engine):pytest.skip('Optional AWK engine unavailable')
    command=[engine,'--posix'] if engine=='gawk' else [engine,'awk']
    rows,_=parse(SCRIPT,'service_control',source='/customer/control.sh',executable=command)
    actions=values(rows,'sas.service.actions')
    assert [a for r in actions for a in r['actions']]==['start','stop','restart','status']
    assert all(not r['complete'] and not r['runtime_tested'] for r in actions)
    assert all(r['dispatcher_line']==3 and r['argument_alias_line']==2 for r in actions)
    assert {'key':'JAVA_HOME','value':'/runtime/java','scope':'literal_source_not_executed','effective_state_verified':False} in values(rows,'sas.configuration')


def test_sensitive_inner_case_multiline_and_heredoc_do_not_supply_options(tmp_path):
    marker=tmp_path/'must-not-execute'
    raw='''case "$1" in
start)
case "$PASSWORD" in
 SECRET_SENTINEL) : ;;
esac
;;
stop) : ;;
esac
'''+f'touch {marker}\nPASSWORD=PRIVATE_SENTINEL\n'
    rows,text=parse(raw,'service_control')
    assert [a for r in values(rows,'sas.service.actions') for a in r['actions']]==['start','stop']
    assert not marker.exists() and 'SENTINEL' not in text
    for prefix,suffix in [("cat <<'EOF'\n",'EOF\n'),("VALUE='\n","'\n")]:
        rows,_=parse(prefix+SCRIPT+suffix,'service_control')
        assert not values(rows,'sas.service.actions')


def manual(key,value,host='node-a'):
    return {'key':key,'value':value,'host':host,'status':'confirmed','method':'manual',
            'evidence_class':'operator_assertion','source':{'file':'owner.json','locator':'Explicit owner instruction'}}


def test_installer_admin_for_configured_controller_with_proposal_and_systemd_precedence():
    path='/customer/Lev9/ObjectSpawner/ObjectSpawner.sh'
    installer={'key':'sas.installer_account','value':'sas-install','host':'node-a','status':'confirmed',
               'evidence_class':'installation_registry','source':{'file':'registry.xml','line':7}}
    facts=startup_facts(controller(path))+[installer]
    assert next(r for r in model(facts).services('node-a') if r['script']['value']==path)['run_as']['value']=='sas-install'
    facts.append(manual('report.run_as_from_installer','yes'))
    row=next(r for r in model(facts).services('node-a') if r['script']['value']==path)
    assert row['run_as']['value']=='sas-install' and row['run_as']['highlight']
    facts.append({'key':'sas.services','value':{'executable':path,'User':'actual-service'},'host':'node-a','status':'confirmed',
                  'source':{'command':['systemctl','show']}})
    row=next(r for r in model(facts).services('node-a') if r['script']['value']==path)
    assert row['run_as']['value']=='actual-service' and not row['run_as'].get('highlight')


def test_manual_agent_path_uses_unique_target_home_and_no_runtime_claim():
    from app.platforms.sas94.service_details import enrich
    from app.platforms.sas94.engagement import missing
    f=[manual('report.service_path',{'service_type':'SAS Deployment Agent','root_key':'sas.home','relative_path':'SASDeploymentAgent/9.4/agent.sh'}),
       {'key':'sas.home','value':'/customer/home','host':'node-a','status':'confirmed','source':{'file':'registry.xml'}}]
    row={'type':{'value':'SAS Deployment Agent'},**{k:missing('Not supplied') for k in ('script','operands','run_as','depends_on')}}
    enrich(model(f),'node-a',[row])
    assert row['script']['value']=='/customer/home/SASDeploymentAgent/9.4/agent.sh'
    assert row['script']['status']=='provided' and not row['script']['existence_verified']


def test_dependency_guidance_preserves_functional_qualification_and_review_state():
    from app.platforms.sas94.service_details import enrich
    from app.platforms.sas94.engagement import missing
    m=model([])
    m.r.inventory['service_dependency_guidance']=[{'service_type':'SAS Environment Manager Configuration',
        'text':'Functional: WIP Data Server; SAS Web Application Server',
        'scope':{'host':'node-a'},'status':'confirmed','evidence_class':'supplied_reference_guidance',
        'source':{'path':'dependency-matrix.docx','locator':'table 2 row 6'}}]
    row={'type':{'value':'SAS Environment Manager Configuration'},**{k:missing('Not supplied') for k in ('script','operands','run_as','depends_on')}}
    enrich(m,'node-a',[row])
    assert row['depends_on']['value'].startswith('Functional:')
    assert row['depends_on']['status']=='inferred' and row['depends_on']['highlight']


@pytest.mark.parametrize('content', ['original', 'extracts'])
def test_portable_collector_exports_actual_service_options_and_keeps_scripts_unexecuted(tmp_path, content):
    from tests.test_sas94_shell_entry import run, package, tools_path
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.report import Resolver
    config=tmp_path/'config/Lev9';home=tmp_path/'SASHome'
    paths=[config/'SASMeta/MetadataServer/MetadataServer.sh',
           config/'SchedulingServer/SchedulingServer.sh',home/'SASDeploymentAgent/9.4/agent.sh']
    marker=tmp_path/'must-not-execute'
    for p in paths:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(SCRIPT+f'\ntouch {marker}\nPASSWORD=PRIVATE_SENTINEL\n')
    (config/'sas.servers').write_text(controller(str(paths[0])))
    result,destination=run(tmp_path,'--roles','auto','--config-root',config,'--sas-home',home,'--skip-sas',
                           '--file-content',content,
                           tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=90)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(destination)
    assert archives and bundle['package_verification']['verified'] and not marker.exists()
    assert 'PRIVATE_SENTINEL' not in json.dumps(bundle)
    actual=bundle['inventories']['service_actions']
    if content == 'original':
        assert all(r['source']['sanitized_from']['sha256'] != r['source']['sha256'] for r in actual)
        assert all(b'PRIVATE_SENTINEL' not in (directory/('ficheiros'+str(p))).read_bytes() for p in paths)
    assert {r['source']['path'] for r in actual}==set(map(str,paths))
    assert all(r['record_scope']=='declared_argument_case_labels' for r in actual)
    rows=RemainingData(Resolver(bundle,{})).services(bundle['hosts'][0]['hostname'])
    assert all(next(r for r in rows if r['script']['value']==str(p))['operands']['value']=='start, stop, restart, status' for p in (paths[0],paths[2]))

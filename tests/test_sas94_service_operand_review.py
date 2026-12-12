"""Owner operands and actual administration-script collection; no live SAS."""
import json
from tests.test_sas94_service_configuration import model, controller, startup_facts
from tests.test_sas94_service_details import manual, SCRIPT
from tests.test_sas94_service_order import row
from app.platforms.sas94.service_details import enrich


def test_owner_actions_are_scoped_and_collected_actions_take_precedence():
    p='/customer/Lev9/ObjectSpawner/ObjectSpawner.sh'
    review=manual('report.service_operands',{'service_type':'*','actions':['start','stop','status']})
    facts=[*startup_facts(controller(p)),review]
    r=next(r for r in model(facts).services('node-a') if r['script']['value']==p)
    assert r['operands']['value']=='start, stop, status'
    assert r['operands']['status']=='provided' and not r['operands']['runtime_tested']
    assert r['operands']['previous_assessment']['value']=='start'
    remote={**review,'host':'other'}
    r=next(r for r in model([*startup_facts(controller(p)),remote]).services('node-a') if r['script']['value']==p)
    assert r['operands']['value']=='start'
    from tests.test_sas94_shell_files import parse
    actual=parse(SCRIPT,'service_control',source=p,host='node-a')[0]
    r=next(r for r in model(facts+actual).services('node-a') if r['script']['value']==p)
    assert r['operands']['value']=='start, stop, restart, status'


def test_exact_multiword_owner_operand_and_explicit_path_correction():
    old=manual('report.service_path',{'service_type':'SAS Deployment Agent','root_key':'sas.home',
                                    'relative_path':'SASDeploymentAgent/9.4/agent.sh'})
    home={'key':'sas.home','value':'/customer/home','host':'node-a','status':'confirmed','source':{'file':'registry.xml'}}
    m=model([old,home]);old_fact=next(f for f in m.r.facts if f['key']=='report.service_path')
    corrected={**old_fact,'id':'correction','value':{**old_fact['value'],
               'relative_path':'SASDeploymentAgent/9.4/agentadmin.sh','supersedes':[old_fact['id']]}}
    m.r.facts.append(corrected)
    for label,actions in [('*',['start','stop','status']),('SAS Deployment Agent',['start','stop','stat up'])]:
        m.r.facts.append({**old_fact,'id':label,'key':'report.service_operands','value':{'service_type':label,'actions':actions}})
    r=row('SAS Deployment Agent');enrich(m,'node-a',[r])
    assert r['script']['value']=='/customer/home/SASDeploymentAgent/9.4/agentadmin.sh'
    assert not r['script']['existence_verified']
    assert r['operands']['value']=='start, stop, stat up'
    assert not r['operands']['runtime_tested']


def test_collector_reads_both_agent_scripts_prioritizes_controls_and_never_executes(tmp_path):
    from tests.test_sas94_shell_entry import run, package, tools_path
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.report import Resolver
    config=tmp_path/'config/Lev9';home=tmp_path/'home'
    paths=[home/'SASDeploymentAgent/9.4/agent.sh',home/'SASDeploymentAgent/9.4/agentadmin.sh',
           config/'Web/WebAppServer/Custom14_2/bin/tcruntime-ctl.sh']
    marker=tmp_path/'must-not-execute'
    for p in paths:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(SCRIPT+'\ntouch '+str(marker)+'\nPASSWORD=ADMIN_PRIVATE_SENTINEL\n')
    # Generic config must not be read ahead of discovered service controls.
    (config/'sasv9.cfg').write_text('-MEMSIZE 4G\n')
    (config/'sas.servers').write_text(controller(str(paths[2])))
    result,destination=run(tmp_path,'--roles','auto','--config-root',config,'--sas-home',home,'--skip-sas',
                           tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=90)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(destination)
    assert archives and bundle['package_verification']['verified'] and not marker.exists()
    assert 'ADMIN_PRIVATE_SENTINEL' not in json.dumps(bundle)
    entries=[json.loads(l) for l in (directory/'evidence/files.jsonl').read_text().splitlines()]
    indices=[]
    for p in paths:
        i=next(i for i,r in enumerate(entries) if r['path']==str(p));indices.append(i)
        assert entries[i]['sha256'] and entries[i]['collected_content']
        assert any(r['source']['path']==str(p) for r in bundle['inventories']['service_actions'])
    assert max(indices)<next(i for i,r in enumerate(entries) if r['path']==str(config/'sasv9.cfg'))
    rows=RemainingData(Resolver(bundle,{})).services(bundle['hosts'][0]['hostname'])
    agents=[r for r in rows if r['type']['value']=='SAS Deployment Agent']
    assert len(agents)==1 and agents[0]['script']['value']==str(paths[1])
    assert agents[0]['operands']['value']=='start, stop, restart, status'


def test_deployment_agent_status_requires_the_installed_94_admin_stat_dispatch():
    from app.platforms.sas94.service_details import _public_operands
    m = model([])
    record = {'record_scope':'declared_argument_case_labels', 'actions':['start','stop','stat'],
              'source':{'path':'/example/SASDeploymentAgent/9.4/agentadmin.sh', 'line':6}}
    def supported():
        return _public_operands(m, 'node-a', 'SAS Deployment Agent', [record])['value']
    assert supported() == 'start, stop, stat up'
    record['source']['path'] = '/example/SASDeploymentAgent/9.4/agent.sh'
    assert supported() == 'start, stop'
    record['source']['path'] = '/example/SASDeploymentAgent/9.4/agentadmin.sh'
    record['actions'] = ['start','stop']
    assert supported() == 'start, stop'

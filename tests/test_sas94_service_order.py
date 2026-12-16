"""Startup-table review, ordering and source precedence; no live SAS tests."""
from app.platforms.sas94.service_order import order
from app.platforms.sas94.service_details import enrich
from tests.test_sas94_service_configuration import model, file_evidence, controller, startup_facts
from tests.test_sas94_service_details import manual


def row(name, dependencies=''):
    return {'type': {'value': name}, 'script': {'value': None},
            'operands': {'value': None}, 'run_as': {'value': None},
            'depends_on': {'value': dependencies or None, 'display_value': dependencies}}


def test_exclusion_is_scoped_preserves_inventory_and_flags_contradicting_controller():
    p='/customer/Lev9/DeploymentTesterServer/DeploymentTesterServer.sh'
    review=manual('report.startup_candidate_review','yes')
    exclusion=manual('report.startup_service_exclusions',['SAS Deployment Tester Server'])
    m=model([file_evidence(p),review,exclusion])
    assert not m.services('node-a')
    assert m.r.inventory['configuration_file_references']
    assert any(i.get('kind')=='operator_excluded_startup_member' and i['excluded_row']['script']['value']==p for i in m.issues)
    assert not any(i.get('kind')=='membership_conflict' for i in m.issues)
    remote={**exclusion,'host':'other'}
    assert any(r['script']['value']==p for r in model([file_evidence(p),review,remote]).services('node-a'))
    m=model([exclusion,*startup_facts(controller(p))]);m.services('node-a')
    assert any(i.get('kind')=='membership_conflict' for i in m.issues)


def test_dependencies_precede_multiple_instances_and_order_does_not_add_services():
    m=model([manual('report.service_order',['SAS Web Application Server: Blue','SAS Metadata Server'])])
    rows=[row('SAS Environment Manager Agent Configuration','SAS Environment Manager Server'),
          row('SAS Web Application Server: Green','SAS Metadata Server\nSAS JMS Broker'),
          row('SAS Environment Manager Configuration','SAS Web Application Server'),
          row('SAS Web Application Server: Blue','SAS Metadata Server'),row('SAS Metadata Server')]
    result=order(m,'node-a',rows);names=[r['type']['value'] for r in result]
    assert names==['SAS Metadata Server','SAS Web Application Server: Blue','SAS Web Application Server: Green',
                   'SAS Environment Manager Configuration','SAS Environment Manager Agent Configuration']
    assert any(i.get('prerequisite')=='SAS JMS Broker' for i in m.issues)
    assert result[1]['type']['presentation_order']['prerequisite_rows']==['SAS Metadata Server']
    assert len(result)==len(rows)


def test_cycles_are_reported_without_dropping_rows_or_hanging():
    m=model([]);rows=[row('Alpha','Beta'),row('Beta','Alpha'),row('Independent')]
    assert [r['type']['value'] for r in order(m,'node-a',rows)]==['Independent','Alpha','Beta']
    assert any(i['kind']=='dependency_cycle' for i in m.issues)


def test_assessment_keeps_qualifications_source_and_old_value_without_leaking_hosts():
    m=model([])
    assessment={'service_type':'SAS Object Spawner','text':'Shared functional prerequisites; not all direct startup blockers.',
                'service_names':['SAS JMS Broker'],'supporting_sources':[{'path':'DocB.xml','locator':'TextStore/@StoredText'}],
                'status':'confirmed','scope':{'host':'node-a'},'source':{'path':'assessment.json'}}
    m.r.inventory['service_dependency_assessments']=[assessment]
    r=row(assessment['service_type']);enrich(m,'node-a',[r])
    assert r['depends_on']['display_value']=='SAS JMS Broker'
    assert r['depends_on']['value']==assessment['text'] and r['depends_on']['highlight']
    assert assessment['supporting_sources'][0] in r['depends_on']['sources']
    assert not r['depends_on']['runtime_tested'] and r['depends_on']['previous_assessment']['value'] is None
    r=row(assessment['service_type']);enrich(m,'other',[r]);assert r['depends_on']['value'] is None
    m.r.inventory['service_dependency_assessments'].append({**assessment,'service_names':['Unrelated']})
    r=row(assessment['service_type']);enrich(m,'node-a',[r])
    assert r['depends_on']['value'] is None and r['depends_on']['status']=='conflict'


def test_web_assessment_alone_never_creates_an_instance_dependency():
    m=model([])
    label='SAS Web Application Server: Blue'
    m.r.inventory['service_dependency_assessments']=[{
        'service_type':label,'text':'General guidance','service_names':['SAS JMS Broker'],
        'status':'confirmed','scope':{'host':'node-a'},'source':{'path':'assessment.json'}}]
    r=row(label)
    enrich(m,'node-a',[r])
    assert not r['depends_on'].get('value')

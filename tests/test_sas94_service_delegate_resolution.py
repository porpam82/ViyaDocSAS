"""Selected service bundles cannot leak evidence across branches or captures."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from app.platforms.sas94.service_delegates import DELEGATE, CONTRACT
from tests.test_sas94_startup_declarations import MAIN, RAW, DISPATCH, WEB, WHEN, model


ROOT='/synthetic/Lev9/Web/SASEnvironmentManager/agent-9.9'
WRAPPER=ROOT+'/bin/hq-agent.sh'
SELECTOR=ROOT+'/conf/rollback.properties'
HELPER=ROOT+'/bundles/agent-7.6/bin/hq-agent.sh'
NOWRAPPER=ROOT+'/bundles/agent-7.6/bin/hq-agent-nowrapper.sh'


def fact(key,value,path,digest,line=1):
    return {'key':key,'value':deepcopy(value),'host':'node-a','status':'confirmed',
            'evidence_class':'literal_source_not_executed',
            'source':{'file':path,'sha256':digest,'collected_utc':WHEN,'line':line}}


def fixture(*,nowrap=True,change=None):
    facts=[fact('sas.service.delegate',DELEGATE,WRAPPER,'b'*64),
           fact('sas.service.bundle_selector',{'contract':CONTRACT,'property':'set.HQ_AGENT_BUNDLE',
                'bundle':'agent-7.6','compatible_match_count':1,'runtime_tested':False},SELECTOR,'c'*64),
           fact('sas.service.actions',{'scope':'documented_public_usage',
                'actions':['start','stop','restart','status','dump','ping','setup','set-property']},HELPER,'d'*64)]
    files={WRAPPER:'b'*64,SELECTOR:'c'*64,HELPER:'d'*64}
    if nowrap:
        facts.append(fact('sas.service.actions',{'scope':'documented_public_usage',
                          'actions':['start','set-property','wrong_branch']},NOWRAPPER,'e'*64))
        files[NOWRAPPER]='e'*64
    observation=fact('sas.service.delegate_path_observation',{
        'schema':'service-delegate-path-v1','path':WRAPPER,'absolute_path':True,
        'symlink_free':True,'parent_chain_searchable':True,'regular_file':True,
        'whitespace_free':True,'probe_completed':True,'observer':'collector_account',
        'content_read':False,'fingerprint_stable':True},WRAPPER,'b'*64)
    observation['evidence_class']='filesystem_observation'
    facts.append(observation)
    if change:change(facts,files)
    controller=RAW.replace('/Web/WebServer', '/Web/SASEnvironmentManager/agent-9.9').replace('httpdctl','hq-agent.sh')
    return model({MAIN:controller+DISPATCH},files=files,extra_facts=facts)


def row(data):
    return next(row for row in data.services('node-a') if row['script']['value']==WRAPPER)


def test_exact_selected_helpers_supply_only_their_argument_branches():
    data=fixture()
    operands=row(data)['operands']
    assert operands['value']=='start, stop, restart, status, dump, ping, set-property, setup'
    assert operands['mapping_basis']=='documented_selected_delegate_usage'
    assert operands['branch_coverage']=='documented' and operands['complete'] is False
    assert not operands.get('highlight') and operands['runtime_tested'] is False
    assert {WRAPPER,SELECTOR,HELPER,NOWRAPPER}<={source['path'] for source in operands['sources']}
    assert all(item['script']['value'] not in {HELPER,NOWRAPPER} for item in data.services('node-a'))
    assert row(data)['run_as']['value'] is None


def test_missing_special_branch_never_borrows_set_property_from_regular_helper():
    data=fixture(nowrap=False)
    operands=row(data)['operands']
    assert operands['value']=='start, stop, restart, status, dump, ping, setup'
    assert operands['branch_coverage']=='partial'
    assert any(issue['kind']=='partial_delegate_usage' for issue in data.issues)


@pytest.mark.parametrize('change',[
    lambda facts,files:facts[0]['value'].update(forwards_all_arguments=False),
    lambda facts,files:facts[0]['source'].update(sha256='f'*64),
    lambda facts,files:facts[1].update(host='node-b'),
    lambda facts,files:facts[1]['source'].update(sha256='f'*64),
    lambda facts,files:facts[1]['source'].update(collected_utc='2025-01-01T00:00:00Z'),
    lambda facts,files:facts[1]['value'].update(compatible_match_count=2),
    lambda facts,files:facts[1]['value'].update(bundle='../agent-7.6'),
    lambda facts,files:facts[1]['value'].update(bundle='$HQ_AGENT_BUNDLE'),
    lambda facts,files:facts[1]['value'].update(bundle='another-version'),
    lambda facts,files:files.pop(SELECTOR),
])
def test_unbound_or_ambiguous_selector_does_not_enrich_parent(change):
    assert row(fixture(change=change))['operands']['value']=='start'


@pytest.mark.parametrize('change',[
    lambda facts,files:facts[2].update(host='node-b'),
    lambda facts,files:facts[2]['source'].update(sha256='f'*64),
    lambda facts,files:files.pop(HELPER),
    lambda facts,files:facts[2]['value'].update(scope='declared_argument_case_labels'),
    lambda facts,files:facts.append(fact('sas.service.actions',{'scope':'documented_public_usage',
                                   'actions':['different']},HELPER,'d'*64,line=99)),
])
def test_helper_capture_conflict_cannot_supply_any_other_branch(change):
    assert row(fixture(nowrap=False,change=change))['operands']['value']=='start'


def test_conflicting_selector_values_are_not_chosen_arbitrarily():
    def conflict(facts,files):
        second=deepcopy(facts[1]);second['value']['bundle']='agent-8.8';second['source']['line']=2
        facts.append(second)
    assert row(fixture(change=conflict))['operands']['value']=='start'


@pytest.mark.parametrize('field',['absolute_path','symlink_free','parent_chain_searchable',
                                  'regular_file','whitespace_free','probe_completed','fingerprint_stable'])
def test_unobserved_wrapper_path_conditions_cannot_bind_helpers(field):
    def unavailable(facts,files):facts[-1]['value'][field]=False
    assert row(fixture(change=unavailable))['operands']['value']=='start'


@pytest.mark.parametrize('change',[
    lambda facts,files:facts.pop(),
    lambda facts,files:facts[-1].update(evidence_class='literal_source_not_executed'),
    lambda facts,files:facts[-1]['source'].update(sha256='f'*64),
    lambda facts,files:facts[-1]['source'].update(line=999),
    lambda facts,files:facts[-1]['value'].update(path=HELPER),
    lambda facts,files:facts[-1]['value'].update(content_read=True),
])
def test_path_observation_must_belong_to_the_exact_outer_contract(change):
    assert row(fixture(change=change))['operands']['value']=='start'


def test_actual_docx_contains_branch_bound_public_commands(tmp_path):
    output=tmp_path/'selected-agent.docx'
    generate_report(fixture().r.bundle,output)
    with ZipFile(output) as package:
        root=etree.fromstring(package.read('word/document.xml'))
    service=next(row for row in root.findall('.//w:tr',NS)
                 if [text_of(cell).strip() for cell in row.findall('w:tc',NS)][1:2]==[WRAPPER])
    cells=service.findall('w:tc',NS)
    assert text_of(cells[0])=='SAS Environment Manager Agent'
    assert text_of(cells[2])=='start, stop, restart, status, dump, ping, set-property, setup'
    assert not cells[2].findall('.//w:highlight',NS)

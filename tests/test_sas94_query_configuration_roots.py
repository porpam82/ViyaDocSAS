"""Portable Metadata launch projections require explicit component ownership."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection, _finish, validate_bundle
from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.report_metadata import LAUNCH_PROJECTION


WHEN = '2026-11-12T10:00:00Z'
HOST = 'owner.example'
ROOT = '/synthetic/Lev1/Arbitrary/WorkspaceServer'


def fixture():
    rows = [
        {'query_type':'ServerComponent','uri':'S','attribute':'ClassIdentifier','value':'440196D4-90F0-11D0-9F41-00A024BB830C'},
        {'query_type':'ServerComponent','uri':'S','attribute':'Name','value':'Custom workspace'},
        {'query_type':'ServerComponent','uri':'S','association':'AssociatedMachine','target_uri':'M'},
        {'query_type':'Machine','uri':'M','attribute':'DNSName','value':HOST},
        {'query_type':'ServerComponent','uri':'S','association':'Properties','target_uri':'P'},
        {'query_type':'Property','uri':'P','attribute':'PropertyName','value':'Command'},
        {'query_type':'Property','uri':'P','attribute':'DefaultValue','value':ROOT+'/WorkspaceServer.sh','source':LAUNCH_PROJECTION},
    ]
    return {'schema':'sas94-collection-v1','collection_id':'query-fixture','client':'Synthetic Example',
            'environment':'TEST','hostname':'query.example','collected_utc':WHEN,'facts':[
        {'key':'sas.metadata','host':None,'status':'confirmed','evidence_class':'configured_metadata',
         'value':dict(row,host='query.example',timestamp=WHEN,return_code='0',status='ok'),
         'source':{'file':'/probe/metadata.csv','sha256':'a'*64,'line':i,'locator':'CSV row '+str(i),'collected_utc':WHEN}}
        for i,row in enumerate(rows,1)]}


def adapt(data):
    bundle = _adapt_collection(data,{'path':'synthetic.json','sha256':'b'*64})
    assert validate_bundle(bundle)['passed']
    return bundle


def component(bundle):
    return bundle['inventories']['metadata_configuration_components'][0]


def test_portable_launcher_reaches_key_configuration_with_explicit_owner_and_sources():
    bundle=adapt(fixture());row=component(bundle)
    assert row['registered_host']==HOST and row['scope']['host']==HOST
    assert row['query_session_host']=='query.example'
    assert row['configuration_root']==ROOT and row['operationally_tested'] is False
    assert {r['line'] for r in row['field_sources']['configuration_root']['related_sources']}=={5,6}
    assert {r['line'] for r in row['field_sources']['registered_host']['related_sources']}=={3}
    model=ConfigurationData(Resolver(bundle,{}))
    assert any(c['root']==ROOT and c['kind']=='workspace_server' for c in model.components(HOST))
    assert not any(c['root']==ROOT for c in model.components('query.example'))
    original=deepcopy(bundle);_finish(bundle)
    assert bundle==original


@pytest.mark.parametrize('dimension',['missing_edge','name_only','foreign_host','foreign_capture','foreign_directory',
                                      'wrong_type','contradictory_host'])
def test_query_session_never_supplies_an_unproven_owner(dimension):
    data=fixture();edge,machine=data['facts'][2:4]
    if dimension=='missing_edge':edge['value']['association']='Unrelated'
    elif dimension=='name_only':machine['value']['attribute']='Name'
    elif dimension=='foreign_host':machine['value']['host']='other-query.example'
    elif dimension=='foreign_capture':machine['source']['collected_utc']='2026-11-12T11:00:00Z'
    elif dimension=='foreign_directory':machine['source']['file']='/different/metadata.csv'
    elif dimension=='wrong_type':machine['value']['query_type']='IdentityGroup'
    else:
        extra=deepcopy(machine);extra['value'].update(attribute='HostName',value='another.example')
        extra['source'].update(line=8,locator='CSV row 8');data['facts'].append(extra)
    row=component(adapt(data))
    assert row['registered_host'] is None and row['scope']['host'] is None


@pytest.mark.parametrize('dimension',['missing_edge','wrong_property','raw_command','foreign_capture','unsafe_path','parentheses','del','conflict'])
def test_unproven_or_conflicting_launchers_never_supply_a_configuration_root(dimension):
    data=fixture();edge,name,value=data['facts'][4:]
    if dimension=='missing_edge':edge['value']['association']='Unrelated'
    elif dimension=='wrong_property':name['value']['value']='Unrelated'
    elif dimension=='raw_command':value['value']['source']='METADATA_GETATTR'
    elif dimension=='foreign_capture':value['source']['collected_utc']='2026-11-12T11:00:00Z'
    elif dimension=='unsafe_path':value['value']['value']='/synthetic/../Other.sh'
    elif dimension=='parentheses':value['value']['value']='/synthetic/(expression).sh'
    elif dimension=='del':value['value']['value']='/synthetic/delete\x7fcharacter.sh'
    else:
        extra=deepcopy(value);extra['value']['value']='/elsewhere/Other.sh'
        extra['source'].update(line=8,locator='CSV row 8');data['facts'].append(extra)
    assert component(adapt(data))['configuration_root'] is None


def test_machine_display_name_requires_its_own_component_connection():
    data=fixture();data['facts'][3]['value']['attribute']='Name'
    for row in [
        {'query_type':'ServerComponent','uri':'S','association':'SourceConnections','target_uri':'C'},
        {'query_type':'TCPIPConnection','uri':'C','attribute':'HostName','value':HOST},
    ]:
        entry=deepcopy(data['facts'][0]);entry['value']={**entry['value'],**row}
        if 'association' in row:
            entry['value'].pop('attribute',None);entry['value'].pop('value',None)
        entry['source'].update(line=len(data['facts'])+1,locator='extra '+str(len(data['facts'])))
        data['facts'].append(entry)
    assert component(adapt(data))['registered_host']==HOST
    data['facts'][-2]['value']['uri']='OTHER'
    assert component(adapt(data))['registered_host'] is None


@pytest.mark.parametrize('public_type',['ConnectServer','SASConnectServer'])
def test_existing_connect_public_types_reach_connect_configuration_specifications(public_type):
    data=fixture()
    data['facts'][0]['value'].update(attribute='PublicType',value=public_type)
    data['facts'][-1]['value']['value']='/synthetic/Lev1/ConnectServer/ConnectServer.sh'
    bundle=adapt(data)
    assert component(bundle)['kind']=='connect_server'
    assert any(c['kind']=='connect_server' and c['root']=='/synthetic/Lev1/ConnectServer'
               for c in ConfigurationData(Resolver(bundle,{})).components(HOST))

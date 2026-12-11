"""Portable Metadata property joins keep query boundaries and source evidence."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.report_metadata import LAUNCH_PROJECTION, Metadata


HOST = 'query.example'
WHEN = '2026-11-12T10:00:00Z'
OWNER = 'A0000001.A0000001'
PROPERTY = 'A0000001.A0000002'


def collection(key='LogDir', value='/synthetic/logs', *, projection='METADATA_GETATTR', association='Properties'):
    rows = [
        {'query_type':'ServerComponent', 'uri':OWNER, 'attribute':'ClassIdentifier', 'value':'workspace', 'return_code':'0', 'status':'ok'},
        {'query_type':'ServerComponent', 'uri':OWNER, 'association':association, 'target_uri':PROPERTY},
        {'query_type':'Property', 'uri':PROPERTY, 'attribute':'PropertyName', 'value':key, 'return_code':'0', 'status':'ok'},
        {'query_type':'Property', 'uri':PROPERTY, 'attribute':'DefaultValue', 'value':value, 'return_code':'0', 'status':'ok', 'source':projection},
    ]
    facts=[]
    for number,row in enumerate(rows,1):
        row.update(host=HOST,timestamp=WHEN)
        association_row='association' in row
        facts.append({'key':'sas.metadata', 'value':row, 'host':None, 'status':'confirmed',
                      'evidence_class':'configured_metadata',
                      'source':{'file':'/probe/metadata-'+('associations' if association_row else 'attributes')+'.csv',
                                'sha256':('b' if association_row else 'a')*64, 'line':number,
                                'locator':'selected-row:'+str(number), 'collected_utc':WHEN}})
    return {'schema':'sas94-collection-v1','collection_id':'property-query-one',
            'client':'Synthetic Example','environment':'TEST','hostname':HOST,
            'collected_utc':WHEN,'facts':facts}


def model(data):
    bundle=_adapt_collection(data,{'path':'synthetic.json','sha256':'f'*64})
    return Metadata(Resolver(bundle,{}))


@pytest.mark.parametrize('association',['Properties','CustomizedProperties'])
@pytest.mark.parametrize('key',['LogDir','LogExt','OutputDir','OutDir','WorkingDirectory','Directory','LoadBalancing','LoadBalance','ServerType'])
def test_allowed_properties_join_only_with_owner_name_and_value_evidence(association,key):
    metadata=model(collection(key,association=association))
    value=metadata.prop(OWNER,key)
    assert value['value']=='/synthetic/logs' and value['status']=='confirmed'
    assert metadata.prop('unrelated-owner',key)['value'] is None
    source=value['sources'][0]
    assert source['line']==4 and source['path'].endswith('metadata-attributes.csv')
    assert {ref['line'] for ref in source['related_sources']}=={2,3}
    assert all(ref['source_id'] and ref['sha256'] for ref in source['related_sources'])


@pytest.mark.parametrize('key',['Command','CmdLine'])
def test_launcher_projection_is_explicit_and_never_exports_operands(key):
    metadata=model(collection(key,'/synthetic/path with spaces/WorkspaceServer.sh',projection=LAUNCH_PROJECTION))
    assert metadata.prop(OWNER,'LaunchScript')['value']=='/synthetic/path with spaces/WorkspaceServer.sh'
    assert metadata.prop(OWNER,key)['value'] is None
    entry=metadata.properties[(OWNER,'LaunchScript')][0]
    assert entry['arguments_exported'] is False


@pytest.mark.parametrize('value,projection',[
    ('/synthetic/WorkspaceServer.sh','METADATA_GETATTR'),
    ('relative/WorkspaceServer.sh',LAUNCH_PROJECTION),
    ('/synthetic/WorkspaceServer.sh -flag',LAUNCH_PROJECTION),
    ('/synthetic/WorkspaceServer.sh /elsewhere/Other.sh',LAUNCH_PROJECTION),
    ('/synthetic/../other.sh',LAUNCH_PROJECTION),
    ('/$VARIABLE/WorkspaceServer.sh',LAUNCH_PROJECTION),
    ('/synthetic/$(side-effect).sh',LAUNCH_PROJECTION),
    ('/synthetic/one;two.sh',LAUNCH_PROJECTION),
    ('/synthetic/(expression).sh',LAUNCH_PROJECTION),
    ('/synthetic/delete\x7fcharacter.sh',LAUNCH_PROJECTION),
])
def test_unprojected_or_ambiguous_command_values_are_not_used(value,projection):
    metadata=model(collection('Command',value,projection=projection))
    assert metadata.prop(OWNER,'LaunchScript')['value'] is None


@pytest.mark.parametrize('dimension',[
    'name_query_host','value_query_host','name_directory','value_directory','value_capture',
    'wrong_target','wrong_owner','wrong_association','wrong_owner_type','name_error','value_error',
    'unconfirmed_link','secret_property','unsupported_property',
])
def test_missing_or_foreign_property_parts_do_not_join(dimension):
    data=collection()
    _,link,name,value=data['facts']
    if dimension=='name_query_host':name['value']['host']='foreign.example'
    elif dimension=='value_query_host':value['value']['host']='foreign.example'
    elif dimension=='name_directory':name['source']['file']='/other/metadata-attributes.csv'
    elif dimension=='value_directory':value['source']['file']='/other/metadata-attributes.csv'
    elif dimension=='value_capture':value['source']['collected_utc']='2026-11-12T11:00:00Z'
    elif dimension=='wrong_target':link['value']['target_uri']='A0000001.OTHER'
    elif dimension=='wrong_owner':link['value']['uri']='A0000001.OTHER'
    elif dimension=='wrong_association':link['value']['association']='UsingComponents'
    elif dimension=='wrong_owner_type':link['value']['query_type']='Machine'
    elif dimension=='name_error':name['value']['return_code']='-3'
    elif dimension=='value_error':value['value']['status']='query_failed'
    elif dimension=='unconfirmed_link':link['status']='inferred'
    elif dimension=='secret_property':name['value']['value']='Password'
    elif dimension=='unsupported_property':name['value']['value']='UnrelatedBusinessSetting'
    assert model(data).prop(OWNER,'LogDir')['value'] is None


def test_conflicting_defaults_remain_conflicts_with_all_sources():
    data=collection()
    extra=deepcopy(data['facts'][-1]);extra['value']['value']='/different/logs'
    extra['source'].update(line=5,locator='selected-row:5');data['facts'].append(extra)
    record=model(data).prop(OWNER,'LogDir')
    assert record['value'] is None and record['status']=='conflict'
    assert {row['line'] for row in record['sources']}=={4,5,2,3}


def test_conflicting_property_names_remain_unselected_and_auditable():
    data=collection()
    extra=deepcopy(data['facts'][2]);extra['value']['value']='OutDir'
    extra['source'].update(line=5,locator='selected-row:5');data['facts'].append(extra)
    metadata=model(data)
    assert metadata.prop(OWNER,'LogDir')['value'] is None
    assert metadata.prop(OWNER,'OutDir')['value'] is None
    assert metadata.query_property_issues[0]['reason']=='conflicting_property_names'
    assert {ref['line'] for ref in metadata.query_property_issues[0]['sources']}=={2,3,5}

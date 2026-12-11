"""Capture normalization and bounded mapping catalogs retain exact evidence."""
from copy import deepcopy
import json

import pytest

from app.platforms.sas94.cli import _json, _mapping_source_catalog, _unresolved_fields
from app.platforms.sas94.evidence import _adapt_collection, validate_bundle


def collection():
    return {'schema':'sas94-collection-v1','client':'Synthetic Example','environment':'TEST',
            'hostname':'node.example','collected_utc':'2026-11-12T10:00:00Z','facts':[
        {'key':'sas.configuration','value':{'key':'setting'+str(i),'value':str(i)},
         'host':'node.example','status':'confirmed','evidence_class':'file_configuration',
         'source':{'file':'/synthetic/instance/config.properties','sha256':'a'*64,
                   'line':i,'locator':'property:setting'+str(i)}} for i in range(1,101)]}


PACKAGE={'path':'synthetic-package','sha256':'b'*64,'integrity_verified':True,
         'verification':{'verified':True,'checked':100,'details':['synthetic verification']*200}}


def test_one_capture_source_retains_all_original_fact_coordinates_and_verification():
    data=collection();original=deepcopy(data)
    bundle=_adapt_collection(data,PACKAGE)
    sources=[s for s in bundle['sources'] if s['parser']!='operator_context']
    assert len(sources)==1 and data==original
    facts=[f for f in bundle['facts'] if f['key'].startswith('configuration.')]
    assert len(facts)==100 and {f['source']['line'] for f in facts}==set(range(1,101))
    assert {f['source']['locator'] for f in facts}=={'property:setting'+str(i) for i in range(1,101)}
    assert all(f['source']['sha256']=='a'*64 and f['source']['source_id']==sources[0]['id'] for f in facts)
    assert 'verification' not in sources[0]['package']
    assert bundle['collection_packages'][0]['verification']==PACKAGE['verification']
    assert validate_bundle(json.loads(json.dumps(bundle)))['passed']


@pytest.mark.parametrize('dimension',['path','sha256','command','collected_utc','collection_host','related_sources'])
def test_distinct_capture_coordinates_or_input_graphs_stay_distinct(dimension):
    data=collection();data['facts']=data['facts'][:2]
    other=data['facts'][1]['source']
    if dimension=='path':other['file']='/other/config.properties'
    elif dimension=='command':other['command']=['different invocation']
    elif dimension=='related_sources':other['related_sources']=[{'file':'/input/config','sha256':'c'*64,'line':1}]
    else:other[dimension]='different'
    bundle=_adapt_collection(data,PACKAGE)
    assert len([s for s in bundle['sources'] if s['parser']!='operator_context'])==2
    assert validate_bundle(bundle)['passed']


@pytest.mark.parametrize('mutation',['verification','missing_package','reference_hash','reference_path'])
def test_shared_verification_cannot_be_detached_or_changed(mutation):
    bundle=_adapt_collection(collection(),PACKAGE)
    if mutation=='verification':bundle['collection_packages'][0]['verification']={}
    elif mutation=='missing_package':bundle['collection_packages']=[]
    elif mutation=='reference_hash':bundle['sources'][0]['package']['verification_ref']['verification_sha256']='c'*64
    else:bundle['sources'][0]['package']['verification_ref']['path']='another'
    assert any(e.startswith('source_package_verification_mismatch:') for e in validate_bundle(bundle)['errors'])


def test_full_shared_package_verification_still_undergoes_confidentiality_validation():
    package=deepcopy(PACKAGE)
    package['verification']['password']='SYNTHETIC_SECRET_NOT_FOR_EXPORT'
    bundle=_adapt_collection(collection(),package)
    assert 'unsafe_collection_package:0' in validate_bundle(bundle)['errors']


def test_mapping_catalog_keeps_transitive_sources_and_does_not_mutate_models(tmp_path):
    sources=[{'id':'a','path':'one','input_sources':[{'source_id':'b','related_sources':[{'source_id':'c'}]}]},
             {'id':'b','path':'two'},{'id':'c','path':'three'},{'id':'unused','path':'four'}]
    mapping={'cells':[{'source':{'source_id':'a','line':42}}],'source_catalog':sources}
    original=deepcopy(mapping)
    _json(tmp_path/'mapping.json',mapping)
    result=json.loads((tmp_path/'mapping.json').read_text())
    assert [s['id'] for s in result['source_catalog']]==['a','b','c']
    assert result['source_catalog']==sources[:3] and mapping==original
    assert result['source_catalog_total_count']==4 and 'source_catalog_unresolved_ids' not in result
    assert _mapping_source_catalog({'page_mapping':mapping})['page_mapping']['source_catalog']==sources[:3]
    assert _mapping_source_catalog({'source':{'source_id':'missing'},'source_catalog':[]})['source_catalog_unresolved_ids']==['missing']


def test_only_unhighlighted_standard_support_prose_is_excluded_from_gap_counts():
    standard={'field':'support.entitlement_statement','status':'standard','method':'template_standard','highlight':False}
    rows=[standard,dict(standard,field='support.entitlement_confirmed'),dict(standard,status='not_found'),
          dict(standard,highlight=True),dict(standard,method='inferred'),
          {'field':'other','status':'not_found','required':True}]
    assert _unresolved_fields({'fields':rows})==rows[1:]


@pytest.mark.parametrize('key,values',[
    ('configuration.memsize',['2G','4G']),
    ('sas.log_locations',[{'appender':'Main','property':'FileName','path':'/a.log'},
                          {'appender':'Main','property':'FileName','path':'/b.log'}]),
    ('collection.file_parse',[{'mode':'xml','records':1},{'mode':'xml','records':2}]),
])
def test_configuration_observations_are_scoped_to_their_file_but_same_file_conflicts_remain(key,values):
    data=collection();data['facts']=data['facts'][:2]
    for i,fact in enumerate(data['facts']):fact.update(key=key,value=values[i])
    data['facts'][1]['source']['file']='/synthetic/other/config.properties'
    bundle=_adapt_collection(data,PACKAGE)
    assert not bundle['validation']['conflicts']
    data['facts'][1]['source']['file']=data['facts'][0]['source']['file']
    for fact in data['facts']:
        fact['validation']={'shell_payload':{'path':'collection/sas_configuration/facts.jsonl','line':7}}
    bundle=_adapt_collection(data,PACKAGE)
    assert len(bundle['validation']['conflicts'])==1
    assert all(f['validation']['shell_payload']['line']==7 for f in bundle['facts']
               if f['key']==key)


def test_host_facts_still_conflict_across_files():
    data=collection();data['facts']=data['facts'][:2]
    for i,fact in enumerate(data['facts']):
        fact.update(key='system.hostname',value='host'+str(i));fact['source']['file']='/capture/'+str(i)
    assert _adapt_collection(data,PACKAGE)['validation']['conflicts']


def test_repeated_sas_includes_are_ordered_references_not_single_value_settings():
    data=collection();data['facts']=data['facts'][:2]
    for i,fact in enumerate(data['facts']):
        fact.update(key='configuration.include',value='/synthetic/include'+str(i)+'.sas')
        fact['source']['locator']='%include literal'
    bundle=_adapt_collection(data,PACKAGE)
    assert not bundle['validation']['conflicts']
    includes=[f for f in bundle['facts'] if f['key']=='configuration.include']
    assert len(includes)==2 and [f['source']['line'] for f in includes]==[1,2]
    for fact in data['facts']:fact['source']['locator']='property:include'
    assert _adapt_collection(data,PACKAGE)['validation']['conflicts']


def test_conditional_xml_values_keep_their_recorded_branch_without_evaluating_it():
    data=collection();data['facts']=data['facts'][:2]
    for i,fact in enumerate(data['facts']):
        fact.update(key='configuration.appserver.dir',value='/synthetic/dir'+str(i))
        fact['source']['locator']='/project[1]/if[1]/then[1]/'+('if[2]/then[1]/' if i else '')+'var[1]/@value'
    bundle=_adapt_collection(data,PACKAGE)
    assert not bundle['validation']['conflicts']
    assert len([f for f in bundle['facts'] if f['key']=='configuration.appserver.dir'])==2
    data['facts'][1]['source']['locator']=data['facts'][0]['source']['locator']
    assert _adapt_collection(data,PACKAGE)['validation']['conflicts']


def test_resource_limits_keep_subject_dimensions_and_conflicting_values():
    data=collection();data['facts']=data['facts'][:2]
    for i,fact in enumerate(data['facts']):
        fact.update(key='system.resource_limits',value={'domain':'sas','limit_type':'soft',
                    'item':['nofile','stack'][i],'value':str(i)})
        fact['source']['file']='/synthetic/limits.conf'
    assert not _adapt_collection(data,PACKAGE)['validation']['conflicts']
    data['facts'][1]['value']['item']='nofile'
    assert _adapt_collection(data,PACKAGE)['validation']['conflicts']

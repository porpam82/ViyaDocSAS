"""LASR property evidence cannot be assembled from separate query captures."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection, consolidate
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.solution_configuration import lasr_modes
from tests.test_sas94_query_property_mapping import OWNER, collection


def captured(facts=None, *, value='1', package='capture-a.json', digest='a', change=None):
    data=collection('SMPMODE',value)
    data['facts'][0]['value']['value']='SASIOLA'
    if facts is not None:data['facts']=[data['facts'][index] for index in facts]
    if change:change(data)
    return _adapt_collection(data,{'path':package,'sha256':digest*64})


def model(*bundles):
    return RemainingData(Resolver(consolidate(list(bundles)),{}))


@pytest.mark.parametrize('part',[0,1,2,3],ids=['owner-class','owner-link','property-name','property-value'])
@pytest.mark.parametrize('boundary',['package_hash','package_path'])
def test_lasr_never_joins_a_missing_part_from_another_package(part,boundary):
    first=captured([index for index in range(4) if index!=part])
    second=captured([part],package='capture-b.json' if boundary=='package_path' else 'capture-a.json',
                    digest='b' if boundary=='package_hash' else 'a')
    metadata=model(first,second)
    assert not any(key=='SMPMODE' and records for (_,key),records in metadata.m.properties.items())
    assert metadata.va()[2].get('value') is None


@pytest.mark.parametrize('part',[0,1,2,3],ids=['owner-class','owner-link','property-name','property-value'])
@pytest.mark.parametrize('boundary',['capture_time','query_host','query_directory'])
def test_lasr_parts_require_the_same_capture_query_host_and_directory(part,boundary):
    def change(data):
        row=data['facts'][part]
        if boundary=='capture_time':row['source']['collected_utc']='2026-11-12T11:00:00Z'
        elif boundary=='query_host':row['value']['host']='other-query.example'
        else:row['source']['file']=row['source']['file'].replace('/probe/','/other-query/')
    metadata=model(captured(change=change))
    assert not any(key=='SMPMODE' and records for (_,key),records in metadata.m.properties.items())
    assert metadata.va()[2].get('value') is None


def test_lasr_attribute_timestamps_can_differ_inside_one_captured_query():
    def different_attribute_times(data):
        for index,row in enumerate(data['facts']):
            row['value']['timestamp']=f'2026-11-12T10:00:0{index}Z'
    metadata=model(captured(change=different_attribute_times))
    assert metadata.m.prop(OWNER,'SMPMODE')['value']=='1'
    assert metadata.va()[2]['applicability']=='not_applicable'
    evidence=metadata.m.properties[(OWNER,'SMPMODE')][0]
    assert evidence['original_object_id']==OWNER
    assert {source['line'] for source in evidence['sources']}=={1,2,3}
    assert evidence['source']['line']==4


def test_complete_lasr_captures_with_same_object_keep_conflicting_modes_unresolved():
    metadata=model(captured(value='1'),captured(value='0',package='capture-b.json',digest='b'))
    modes=lasr_modes(metadata)
    assert len(modes)==2
    assert all(row['mode']['value'] is None and row['mode']['status']=='conflict' for row in modes)
    assert all(set(row['mode']['candidates'])=={'0','1'} for row in modes)
    assert all(row['mode']['sources'] for row in modes)
    assert metadata.va()[2].get('value') is None


def test_distinct_lasr_objects_preserve_their_separately_confirmed_modes():
    def different_owner(data):
        for row in data['facts']:
            if row['value']['query_type']=='ServerComponent':
                row['value']['uri']='A0000001.DISTINCT'
    metadata=model(captured(value='1'),captured(value='0',package='capture-b.json',digest='b',change=different_owner))
    modes=lasr_modes(metadata)
    assert len(modes)==2
    assert {row['mode']['value'] for row in modes}=={'0','1'}
    assert all(row['mode']['status']=='confirmed' for row in modes)
    assert metadata.va()[2].get('value') is None


def test_conflicting_lasr_defaults_inside_the_same_capture_are_not_selected():
    def contradictory(data):
        extra=deepcopy(data['facts'][-1])
        extra['value']['value']='0'
        extra['source'].update(line=5,locator='selected-row:5')
        data['facts'].append(extra)
    metadata=model(captured(change=contradictory))
    mode=metadata.m.prop(OWNER,'SMPMODE')
    assert mode['status']=='conflict' and mode['value'] is None
    assert {source['line'] for source in mode['sources']}=={1,2,3,4,5}
    assert metadata.va()[2].get('value') is None

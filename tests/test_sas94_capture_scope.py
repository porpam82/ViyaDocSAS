"""Shared capture boundaries must not invent cross-execution associations."""
from copy import deepcopy

import pytest

from app.platforms.sas94.capture_scope import capture_identity, query_capture_scope, same_capture
from app.platforms.sas94.evidence import _adapt_collection, consolidate, validate_bundle
from tests.test_sas94_query_configuration_roots import fixture, HOST, ROOT


def imported(data, *, package='a', captured=None):
    data = deepcopy(data)
    if captured:
        for fact in data['facts']:
            fact['source']['collected_utc'] = captured
    return _adapt_collection(data, {'path': 'capture-' + package + '.json', 'sha256': package * 64})


@pytest.mark.parametrize('boundary', ['same_capture', 'different_package', 'different_capture_time'])
def test_metadata_component_derivation_requires_one_original_capture(boundary):
    data = fixture()
    left, right = deepcopy(data), deepcopy(data)
    left['facts'] = data['facts'][:2] + data['facts'][4:]
    right['facts'] = data['facts'][2:4]
    package = 'b' if boundary == 'different_package' else 'a'
    captured = '2026-11-13T00:00:00Z' if boundary == 'different_capture_time' else None
    merged = consolidate([imported(left), imported(right, package=package, captured=captured)])
    assert validate_bundle(merged)['passed']
    components = merged['inventories']['metadata_configuration_components']
    locations = [row for row in components if row.get('configuration_root') == ROOT]
    assert locations
    assert [row['registered_host'] for row in locations] == ([HOST] if boundary == 'same_capture' else [None])


def test_reused_collection_id_and_identical_source_content_do_not_collide_across_packages():
    first, second = imported(fixture()), imported(fixture(), package='b')
    first_sources = {row['id'] for row in first['sources'] if row['parser'] != 'operator_context'}
    second_sources = {row['id'] for row in second['sources'] if row['parser'] != 'operator_context'}
    assert first_sources.isdisjoint(second_sources)
    assert validate_bundle(consolidate([first, second]))['passed']


def test_query_scope_does_not_require_equal_per_row_query_timestamps():
    data = fixture()
    for number, fact in enumerate(data['facts']):
        fact['value']['timestamp'] = f'2026-11-12T10:00:{number:02}Z'
    bundle = imported(data)
    assert any(row.get('registered_host') == HOST and row.get('configuration_root') == ROOT
               for row in bundle['inventories']['metadata_configuration_components'])
    sources = {source['id']: source for source in bundle['sources']}
    assert len({query_capture_scope(row, sources) for row in bundle['inventories']['metadata_rows']}) == 1


def test_shared_capture_identity_handles_legacy_sources_without_rewriting_claimed_groups():
    row = {'source': {'source_id': 'one', 'path': '/capture-a/metadata/attributes.csv', 'sha256': 'a' * 64},
           'scope': {'source_group': 'metadata'}, 'host': 'query'}
    other = deepcopy(row)
    other['source'].update(source_id='two', path='/capture-b/metadata/attributes.csv')
    sources = {
        'one': {'path': row['source']['path'], 'relative_path': 'metadata/attributes.csv'},
        'two': {'path': other['source']['path'], 'relative_path': 'metadata/attributes.csv'},
    }
    assert query_capture_scope(row, sources) != query_capture_scope(other, sources)
    assert row['scope'] == other['scope'] == {'source_group': 'metadata'}
    sources['two']['path'] = '/capture-a/metadata/associations.csv'
    sources['two']['relative_path'] = 'metadata/associations.csv'
    other['source']['path'] = sources['two']['path']
    assert query_capture_scope(row, sources) == query_capture_scope(other, sources)
    assert same_capture(row, other, sources)


def test_incomplete_package_identity_cannot_downgrade_to_shared_directory():
    bundle = imported(fixture())
    row = bundle['inventories']['metadata_rows'][0]
    sources = {source['id']: source for source in bundle['sources']}
    source = sources[row['source']['source_id']]
    del source['package']['sha256']
    assert capture_identity(row, sources)[0] == 'source'

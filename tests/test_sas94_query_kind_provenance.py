"""Derived Metadata kinds cite the attributes that actually identify them."""
from copy import deepcopy

from app.platforms.sas94.parsers import metadata_component_kind
from tests.test_sas94_query_configuration_roots import adapt, fixture


def with_public_type(value):
    data = fixture()
    extra = deepcopy(data['facts'][0])
    extra['value'].update(attribute='PublicType', value=value)
    extra['source'].update(line=8, locator='CSV row 8')
    data['facts'].append(extra)
    return data


def test_generic_public_type_does_not_replace_class_identifier_kind_provenance():
    data = with_public_type('Server')
    bundle = adapt(data)
    row = bundle['inventories']['metadata_configuration_components'][0]
    assert row['kind'] == 'workspace_server'
    assert row['field_sources']['kind']['line'] == 1
    assert row['source']['line'] == 1
    assert any(item.get('attribute') == 'PublicType' and item.get('value') == 'Server'
               for item in bundle['inventories']['metadata_rows'])


def test_recognized_public_type_can_prove_kind_when_class_is_unknown():
    data = with_public_type('WorkspaceServer')
    data['facts'][0]['value']['value'] = 'synthetic-unknown-class'
    row = adapt(data)['inventories']['metadata_configuration_components'][0]
    assert row['kind'] == 'workspace_server'
    assert row['field_sources']['kind']['line'] == 8


def test_compatible_kind_evidence_references_only_recognized_contributors():
    data = with_public_type('WorkspaceServer')
    row = adapt(data)['inventories']['metadata_configuration_components'][0]
    source = row['field_sources']['kind']
    refs = [source, *source.get('related_sources', [])]
    originals = {fact['source']['line']: fact['value'] for fact in data['facts']}
    for ref in refs:
        original = originals[ref['line']]
        public = original['value'] if original['attribute'] == 'PublicType' else None
        cls = original['value'] if original['attribute'] == 'ClassIdentifier' else None
        assert metadata_component_kind(public, cls) == row['kind']


def test_conflicting_recognized_kinds_never_create_a_component_binding():
    bundle = adapt(with_public_type('ConnectServer'))
    assert not bundle['inventories'].get('metadata_configuration_components')

"""Current Registry details need an exact generation receipt, never a guessed join."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection, _finish, consolidate, validate_bundle
from app.platforms.sas94.registry_details import MARKER


WHEN = '2026-11-12T10:00:00Z'
HOST = 'node.example'
HOME = '/synthetic/home'
REGISTRY = HOME + '/deploymntreg/registry.xml'
COMMAND = ['java -jar ' + HOME + '/deploymntreg/sas.tools.viewregistry.jar -out /private/current']
PACKAGE = {'path': 'synthetic-package.json', 'sha256': 'f' * 64}


def collection():
    def fact(key, value, source, evidence='installation_registry'):
        return {'key': key, 'value': value, 'host': HOST, 'status': 'confirmed',
                'evidence_class': evidence, 'source': source}
    current = {'command': COMMAND, 'sha256': 'a' * 64, 'collected_utc': WHEN,
               'line': 6, 'locator': 'current product'}
    receipt = {'command': COMMAND, 'sha256': 'a' * 64, 'collected_utc': WHEN,
               'locator': 'current generation'}
    xml = {'file': REGISTRY, 'sha256': 'b' * 64, 'collected_utc': '2026-11-12T09:59:00Z',
           'line': 10, 'locator': '/Registry[1]/Key[1]/Key[2]/Key[1]/Key[1]/Key[1]'}
    facts = [
        fact('sas.products', {'platform': 'lax', 'product_id': 'base', 'version': '9.4',
                              'displayname': 'Base SAS'}, deepcopy(current)),
        fact('sas.products', {'platform': 'lax', 'product_id': 'extra', 'version': '1.0',
                              'displayname': 'Extra'}, dict(deepcopy(current), line=16, locator='unmatched product')),
        fact('inventory.registry_history_products', {'platform': 'lax', 'product_id': 'base', 'version': '9.4',
                                                     'displayname': 'Base SAS', 'location': HOME+'/SASFoundation/9.4',
                                                     'order': 'SYNTHETIC-ORDER'}, deepcopy(xml)),
        fact('inventory.registry_history_products', {'platform': 'lax', 'product_id': 'base', 'version': '9.3',
                                                     'displayname': 'Historical Base SAS', 'location': '/historical/9.3'},
             dict(deepcopy(xml), line=30, locator='/Registry[1]/Key[1]/Key[2]/Key[1]/Key[1]/Key[2]')),
        fact('inventory.registry_generation', {'sas_home': HOME, 'scope': 'current', 'status': 'completed',
                                              'detail': 'registry_generated', 'registry': REGISTRY,
                                              'registry_sha256': 'b'*64, 'output_sha256': 'a'*64,
                                              'generated_at': WHEN, 'output_bytes': 120, 'exit_code': 0},
             receipt, 'collection_execution')]
    return {'schema': 'sas94-collection-v1', 'collection_id': 'synthetic-current',
            'client': 'Synthetic Example', 'environment': 'TEST', 'hostname': HOST,
            'collected_utc': WHEN, 'facts': facts}


def adapt(data):
    bundle = _adapt_collection(data, PACKAGE)
    assert validate_bundle(bundle)['passed'], validate_bundle(bundle)['errors']
    return bundle


def current_base(bundle):
    return next(row for row in bundle['inventories']['products'] if row['product_id'] == 'base')


def test_only_proven_current_member_details_are_enriched_with_three_source_references(monkeypatch):
    monkeypatch.setattr('app.platforms.sas94.evidence._now', lambda: WHEN)
    data = collection()
    original = deepcopy(data)
    without_receipt = deepcopy(data)
    without_receipt['facts'].pop()
    baseline = adapt(without_receipt)
    bundle = adapt(data)
    assert data == original
    rows = bundle['inventories']['products']
    assert len(rows) == 2
    enriched = current_base(bundle)
    assert enriched['installation_path'] == HOME + '/SASFoundation/9.4'
    assert enriched['order_number'] == 'SYNTHETIC-ORDER'
    assert enriched['derivation'] == MARKER
    assert rows[1]['installation_path'] is None
    assert enriched['source']['command'] == COMMAND
    assert enriched['scope'] == current_base(baseline)['scope']
    # Original current and historical observations are neither mutated nor removed.
    actual = {fact['id']: fact for fact in bundle['facts']}
    for fact in baseline['facts']:
        if fact['key'].startswith(('inventory.products', 'inventory.registry_history')):
            assert actual[fact['id']] == fact
    reference = enriched['field_sources']['installation_path']
    assert reference['path'] == REGISTRY and reference['sha256'] == 'b' * 64
    assert reference['hash_basis'] == 'source_content'
    assert reference['locator'].endswith('/Value[@name="location"]/@data')
    assert reference['line'] is None  # Only the INSTALL node line was collected.
    assert {ref['source_id'] for ref in reference['related_sources']} == {
        actual[enriched['registry_membership_fact_id']]['source']['source_id'],
        actual[enriched['registry_generation_fact_id']]['source']['source_id']}
    assert enriched['registry_input_fact_id'] in actual
    before = deepcopy(bundle)
    _finish(bundle)
    assert bundle == before


@pytest.mark.parametrize('dimension', [
    'xml_hash', 'xml_path', 'xml_host', 'xml_version', 'xml_platform', 'xml_status', 'xml_class',
    'current_version', 'current_host', 'current_status', 'current_command', 'current_hash', 'current_time',
    'receipt_scope', 'receipt_status', 'receipt_result', 'receipt_exit', 'receipt_hash', 'receipt_xml_hash',
    'receipt_home', 'receipt_time', 'receipt_size', 'receipt_all_command', 'receipt_payload_hash',
    'ambiguous_xml', 'ambiguous_receipt', 'ambiguous_current', 'conflicting_name', 'conflicting_path',
    'invalid_details', 'missing_identity',
])
def test_unproven_or_ambiguous_relationships_never_fill_a_folder(dimension):
    data = collection()
    current, _, xml, _, receipt = data['facts']
    if dimension.startswith('xml_'):
        field = dimension[4:]
        if field == 'hash': xml['source']['sha256'] = 'c'*64
        elif field == 'path': xml['source']['file'] = '/another/deploymntreg/registry.xml'
        elif field == 'host': xml['host'] = 'another.example'
        elif field == 'status': xml['status'] = 'inferred'
        elif field == 'class': xml['evidence_class'] = 'planned_configuration'
        else: xml['value'][field] = 'other'
    elif dimension.startswith('current_'):
        field = dimension[8:]
        if field == 'host': current['host'] = 'another.example'
        elif field == 'status': current['status'] = 'inferred'
        elif field == 'version': current['value']['version'] = '9.5'
        elif field == 'command': current['source']['command'] = ['another command']
        else: current['source'][{'hash':'sha256', 'time':'collected_utc'}[field]] = 'different'
    elif dimension.startswith('receipt_'):
        field = dimension[8:]
        if field == 'scope': receipt['value']['scope'] = 'all'
        elif field == 'status': receipt['status'] = 'inferred'
        elif field == 'result': receipt['value']['status'] = 'partial'
        elif field == 'exit': receipt['value']['exit_code'] = 1
        elif field == 'hash': receipt['value']['output_sha256'] = 'c'*64
        elif field == 'xml_hash': receipt['value']['registry_sha256'] = 'c'*64
        elif field == 'home': receipt['value']['sas_home'] = '/another/home'
        elif field == 'time': receipt['value']['generated_at'] = '2026-11-12T11:00:00Z'
        elif field == 'size': receipt['value']['output_bytes'] = 0
        elif field == 'payload_hash': receipt['source'].pop('sha256')
        elif field == 'all_command':
            receipt['source']['command'] = [COMMAND[0]+' -all']
            current['source']['command'] = receipt['source']['command']
    elif dimension.startswith('ambiguous_'):
        extra = deepcopy({'ambiguous_xml':xml, 'ambiguous_receipt':receipt, 'ambiguous_current':current}[dimension])
        extra['source']['locator'] += '/duplicate'
        data['facts'].append(extra)
    elif dimension == 'conflicting_name': xml['value']['displayname'] = 'Different product name'
    elif dimension == 'conflicting_path': current['value']['installation_path'] = '/recorded/current/path'
    elif dimension == 'invalid_details': xml['value']['location'] = ['wrong', 'shape']
    elif dimension == 'missing_identity': xml['value']['platform'] = None
    bundle = adapt(data)
    row = current_base(bundle)
    assert 'derivation' not in row
    assert row['installation_path'] == ('/recorded/current/path' if dimension == 'conflicting_path' else None)


def test_parts_from_separate_packages_do_not_join_after_consolidation():
    left, right = collection(), collection()
    left['facts'] = [fact for fact in left['facts'] if fact['key'] != 'inventory.registry_history_products']
    right['collection_id'] = 'other-package'
    right['facts'] = [fact for fact in right['facts'] if fact['key'] == 'inventory.registry_history_products']
    bundle = consolidate([adapt(left), adapt(right)])
    assert validate_bundle(bundle)['passed']
    assert current_base(bundle)['installation_path'] is None


def test_compact_references_distinguish_original_content_from_package_fallback_hash():
    data = collection()
    data['facts'] = [data['facts'][0], {'key':'system.kernel', 'value':'synthetic', 'host':HOST,
                                      'status':'confirmed', 'evidence_class':'live_system',
                                      'source': {'command':['uname -r'], 'locator':'kernel'}}]
    bundle = adapt(data)
    assert current_base(bundle)['source']['hash_basis'] == 'source_content'
    kernel = next(fact for fact in bundle['facts'] if fact['key'] == 'system.kernel')
    assert kernel['source']['hash_basis'] == 'collection_payload'
    assert kernel['source']['sha256'] == PACKAGE['sha256']


def test_validator_rejects_relabeling_a_fact_hash_as_another_kind():
    bundle = adapt(collection())
    fact = next(f for f in bundle['facts'] if f['key'] == 'inventory.products')
    fact['source']['hash_basis'] = 'collection_payload'
    errors = validate_bundle(bundle)['errors']
    assert 'fact_source_hash_basis_mismatch:' + fact['id'] in errors


@pytest.mark.parametrize('related', [False, True])
def test_validator_checks_field_and_related_reference_hash_basis(related):
    bundle = adapt(collection())
    reference = current_base(bundle)['field_sources']['installation_path']
    if related:
        reference = reference['related_sources'][0]
    reference['hash_basis'] = 'collection_payload'
    assert 'inventory_field_source_mismatch:products' in validate_bundle(bundle)['errors']

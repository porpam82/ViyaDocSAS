"""Licence release attribution needs the exact current Registry generation."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import consolidate
from app.platforms.sas94.licensing import LicenseData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_current_registry_details import collection, adapt, HOST, WHEN


def data():
    package = collection()
    current, _, xml, _, receipt = package['facts']
    package['facts'].extend([
        {'key': 'sas.order', 'value': 'SYNTHETIC-ORDER', 'host': HOST,
         'status': 'confirmed', 'evidence_class': 'installation_registry',
         'source': dict(deepcopy(xml['source']), line=5, locator='/Registry/COMMON/last_order')},
        {'key': 'sas.maintenance', 'value': '94M9', 'host': HOST,
         'status': 'confirmed', 'evidence_class': 'installation_registry',
         'source': dict(deepcopy(current['source']), line=4, locator='MAINTENANCE')},
        {'key': 'sas.supplied_license',
         'value': {'order_number': 'SYNTHETIC-ORDER', 'site_number': '12345678',
                   'platform': 'LIN X64', 'site_name': 'Synthetic entitlement',
                   'expiry_date': '2027-01-01', 'products': [{'name': 'Base SAS'}]},
         'host': None, 'status': 'confirmed', 'evidence_class': 'supplied_license',
         'source': {'file': '/synthetic/licenses/selected.txt', 'sha256': 'c'*64,
                    'collected_utc': WHEN, 'line': 1, 'locator': 'SID selected labels'}},
    ])
    return package


def reference(package):
    model = LicenseData(Resolver(adapt(package), {}))
    assert len(model.groups) == 1
    return model.internal_reference(model.groups[0])


def test_current_receipt_recovers_release_only_and_retains_all_binding_sources():
    package = data()
    original = deepcopy(package)
    result = reference(package)
    assert package == original
    assert result['value'] == 'SAS 9.4 TS1M9, Rev. To be confirmed'
    assert result['status'] == 'partial'
    release = result['dynamic_fields']['sas.release']
    assert result['dynamic_fields']['sas.revision']['value'] is None
    assert len(release['registry_generation_bindings']) == 1
    binding = release['registry_generation_bindings'][0]
    assert binding['order']['value'] == 'SYNTHETIC-ORDER'
    assert binding['generation']['value']['scope'] == 'current'
    assert binding['order']['source'] in release['sources']
    assert binding['generation']['source'] in release['sources']
    assert binding['order']['id'] in release['fact_ids']
    assert binding['generation']['id'] in release['fact_ids']
    assert any(s['locator'] == 'MAINTENANCE' for s in release['sources'])


@pytest.mark.parametrize('change', [
    'order_hash', 'order_path', 'order_host', 'order_basis', 'release_hash',
    'release_time', 'release_host', 'release_command', 'release_class',
    'release_status', 'receipt_scope', 'receipt_status', 'receipt_exit',
    'receipt_input_hash', 'receipt_output_hash', 'receipt_time',
    'receipt_size', 'receipt_all', 'missing_receipt', 'duplicate_receipt',
])
def test_unproven_registry_relationship_does_not_fill_the_release(change):
    package = data()
    receipt, order, release = package['facts'][4:7]
    if change == 'order_hash': order['source']['sha256'] = 'd'*64
    elif change == 'order_path': order['source']['file'] = '/foreign/deploymntreg/registry.xml'
    elif change == 'order_host': order['host'] = 'foreign.example'
    elif change == 'order_basis': order['source'].pop('sha256')
    elif change == 'release_hash': release['source']['sha256'] = 'd'*64
    elif change == 'release_time': release['source']['collected_utc'] = '2026-11-12T10:01:00Z'
    elif change == 'release_host': release['host'] = 'foreign.example'
    elif change == 'release_command': release['source']['command'] = ['different command']
    elif change == 'release_class': release['evidence_class'] = 'planned_configuration'
    elif change == 'release_status': release['status'] = 'inferred'
    elif change == 'receipt_scope': receipt['value']['scope'] = 'all'
    elif change == 'receipt_status': receipt['value']['status'] = 'partial'
    elif change == 'receipt_exit': receipt['value']['exit_code'] = 1
    elif change == 'receipt_input_hash': receipt['value']['registry_sha256'] = 'd'*64
    elif change == 'receipt_output_hash': receipt['value']['output_sha256'] = 'd'*64
    elif change == 'receipt_time': receipt['value']['generated_at'] = '2026-11-12T10:01:00Z'
    elif change == 'receipt_size': receipt['value']['output_bytes'] = 0
    elif change == 'receipt_all':
        receipt['source']['command'] = [receipt['source']['command'][0] + ' -all']
        release['source']['command'] = deepcopy(receipt['source']['command'])
    elif change == 'missing_receipt': package['facts'].remove(receipt)
    elif change == 'duplicate_receipt':
        duplicate = deepcopy(receipt)
        duplicate['source']['locator'] += '/duplicate'
        package['facts'].append(duplicate)
    result = reference(package)
    assert result['status'] == 'partial'
    assert result['dynamic_fields']['sas.release']['value'] is None
    assert result['dynamic_fields']['sas.revision']['value'] is None


def test_receipt_in_another_collection_cannot_bind_an_order():
    left, right = data(), data()
    left['facts'] = [f for f in left['facts'] if f['key'] != 'sas.order']
    right['collection_id'] = 'other-package'
    right['facts'] = [f for f in right['facts'] if f['key'] == 'sas.order']
    bundle = consolidate([adapt(left), adapt(right)])
    model = LicenseData(Resolver(bundle, {}))
    result = model.internal_reference(model.groups[0])
    assert result['dynamic_fields']['sas.release']['value'] is None


def test_ambiguous_current_maintenance_keeps_the_conflict():
    package = data()
    duplicate = deepcopy(package['facts'][6])
    duplicate['value'] = '94M8'
    duplicate['source'].update(line=44, locator='second maintenance observation')
    package['facts'].append(duplicate)
    result = reference(package)
    assert result['dynamic_fields']['sas.release']['status'] == 'conflict'
    assert result['dynamic_fields']['sas.release']['value'] is None


def test_other_order_and_site_do_not_borrow_current_release_or_products():
    bundle = adapt(data())
    other = deepcopy(bundle['inventories']['licenses'][0])
    other.update(order_number='OTHER-ORDER', site_number='87654321')
    other['source']['source_id'] = 'different-entitlement-source'
    bundle['inventories']['licenses'].append(other)
    model = LicenseData(Resolver(bundle, {}))
    assert len(model.groups) == 2
    result = model.internal_reference(model.groups[1])
    assert result['dynamic_fields']['sas.release']['value'] is None
    assert model.products(model.groups[1])[0]['value'] is None


def test_runtime_observation_is_not_merged_into_supplied_entitlement():
    package = data()
    package['facts'].append({
        'key': 'sas.license',
        'value': {'site_number': '12345678', 'platform': 'LIN X64',
                  'site_name': 'Synthetic entitlement', 'expiry_date': '01JAN2027',
                  'current_version': '9.04.01M9P01012026'},
        'host': HOST, 'status': 'confirmed', 'evidence_class': 'sas_session',
        'source': {'file': '/synthetic/query/setinit.log', 'sha256': 'e'*64,
                   'collected_utc': WHEN, 'line': 1, 'locator': 'SETINIT selected labels'}})
    model = LicenseData(Resolver(adapt(package), {}))
    assert len(model.groups) == 2
    observed = next(r for r in model.groups if r['evidence_class'] == 'sas_session')
    assert not observed.get('order_number')
    assert model.internal_reference(observed)['dynamic_fields']['sas.release']['value'] is None
    assert model.products(observed)[0]['value'] is None
    from lxml import etree
    from zipfile import ZipFile
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    from app.platforms.sas94.report import NS
    with ZipFile(DEFAULT_TEMPLATE) as template:
        body = etree.fromstring(template.read('word/document.xml')).find('w:body',NS)
    model.describe_block(body[165],observed)
    model.describe_block(body[166],observed)
    assert 'PROC SETINIT' in ''.join(body[165].itertext())
    assert 'Site Name:' not in ''.join(body[166].itertext())
    assert 'Product(s):' in ''.join(body[166].itertext())

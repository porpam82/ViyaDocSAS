"""Generated Registry rows join only within their exact captured output."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.hotfixes import HotfixData
from app.platforms.sas94.report import Resolver


def generated_bundle():
    source = {'command': ["java -jar /synthetic/home/deploymntreg/sas.tools.viewregistry.jar -out /private/current"],
              'sha256': 'a' * 64, 'collected_utc': '2026-12-10T10:00:00Z'}
    facts = []
    for key, value, line in [
        ('sas.products', {'product_id': 'base', 'version': '9.4', 'platform': 'lax', 'displayname': 'Base SAS'}, 6),
        ('sas.hotfixes', {'product_id': 'base', 'product_version': '9.4', 'displayname': 'Hotfix A10001'}, 12),
        ('sas.hotfixes', {'product_id': 'base', 'product_version': '9.4', 'displayname': 'Hotfix A10002'}, 14),
    ]:
        facts.append({'key': key, 'value': value, 'host': 'node.example', 'status': 'confirmed',
                      'evidence_class': 'installation_registry',
                      'source': dict(source, line=line, locator='generated row ' + str(line))})
    return _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Synthetic Example',
                              'environment': 'TEST', 'hostname': 'node.example',
                              'collected_utc': '2026-12-10T10:00:00Z', 'facts': facts},
                             {'path': 'synthetic-package.json', 'sha256': 'b' * 64})


def test_command_product_and_hotfix_rows_retain_same_output_provenance():
    bundle = generated_bundle()
    products, hotfixes = bundle['inventories']['products'], bundle['inventories']['hotfixes']
    assert ':' not in products[0]['scope']['source_group']
    assert products[0]['source']['source_id'] == hotfixes[0]['source']['source_id']
    assert products[0]['source']['line'] != hotfixes[0]['source']['line']
    rows = HotfixData(Resolver(bundle, {})).rows('node.example')
    assert len(rows) == 1
    assert rows[0]['product']['value'] == 'Base SAS'
    assert rows[0]['hotfix_numbers']['value'] == 'A10001, A10002'
    assert rows[0]['product']['sources'][0]['line'] == 6
    assert {source['line'] for source in rows[0]['hotfix_numbers']['sources']} == {12, 14}
    assert rows[0]['product']['fact_ids']


@pytest.mark.parametrize('dimension', ['package', 'command', 'sha256', 'collected_at', 'host', 'version'])
@pytest.mark.parametrize('legacy_record_ids', [False, True])
def test_different_registry_output_never_supplies_a_product_name(dimension, legacy_record_ids):
    bundle = generated_bundle()
    product = bundle['inventories']['products'][0]
    if legacy_record_ids:
        # Exercise the old per-record ID representation as well as one shared
        # capture ID. The consumer must inspect the full source coordinates.
        product['source']['source_id'] = 'legacy-distinct-product-source'
    if dimension == 'package':
        product['scope']['source_group'] = 'different-package'
    elif dimension == 'command':
        product['source']['path'] += ' -all'
    elif dimension == 'host':
        product['scope']['host'] = 'another.example'
    elif dimension == 'version':
        product['version'] = '9.5'
    else:
        product['source'][dimension] = 'different-capture'
    rows = HotfixData(Resolver(bundle, {})).rows('node.example')
    assert len(rows) == 2
    assert all(row['product']['status'] == 'not_found' and row['product']['value'] is None for row in rows)


def test_conflicting_names_within_same_output_still_block_the_join():
    bundle = generated_bundle()
    duplicate = deepcopy(bundle['inventories']['products'][0])
    duplicate['name'] = 'Conflicting name'
    bundle['inventories']['products'].append(duplicate)
    rows = HotfixData(Resolver(bundle, {})).rows('node.example')
    assert all(row['product']['status'] == 'conflict' and row['product']['value'] is None for row in rows)

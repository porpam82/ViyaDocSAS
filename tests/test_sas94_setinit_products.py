"""Runtime SETINIT product names stay within their recorded licence section."""
from copy import deepcopy
import hashlib

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.licensing import LicenseData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_shell_sas import parse, runtime_files


HEADER = ("Original site validation data:\nCurrent version: 9.4\nSite name: 'Synthetic Runtime'.\n"
          'Site number: 123456.\nExpiration: 27FEB2027.\nOperating System: LIN X64.\n'
          'Product expiration dates:\n')
PRODUCTS = ('---Synthetic Runtime Product One       27FEB2027 (CPU A)\n'
            '---Synthetic Runtime Product Two       28FEB2027 (CPU A)\n')


def run(tmp_path, text=HEADER + PRODUCTS, *, mutate_files=None, timeout=15):
    files = runtime_files(tmp_path)
    log = tmp_path / 'setinit.log'; log.write_text(text)
    if mutate_files:
        mutate_files(files)
    result, facts = parse('runtime', files, salvage=True, timeout=timeout)
    # The standalone parser preserves the supplied capture hash when provided;
    # production collection also retains its own original-file/hash receipt.
    runtime = [fact for fact in facts if fact['key'] == 'sas.license']
    for fact in runtime:
        fact['source']['sha256'] = hashlib.sha256(log.read_bytes()).hexdigest()
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'collection_id': 'runtime-products',
                               'client': 'Synthetic', 'environment': 'TEST', 'hostname': 'collector.example',
                               'facts': facts}, {'path': 'synthetic.json', 'sha256': 'f' * 64})
    model = LicenseData(Resolver(bundle, {}))
    group = next((row for row in model.groups if row.get('evidence_class') == 'sas_session'), None)
    return result, facts, model, group


def projection(facts):
    return next(fact['value'] for fact in facts if fact['key'] == 'sas.license')


def test_product_section_reaches_word_names_with_runtime_sources_and_individual_expiry(tmp_path):
    result, facts, model, group = run(tmp_path)
    raw = projection(facts)
    assert result.returncode == 0 and raw['runtime_product_projection']['complete'] is True
    assert raw['runtime_product_projection']['site_line'] == 4
    assert raw['runtime_product_projection']['header_line'] == 7
    assert raw['products'][0]['lines'] == [8]
    assert raw['products'][1]['expiry_date'] == '28FEB2027'
    assert 'order_number' not in raw
    names = model.products(group)
    assert [row['value'] for row in names] == ['Synthetic Runtime Product One', 'Synthetic Runtime Product Two']
    assert {row['runtime_product_details']['expiry_date'] for row in names} == {'2027-02-27', '2027-02-28'}
    assert all(row['evidence_classes'] == ['sas_session'] for row in names)
    assert {row['sources'][0]['line'] for row in names} == {8, 9}
    for row in names:
        source = row['sources'][0]
        assert source['path'].endswith('/setinit.log') and source['sha256']
        assert {ref['line'] for ref in source['related_sources']} == {4, 7}
    assert group.get('order_number') is None and group['applied_to_host'] is None
    assert not model.resolver.inventory.get('licensed_products')


def test_pagination_and_equal_duplicate_keep_exact_occurrence_lines(tmp_path):
    text = HEADER + PRODUCTS[:PRODUCTS.index('\n') + 1]
    text += '\f6                                                          The SAS System                          11:53 Thursday, December 10, 2026\n'
    text += PRODUCTS
    _, facts, model, group = run(tmp_path, text)
    raw = projection(facts)
    assert raw['runtime_product_projection']['complete'] is True
    assert len(raw['products']) == 2 and raw['products'][0]['lines'] == [8, 10]
    assert {source['line'] for source in model.products(group)[0]['sources']} == {8, 10}


@pytest.mark.parametrize('dimension', ['outside', 'echo', 'multiple_sections', 'multiple_headers', 'wrong_site',
                                      'expiry_conflict', 'cpu_conflict', 'name_case_conflict', 'bad_date',
                                      'late_error', 'late_unknown', 'missing_status', 'failed_status',
                                      'control', 'injection', 'secret', 'multiline', 'too_long', 'too_many',
                                      'large_original_header', 'large_product_header', 'page_header_budget'])
def test_ambiguous_or_incomplete_sections_never_publish_earlier_products(tmp_path, dimension):
    text = HEADER + PRODUCTS
    mutate = None
    if dimension == 'outside': text = PRODUCTS + HEADER + PRODUCTS
    elif dimension == 'echo': text = HEADER + '17  ' + PRODUCTS
    elif dimension == 'multiple_sections': text += HEADER + PRODUCTS
    elif dimension == 'multiple_headers': text += 'Product expiration dates:\n' + PRODUCTS
    elif dimension == 'wrong_site': text = HEADER.replace('Product expiration dates:', 'Site number: 654321.\nProduct expiration dates:') + PRODUCTS
    elif dimension == 'expiry_conflict': text += PRODUCTS.splitlines()[0].replace('27FEB2027', '26FEB2027') + '\n'
    elif dimension == 'cpu_conflict': text += PRODUCTS.splitlines()[0].replace('CPU A', 'CPU B') + '\n'
    elif dimension == 'name_case_conflict': text += PRODUCTS.splitlines()[0].replace('Product One', 'PRODUCT ONE') + '\n'
    elif dimension == 'bad_date': text = HEADER + PRODUCTS.replace('27FEB2027', '31FEB2027')
    elif dimension == 'late_error': text += 'ERROR: Synthetic procedure failure\n'
    elif dimension == 'late_unknown': text += 'unrecognized trailer\n'
    elif dimension == 'missing_status': mutate = lambda files: files.remove(tmp_path / 'runtime-status.csv')
    elif dimension == 'failed_status':
        def mutate(files):
            status = tmp_path / 'runtime-status.csv'
            status.write_text(status.read_text().replace('licence_status,Synthetic SAS query,0,ok', 'licence_status,Synthetic SAS query,8,failed'))
    elif dimension == 'control': text += '---Unexpected\x01Name       27FEB2027 (CPU A)\n'
    elif dimension == 'injection': text += '---$(touch sentinel)       27FEB2027 (CPU A)\n'
    elif dimension == 'secret': text += '---password=PRIVATE_SENTINEL       27FEB2027 (CPU A)\n'
    elif dimension == 'multiline': text += '---Long product\ncontinued       27FEB2027 (CPU A)\n'
    elif dimension == 'too_long': text += '---' + 'X' * 1100 + '       27FEB2027 (CPU A)\n'
    elif dimension == 'too_many': text += ''.join('---Product ' + str(number) + '       27FEB2027 (CPU A)\n' for number in range(1025))
    elif dimension == 'large_original_header': text = ' ' * (2 * 1024 * 1024 + 1) + text
    elif dimension == 'large_product_header': text = HEADER.replace('Product expiration dates:', ' ' * 1025 + 'Product expiration dates:') + PRODUCTS
    else:
        page = '6' + ' ' * 900 + 'The SAS System   11:53 Thursday, December 10, 2026\n'
        text += page * 2250
    # This adversarial case verifies original-input byte accounting across more
    # than 2 MiB of page headers, not a wall-clock timeout. Allow CPU contention
    # in the functional harness; the parser's byte budget and rejection remain.
    timeout = 60 if dimension == 'page_header_budget' else 15
    result, facts, model, group = run(tmp_path, text, mutate_files=mutate, timeout=timeout)
    raw = projection(facts)
    assert raw['products'] == []
    assert raw['runtime_product_projection']['complete'] is False
    assert not any(row.get('value') for row in model.products(group))
    assert 'PRIVATE_SENTINEL' not in result.stdout and 'touch sentinel' not in result.stdout
    assert any(fact['key'] == 'collection.parser' for fact in facts)


@pytest.mark.parametrize('dimension', ['marker', 'complete', 'site', 'section', 'line', 'overlap',
                                      'source_id', 'source_hash', 'capture', 'session_host', 'mixed_group',
                                      'expiry', 'cpu', 'name'])
def test_consumer_rejects_unbound_or_tampered_runtime_projection(tmp_path, dimension):
    _, _, model, group = run(tmp_path)
    selected = group['_license_rows'][0]
    if dimension == 'marker': selected['runtime_product_projection']['kind'] = 'other'
    elif dimension == 'complete': selected['runtime_product_projection']['complete'] = False
    elif dimension == 'site': selected['products'][0]['site_number'] = '654321'
    elif dimension == 'section': selected['products'][0]['section_header_line'] = 4
    elif dimension == 'line': selected['products'][0]['lines'] = [3]
    elif dimension == 'overlap': selected['products'][1]['lines'] = selected['products'][0]['lines']
    elif dimension == 'source_id': selected['field_sources']['site_number']['source_id'] = 'foreign'
    elif dimension == 'source_hash': selected['field_sources']['site_number']['sha256'] = 'e' * 64
    elif dimension == 'capture': selected['field_sources']['site_number']['collected_at'] = '2026-11-03T03:05:00Z'
    elif dimension == 'session_host': selected['reported_session_host'] = 'foreign.example'
    elif dimension == 'mixed_group': group['_license_rows'].append(deepcopy(selected))
    elif dimension == 'expiry': selected['products'][0]['expiry_date'] = '31FEB2027'
    elif dimension == 'cpu': selected['products'][0]['cpu'] = 'A\nB'
    else: selected['products'][0]['name'] = 'password=PRIVATE_SENTINEL'
    assert not any(row.get('value') for row in model.products(group))


def test_scalar_only_legacy_observation_stays_explicitly_without_product_names(tmp_path):
    text = "Site name: 'Synthetic'.\nSite number: 123456.\nExpiration: 27FEB2027.\n"
    result, facts, model, group = run(tmp_path, text)
    assert 'runtime_product_projection' not in projection(facts)
    assert not any(fact['key'] == 'collection.parser' for fact in facts)
    assert result.returncode == 0 and not any(row.get('value') for row in model.products(group))


def test_same_site_platform_expiry_does_not_merge_supplied_and_runtime_products(tmp_path):
    _, facts, _, _ = run(tmp_path)
    facts.append({'key': 'sas.supplied_license', 'host': None, 'status': 'confirmed',
                  'evidence_class': 'supplied_license',
                  'source': {'file': '/synthetic/supplied.txt', 'sha256': 'e' * 64, 'line': 1,
                             'collected_utc': '2026-11-02T03:05:00Z'},
                  'value': {'site_number': '123456', 'site_name': 'Synthetic Runtime',
                            'expiry_date': '27FEB2027', 'platform': 'LIN X64', 'order_number': 'TEST0001',
                            'products': [{'name': 'Supplied Entitlement Only', 'site_number': '123456',
                                          'line': 20, 'field_lines': {'name': 20}}]}})
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'collection_id': 'separate-license-classes',
                                'client': 'Synthetic', 'environment': 'TEST', 'facts': facts},
                               {'path': 'synthetic.json', 'sha256': 'f' * 64})
    model = LicenseData(Resolver(bundle, {}))
    assert len(model.groups) == 2
    by_class = {group['evidence_class']: [record['value'] for record in model.products(group)]
                for group in model.groups}
    assert by_class['supplied_license'] == ['Supplied Entitlement Only']
    assert by_class['sas_session'] == ['Synthetic Runtime Product One', 'Synthetic Runtime Product Two']


def test_literal_share_net_survives_the_standalone_parser(tmp_path):
    result, facts, model, group = run(tmp_path, HEADER + PRODUCTS.replace(
        'Synthetic Runtime Product Two', 'SAS/SHARE*NET'))
    assert result.returncode == 0
    assert projection(facts)['runtime_product_projection']['complete']
    assert model.products(group)[1]['value'] == 'SAS/SHARE*NET'

"""Metadata queries join by explicit URI associations, never by guessed hosts."""
import copy
import csv
import hashlib

from app.platforms.sas94.evidence import (
    _adapt_collection,
    analyze_sources,
    consolidate,
    validate_bundle,
)


ATTRIBUTES = 'timestamp host source query_type uri attribute value return_code status'.split()
ASSOCIATIONS = 'timestamp host source query_type uri association target_uri'.split()


def metadata_exports(root, *, extra_attributes=(), extra_associations=()):
    root.mkdir(parents=True, exist_ok=True)
    attributes = []
    for kind, uri, values in [
        ('IdentityGroup', 'A.Group', {'Name': 'Risk Analysts'}),
        ('SASLibrary', 'A.Lib', {'Name': 'Risk Data', 'Libref': 'RISK', 'Engine': 'BASE'}),
        ('Directory', 'A.Dir', {'DirectoryName': '/sas/risk'}),
        ('TCPIPConnection', 'A.Connection', {'Name': 'Internal URI', 'HostName': 'web.example.test',
                                           'Port': '8443', 'CommunicationProtocol': 'https', 'Service': '/risk'}),
    ]:
        for key, value in values.items():
            attributes.append(dict(zip(ATTRIBUTES, [
                '2026-10-28T12:00:00', 'query-session-host', 'METADATA_GETATTR; selected attributes only',
                kind, uri, key, value, '0', 'ok',
            ])))
    for kind, uri, key, value, status in extra_attributes:
        attributes.append(dict(zip(ATTRIBUTES, [
            '2026-10-28T12:00:01', 'query-session-host', 'METADATA_GETATTR; selected attributes only',
            kind, uri, key, value, '0', status,
        ])))
    associations = [dict(zip(ASSOCIATIONS, [
        '2026-10-28T12:00:00', 'query-session-host', 'METADATA_GETNASN; target content is not fetched',
        'SASLibrary', 'A.Lib', 'UsingPackages', 'A.Dir',
    ]))]
    for target in extra_associations:
        associations.append(dict(associations[0], target_uri=target))
    for filename, columns, rows in [('metadata-attributes.csv', ATTRIBUTES, attributes),
                                    ('metadata-associations.csv', ASSOCIATIONS, associations)]:
        with (root / filename).open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, columns)
            writer.writeheader()
            writer.writerows(rows)
    return attributes, associations


def test_metadata_join_has_exact_sources_without_physical_host_inference(tmp_path):
    metadata_exports(tmp_path)
    bundle = analyze_sources(tmp_path, client='Synthetic')
    assert validate_bundle(bundle)['passed']
    group = bundle['inventories']['groups'][0]
    library = bundle['inventories']['libraries'][0]
    endpoint = bundle['inventories']['endpoints'][0]
    assert (group['name'], group['purpose']) == ('Risk Analysts', None)
    assert (library['name'], library['libref'], library['engine'], library['path']) == (
        'Risk Data', 'RISK', 'BASE', '/sas/risk')
    assert endpoint['url'] == 'https://web.example.test:8443/risk'
    assert endpoint['product'] is None  # A connection Name is not a product name.
    assert endpoint['operationally_tested'] is False
    assert all(row['scope']['host'] is None for row in [group, library, endpoint])
    assert all(row['query_session_host'] == 'query-session-host' for row in [group, library, endpoint])
    group_source = group['field_sources']['name']
    assert group_source['line'] == 2
    assert group_source['locator'] == 'csv-row:2'
    assert group_source['recorded_at'] == '2026-10-28T12:00:00'
    assert group_source['collected_at'] is None  # No file date or timezone invented.
    assert group_source['path'] == str(tmp_path / 'metadata-attributes.csv')
    assert group_source['sha256'] == hashlib.sha256((tmp_path / 'metadata-attributes.csv').read_bytes()).hexdigest()
    path_source = library['field_sources']['path']
    assert path_source['line'] == 6
    assert path_source['related_sources'][0]['path'] == str(tmp_path / 'metadata-associations.csv')
    assert path_source['related_sources'][0]['line'] == 2
    url_source = endpoint['field_sources']['url']
    assert [url_source['line']] + [source['line'] for source in url_source['related_sources']] == [8, 9, 10, 11]
    assert 'not a connectivity test' in url_source['derivation']


def test_metadata_attribute_conflicts_do_not_choose_a_value(tmp_path):
    metadata_exports(tmp_path, extra_attributes=[
        ('IdentityGroup', 'A.Group', 'Name', 'Different Group', 'ok'),
        ('TCPIPConnection', 'A.Connection', 'Port', '9443', 'ok'),
    ])
    bundle = analyze_sources(tmp_path, client='Synthetic')
    assert bundle['inventories']['groups'][0]['name'] is None
    assert bundle['inventories']['groups'][0]['conflicting_attributes'] == ['Name']
    assert bundle['inventories']['endpoints'][0]['url'] is None
    conflicts = [event for event in bundle['events'] if event['kind'] == 'metadata_attribute_conflict']
    assert {event['attribute'] for event in conflicts} == {'Name', 'Port'}
    assert all(len(event['fact_ids']) == 2 for event in conflicts)
    assert validate_bundle(bundle)['passed']


def test_metadata_status_probe_does_not_redeclare_previous_object_type(tmp_path):
    metadata_exports(tmp_path)
    with (tmp_path / 'metadata-status.csv').open('w', encoding='utf-8', newline='') as stream:
        columns = 'timestamp host phase query_type uri probe return_code status detail'.split()
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        writer.writerow(dict(zip(columns, ['2026-10-28T12:00:00', 'query-session-host',
                                           'object_query', 'Machine', 'A.Group', 'Machine', '2',
                                           'matched_visible_objects', 'Next type begins.'])))
    bundle = analyze_sources(tmp_path, client='Synthetic')
    assert bundle['inventories']['groups'][0]['name'] == 'Risk Analysts'
    assert not any(event['kind'] == 'metadata_type_conflict' for event in bundle['events'])


def test_metadata_multiple_directories_preserved_and_missing_target_explicit(tmp_path):
    complete = tmp_path / 'complete'
    metadata_exports(complete, extra_attributes=[
        ('Directory', 'A.Dir2', 'DirectoryName', '/sas/risk2', 'ok')], extra_associations=['A.Dir2'])
    bundle = analyze_sources(complete, client='Synthetic')
    library = bundle['inventories']['libraries'][0]
    assert library['path'] == ['/sas/risk', '/sas/risk2']
    assert library['exported_directory_targets_resolved'] is True
    incomplete = tmp_path / 'incomplete'
    metadata_exports(incomplete, extra_associations=['A.Missing'])
    library = analyze_sources(incomplete, client='Synthetic')['inventories']['libraries'][0]
    assert library['path'] is None
    assert library['exported_directory_targets_resolved'] is False
    assert library['associated_directories'][0]['path'] == '/sas/risk'


def test_metadata_failed_attribute_not_used_and_secret_named_row_omitted(tmp_path):
    metadata_exports(tmp_path, extra_attributes=[
        ('TCPIPConnection', 'A.Connection', 'Port', '9443', 'connection_error'),
        ('TCPIPConnection', 'A.Connection', 'Password', 'opaque-sensitive-content', 'ok'),
    ])
    bundle = analyze_sources(tmp_path, client='Synthetic')
    assert bundle['inventories']['endpoints'][0]['url'] == 'https://web.example.test:8443/risk'
    assert 'opaque-sensitive-content' not in str(bundle)
    assert any(event['kind'] == 'sensitive_field_omitted' for event in bundle['events'])


def test_metadata_query_sets_do_not_join_same_uri_across_folders(tmp_path):
    metadata_exports(tmp_path / 'query-one')
    metadata_exports(tmp_path / 'query-two', extra_attributes=[
        ('IdentityGroup', 'A.Group', 'Name', 'Conflicting Within Second Set', 'ok')])
    bundle = analyze_sources(tmp_path, client='Synthetic')
    groups = {row['scope']['source_group']: row for row in bundle['inventories']['groups']}
    assert groups['query-one']['name'] == 'Risk Analysts'
    assert groups['query-two']['name'] is None
    assert len(bundle['inventories']['libraries']) == 2


def test_direct_csv_and_linux_adapter_share_metadata_semantics_and_merge_idempotently(tmp_path):
    attributes, associations = metadata_exports(tmp_path)
    direct = analyze_sources(tmp_path, client='Synthetic')
    remote = {'schema': 'sas94-collection-v1', 'client': 'Synthetic', 'environment': 'unknown',
              'hostname': 'collector-host', 'mode': 'offline_files_only',
              'collected_utc': '2026-10-28T12:00:00Z', 'facts': []}
    for filename, rows in [('metadata-attributes.csv', attributes), ('metadata-associations.csv', associations)]:
        sha = hashlib.sha256((tmp_path / filename).read_bytes()).hexdigest()
        for line, row in enumerate(rows, 2):
            remote['facts'].append({'key': 'sas.metadata', 'value': row, 'host': row['host'],
                                    'status': 'confirmed', 'method': 'automatic', 'evidence_class': 'sas_session',
                                    'source': {'file': str(tmp_path / filename), 'sha256': sha,
                                               'line': line, 'locator': 'CSV row'}})
    adapted = _adapt_collection(remote, {'path': 'synthetic.zip', 'sha256': 'b' * 64})
    for category, fields in [('groups', ['name', 'purpose']),
                             ('libraries', ['name', 'libref', 'engine', 'path']),
                             ('endpoints', ['name', 'product', 'host', 'port', 'protocol', 'service', 'url'])]:
        actual, expected = adapted['inventories'][category][0], direct['inventories'][category][0]
        assert {key: actual[key] for key in fields} == {key: expected[key] for key in fields}
        assert actual['scope']['host'] is None
        assert actual['source']['recorded_at'] == '2026-10-28T12:00:00'
        assert actual['source']['collected_at'] == '2026-10-28T12:00:00Z'
    assert validate_bundle(adapted)['passed']
    merged = consolidate([adapted, adapted])
    assert len(merged['facts']) == len(adapted['facts'])
    assert len(merged['inventories']['libraries']) == 1
    assert validate_bundle(merged)['passed']


def test_related_metadata_source_hash_must_match_declared_source(tmp_path):
    metadata_exports(tmp_path)
    bundle = analyze_sources(tmp_path, client='Synthetic')
    altered = copy.deepcopy(bundle)
    altered['inventories']['libraries'][0]['field_sources']['path']['related_sources'][0]['sha256'] = '0' * 64
    result = validate_bundle(altered)
    assert not result['passed']
    assert 'inventory_field_source_mismatch:libraries' in result['errors']

"""Section 4.1.5 is a useful location inventory, not a diagnostic dump."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.product_repositories import RepositoryData, render, repository_path
from app.platforms.sas94.evidence import _adapt_collection, consolidate
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_report_component_scope import HOST, ROOT, bundle, component, fact, policy


def model(*facts, required_properties=(), answers=None):
    return RepositoryData(Resolver(bundle(component(), *facts), answers or {}),
                          required_properties=required_properties)


def metadata_manifest(*, base=ROOT, location='Backups', guid='synthetic-instance-1',
                      host=HOST, source=None):
    path = source or ROOT + '/MetadataServerBackupManifest.xml'
    rows = []
    for prop, value in [('GUID', guid), ('Pathname', base), ('BackupLocation', location)]:
        row = fact('sas.metadata_backup', {'record_type': 'manifest_server', 'property': prop,
                   'value': value, 'configuration_element': '/MetadataServerBackupManifest/MetadataServer'},
                   path, host=host, digest='d' * 64, line=2)
        row['source']['locator'] = '/MetadataServerBackupManifest[1]/MetadataServer[1]/@' + prop
        rows.append(row)
    return rows


def policy_guid(value='synthetic-instance-1'):
    row = fact('sas.metadata_backup', {'record_type': 'policy_server', 'property': 'GUID', 'value': value},
               ROOT + '/Backups/MetadataServerBackupConfiguration.xml', line=2)
    row['source']['locator'] = '/MetadataServerBackupConfiguration[1]/MetadataServer[1]/@GUID'
    return row


def property_fact(value, key='bihpgrdc.autoload.dir', file='/site/Lev7/Utilities/configuration.properties', host=HOST):
    return fact('sas.configuration', {'key': key, 'value': value}, file, host=host)


@pytest.mark.parametrize('value', ['/custom/repositories/one', '/custom/path with spaces', '/custom/repository/'])
def test_absolute_repository_is_displayed_without_diagnostics_or_highlight(value):
    repository = model(property_fact(value))
    rows = repository.report_rows(HOST)
    assert len(rows) == 1
    assert rows[0]['path']['value'] == value.rstrip('/')
    assert not rows[0]['path'].get('highlight')
    assert rows[0]['path']['sources']


@pytest.mark.parametrize('value', ['Backups', '${LEVEL_ROOT}/Backups', '@level@/Backups',
                                  '/path/../unknown', '/path\nRuntime not verified',
                                  '/path (relative policy value; absolute destination unverified)',
                                  'To be confirmed'])
def test_invalid_location_is_omitted_but_diagnostic_is_preserved(value):
    repository = model(property_fact(value))
    assert not repository.report_rows(HOST)
    assert repository.rows(HOST)
    assert repository.mapping()['hosts'][0]['omitted_rows']
    assert not repository_path(value)


def test_optional_product_with_no_repository_does_not_create_word_placeholder():
    installed = fact('sas.products', {'product_id': 'svrbakupevm',
                     'name': 'SAS Deployment Backup and Recovery Tool'}, '/install/registry.xml',
                     kind='installation_registry')
    repository = model(installed)
    assert repository.rows(HOST)[0]['product_id'] == 'svrbakupevm'
    nodes, _, displayed = render(repository, HOST)
    assert displayed == []
    assert len(nodes[-1].findall('w:tr', NS)) == 1  # Keep the approved header/structure.
    assert 'To be confirmed' not in text_of(nodes[-1])


def test_explicit_required_missing_property_keeps_the_required_yellow_gap():
    repository = model(required_properties={'svrbakupevm.shared.vault.dir'})
    nodes, _, displayed = render(repository, HOST)
    assert len(displayed) == 1 and displayed[0]['required']
    assert displayed[0]['path']['value'] is None
    assert 'To be confirmed' in text_of(nodes[-1])
    assert nodes[-1].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)
    assert 'required repository property' not in text_of(nodes[-1])


def test_relative_policy_is_not_a_location_without_proven_base():
    repository = model(policy())
    assert repository.rows(HOST)[0]['path']['value'] == 'Backups'
    assert not repository.report_rows(HOST)
    nodes, _, _ = render(repository, HOST)
    assert 'relative policy value' not in text_of(nodes[-1])
    assert 'Backups' not in text_of(nodes[-1])


def test_matching_current_manifest_resolves_relative_policy_with_sources():
    repository = model(policy(), policy_guid(), *metadata_manifest())
    row, = repository.report_rows(HOST)
    assert row['product'] == 'SAS Metadata Server'
    assert row['path']['value'] == ROOT + '/Backups'
    assert row['path']['directory_resolved'] and not row['path']['highlight']
    assert not row['path']['existence_verified'] and not row['path']['runtime_verified']
    assert {source['path'] for source in row['path']['sources']} == {
        ROOT + '/Backups/MetadataServerBackupConfiguration.xml', ROOT + '/MetadataServerBackupManifest.xml'}
    evidence = next(row for row in repository.backup_policies if row['property'] == 'BackupLocation')
    assert evidence['literal_path'] == 'Backups'
    assert evidence['resolution'] == 'current_metadata_manifest'


@pytest.mark.parametrize('change', ['wrong_guid', 'different_location', 'different_root', 'other_host',
                                   'historical_manifest', 'different_time', 'mixed_hash', 'missing_policy_guid',
                                   'variable', 'parent_traversal'])
def test_unproven_manifest_cannot_resolve_a_policy(change):
    observations = metadata_manifest()
    pg = policy_guid()
    p = policy()
    if change == 'wrong_guid': observations[0]['value']['value'] = 'different-instance'
    if change == 'different_location': observations[2]['value']['value'] = 'AnotherBackup'
    if change == 'different_root': observations[1]['value']['value'] = '/site/other/MetadataServer'
    if change == 'other_host':
        for row in observations: row['host'] = 'other.example.test'
    if change == 'historical_manifest':
        for row in observations: row['source']['file'] = ROOT + '/Backups/old/MetadataServerBackupManifest.xml'
    if change == 'different_time':
        for row in observations: row['source']['collected_utc'] = '2026-10-01T00:00:00Z'
    if change == 'mixed_hash': observations[1]['source']['sha256'] = 'e' * 64
    if change == 'missing_policy_guid': pg['value']['record_type'] = 'unrelated'
    if change in {'variable', 'parent_traversal'}:
        value = '${ROOT}/Backups' if change == 'variable' else '../Backups'
        p['value']['value'] = value
        observations[2]['value']['value'] = value
    repository = model(p, pg, *observations)
    assert not repository.report_rows(HOST)


def test_equal_destinations_merge_their_sources_and_distinct_paths_survive():
    repository = model(property_fact('/autoload/feed', 'bihpgrdc.autoload.a.dir'),
                       property_fact('/autoload/feed/', 'bihpgrdc.autoload.b.dir', file='/other/config.properties'),
                       property_fact('/autoload/other', 'bihpgrdc.autoload.c.dir'))
    rows = repository.report_rows(HOST)
    assert len(rows) == 2
    merged = next(row for row in rows if row['path']['value'] == '/autoload/feed')
    assert len(merged['evidence']) == 2
    assert len(merged['path']['sources']) == 2
    assert len(merged['merged_answer_keys']) == 2
    assert not repository.mapping()['hosts'][0]['omitted_rows']


def test_conflicting_optional_values_remain_diagnostic_and_do_not_pick_a_location():
    repository = model(property_fact('/one'), property_fact('/two', file='/other/config.properties'))
    assert not repository.report_rows(HOST)
    row, = repository.rows(HOST)
    assert row['path']['status'] == 'conflict'
    assert row['path']['candidates'] == ['/one', '/two']


def test_explicit_manual_location_is_retained_with_original_observation():
    observations = [property_fact('/recorded')]
    original = model(*observations)
    key = original.rows(HOST)[0]['answer_key']
    repository = model(*observations, answers={key: {'value': '/reviewed'}})
    row, = repository.report_rows(HOST)
    assert row['path']['value'] == '/reviewed'
    assert row['path']['resolution']['previous']['value'] == '/recorded'


def test_identical_destinations_on_different_hosts_are_not_lost():
    other = 'node-b'
    other_bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example',
        'environment': 'TEST', 'hostname': other, 'collected_utc': '2026-11-01T00:00:00Z',
        'facts': [fact('system.hostname', other, '/etc/hostname', host=other, kind='live_system'),
                  property_fact('/shared/repository', host=other)]},
        {'path': 'second-synthetic-collector.json', 'sha256': 'c' * 64})
    data = consolidate([bundle(component(), property_fact('/shared/repository')), other_bundle])
    # Keep each host's original source association; consolidation is not a
    # reason to collapse the corresponding per-host documentation sections.
    repository = RepositoryData(Resolver(data, {}))
    assert repository.report_rows(HOST)[0]['path']['value'] == '/shared/repository'
    assert repository.report_rows(other)[0]['path']['value'] == '/shared/repository'


def test_mandatory_conflict_preserves_candidates_but_never_chooses_a_path():
    repository = model(property_fact('/one'), property_fact('/two', file='/other/config.properties'),
                       required_properties={'bihpgrdc.autoload.dir'})
    row, = repository.report_rows(HOST)
    assert row['required'] and row['path']['highlight']
    assert row['path']['value'] is None and row['path']['candidates'] == ['/one', '/two']


def test_deduplication_preserves_explicit_requirement_from_any_property():
    repository = model(property_fact('/shared', 'bihpgrdc.autoload.a.dir'),
                       property_fact('/shared', 'bihpgrdc.autoload.z.dir'),
                       required_properties={'bihpgrdc.autoload.z.dir'})
    row, = repository.report_rows(HOST)
    assert row['required'] and len(row['evidence']) == 2


@pytest.mark.parametrize('value', ['/private/path?password=PRIVATE_SENTINEL',
                                  '/private/path token=PRIVATE_SENTINEL',
                                  '/private/${ACCESS_TOKEN}',
                                  '-----BEGIN PRIVATE KEY-----'])
def test_sensitive_or_expression_values_cannot_be_repository_locations(value):
    assert not repository_path(value)
    repository = model(property_fact(value))
    assert not repository.report_rows(HOST)


def test_actual_generated_docx_contains_only_qualified_repository_locations(tmp_path):
    data = bundle(component(), policy(), policy_guid(), *metadata_manifest(),
                  property_fact('/autoload/feed'),
                  property_fact('/autoload/feed/', 'bihpgrdc.autoload.duplicate.dir'),
                  property_fact('', 'svrbakupevm.shared.vault.dir'))
    output = tmp_path / 'repository-contract.docx'
    generate_report(data, output)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        document = etree.fromstring(archive.read('word/document.xml'))
    candidates = [table for table in document.findall('.//w:tbl', NS)
                  if 'Repository Location' in text_of(table.find('w:tr', NS))]
    assert len(candidates) == 1
    table = candidates[0]
    rows = table.findall('w:tr', NS)[1:]
    cells = [[text_of(cell) for cell in row.findall('w:tc', NS)] for row in rows]
    assert cells == [['SAS Metadata Server', ROOT + '/Backups'],
                     ['SAS Visual Analytics High-Performance Configuration', '/autoload/feed']]
    assert not table.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)
    assert all(repository_path(values[1]) for values in cells)

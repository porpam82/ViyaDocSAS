"""Configured placement, non-file logging and current Metadata backup policy."""
from copy import deepcopy

import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.architecture import ArchitectureData
from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.log_locations import LogData
from app.platforms.sas94.product_repositories import RepositoryData, render
from app.platforms.sas94.report import Resolver


HOST = 'node-a.example.test'
ROOT = '/site/Lev7/SASMeta/MetadataServer'


def fact(key, value, path, *, host=HOST, kind='file_configuration', digest='a' * 64, line=1):
    return {'key': key, 'value': value, 'host': host, 'status': 'confirmed',
            'evidence_class': kind,
            'source': {'file': path, 'sha256': digest, 'line': line, 'locator': '/fixture',
                       'collected_utc': '2026-11-01T00:00:00Z'}}


def component(root=ROOT, typ='metadata_server', marker='MetadataServer.sh', *, host=HOST):
    path = root + '/' + marker
    return fact('sas.components', {'type': typ, 'host': host, 'locality': 'local',
        'identification_status': 'identified', 'evidence_kind': 'filesystem',
        'collection_status': 'partial', 'paths': {'root': root, 'level': '/site/Lev7'},
        'files': [{'path': path, 'kind': 'file', 'lifecycle': 'runtime', 'sha256': 'a' * 64}],
        'processes': []}, path, host=host, kind='component_discovery')


def bundle(*facts):
    return _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example',
        'environment': 'TEST', 'hostname': HOST, 'collected_utc': '2026-11-01T00:00:00Z',
        'facts': [fact('system.hostname', 'node-a', '/etc/hostname', kind='live_system'),
                  fact('system.fqdn', HOST, '/capture/hostname-fqdn', kind='live_system'),
                  fact('sas.version', '9.4M9', '/capture/version', kind='sas_session'),
                  fact('sas.paths.home', '/site/SASHome', '/capture/home'), *facts]},
        {'path': 'synthetic-collector.json', 'sha256': 'b' * 64})


def architecture(*facts):
    return ArchitectureData(Resolver(bundle(*facts), {})).mapping()


def test_local_components_recover_roles_without_creating_hosts_or_edges():
    rows = [component(), component('/site/Lev7/App/Workspace', 'workspace_server', 'WorkspaceServer.sh'),
            component('/site/Lev7/Web/Instance', 'web_app_server', 'catalina.sh')]
    mapping = architecture(*rows, deepcopy(rows[0]))
    host, = mapping['hosts']
    assert {row['value'] for row in host['roles']} == {'Metadata', 'Compute', 'Midtier'}
    assert all(row['evidence_state'] == 'configured' and row['sources'] for row in host['roles'])
    assert 'Exhaustive installation coverage is not established' in host['configuration_coverage']['value']
    assert mapping['deployment']['value'] is None
    assert not mapping['relationships']


@pytest.mark.parametrize('change', ['candidate', 'foreign', 'reference', 'hash', 'unqualified', 'snapshot'])
def test_unqualified_component_cannot_fill_role(change):
    row = component()
    if change == 'candidate': row['value']['identification_status'] = 'candidate'
    if change == 'foreign': row['value']['host'] = 'node-b.example.test'
    if change == 'reference': row['value']['files'][0]['lifecycle'] = 'reference'
    if change == 'hash': row['value']['files'][0]['sha256'] = 'c' * 64
    if change == 'unqualified': row['evidence_class'] = 'filesystem_inventory'
    if change == 'snapshot': row = component(ROOT + '/Backups/2026-11-01T01_00_00-06_00/ConfigurationFiles')
    assert not architecture(row)['hosts'][0]['roles']


def test_exact_process_binding_preserves_explicitly_referenced_retained_path():
    row = component(ROOT + '/Backups/2026-11-01T01_00_00-06_00/ConfigurationFiles')
    row['value']['processes'] = [{'status': 'confirmed', 'association': 'longest_path_prefix',
        'matched_path': row['value']['paths']['root'] + '/sasv9.cfg',
        'source': {'command': ['/proc/123/cmdline'], 'sha256': 'd' * 64}}]
    role, = architecture(row)['hosts'][0]['roles']
    assert role['value'] == 'Metadata' and role['evidence_state'] == 'observed'


def appender(root, *, count=1, digest='a' * 64):
    path = root + '/logconfig.xml'
    return [fact('sas.logging.appenders', {'record_type': 'non_file_appender', 'appender': 'SessionLog',
                'class': 'sLogAppender', 'destination_kind': 'sas_session', 'parameters': {},
                'reference_count': count}, path),
            fact('sas.logging.references', {'record_type': 'appender_reference', 'owner_type': 'root',
                'owner': 'root', 'target_appender': 'SessionLog'}, path, digest=digest, line=4)]


def test_non_file_logging_is_not_reported_as_a_missing_file():
    root = '/site/Lev7/App/Workspace'
    model = LogData(Resolver(bundle(component(root, 'workspace_server', 'WorkspaceServer.sh'),
                                   *appender(root)), {}))
    rows = [row for row in model.rows(HOST) if row['product'] == 'SAS Workspace Server']
    row, = rows
    assert row['path']['location_scope'] == 'non_file'
    assert row['path']['value'].startswith('SAS session log')
    assert not row['path']['highlight'] and not row['path']['directory_resolved']
    assert len(row['path']['sources']) == 2
    assert not row['path']['runtime_verified']


@pytest.mark.parametrize('count,digest', [(0, 'a' * 64), (1, 'c' * 64), (2, 'a' * 64)])
def test_unreferenced_or_mismatched_appender_does_not_satisfy_destination(count, digest):
    root = '/site/Lev7/App/Workspace'
    model = LogData(Resolver(bundle(component(root, 'workspace_server', 'WorkspaceServer.sh'),
                                   *appender(root, count=count, digest=digest)), {}))
    rows = [row for row in model.rows(HOST) if row['product'] == 'SAS Workspace Server']
    assert all(row['path']['value'] is None for row in rows)
    assert model.mapping()['non_file_appender_definitions']


def policy(value='Backups', path=None, prop='BackupLocation'):
    return fact('sas.metadata_backup', {'record_type': 'policy', 'property': prop,
        'value': value, 'configuration_element': '/MetadataServerBackupConfiguration/BackupConfiguration',
        'variables_expanded': False, 'existence_verified': False},
        path or ROOT + '/Backups/MetadataServerBackupConfiguration.xml', line=3)


def test_metadata_backup_policy_keeps_relative_value_and_original_source():
    model = RepositoryData(Resolver(bundle(component(), policy(), policy('7', prop='DaysToRetainBackups')), {}))
    row, = model.rows(HOST)
    assert row['product'] == 'SAS Metadata Server (backup policy)'
    assert row['property'] == 'BackupLocation' and row['path']['value'] == 'Backups'
    assert row['path']['highlight'] and not row['path']['directory_resolved']
    assert row['path']['sources'][0]['line'] == 3
    assert len(model.mapping()['metadata_backup_policy']) == 2
    nodes, _, _ = render(model, HOST)
    # The literal and unresolved base remain in diagnostics, never the location
    # column (owner's permanent-product instruction, December 2026).
    assert 'relative policy value; absolute destination unverified' not in ''.join(text_of(node) for node in nodes)
    assert model.report_rows(HOST) == []
    assert model.mapping()['hosts'][0]['omitted_rows'][0]['row']['path']['value'] == 'Backups'


@pytest.mark.parametrize('source', [ROOT + '/Backups/2026-11-01/ManifestFiles/MetadataServerBackupConfiguration.xml',
                                  '/site/Lev7/Backup/Vault/2026-11-01/metadataserver/ManifestFiles/MetadataServerBackupConfiguration.xml',
                                  '/unrelated/Backups/MetadataServerBackupConfiguration.xml'])
def test_retained_and_unowned_policy_does_not_fill_current_backup(source):
    model = RepositoryData(Resolver(bundle(component(), policy(path=source)), {}))
    assert not model.backup_policies
    assert all(row['path']['value'] is None for row in model.rows(HOST))


def test_absolute_backup_policy_and_metadata_property_conflict_remains_visible():
    model = RepositoryData(Resolver(bundle(component(), policy('/policy/backup'),
        fact('sas.configuration', {'key': 'iomsrv.metadatasrv.backup.dir', 'value': '/metadata/backup'},
             ROOT + '/config.properties')), {}))
    rows = model.rows(HOST)
    assert len(rows) == 2
    assert all(row['path']['status'] == 'conflict' for row in rows)
    assert all(row['path']['candidates'] == ['/metadata/backup', '/policy/backup'] for row in rows)


def test_other_instance_backup_values_are_not_forced_into_one_conflict():
    model = RepositoryData(Resolver(bundle(component(), policy('/policy/backup'),
        fact('sas.configuration', {'key': 'iomsrv.metadatasrv.backup.dir', 'value': '/second/backup'},
             '/site/Lev7/OtherMeta/MetadataServer/config.properties')), {}))
    rows = model.rows(HOST)
    assert len(rows) == 2
    assert all(row['path']['status'] == 'confirmed' for row in rows)
    assert {row['path']['value'] for row in rows} == {'/policy/backup', '/second/backup'}


def test_file_appenders_with_same_property_remain_distinct():
    root = '/site/Lev7/App/Workspace'
    path = root + '/logconfig.apm.xml'
    facts = [fact('sas.log_locations', {'appender': name, 'property': 'FileNamePattern',
             'record_type': 'rotation_pattern', 'path': destination}, path, line=line)
             for name, destination, line in [('Session', '/logs/session.log', 2), ('ARM', '/logs/arm.log', 4)]]
    model = LogData(Resolver(bundle(component(root, 'workspace_server', 'WorkspaceServer.sh'), *facts), {}))
    rows = [row for row in model.rows(HOST) if row['product'] == 'SAS Workspace Server']
    assert {row['path']['value'] for row in rows} == {'/logs/session.log', '/logs/arm.log'}
    assert {row['appender'] for row in rows} == {'Session', 'ARM'}
    assert len({row['answer_key'] for row in rows}) == 2
    conflict = deepcopy(facts[0])
    conflict['value']['path'] = '/logs/contradiction.log'
    rows = LogData(Resolver(bundle(component(root, 'workspace_server', 'WorkspaceServer.sh'), *facts, conflict), {})).rows(HOST)
    assert next(row for row in rows if row.get('appender') == 'Session')['path']['status'] != 'confirmed'
    assert next(row for row in rows if row.get('appender') == 'ARM')['path']['value'] == '/logs/arm.log'


@pytest.mark.parametrize('lifecycle,digest,expected', [('runtime', 'c' * 64, True),
                                                   ('reference', 'c' * 64, False),
                                                   ('runtime', None, False)])
def test_file_inventory_proves_location_without_claiming_content_parse(lifecycle, digest, expected):
    from app.platforms.sas94.key_configuration import ConfigurationData
    root = '/site/Lev7/App/Workspace'
    row = component(root, 'workspace_server', 'WorkspaceServer.sh')
    path = root + '/sasv9_usermods.cfg'
    row['value']['files'].append({'path': path, 'kind': 'file', 'lifecycle': lifecycle, 'sha256': digest,
                                 'status': 'partial', 'reason': 'no_supported_fields',
                                 'source': {'file': path, 'sha256': digest, 'locator': 'filesystem entry'}})
    model = ConfigurationData(Resolver(bundle(row), {}))
    record = next(record['path'] for _, rows in model.groups(HOST) for record in rows
                  if record.get('required_file') == 'sasv9_usermods.cfg')
    assert (record['status'] == 'confirmed') is expected
    if expected:
        assert record['path_basis'] == 'observed_file_inventory'
        assert record['existence_verified'] and not record['content_verified']
        observation, = record['file_inventory_evidence']
        assert observation['file']['path'] == path and observation['file']['sha256'] == digest
        assert observation['content_parse_status'] == 'partial' and not observation['runtime_verified']
        assert observation['inventory_source'] in record['sources']
        assert observation['inventory_fact_id'] in record['fact_ids']
        assert all(source.get('source_id') for source in record['sources'])
        assert 'operational' in record['derivation']


def test_inventoried_configuration_location_passes_report_source_manifest(tmp_path):
    from app.platforms.sas94.report import generate_report
    root = '/site/Lev7/App/Workspace'
    row = component(root, 'workspace_server', 'WorkspaceServer.sh')
    path = root + '/sasv9_usermods.cfg'
    row['value']['files'].append({'path': path, 'kind': 'file', 'lifecycle': 'runtime',
        'sha256': 'c' * 64, 'status': 'partial', 'reason': 'no_supported_fields',
        'source': {'file': path, 'sha256': 'c' * 64, 'locator': 'filesystem entry'}})
    evidence = bundle(row)
    output = tmp_path / 'inventoried-configuration.docx'
    rendered = generate_report(evidence, output)
    assert output.is_file()
    matched = [entry for entry in rendered['coverage']['fields']
               if entry.get('normalized_field') == 'servers[].configuration_files.item.path'
               and entry.get('value') == path]
    assert matched and all(entry['status'] == 'confirmed' for entry in matched)
    sources = {source['id']: source for source in evidence['sources']}
    for entry in matched:
        assert entry['fact_ids'] and entry['sources']
        assert all(source['sha256'] == sources[source['source_id']]['sha256']
                   for source in entry['sources'])
        observation, = entry['file_inventory_evidence']
        assert observation['file']['path'] == path
        assert observation['file']['sha256'] == 'c' * 64
        assert observation['inventory_fact_id'] in entry['fact_ids']


@pytest.mark.parametrize('build,release', [('9.04.01M9P06052025', 'SAS 9.4 TS1M9'),
                                        ('9.04.01M7P080620', 'SAS 9.4 TS1M7'),
                                        ('9.04.01M9P0605202', None)])
def test_runtime_release_accepts_evidenced_build_date_widths(build, release):
    from app.platforms.sas94.engagement import EngagementData
    model = EngagementData(Resolver(bundle(fact('sas.maintenance', build, '/capture/runtime.csv', kind='sas_session')), {}))
    record = model.installed_release()
    assert record['value'] == release
    if release:
        assert record['release_observations'][0]['value'] == build
        assert record['sources'][0]['path'] == '/capture/runtime.csv'


@pytest.mark.parametrize('explicit_property', [False, True])
def test_log_appender_legacy_manual_answer_remains_applicable(explicit_property):
    from app.platforms.sas94.report import scoped_answer_key
    root = '/site/Lev7/App/Workspace'
    path = root + '/logconfig.xml'
    value = {'appender': 'Session', 'path': '/logs/session.log', 'record_type': 'rotation_pattern'}
    if explicit_property:
        value['property'] = 'FileNamePattern'
    evidence = bundle(component(root, 'workspace_server', 'WorkspaceServer.sh'), fact('sas.log_locations', value, path))
    field = 'servers[' + HOST + '].logs.item.path'
    old = scoped_answer_key(field, [HOST, 'SAS Workspace Server', 'FileNamePattern' if explicit_property else 'Session',
                                   path, None, '/logs/session.log'])
    rows = LogData(Resolver(evidence, {old: '/manual/reviewed.log'})).rows(HOST)
    row, = rows
    assert row['path']['value'] == '/manual/reviewed.log'
    assert row['answer_key'] != old


@pytest.mark.parametrize('suffix,runtime', [('current', False), ('2026-11-01', False),
                                          ('2026-11-01T01_00_00-06_00', True)])
def test_current_source_evidence_is_consistent_across_consumers(suffix, runtime):
    root = ROOT + '/Backups/' + suffix + '/ConfigurationFiles'
    row = component(root)
    if runtime:
        row['value']['processes'] = [{'status': 'confirmed', 'association': 'longest_path_prefix',
            'matched_path': root + '/sasv9.cfg',
            'source': {'command': ['/proc/123/cmdline'], 'sha256': 'd' * 64}}]
    evidence = bundle(row, *appender(root), policy(path=root + '/Backups/MetadataServerBackupConfiguration.xml'))
    resolver = Resolver(evidence, {})
    assert ArchitectureData(resolver).mapping()['hosts'][0]['roles']
    assert len([record for record in LogData(resolver).rows(HOST) if record.get('non_file_destination')]) == 1
    assert len(RepositoryData(resolver).backup_policies) == 1


def test_nonfile_routes_preserve_separate_instances_and_parameters():
    facts = []
    for name, facility in [('MetaOne', 'LOG_LOCAL0'), ('MetaTwo', 'LOG_LOCAL1')]:
        root = '/site/Lev7/' + name + '/MetadataServer'
        facts.append(component(root))
        definitions = appender(root)
        definitions[0]['value'].update(appender='UnixSysLog', destination_kind='syslog',
            **{'class': 'UNXFacilityAppender', 'parameters': {'facility': facility}})
        definitions[1]['value']['target_appender'] = 'UnixSysLog'
        facts.extend(definitions)
    rows = [row for row in LogData(Resolver(bundle(*facts), {})).rows(HOST) if row.get('non_file_destination')]
    assert len(rows) == 2
    assert {row['configured_parameters']['facility'] for row in rows} == {'LOG_LOCAL0', 'LOG_LOCAL1'}
    assert len({row['component_id'] for row in rows}) == 2
    for row in rows:
        assert row['configured_parameters']['facility'] in row['path']['value']
        assert row['component_id'] in row['path']['value']


def test_configuration_path_filters_unrelated_files_before_expensive_host_resolution():
    from app.platforms.sas94.key_configuration import ConfigurationData
    root = '/site/Lev7/App/Workspace'
    other = component('/remote/Workspace', 'workspace_server', 'WorkspaceServer.sh', host='other.example.test')
    model = ConfigurationData(Resolver(bundle(other), {}))
    original = model.belongs
    def guard(candidate, host):
        assert candidate != 'other.example.test', 'Unrelated files must be filtered before host resolution'
        return original(candidate, host)
    model.belongs = guard
    record = model.path({'kind': 'workspace_server', 'relative_file': 'sasv9_usermods.cfg'},
                        {'kind': 'workspace_server', 'root': root, 'evidence': {}}, HOST)
    assert record['value'] is None


def test_parent_runtime_cannot_promote_unreferenced_snapshot_logging():
    parent = component()
    parent['value']['processes'] = [{'status': 'confirmed', 'association': 'longest_path_prefix',
        'matched_path': ROOT + '/sasv9.cfg', 'source': {'command': ['/proc/123/cmdline'], 'sha256': 'd' * 64}}]
    retained = ROOT + '/Backups/2026-11-01T01_00_00-06_00/ConfigurationFiles'
    for child in ([], [component(retained)]):
        model = LogData(Resolver(bundle(parent, *child, *appender(retained)), {}))
        assert not any(row.get('non_file_destination') for row in model.rows(HOST))


@pytest.mark.parametrize('auxiliary_files', [False, True])
def test_runtime_grid_marker_is_not_lost_when_auxiliary_files_exist(auxiliary_files):
    root = '/site/grid/control'
    row = component(root, 'lsf_control', 'lsf.conf')
    row['source'] = {'command': ['/capture/processes'], 'sha256': 'e' * 64, 'locator': 'observed mbatchd path'}
    row['value']['evidence_kind'] = 'filesystem' if auxiliary_files else 'runtime'
    row['value']['files'] = row['value']['files'] if auxiliary_files else []
    row['value']['processes'] = [{'status': 'confirmed', 'association': 'longest_path_prefix',
        'matched_path': root, 'source': {'command': ['/capture/processes'], 'sha256': 'e' * 64}}]
    role, = architecture(row)['hosts'][0]['roles']
    assert role['value'] == 'Grid Control' and role['evidence_state'] == 'observed'
    assert role['sources']


def test_unassigned_host_is_never_recovered_from_literal_none_alias():
    from app.platforms.sas94.key_configuration import ConfigurationData
    aliases = fact('system.host_aliases', ['None', 'service-alias.example.test'], '/operator/aliases', kind='operator_assertion')
    model = ConfigurationData(Resolver(bundle(aliases), {}))
    assert model.belongs(None, HOST) is False
    assert model.belongs('', HOST) is False
    assert model.belongs('service-alias.example.test', HOST) is True


@pytest.mark.parametrize('key,first,second', [
    ('sas.metadata_backup', {'record_type': 'policy', 'property': 'BackupLocation', 'value': 'Backups',
                            'configuration_element': '/Policy[1]'},
                           {'record_type': 'policy', 'property': 'DaysToRetainBackups', 'value': '7',
                            'configuration_element': '/Policy[1]'}),
    ('sas.logging.appenders', {'record_type': 'non_file_appender', 'appender': 'Session', 'class': 'sLogAppender'},
                             {'record_type': 'non_file_appender', 'appender': 'Syslog', 'class': 'UNXFacilityAppender'}),
    ('sas.logging.references', {'record_type': 'appender_reference', 'owner_type': 'logger', 'owner': 'A', 'target_appender': 'Session'},
                              {'record_type': 'appender_reference', 'owner_type': 'logger', 'owner': 'B', 'target_appender': 'Session'}),
    ('sas.environment_references', {'record_type': 'service_registry_reference', 'environment_element': '/environments/environment[1]',
                                   'interface_type': 'SOAP', 'service_registry_url': 'https://one.example.test/registry'},
                                  {'record_type': 'service_registry_reference', 'environment_element': '/environments/environment[2]',
                                   'interface_type': 'SOAP', 'service_registry_url': 'https://two.example.test/registry'}),
])
def test_xml_record_families_are_distinct_but_same_record_disagreement_conflicts(key, first, second):
    a = fact(key, first, '/site/config.xml', line=2)
    b = fact(key, second, '/site/config.xml', line=4)
    normalized = bundle(a, b)
    assert all(row['status'] == 'confirmed' for row in normalized['facts'] if row['key'] == key)
    changed = deepcopy(first)
    # This extra recorded value changes content, never the record identity.
    changed['runtime_verified'] = True
    conflicting = bundle(a, fact(key, changed, '/site/config.xml', line=2))
    assert all(row['status'] == 'conflict' for row in conflicting['facts'] if row['key'] == key)

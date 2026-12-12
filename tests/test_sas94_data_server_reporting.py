"""Instance-scoped PostgreSQL configuration and logs, without database queries."""
from copy import deepcopy
from pathlib import Path

import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import _adapt_collection, consolidate
from app.platforms.sas94.key_configuration import ConfigurationData, catalog, render as render_configuration
from app.platforms.sas94.log_locations import LogData, render as render_logs
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.service_configuration import service_label
from tests.test_sas94_service_configuration import model, file_evidence, controller, startup_facts
from tests.test_sas94_shell_files import parse


def instance(host, root, *, name=None, kind='postgresql_data_server', configurations=(),
             identification='identified', locality='local'):
    def fact(key, value, source, evidence_class='file_configuration'):
        return {'key': key, 'value': value, 'host': host, 'status': 'confirmed',
                'evidence_class': evidence_class,
                'source': {'file': source, 'sha256': 'a' * 64, 'line': 1, 'locator': 'fixture'}}
    marker = root + '/' + configurations[0][0] if configurations else '/collector/processes.txt'
    # A component label/root alone does not establish a configured instance.
    # Supply the same source-qualified file or current-process boundary emitted
    # by discovery, independently of whether its contents yielded log settings.
    placement = ({'files': [{'path': marker, 'kind': 'file', 'lifecycle': 'runtime',
                             'sha256': 'a' * 64}]} if configurations else
                 {'processes': [{'status': 'observed', 'association': 'longest_path_prefix',
                                  'matched_path': root,
                                  'source': {'command': 'ps -eo pid,args', 'sha256': 'a' * 64}}]})
    facts = [fact('system.hostname', host, '/etc/hostname', 'live_system'),
             fact('deployment.type', 'Multi-Machine Deployment', 'operator_prompt', 'manual_user'),
             fact('sas.components', {'type': kind, 'name': name or Path(root).name,
                  'paths': {'root': root}, 'host': host, 'locality': locality,
                  'identification_status': identification, 'collection_status': 'partial', **placement},
                  marker, 'component_discovery')]
    for relative, body, mode in configurations:
        facts.extend(parse(body, mode, host=host, source=root + '/' + relative)[0])
    return _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                             'hostname': host, 'facts': facts, 'collected_utc': '2026-11-16T00:00:00Z'},
                            {'path': host + root.replace('/', '_') + '.json', 'sha256': 'b' * 64})


def two_hosts():
    return consolidate([
        instance('node-a', '/site-a/AnalyticsStore', name='AnalyticsStore', configurations=[
            ('cfg/postgresql.conf', "port=9432\nlog_directory='/var/log/analytics'\n"
             "log_filename='analytics-%Y-%m.log'\nlogging_collector=off\n", 'postgresql'),
            ('access/pg_hba.conf', 'local all all peer\n', 'pg_hba')]),
        instance('node-b', '/database-platform/Green', name='DecisionStore', configurations=[
            ('settings/custom-main.conf', "port=9532\nlog_directory='pg_log'\n"
             "log_filename='decision-%Y.log'\n", 'postgresql'),
            ('identity/pg_ident.conf', 'sas_map sas sas_service\n', 'pg_ident')]),
    ])


def test_custom_postgresql_sources_are_rendered_per_instance_and_host():
    before = deepcopy(catalog())
    model = ConfigurationData(Resolver(two_hosts(), {}))
    expected = {
        'node-a': {'/site-a/AnalyticsStore/cfg/postgresql.conf', '/site-a/AnalyticsStore/access/pg_hba.conf'},
        'node-b': {'/database-platform/Green/settings/custom-main.conf', '/database-platform/Green/identity/pg_ident.conf'},
    }
    for host, paths in expected.items():
        groups = dict(model.groups(host))
        assert set(groups) == {'Additional Configuration files'}
        assert {r['path']['value'] for r in groups['Additional Configuration files']} == paths
        assert all(r['path']['path_basis'] == 'explicit_source_reference' and r['path']['sources']
                   and r['path']['active_configuration_verified'] is False
                   for r in groups['Additional Configuration files'])
        nodes, origins, rows = render_configuration(model, host)
        assert origins == [350, 454, 455]
        rendered = ''.join(text_of(node) for node in nodes)
        assert all(path in rendered for path in paths)
        assert '/data/postgresql.conf' not in rendered
        assert all(r['product'].startswith('PostgreSQL Data Server: ') for r in rows)
    assert catalog() == before and len(before['specifications']) == 37
    assert all(not h['components_without_original_file_specification'] for h in model.mapping()['hosts'])


def test_postgresql_logs_keep_instance_ownership_and_relative_runtime_limitations():
    model = LogData(Resolver(two_hosts(), {}))
    a = model.rows('node-a'); b = model.rows('node-b')
    assert {r['product'] for r in a} == {'PostgreSQL Data Server: AnalyticsStore'}
    assert {r['product'] for r in b} == {'PostgreSQL Data Server: DecisionStore'}
    assert {r['path']['value'] for r in a} == {'/var/log/analytics', 'analytics-%Y-%m.log'}
    assert {r['path']['value'] for r in b} == {'pg_log', 'decision-%Y.log'}
    for row in a + b:
        value = row['path']
        assert value['active_configuration_verified'] is False
        assert value['logging_enabled_verified'] is False and value['existence_verified'] is False
        assert value['highlight'] is not value['value'].startswith('/')
        assert value['sources'] and value['usage_limitation']
        assert row['component_id'] == row['configuration_root']
    assert not model.mapping()['unassigned_locations']
    # Relative settings remain inspectable above, but the amended Word contract
    # only accepts an established absolute directory or a based filename.
    projected, omitted = model.report_projection('node-a')
    assert [r['path']['value'] for r in projected] == ['/var/log/analytics/analytics-%Y-%m.log']
    assert [(r['row']['path']['value'], r['reason']) for r in omitted] == [
        ('/var/log/analytics', 'directory_covered_by_configured_file')]
    nodes, origins, rendered_rows = render_logs(model, 'node-b')
    assert origins == [358, 359, 360]
    text = ''.join(text_of(n) for n in nodes)
    assert rendered_rows == [] and model.report_rows('node-b') == []
    assert 'DecisionStore' not in text and 'AnalyticsStore' not in text and 'pg_log' not in text
    assert '/database-platform/Green/data/pg_log' not in text
    mapped = next(h for h in model.mapping()['hosts'] if h['host'] == 'node-b')
    assert len(mapped['rows']) == len(mapped['omitted_rows']) == 2
    assert all(r['reason'] == 'unresolved_directory_or_invalid_location' for r in mapped['omitted_rows'])


def test_same_named_instances_keep_separate_sources_even_with_shared_log_destination():
    bundles = [instance('node-a', root, name='Auxiliary', configurations=[
        ('postgresql.conf', "log_directory='/shared/logs'\n", 'postgresql')])
        for root in ('/custom/Blue', '/custom/Green')]
    model = LogData(Resolver(consolidate(bundles), {}))
    rows = model.rows('node-a')
    assert len(rows) == 2
    assert {r['component_id'] for r in rows} == {'/custom/Blue', '/custom/Green'}
    assert all(r['path']['value'] == '/shared/logs' for r in rows)
    displayed, = model.report_rows('node-a')
    assert {r['component_id'] for r in [displayed, *displayed['presentation_members']]} == {
        '/custom/Blue', '/custom/Green'}


def test_instance_without_config_or_logs_stays_visible_without_invented_paths():
    bundle = instance('node-a', '/custom/Empty')
    configuration = ConfigurationData(Resolver(bundle, {}))
    row, = dict(configuration.groups('node-a'))['Additional Configuration files']
    assert row['path']['value'] is None and row['required_file'] is None
    assert configuration.mapping()['hosts'][0]['status'] == 'partial'
    logs, = LogData(Resolver(bundle, {})).rows('node-a')
    assert logs['path']['value'] is None and logs['configuration_root'] == '/custom/Empty'


@pytest.mark.parametrize('kwargs', [{'identification': 'candidate'}, {'locality': 'remote'}])
def test_candidate_or_remote_component_cannot_assign_local_postgresql_files(kwargs):
    bundle = instance('node-a', '/custom/Unknown', configurations=[
        ('postgresql.conf', "log_directory='/unknown/logs'\n", 'postgresql')], **kwargs)
    configuration = ConfigurationData(Resolver(bundle, {}))
    assert not configuration.components('node-a')
    assert all(r['path'].get('value') is None for _, rows in configuration.groups('node-a') for r in rows)
    logs = LogData(Resolver(bundle, {}))
    assert all(r['path'].get('value') is None for r in logs.rows('node-a'))
    assert logs.mapping()['unassigned_locations']


@pytest.mark.parametrize('gap', ['placement', 'classification', 'source_hash', 'lifecycle'])
def test_unqualified_component_label_cannot_assign_postgresql_files(gap):
    bundle = instance('node-a', '/custom/Unqualified', configurations=[
        ('postgresql.conf', "log_directory='/unqualified/logs'\n", 'postgresql')])
    for row in bundle['inventories']['discovered_components']:
        if gap == 'placement':
            row.pop('files', None)
            row.pop('processes', None)
        elif gap == 'classification':
            row['evidence_class'] = 'filesystem_inventory'
        elif gap == 'source_hash':
            row['source']['sha256'] = 'c' * 64
        else:
            row['files'][0]['lifecycle'] = 'reference'
    configuration = ConfigurationData(Resolver(bundle, {}))
    assert configuration.components('node-a') == []
    assert all(row['path']['value'] is None for _, rows in configuration.groups('node-a') for row in rows)
    logs = LogData(Resolver(bundle, {}))
    assert not logs.report_rows('node-a') and logs.mapping()['unassigned_locations']


def test_wip_keeps_its_original_table_label_and_standard_file_specifications():
    root = '/site/Lev9/WebInfrastructurePlatformDataServer'
    bundle = instance('node-a', root, kind='web_database', configurations=[
        ('data/postgresql.conf', "log_directory='/var/log/wip'\n", 'postgresql'),
        ('data/pg_hba.conf', 'local all all peer\n', 'pg_hba')])
    model = ConfigurationData(Resolver(bundle, {}))
    groups = dict(model.groups('node-a'))
    assert set(groups) == {'SAS Web Services'}
    rows = groups['SAS Web Services']
    assert {r['required_file'] for r in rows} == {'data/postgresql.conf', 'data/pg_hba.conf'}
    assert {r['product'] for r in rows} == {'SAS Web Infrastructure Platform Data Server Configuration'}
    log, = LogData(Resolver(bundle, {})).rows('node-a')
    assert log['product'] == 'SAS Web Infrastructure Platform Data Server Configuration'
    assert log['path']['value'] == '/var/log/wip'


@pytest.mark.parametrize('launcher,label', [
    ('aacmndbsvrc.sh', 'SAS Advanced Analytics Common Data Server'),
    ('dcmcomdsvrc.sh', 'SAS Decision Manager Common Data Server'),
])
def test_known_data_server_launcher_labels_do_not_invent_startup_membership(launcher, label):
    path = '/custom/Lev9/InstanceBlue/' + launcher
    assert service_label(path) == label
    assert service_label('/custom/backup/InstanceBlue/' + launcher) is None
    assert not any(r['script']['value'] for r in model([file_evidence(path)]).services('node-a'))
    rows = model(startup_facts(controller(path))).services('node-a')
    actual, = [r for r in rows if r['script']['value'] == path]
    assert actual['type']['value'] == label and actual['operands']['value'] == 'start'
    assert actual['run_as']['value'] is None and actual['depends_on']['value'] is None
    controls, _ = parse('case "$1" in\nstart|stop|status) :;;\nesac\n',
                        'service_control', source=path, host='node-a')
    rows = model([*startup_facts(controller(path)), *controls]).services('node-a')
    actual, = [r for r in rows if r['script']['value'] == path]
    assert actual['operands']['value'] == 'start, stop, status'
    assert actual['operands']['runtime_tested'] is False

"""Metadata component discovery using synthetic CSV, never a live SAS server."""

import csv
import shutil

import pytest

from .test_sas94_shell_sas import PREFIX, metadata_files, parse


def append_rows(path, rows):
    with path.open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerows(rows)


def component_files(root, *, dns='local.fixture.example', machine_host='', public_type='WorkspaceServer'):
    files = metadata_files(root)
    attributes = [
        ('ServerComponent', 'A.Component', 'Name', 'Payments east execution'),
        ('ServerComponent', 'A.Component', 'PublicType', public_type),
        ('Machine', 'A.Machine', 'Name', 'Inventory machine label'),
    ]
    if dns:
        attributes.append(('Machine', 'A.Machine', 'DNSName', dns))
    if machine_host:
        attributes.append(('Machine', 'A.Machine', 'HostName', machine_host))
    append_rows(root / 'metadata-attributes.csv',
                [PREFIX + list(row) + ['0', 'ok'] for row in attributes])
    return files


def components(files, *, env=None, **kwargs):
    settings = {'S94_LOCAL_HOST': 'local', 'S94_LOCAL_FQDN': 'local.fixture.example'}
    settings.update(env or {})
    result, facts = parse('components', files, env=settings, **kwargs)
    values = {fact['value']['uri']: fact for fact in facts if fact['key'] == 'sas.components'}
    return result, values, facts


def add_remote_component(root):
    objects = [('ServerComponent', 'A.RemoteComponent'), ('Machine', 'A.RemoteMachine'),
               ('TCPIPConnection', 'A.RemoteConnection')]
    append_rows(root / 'metadata-objects.csv', [PREFIX + list(row) for row in objects])
    attributes = [
        ('ServerComponent', 'A.RemoteComponent', 'Name', 'Arbitrary remote compute name'),
        ('ServerComponent', 'A.RemoteComponent', 'PublicType', 'WorkspaceServer'),
        ('Machine', 'A.RemoteMachine', 'DNSName', 'remote.fixture.example'),
        ('TCPIPConnection', 'A.RemoteConnection', 'HostName', 'remote-vip.fixture.example'),
        ('TCPIPConnection', 'A.RemoteConnection', 'Port', '8591'),
        ('TCPIPConnection', 'A.RemoteConnection', 'CommunicationProtocol', 'bridge'),
    ]
    append_rows(root / 'metadata-attributes.csv',
                [PREFIX + list(row) + ['0', 'ok'] for row in attributes])
    relations = [
        ('LogicalServer', 'A.Logical', 'UsingComponents', 'A.RemoteComponent'),
        ('ServerComponent', 'A.RemoteComponent', 'AssociatedMachine', 'A.RemoteMachine'),
        ('ServerComponent', 'A.RemoteComponent', 'SourceConnections', 'A.RemoteConnection'),
    ]
    append_rows(root / 'metadata-associations.csv', [PREFIX + list(row) for row in relations])


def test_projection_preserves_remote_components_and_uses_explicit_descendant_paths(tmp_path):
    files = component_files(tmp_path)
    add_remote_component(tmp_path)
    result, records, _ = components(files)
    assert result.returncode == 0, result.stderr
    assert set(records) == {'A.Context', 'A.Other', 'A.Logical', 'A.Component', 'A.RemoteComponent'}
    local = records['A.Component']['value']
    remote = records['A.RemoteComponent']['value']
    assert local['id'] == 'metadata:A.Component'
    assert local['name'] == 'Payments east execution'
    assert local['type'] == 'workspace_server'
    assert local['host'] == 'local.fixture.example'
    assert local['locality'] == 'local'
    assert local['identification_status'] == 'identified'
    assert local['evidence_kind'] == 'metadata'
    assert local['collection_scope'] == 'metadata_visible_inventory'
    assert local['physical_configuration_collected'] is False
    assert remote['locality'] == 'remote'
    assert remote['host'] == 'remote.fixture.example'
    assert {item['uri'] for item in local['endpoints']} == {'A.Connection'}
    assert {item['uri'] for item in remote['endpoints']} == {'A.RemoteConnection'}
    assert {item['uri'] for item in records['A.Context']['value']['endpoints']} == {
        'A.Connection', 'A.RemoteConnection'}
    assert not records['A.Other']['value']['endpoints']  # Sharing a Machine proves no ownership.
    for fact in records.values():
        value = fact['value']
        assert value['scan_root_eligible'] is False
        assert value['paths']['root'] is None and value['paths']['scan_root'] is None
        assert value['query_session_host'] == 'query.fixture.example'
        assert all(key in value for key in ('files', 'logs', 'processes', 'services', 'sources', 'limitations'))
        assert value['sources'][0]['file'].endswith('metadata-objects.csv')
        for endpoint in value['endpoints']:
            assert endpoint['relationship_path']
            assert all(edge['source']['file'].endswith('metadata-associations.csv')
                       for edge in endpoint['relationship_path'])


@pytest.mark.parametrize('dns,machine_host,environment,expected', [
    ('local.fixture.example', '', {}, 'local'),
    ('', 'local', {}, 'local'),
    ('local.other.example', '', {}, 'remote'),
    ('local', '', {'S94_LOCAL_HOST': 'local.fixture.example'}, 'remote'),
    ('LOCAL.FIXTURE.EXAMPLE', '', {}, 'remote'),
    ('local.fixture.example.', '', {}, 'remote'),
    ('query.fixture.example', '', {}, 'remote'),
    ('collector.fixture.example', '', {}, 'remote'),
    ('local.fixture.example', '', {'S94_LOCAL_HOST': '', 'S94_LOCAL_FQDN': ''}, 'undetermined'),
    ('', '', {}, 'undetermined'),
])
def test_only_exact_observed_host_or_fqdn_can_establish_locality(tmp_path, dns, machine_host, environment, expected):
    files = component_files(tmp_path, dns=dns, machine_host=machine_host)
    result, records, _ = components(files, env=environment)
    assert result.returncode == 0, result.stderr
    value = records['A.Component']['value']
    assert value['locality'] == expected
    assert value['scan_root_eligible'] is False


def test_endpoint_destination_and_machine_display_name_cannot_bind_a_component_to_local_host(tmp_path):
    files = component_files(tmp_path, dns='')
    attributes = tmp_path / 'metadata-attributes.csv'
    attributes.write_text(attributes.read_text().replace('web.fixture.example', 'local.fixture.example')
                          .replace('Inventory machine label', 'local.fixture.example'))
    result, records, _ = components(files)
    assert result.returncode == 0
    value = records['A.Component']['value']
    assert value['host'] is None and value['locality'] == 'undetermined'
    assert value['endpoints'][0]['host'] == 'local.fixture.example'


def test_multiple_associated_machines_retain_individual_scope_without_guessing_one_host(tmp_path):
    files = component_files(tmp_path)
    add_remote_component(tmp_path)
    append_rows(tmp_path / 'metadata-associations.csv',
                [PREFIX + ['ServerComponent', 'A.Component', 'AssociatedMachine', 'A.RemoteMachine']])
    result, records, _ = components(files)
    assert result.returncode == 0
    value = records['A.Component']['value']
    assert value['host'] is None and value['locality'] == 'undetermined'
    assert {machine['locality'] for machine in value['associated_machines']} == {'local', 'remote'}
    assert 'multiple_associated_machines' in value['limitations']


def test_metadata_configuration_paths_remain_references_never_local_roots(tmp_path):
    files = component_files(tmp_path, dns='remote.fixture.example')
    append_rows(tmp_path / 'metadata-objects.csv', [PREFIX + ['Property', 'A.Path']])
    append_rows(tmp_path / 'metadata-attributes.csv', [
        PREFIX + ['Property', 'A.Path', 'PropertyName', 'ConfigurationDirectory', '0', 'ok'],
        PREFIX + ['Property', 'A.Path', 'DefaultValue', '/custom/Lev42/Payments', '0', 'ok'],
    ])
    append_rows(tmp_path / 'metadata-associations.csv',
                [PREFIX + ['ServerComponent', 'A.Component', 'Properties', 'A.Path']])
    result, records, _ = components(files)
    assert result.returncode == 0
    value = records['A.Component']['value']
    assert value['paths']['root'] is value['paths']['scan_root'] is value['paths']['level'] is None
    reference, = value['paths']['metadata_references']
    assert reference['value'] == '/custom/Lev42/Payments'
    assert reference['uri'] == 'A.Path'
    assert reference['source']['file'].endswith('metadata-attributes.csv')
    assert reference['relationship']['association'] == 'Properties'
    assert value['scan_root_eligible'] is False


@pytest.mark.parametrize('public_type,expected,identified', [
    ('WorkspaceServer', 'workspace_server', 'identified'),
    ('PooledWorkspaceServer', 'pooled_workspace_server', 'identified'),
    ('StoredProcessServer', 'stored_process_server', 'identified'),
    ('ObjectSpawner', 'object_spawner', 'identified'),
    ('MetadataServer', 'metadata_server', 'identified'),
    ('AnUnrecognisedVendorType', 'metadata_server_component', 'candidate'),
    ('', 'metadata_server_component', 'candidate'),
])
def test_type_uses_metadata_public_type_and_not_free_form_object_name(tmp_path, public_type, expected, identified):
    files = component_files(tmp_path, public_type=public_type)
    attributes = tmp_path / 'metadata-attributes.csv'
    attributes.write_text(attributes.read_text().replace('Payments east execution', 'SAS Metadata Server'))
    result, records, _ = components(files)
    assert result.returncode == 0
    value = records['A.Component']['value']
    assert value['type'] == expected
    assert value['identification_status'] == identified
    assert value['public_type'] == public_type


def test_conflicting_machine_attributes_are_not_resolved_arbitrarily(tmp_path):
    files = component_files(tmp_path)
    append_rows(tmp_path / 'metadata-attributes.csv',
                [PREFIX + ['Machine', 'A.Machine', 'DNSName', 'different.fixture.example', '0', 'ok']])
    result, records, _ = components(files)
    assert result.returncode == 0
    fact = records['A.Component']
    assert fact['status'] == 'conflict'
    assert fact['value']['locality'] == 'conflict'
    assert fact['value']['host'] is None
    assert fact['value']['collection_status'] == 'partial'


@pytest.mark.parametrize('failure', ['authentication', 'missing_context', 'missing_attributes', 'malformed_row'])
def test_incomplete_query_keeps_available_component_inventory_and_marks_it_partial(tmp_path, failure):
    files = component_files(tmp_path)
    if failure == 'authentication':
        path = tmp_path / 'metadata-status.csv'
        path.write_text(path.read_text().replace('0,completed_allowlisted_queries_review_rows',
                                                '-1,partial_connection_error'))
    elif failure == 'missing_context':
        files.remove(tmp_path / 'metadata-context.csv')
    elif failure == 'missing_attributes':
        files.remove(tmp_path / 'metadata-attributes.csv')
    else:
        with (tmp_path / 'metadata-attributes.csv').open('a') as stream:
            stream.write('not,enough,cells\n')
    result, records, _ = components(files, salvage=True)
    assert result.returncode == 0, result.stderr
    assert 'A.Component' in records
    assert all(fact['value']['collection_status'] == 'partial' for fact in records.values())
    assert all(fact['value']['query_completed'] is False for fact in records.values())


def test_discovery_does_not_remove_remote_objects_or_endpoints_from_existing_outputs(tmp_path):
    files = component_files(tmp_path)
    add_remote_component(tmp_path)
    result, records, _ = components(files)
    assert result.returncode == 0 and 'A.RemoteComponent' in records
    result, facts = parse('metadata', files)
    assert result.returncode == 0
    assert any(fact['value'].get('uri') == 'A.RemoteMachine' for fact in facts)
    result, facts = parse('endpoints', files)
    assert result.returncode == 0
    assert {fact['value']['uri'] for fact in facts} == {'A.Connection', 'A.RemoteConnection'}


@pytest.mark.parametrize('failure', ['missing_target', 'relation_limit'])
def test_unresolved_or_bounded_component_graph_is_reported_as_partial(tmp_path, failure):
    files = component_files(tmp_path)
    count = 1 if failure == 'missing_target' else 205
    append_rows(tmp_path / 'metadata-associations.csv',
                [PREFIX + ['ServerComponent', 'A.Component', 'SourceConnections', 'A.Unseen' + str(i)]
                 for i in range(count)])
    result, records, _ = components(files)
    assert result.returncode == 0
    value = records['A.Component']['value']
    assert value['query_completed'] is True  # Query status and projection completeness are distinct.
    assert value['graph_scan_complete'] is False
    assert value['collection_status'] == 'partial'
    assert value['endpoints'][0]['uri'] == 'A.Connection'
    assert 'component_graph_incomplete_or_limited' in value['limitations']
    assert len(value['relations']) <= 200


def test_component_projection_keeps_secret_filtering_from_the_existing_csv_parser(tmp_path):
    files = component_files(tmp_path / 'query')
    secret_file = tmp_path / 'private-password'
    secret_file.write_text("DoNotExport_'UniqueSecret'\n")
    append_rows(tmp_path / 'query/metadata-attributes.csv',
                [PREFIX + ['ServerComponent', 'A.Component', 'Name',
                           "DoNotExport_''UniqueSecret''", '0', 'ok']])
    result, records, facts = components(files, secret_file=secret_file, salvage=True)
    assert result.returncode == 0
    assert 'DoNotExport' not in result.stdout + result.stderr
    assert records['A.Component']['value']['query_completed'] is False
    assert records['A.Component']['value']['collection_status'] == 'partial'
    assert any(fact['key'] == 'collection.parser' for fact in facts)


@pytest.mark.parametrize('implementation', ['mawk', 'gawk', 'busybox'])
def test_component_projection_runs_on_available_posix_awk_implementations(tmp_path, implementation):
    executable = shutil.which(implementation)
    if not executable:
        pytest.skip(implementation + ' is unavailable in the test environment')
    if implementation == 'busybox':
        wrapper = tmp_path / 'busybox-awk'
        wrapper.write_text('#!/bin/sh\nexec ' + executable + ' awk "$@"\n')
        wrapper.chmod(0o700)
        executable = str(wrapper)
    result, records, _ = components(component_files(tmp_path / 'query'), awk=executable)
    assert result.returncode == 0, result.stderr
    assert records['A.Component']['value']['locality'] == 'local'

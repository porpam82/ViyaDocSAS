"""Architecture-independent discovery using actual /bin/sh and synthetic sites.

Python is the development test harness only. SAS/Metadata and selected process
tables are simulated explicitly; none of these tests certifies a SAS site.
"""
import csv
import hashlib
import json
import shlex
import shutil
import subprocess

import pytest

from app.platforms.sas94.evidence import load_collection, validate_bundle
from tests.test_sas94_shell_entry import (
    SCRIPT, assert_no_secret, assert_restricted_modes, environment, events,
    interactive, make_fake_sas, package, run, tools_path,
)
from tests.test_sas94_shell_package import (
    directory, json_bytes, jsonl, observation, payloads, seal,
)
from tests.test_sas94_shell_sas import PREFIX


TOPOLOGIES = [
    ('metadata_isolated', ('metadata',), {'metadata_server'}, None),
    ('compute_isolated', ('compute',), {'workspace_server', 'object_spawner'}, None),
    ('middle_isolated', ('middle',), {'web_app_server', 'web_server'}, None),
    ('metadata_compute', ('metadata', 'compute'), {'metadata_server', 'workspace_server'}, None),
    ('metadata_middle', ('metadata', 'middle'), {'metadata_server', 'web_app_server'}, None),
    ('compute_middle', ('compute', 'middle'), {'workspace_server', 'web_app_server'}, None),
    ('metadata_compute_middle', ('metadata', 'compute', 'middle'),
     {'metadata_server', 'workspace_server', 'web_app_server'}, None),
    ('metadata_grid_control', ('metadata', 'grid'), {'metadata_server', 'lsf_cluster', 'lsf_control'}, 'mbatchd'),
    ('compute_grid_execution', ('compute', 'grid'), {'workspace_server', 'lsf_cluster', 'lsf_execution'}, 'sbatchd'),
    ('vaar_separate', ('vaar',), {'vaar'}, None),
    ('all_in_one', ('metadata', 'compute', 'middle', 'grid', 'vaar'),
     {'metadata_server', 'workspace_server', 'web_app_server', 'lsf_cluster', 'vaar'}, None),
    ('multiple_custom_components', ('custom',), {'workspace_server', 'pooled_workspace_server', 'batch_server'}, None),
    ('unknown_components', ('unknown',), {'unknown'}, None),
    ('metadata_unavailable', ('compute', 'metadata_unavailable'), {'workspace_server'}, None),
    ('partially_configured', ('partial',), {'metadata_server'}, None),
]


def write(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    return path


def site(tmp_path, kinds):
    root = tmp_path / 'configuration'
    root.mkdir()
    grid = None
    for kind in kinds:
        if kind == 'metadata':
            write(root, 'SASMeta/MetadataServer/omaconfig.xml', '<OMA PORT="8561"/>\n')
            write(root, 'SASMeta/MetadataServer/MetadataServer.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
            write(root, 'SASMeta/MetadataServer/sasv9.cfg', '-MEMSIZE 3G\n')
        elif kind == 'compute':
            write(root, 'SASApp/WorkspaceServer/WorkspaceServer.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
            write(root, 'SASApp/WorkspaceServer/sasv9.cfg', '-MEMSIZE 9G\n-METASERVER metadata.fixture.example\n')
            write(root, 'ObjectSpawner/ObjectSpawner.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
            write(root, 'ObjectSpawner/sasv9.cfg', '-OBJECTSERVER\n')
        elif kind == 'middle':
            write(root, 'Web/WebAppServer/SASServer1_1/conf/server.xml',
                  '<Server><Service><Connector port="8543" protocol="HTTP/1.1"/></Service></Server>\n')
            write(root, 'Web/WebAppServer/SASServer1_1/bin/catalina.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
            write(root, 'Web/WebServer/conf/httpd.conf', 'Listen 8443\nServerName web.fixture.example\n')
        elif kind == 'grid':
            grid = tmp_path / 'custom-lsf-root'
            write(grid, 'lsf.conf', 'LSF_CLUSTER_NAME=fixture_cluster\nLSF_LIM_PORT=7869\n')
            write(grid, 'lsf.shared', 'Begin Cluster\nClusterName Servers\nfixture_cluster (fixture-node)\nEnd Cluster\n')
        elif kind == 'vaar':
            write(root, 'VAAR/sasv9.cfg', '-MEMSIZE 5G\n')
        elif kind == 'custom':
            for context, server in [('Risk Calculation', 'WorkspaceServer'),
                                    ('Finance Context', 'WorkspaceServer'),
                                    ('Loan Engine', 'PooledWorkspaceServer'),
                                    ('Nightly Tasks', 'BatchServer')]:
                write(root, context + '/' + server + '/sasv9.cfg', '-MEMSIZE 6G\n')
                write(root, context + '/' + server + '/' + server + '.sh',
                      '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
        elif kind == 'unknown':
            write(root, 'UnmappedEngine/settings.conf', 'SITE_CUSTOM_SETTING=fixture_value\n')
        elif kind == 'partial':
            (root / 'SASMeta/MetadataServer').mkdir(parents=True)
        elif kind == 'metadata_unavailable':
            write(root, 'SASApp/WorkspaceServer/sasv9_usermods.cfg', '-METASERVER unavailable.metadata.fixture.example\n')
        else:
            raise AssertionError(kind)
    return root, grid


def json_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def components(directory):
    path = directory / 'collection/sas_configuration/components.jsonl'
    assert path.is_file(), 'Discovery must be retained in the structured collection package'
    return [row for row in json_rows(path) if row['key'] == 'sas.components']


def simulated_process_table(tools, name):
    """Return one simulated read-only LSF process without fabricating /proc data."""
    script = tools / 'ps'
    script.unlink()
    real_ps = shlex.quote(shutil.which('ps'))
    script.write_text('#!/bin/sh\ncase "$*" in\n'
                      '*comm*) printf "999998 1 fixture_operator {}\\n";;\n'
                      '*) exec {} "$@";;\nesac\n'.format(name, real_ps))
    script.chmod(0o700)


@pytest.mark.parametrize('name,kinds,expected,process', TOPOLOGIES, ids=[item[0] for item in TOPOLOGIES])
def test_requested_topologies_are_discovered_independently_of_metadata_role_hint(tmp_path, name, kinds, expected, process):
    root, grid = site(tmp_path, kinds)
    tools = tools_path(tmp_path)
    if process:
        simulated_process_table(tools, process)
    args = ['--config-root', root, '--roles', 'metadata', '--skip-sas']
    if not process:
        args.append('--offline')
    if grid:
        args += ['--grid-config', grid]
    result, output = run(tmp_path, *args, tools=tools, timeout=70)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    found = components(directory)
    assert expected <= {row['value']['type'] for row in found}, (name, [row['value'] for row in found])
    for row in found:
        assert row['source'].get('locator') or row['source'].get('line') or row['source'].get('command')
        assert row['value']['identification_status'] in {'identified', 'candidate', 'unknown'}
        assert row['value']['collection_status'] in {'completed', 'partial', 'not_available', 'not_applicable', 'failed'}
    assert not any(row['key'] == 'sas.components' for row in bundle['facts'])
    assert bundle['inventories'].get('discovered_components')
    assert not [row for row in bundle['validation'].get('conflicts', [])
                if row.get('key') == 'inventory.discovered_components']
    if 'unknown' in kinds or 'partial' in kinds:
        unresolved = [row for row in found if row['value']['type'] in {'unknown', 'metadata_server'}]
        assert unresolved and all(row['value']['collection_status'] != 'completed' for row in unresolved)
        assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'
    if not process:
        assert not bundle['hosts'], 'Offline fixture files are not evidence of the development host hardware'
    assert not (tmp_path / 'MUST_NOT_EXECUTE_DISCOVERY').exists()
    assert_no_secret(directory, result.stdout + result.stderr)
    assert_restricted_modes(output)


def test_metadata_hint_does_not_suppress_compute_configuration_or_grid_inventory(tmp_path):
    root, grid = site(tmp_path, ('metadata', 'compute', 'grid', 'unknown'))
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', root, '--grid-config', grid)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert {'metadata_server', 'workspace_server', 'lsf_cluster', 'unknown'} <= {
        row['value']['type'] for row in components(directory)}
    assert any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '9G' for row in bundle['facts'])
    assert any(row['key'] == 'inventory.grid_observations' for row in bundle['facts'])


def test_multiple_homes_levels_and_custom_contexts_preserve_distinct_local_origins(tmp_path):
    roots = [tmp_path / 'config-east', tmp_path / 'config-west']
    homes = [tmp_path / 'SASHome-A', tmp_path / 'SASHome-B']
    expected_files = []
    for index, root in enumerate(roots):
        for level in ('Lev1', 'Lev2'):
            folder = level + '/Risk Context {}/WorkspaceServer/'.format(index)
            expected_files.append(write(root, folder + 'sasv9.cfg', '-MEMSIZE {}G\n'.format(index + 7)))
            write(root, folder + 'WorkspaceServer.sh', '#!/bin/sh\nexit 0\n')
    for home in homes:
        expected_files.append(write(home, 'SASFoundation/9.4/sasv9.cfg', '-MEMSIZE 2G\n'))
        write(home, 'SASFoundation/9.4/sas', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
    args = ['--offline', '--roles', 'metadata']
    for root in roots:
        args += ['--config-root', root]
    for home in homes:
        args += ['--sas-home', home]
    result, output = run(tmp_path, *args, timeout=80)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    found = components(directory)
    workspace = [row for row in found if row['value']['type'] == 'workspace_server']
    assert len(workspace) == 4
    assert len({row['value']['id'] for row in workspace}) == 4
    assert len({row['value']['paths']['root'] for row in workspace}) == 4
    inventoried = {row['path'] for row in json_rows(directory / 'evidence/files.jsonl')}
    assert {str(path) for path in expected_files} <= inventoried
    assert not bundle['hosts']


def test_marker_files_identify_components_with_fully_custom_directory_names(tmp_path):
    root = tmp_path / 'configuration'
    engine = 'Financial Platform/Execution Pool'
    write(root, engine + '/WorkspaceServer.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n')
    cfg = write(root, engine + '/sasv9.cfg', '-MEMSIZE 11G\n')
    write(root, 'Customer Portal/Java Instance/bin/catalina.sh', '#!/bin/sh\nexit 0\n')
    web = write(root, 'Customer Portal/Java Instance/conf/server.xml',
                '<Server><Service><Connector port="9543" protocol="HTTP/1.1"/></Service></Server>\n')
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', root)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    found = components(directory)
    assert any(row['value']['type'] == 'workspace_server' and row['value']['paths']['root'] == str(root / engine)
               for row in found)
    assert any(row['value']['type'] == 'web_app_server' for row in found)
    assert any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '11G' for row in bundle['facts'])
    inventoried = {row['path'] for row in json_rows(directory / 'evidence/files.jsonl')}
    assert str(cfg) in inventoried and str(web) in inventoried
    assert not (tmp_path / 'MUST_NOT_EXECUTE_DISCOVERY').exists()


def test_custom_service_observed_inside_confirmed_root_is_associated_read_only(tmp_path):
    root, _ = site(tmp_path, ('compute',))
    tools = tools_path(tmp_path)
    executable = root / 'SASApp/WorkspaceServer/WorkspaceServer.sh'
    working = executable.parent
    trace = tmp_path / 'systemctl-commands.txt'
    systemctl = tools / 'systemctl'
    systemctl.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> __TRACE__
case $1 in
 list-unit-files|list-units) printf 'risk-engine.service enabled\\n';;
 show)
  printf 'Id=risk-engine.service\\nActiveState=active\\nWorkingDirectory=%s\\n' __WORKING__
  printf 'ExecStart={ path=%s ; argv[]=omitted-fixture ; }\\n' __EXE__;;
 *) exit 9;;
esac
'''.replace('__TRACE__', shlex.quote(str(trace))).replace('__WORKING__', shlex.quote(str(working)))
                            .replace('__EXE__', shlex.quote(str(executable))))
    systemctl.chmod(0o700)
    result, output = run(tmp_path, '--roles', 'metadata', '--skip-sas', '--config-root', root, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    found = [row for row in components(directory) if row['value']['type'] == 'workspace_server']
    assert any('risk-engine.service' in json.dumps(row['value']['services']) for row in found)
    assert all(line.split()[0] in {'show', 'list-unit-files', 'list-units'} for line in trace.read_text().splitlines())
    assert_no_secret(directory, result.stdout + result.stderr)


def test_runtime_candidates_without_eligible_paths_are_kept_without_invented_filesystem_roots(tmp_path):
    tools = tools_path(tmp_path)
    simulated_process_table(tools, 'sas')
    launcher = tmp_path / 'untrusted-launcher-link'
    launcher.symlink_to('/bin/sh')
    systemctl = tools / 'systemctl'
    systemctl.write_text('''#!/bin/sh
case $1 in
 list-unit-files|list-units) printf 'sas-custom.service enabled\\n';;
 show)
  printf 'Id=sas-custom.service\\nActiveState=active\\nWorkingDirectory=/\\n'
  printf 'ExecStart={ path=%s ; argv[]=omitted-fixture ; }\\n' __LINK__;;
 *) exit 9;;
esac
'''.replace('__LINK__', shlex.quote(str(launcher))))
    systemctl.chmod(0o700)
    result, output = run(tmp_path, '--roles', 'metadata', '--skip-sas', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    found = [row for row in json_rows(directory / 'collection/services/components.jsonl') if row['key'] == 'sas.components']
    assert {row['value']['name'] for row in found} == {'sas', 'sas-custom.service'}
    for row in found:
        value = row['value']
        assert value['paths']['root'] is None
        assert value['scan_root_eligible'] is False
        assert value['identification_status'] == 'candidate'
        assert value['collection_status'] == 'partial'
        assert not value['files'] and not value['logs']
        assert row['source'].get('command')
    assert any(row['name'] == 'sas-custom.service' for row in bundle['inventories']['discovered_components'])
    inventory = json_rows(directory / 'evidence/files.jsonl')
    assert not any(row['path'] in {'/', str(launcher)} for row in inventory)
    assert not any(row['path'].startswith('/bin/') for row in inventory)
    assert_no_secret(directory, result.stdout + result.stderr)


def test_configured_metadata_and_web_endpoints_keep_the_owning_file_without_constructing_urls(tmp_path):
    root, _ = site(tmp_path, ('metadata', 'middle'))
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', root)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    found = components(directory)
    expected = {
        'metadata_server': (root / 'SASMeta/MetadataServer/omaconfig.xml', '8561'),
        'web_app_server': (root / 'Web/WebAppServer/SASServer1_1/conf/server.xml', '8543'),
        'web_server': (root / 'Web/WebServer/conf/httpd.conf', '8443'),
    }
    for kind, (path, port) in expected.items():
        endpoint_rows = [endpoint for row in found if row['value']['type'] == kind
                         for endpoint in row['value']['endpoints']]
        assert endpoint_rows, kind
        matching = [row for row in endpoint_rows if port in row['value']]
        assert matching, (kind, endpoint_rows)
        assert all(row['source']['file'] == str(path) for row in matching)
        assert all(row['source'].get('locator') for row in matching)
        assert not any('://' in row['value'] for row in endpoint_rows), 'Separate configuration fields must not invent an endpoint URL'


def test_declined_additional_components_remain_in_inventory_without_configuration_values(tmp_path):
    root, _ = site(tmp_path, ('metadata', 'compute'))
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', root,
                         '--include-additional', 'no')
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    workspace = [row for row in components(directory) if row['value']['type'] == 'workspace_server']
    assert workspace
    assert all(row['value']['collection_status'] != 'completed' for row in workspace)
    assert not any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '9G' for row in bundle['facts'])
    assert any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '3G' for row in bundle['facts'])
    inventory = json_rows(directory / 'evidence/files.jsonl')
    assert any(row['path'].endswith('/WorkspaceServer/sasv9.cfg') for row in inventory)


def test_interactive_operator_can_decline_extra_component_collection_after_discovery(tmp_path):
    def add_metadata(root):
        write(root, 'SASMeta/MetadataServer/omaconfig.xml', '<OMA PORT="8561"/>\n')
        write(root, 'SASMeta/MetadataServer/MetadataServer.sh', '#!/bin/sh\nexit 0\n')
        write(root, 'SASMeta/MetadataServer/sasv9.cfg', '-MEMSIZE 3G\n')
    code, transcript, output, _ = interactive(tmp_path, roles='metadata', include_additional='n', config_setup=add_metadata)
    assert code == 0, transcript
    assert transcript.count('Incluir também esses ficheiros?') == 1
    assert transcript.count('Iniciar a recolha?') == 1
    directory, _, bundle = package(output)
    assert any(row['value']['type'] == 'workspace_server' for row in components(directory))
    assert not any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '4G' for row in bundle['facts'])
    assert any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '3G' for row in bundle['facts'])
    policy = next(row['value'] for row in bundle['facts'] if row['key'] == 'collection.discovery.policy')
    assert policy['selected_roles'] == 'metadata' and policy['include_additional'] == 'no'


@pytest.mark.parametrize('selection,selected_role', [('1,2', 'metadata,compute'), ('2', 'compute')])
def test_interactive_tier_selection_collects_workspace_without_metadata_role_hint(tmp_path, selection, selected_role):
    code, transcript, output, _ = interactive(tmp_path, roles=selection)
    assert code == 0, transcript
    directory, _, bundle = package(output)
    policy = next(row['value'] for row in bundle['facts'] if row['key'] == 'collection.discovery.policy')
    assert policy['selected_roles'] == selected_role
    assert any(row['value']['type'] == 'workspace_server' for row in components(directory))
    assert any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '4G' for row in bundle['facts'])
    assert transcript.count('Iniciar a recolha?') == 1


def test_identified_metadata_with_malformed_configuration_is_only_partial(tmp_path):
    root, _ = site(tmp_path, ('metadata',))
    oma = root / 'SASMeta/MetadataServer/omaconfig.xml'
    oma.write_text('<OMA PORT="8561"><unclosed></OMA>\n')
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', root)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    metadata = [row['value'] for row in components(directory) if row['value']['type'] == 'metadata_server']
    assert len(metadata) == 1
    assert metadata[0]['identification_status'] == 'identified'
    assert metadata[0]['collection_status'] != 'completed'
    expected_files = sum(path.is_file() for path in oma.parent.rglob('*'))
    assert metadata[0]['file_count'] == expected_files
    inventory = next(row for row in json_rows(directory / 'evidence/files.jsonl') if row['path'] == str(oma))
    assert inventory['status'] != 'completed'
    assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'


def test_two_foundation_homes_are_discovered_without_claiming_compute_configuration(tmp_path):
    homes = [tmp_path / 'install-one', tmp_path / 'install-two']
    expected_files = set()
    for home in homes:
        expected_files.add(write(home, 'SASFoundation/9.4/sasv9.cfg', '-MEMSIZE 2G\n'))
        expected_files.add(write(home, 'SASFoundation/9.4/sas', '#!/bin/sh\ntouch MUST_NOT_EXECUTE_DISCOVERY\n'))
    result, output = run(tmp_path, '--offline', '--roles', 'auto',
                         '--sas-home', homes[0], '--sas-home', homes[1])
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    found = components(directory)
    foundation = [row['value'] for row in found if row['value']['type'] == 'sas_foundation']
    assert len(foundation) == len(homes)
    assert {row['paths']['scan_root'] for row in foundation} == {str(home) for home in homes}
    assert {row['role'] for row in foundation} == {'all'}
    assert not any(row['value']['type'] in {'workspace_server', 'pooled_workspace_server', 'batch_server', 'object_spawner'}
                   or row['value']['role'] == 'compute' for row in found)
    assert sum(row['file_count'] for row in foundation) == len(expected_files)
    inventoried = {row['path'] for row in json_rows(directory / 'evidence/files.jsonl')}
    assert {str(path) for path in expected_files} <= inventoried
    assert not bundle['hosts']
    assert not (tmp_path / 'MUST_NOT_EXECUTE_DISCOVERY').exists()


def append_csv(path, records):
    with path.open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerows(records)


def test_remote_metadata_path_is_retained_as_evidence_and_never_scanned_locally(tmp_path):
    executable, _ = make_fake_sas(tmp_path)
    remote_root = tmp_path / 'remote-object-path-that-also-exists-locally'
    remote_file = write(remote_root, 'WorkspaceServer/sasv9.cfg', '-MEMSIZE 81G\n')
    fixtures = tmp_path / 'sas-fixtures/metadata'
    append_csv(fixtures / 'metadata-objects.csv', [PREFIX + ['Directory', 'A.RemoteDirectory']])
    append_csv(fixtures / 'metadata-attributes.csv', [
        PREFIX + ['Directory', 'A.RemoteDirectory', 'Name', 'Remote SAS configuration', '0', 'ok'],
        PREFIX + ['Directory', 'A.RemoteDirectory', 'DirectoryName', str(remote_root), '0', 'ok'],
        PREFIX + ['Machine', 'A.Machine', 'HostName', 'remote-host.fixture.example', '0', 'ok'],
        PREFIX + ['ServerComponent', 'A.Component', 'Name', 'Remote Workspace Server', '0', 'ok'],
    ])
    append_csv(fixtures / 'metadata-associations.csv', [
        PREFIX + ['Directory', 'A.RemoteDirectory', 'AssociatedMachine', 'A.Machine'],
        PREFIX + ['ServerComponent', 'A.Component', 'UsingPackages', 'A.RemoteDirectory'],
    ])
    code, transcript, output, _ = interactive(tmp_path, fake=executable, timeout=80)
    assert code == 0, transcript
    directory, _, bundle = package(output)
    assert any(row['key'] == 'inventory.metadata_rows' and row['value'].get('value') == str(remote_root)
               for row in bundle['facts'])
    inventory = json_rows(directory / 'evidence/files.jsonl')
    assert not any(row['path'].startswith(str(remote_root)) for row in inventory)
    assert not any(row['source']['path'] == str(remote_file) for row in bundle['facts'])
    assert not any(row['key'] == 'configuration.MEMSIZE' and row['value'] == '81G' for row in bundle['facts'])
    assert_no_secret(directory, transcript)


def test_metadata_authentication_failure_keeps_local_component_discovery(tmp_path):
    executable, _ = make_fake_sas(tmp_path, mode='metadata_failure')
    code, transcript, output, _ = interactive(tmp_path, fake=executable, timeout=80)
    assert code == 0, transcript
    directory, _, bundle = package(output)
    assert any(row['value']['type'] == 'workspace_server' for row in components(directory))
    assert any(row.get('probe', '').startswith('sas_metadata') and row['status'] in {'failed', 'partial'}
               for row in events(directory))
    assert any(row['key'] == 'system.hostname' for row in bundle['facts'])


def test_v4_envelope_accepts_multiple_discovery_rows_as_inventory_without_scalar_conflicts(tmp_path):
    data = payloads(facts=[])
    findings = []
    for name, state in [('WorkspaceA', 'candidate'), ('WorkspaceB', 'candidate'), ('Unrecognized', 'unknown')]:
        value = {'id': 'fixture:' + name, 'name': name,
                 'type': 'workspace_server' if state != 'unknown' else 'unknown',
                 'host': 'host-a.example', 'paths': {'root': '/sas/' + name},
                 'files': [], 'logs': [], 'processes': [], 'services': [], 'endpoints': [],
                 'sources': [], 'identification_status': state, 'collection_status': 'partial',
                 'limitations': ['Directory signature only; no live validation']}
        findings.append(observation('sas.components', value, source='/sas/' + name,
                                    status='inferred', evidence_class='component_discovery'))
    data['collection/sas_configuration/components.jsonl'] = jsonl(findings)
    bundle = load_collection(directory(tmp_path / 'collection', seal(data)))
    assert validate_bundle(bundle)['passed']
    inventory = bundle['inventories']['discovered_components']
    assert len(inventory) == 3
    assert {row['identification_status'] for row in inventory} == {'candidate', 'unknown'}
    assert {row['status'] for row in inventory} == {'inferred'}
    assert not bundle['validation']['conflicts']
    assert not bundle['inventories'].get('products')
    assert all(row['source']['locator'] for row in inventory)
    assert not any(row['key'] == 'sas.components' for row in bundle['facts'])


def test_offline_component_inventory_does_not_claim_analysis_machine_or_sas_operations(tmp_path):
    data = payloads(facts=[])
    envelope = json.loads(data['collection.json'])
    envelope['mode'] = 'offline_files_only'
    data['collection.json'] = json_bytes(envelope)
    item = observation('sas.components', {'id': 'unknown-source:Meta', 'name': 'Meta', 'type': 'metadata_server',
                                          'host': None, 'paths': {'root': '/copied/site/Meta'},
                                          'identification_status': 'candidate', 'collection_status': 'partial'},
                       host=None, source='/copied/site/Meta', status='inferred', evidence_class='component_discovery')
    data['collection/sas_configuration/components.jsonl'] = jsonl([item])
    bundle = load_collection(directory(tmp_path / 'collection', seal(data)))
    assert not bundle['hosts']
    assert not bundle['inventories'].get('services')
    component = bundle['inventories']['discovered_components'][0]
    assert component['host'] is None and component['scope']['host'] is None
    assert component['identification_status'] == 'candidate'


def test_truncated_distributed_library_stops_without_running_sas_or_publishing_an_archive(tmp_path):
    distribution = tmp_path / 'copied-collector-package'
    distribution.mkdir()
    for source in SCRIPT.parent.iterdir():
        if source.is_file() and source.suffix in {'.sh', '.awk', '.sas', '.tsv'}:
            shutil.copy2(source, distribution / source.name)
    (distribution / 'discovery_sas94.sh').write_text('# Truncated transfer: discovery implementation missing.\n')
    executable, trace = make_fake_sas(tmp_path)
    tools = tools_path(tmp_path)
    output = tmp_path / 'unusable-package-results'
    result = subprocess.run(
        ['/bin/sh', str(distribution / 'collect_sas94.sh'), '--non-interactive', '--yes',
         '--client', 'Synthetic incomplete package', '--environment', 'TEST', '--roles', 'metadata',
         '--sas-executable', str(executable), '--output-root', str(output), '--command-timeout', '1'],
        env=environment(tools, tmp_path), cwd=tmp_path, capture_output=True, text=True, timeout=20)
    assert result.returncode != 0
    assert not list(trace.glob('*pid')), 'A broken collector package must not launch the configured SAS executable'
    assert not list(output.glob('*.tar*'))
    assert not list(output.glob('.sas94-private-*'))
    assert not list(output.rglob('collection.json'))
    assert_no_secret(output, result.stdout + result.stderr)


def test_same_directory_as_logs_and_additional_retains_response_parser_once_with_source_hash(tmp_path):
    root = tmp_path / 'shared-original-inputs'
    response = write(root, 'SDW_ConfigFinal.response',
                     'SAS_HOME=/fixture/SASHome\n'
                     'CONFIGURATION_DIRECTORY=/fixture/config\n'
                     'CONFIGURATION_LEVEL=Lev2\n'
                     'metadata.host.name=metadata.fixture.example\n'
                     'METAPASS=FOREIGN_SECRET_94\n')
    log = write(root, 'deployment.log', 'NOTE: synthetic installation record\nWARNING: fixture observation\n')
    original_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (response, log)}
    tools = tools_path(tmp_path, optional=('sha256sum',))
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--logs', root, '--additional', root, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert bundle['package_verification']['verified'] is True
    inventory = [row for row in json_rows(directory / 'evidence/files.jsonl') if row['path'].startswith(str(root) + '/')]
    assert {row['path'] for row in inventory} == {str(response), str(log)}
    assert len(inventory) == 2, 'Different input views must not duplicate files or metadata-only operational log inventory'
    log_inventory = next(row for row in inventory if row['path'] == str(log))
    assert log_inventory['content_read'] is False
    assert log_inventory['sha256'] is None
    assert log_inventory['original_content'] is None
    assert log_inventory['collected_content'] is None
    response_inventory = next(row for row in inventory if row['path'] == str(response))
    assert response_inventory['rule'] == 'additional_response'
    assert response_inventory['status'] == 'completed'
    assert response_inventory['sha256'] == original_hashes[str(response)]
    raw_settings = [row for path in directory.glob('collection/*/*.jsonl') for row in json_rows(path)
                    if row.get('key') == 'sas.configuration' and row['value'].get('key') == 'SAS_HOME'
                    and row['source'].get('file') == str(response)]
    assert len(raw_settings) == 1
    assert raw_settings[0]['value']['value'] == '/fixture/SASHome'
    assert raw_settings[0]['source']['line'] == 1
    assert raw_settings[0]['source']['sha256'] == original_hashes[str(response)]
    normalized = [row for row in bundle['facts'] if row['key'] == 'configuration.SAS_HOME']
    assert len(normalized) == 1 and normalized[0]['value'] == '/fixture/SASHome'
    assert normalized[0]['source']['path'] == str(response)
    assert normalized[0]['source']['sha256'] == original_hashes[str(response)]
    assert {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (response, log)} == original_hashes
    assert_no_secret(directory, result.stdout + result.stderr)

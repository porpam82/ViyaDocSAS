"""Vendor defaults and retained payloads cannot populate active configuration."""
import json

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_vault_snapshot_keeps_policy_and_current_configuration_outside_payload(tmp_path, content):
    config = tmp_path / 'Synthetic Level'
    vault = config / 'Backup/Vault'
    snapshot = vault / '2026-11-04T01_00_00'
    put(snapshot, 'content/repository/datastore/config.xml',
        '<Root><Property name="hostname" value="MUST_NOT_READ_BACKUP_PAYLOAD"/></Root>\n')
    put(snapshot, 'levconfig/SASApp/sasv9.cfg', '-MEMSIZE 99G\n')
    controls = [put(vault, name, '<Backup><Property name="backup.retention" value="14"/></Backup>\n')
                for name in ('BackupConfiguration.xml','BackupHistory.xml','CONFIGDIR.xml','SASTiers.xml')]
    controls += [put(config, 'SASMeta/MetadataServer/Backups/MetadataServerBackupConfiguration.xml',
                     '<Backup><Property name="backup.retention" value="14"/></Backup>\n'),
                 put(config, 'CustomService/Vault/2026-11-04T01_00_00/sasv9.cfg', '-MEMSIZE 4G\n'),
                 put(vault, 'current/site.properties', 'hostname=current.fixture.example\n')]
    result, output = run(tmp_path, '--offline', '--config-root', config,
                         '--additional', snapshot / 'content', '--file-content', content)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    assert all(inventory[str(path)]['status'] == 'completed' for path in controls)
    assert not any(path.startswith(str(snapshot) + '/') for path in inventory)
    assert 'MUST_NOT_READ_BACKUP_PAYLOAD' not in json.dumps(bundle)
    assert all(b'MUST_NOT_READ_BACKUP_PAYLOAD' not in path.read_bytes()
               for path in directory.rglob('*') if path.is_file())
    assert any(row.get('source') == str(snapshot) and row.get('detail') == 'historical_candidate_subtree_not_inspected'
               for row in records(directory/'validation/events.jsonl'))


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_deployment_manager_distribution_boundary_keeps_installation_inputs(tmp_path, content):
    home = tmp_path / 'SAS Home'
    reference = home / 'SASDeploymentManager/9.4/product_data'
    put(reference, 'component/configure/install.properties', 'hostname=MUST_NOT_USE_VENDOR_DEFAULT\n')
    kept = [put(home, 'SASDeploymentManager/9.4/install.properties', 'hostname=installed.fixture.example\n'),
            put(home, 'CustomTool/9.4/product_data/install.properties', 'hostname=custom.fixture.example\n'),
            put(home, 'SASDeploymentManager/9.4/custom/product_data/install.properties', 'hostname=nested.fixture.example\n'),
            put(home, 'SASDeploymentManager/custom/product_data/install.properties', 'hostname=nonnumeric.fixture.example\n'),
            put(home, 'SASDeploymentManager/9..4/product_data/install.properties', 'hostname=custom-version.fixture.example\n'),
            put(home, 'SASFoundation/9.4/sasv9.cfg', '-MEMSIZE 5G\n')]
    result, output = run(tmp_path, '--offline', '--sas-home', home,
                         '--additional', reference / 'component', '--file-content', content)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    assert all(inventory[str(path)]['status'] == 'completed' for path in kept)
    assert not any(path.startswith(str(reference) + '/') for path in inventory)
    assert 'MUST_NOT_USE_VENDOR_DEFAULT' not in json.dumps(bundle)
    assert any(row.get('source') == str(reference) and row.get('detail') == 'reference_subtree_not_inspected'
               for row in records(directory/'validation/events.jsonl'))


@pytest.mark.parametrize('controller_reference,has_current,large_controller,excluded', [(False,True,False,True),(True,True,False,False),(False,False,False,False),(False,True,True,False)])
def test_retained_appserver_source_requires_current_sibling_and_no_controller_reference(tmp_path, controller_reference, has_current, large_controller, excluded):
    config = tmp_path / 'Synthetic Level'
    generator = config / 'Web/Scripts/AppServer'
    name = 'src.2026-11-04-16.27.02'
    retained = put(generator, name + '/Config/retained.properties', 'hostname=retained.fixture.example\n')
    current = put(generator, 'src/Config/current.properties', 'hostname=current.fixture.example\n') if has_current else None
    put(generator, 'appsrvconfig.sh', '#!/bin/sh\nCLASSPATH=' + (name if controller_reference else 'src') + '/Config\n'
        + ('# Synthetic padding\n' * 4000 if large_controller else ''))
    neighbor = put(generator, 'src.custom/Config/runtime.properties', 'hostname=neighbor.fixture.example\n')
    result, output = run(tmp_path, '--offline', '--config-root', config,
                         '--additional', retained.parent, '--scan-seconds', '20')
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    assert (str(retained) not in inventory) == excluded
    assert ('retained.fixture.example' not in json.dumps(bundle)) == excluded
    assert inventory[str(neighbor)]['status'] == 'completed'
    if current:
        assert inventory[str(current)]['status'] == 'completed'


def test_nested_dated_library_is_not_an_appserver_retained_sibling(tmp_path):
    config = tmp_path / 'Synthetic Level'
    nested = config / 'Web/Scripts/AppServer/src.custom/Nested'
    expected = put(nested, 'lib.2026-11-04-16.27.02/runtime.properties', 'hostname=nested.fixture.example\n')
    put(nested, 'src/current.properties', 'hostname=current.fixture.example\n')
    put(nested, 'appsrvconfig.sh', '#!/bin/sh\nCLASSPATH=src/Config\n')
    result, output = run(tmp_path, '--offline', '--config-root', config)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    assert inventory[str(expected)]['status'] == 'completed'
    assert 'nested.fixture.example' in json.dumps(bundle)

"""Regressions from an All-in-One path inventory; all contents are synthetic.

Run the real portable Shell with a PATH containing no Python. The inventory
supplied by the operator is private and is never a prerequisite of these tests.
"""
import json

from tests.test_sas94_shell_entry import package, run


def put(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    return path


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def components(directory):
    return [r['value'] for r in records(directory / 'collection/sas_configuration/components.jsonl')
            if r.get('key') == 'sas.components']


def test_large_flat_configuration_directory_yields_to_other_installation_roots(tmp_path):
    config, installation = tmp_path / 'Level Green', tmp_path / 'SAS installation'
    # A single directory exceeds the collection limit. Directory-level BFS
    # alone would still starve deploymntreg; the scanner must yield in chunks.
    for number in range(420):
        # Only configuration candidates consume the scan-entry budget;
        # arbitrary .txt payloads have been excluded since the raw collector.
        put(config, 'Noise/entry-{:04}.cfg'.format(number), '-MEMSIZE 1G\n')
    registry = put(installation, 'deploymntreg/registry.xml',
                   '<Registry><Key name="Machine"><Key name="COMMON">'
                   '<Value name="sashome" data="/fixture/installed-home"/>'
                   '</Key></Key></Registry>\n')
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', config,
                         '--sas-home', installation, '--max-files', '300', '--scan-seconds', '30', timeout=70)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = records(directory / 'evidence/files.jsonl')
    entry = next(row for row in inventory if row['path'] == str(registry))
    assert entry['status'] == 'completed'
    assert any(row.get('value') == '/fixture/installed-home' for row in bundle['facts'])
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail') == 'entry_limit' for row in events)
    assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'


def test_web_assets_do_not_hide_active_war_contexts_or_unknown_custom_configuration(tmp_path):
    config = tmp_path / 'Custom Level'
    war = 'Web/WebAppServer/Blue/sas_webapps/example.war'
    for number in range(350):
        put(config, war + '/resources/NLS/entry-{}.properties'.format(number),
            'hostname=DO_NOT_TREAT_TRANSLATION_AS_CONFIG\n')
    context = put(config, war + '/META-INF/context.xml',
                  '<Context><Parameter name="port" value="9443"/></Context>\n')
    custom = put(config, 'Custom Connector/sasv9.cfg', '-METASERVER custom.fixture.invalid\n')
    put(config, 'Web/Temp/ACL/autoexec.sas', 'libname SHOULD_NOT_READ_TEMP "/temporary/session";\n')
    put(config, 'Web/WebAppServer/Blue/conf/server.xml',
        '<Server><Service><Connector port="8543" protocol="HTTP/1.1"/></Service></Server>\n')
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--config-root', config,
                         '--max-files', '100', timeout=60)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = records(directory / 'evidence/files.jsonl')
    assert any(row['path'] == str(context) and row['status'] == 'completed' for row in inventory)
    assert any(row['path'] == str(custom) and row['status'] == 'completed' for row in inventory)
    assert not any('/resources/' in row['path'] for row in inventory)
    assert any(row.get('detail') == 'payload_subtree_not_inspected'
               for row in records(directory / 'validation/events.jsonl'))
    assert 'DO_NOT_TREAT_TRANSLATION_AS_CONFIG' not in json.dumps(bundle)
    assert 'SHOULD_NOT_READ_TEMP' not in json.dumps(bundle)
    assert {'web_app_server', 'unknown'} <= {row['type'] for row in components(directory)}
    assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'


def test_installed_samples_do_not_become_deployment_plans_or_workspace_servers(tmp_path):
    installation = tmp_path / 'installation'
    put(installation, 'SASDeploymentWizard/9.4/sampleplans__example/plan.xml',
        '<Metadata><Group Name="EXAMPLE_NOT_DEPLOYMENT"/></Metadata>\n')
    put(installation, 'SASStudioBasic/3.8/template_unx/workspaceserver/sasv9.cfg',
        '-METASERVER EXAMPLE_NOT_LOCAL_METADATA\n')
    put(installation, 'SASStudioBasic/3.8/template_unx/workspaceserver/WorkspaceServer.sh',
        '#!/bin/sh\nexit 99\n')
    config = tmp_path / 'real context'
    put(config, 'SASMeta/MetadataServer/omaconfig.xml', '<OMA PORT="8561"/>\n')
    put(config, 'Web/WebServer/conf/original/httpd.conf', 'Listen 9999\n')
    result, output = run(tmp_path, '--offline', '--config-root', config, '--sas-home', installation)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert not any(row['type'] == 'workspace_server' for row in components(directory))
    assert not any(row['type'] == 'web_server' and row['identification_status'] == 'identified'
                   for row in components(directory))
    assert 'EXAMPLE_NOT_DEPLOYMENT' not in json.dumps(bundle)
    assert 'EXAMPLE_NOT_LOCAL_METADATA' not in json.dumps(bundle)
    assert any(row.get('detail') == 'reference_subtree_not_inspected'
               for row in records(directory / 'validation/events.jsonl'))


def test_retained_configuration_copies_are_visible_without_populating_live_parameters(tmp_path):
    config = tmp_path / 'Level Indigo'
    current = put(config, 'Finance/WorkspaceServer/sasv9.cfg', '-MEMSIZE 4G\n')
    retained = put(config, 'Finance/WorkspaceServer/sasv9_20200101.cfg',
                   '-MEMSIZE 99G\n-METASERVER DO_NOT_IMPORT_HISTORICAL_HOST\n')
    old = put(config, 'Finance/WorkspaceServer/sasv9.cfg.old', '-MEMSIZE 98G\n')
    old_named = put(config, 'Finance/WorkspaceServer/sasv9_old.cfg', '-MEMSIZE 98G\n')
    dated = put(config, 'Finance/WorkspaceServer/sasv9_usermods_21102026.cfg', '-MEMSIZE 97G\n')
    result, output = run(tmp_path, '--offline', '--config-root', config)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    assert inventory[str(current)]['status'] == 'completed'
    # A .cfg.old payload is outside the selected configuration extensions;
    # retained copies ending in .cfg remain visible as historical candidates.
    assert str(old) not in inventory
    for path in (retained, old_named, dated):
        assert inventory[str(path)]['lifecycle'] == 'historical_candidate'
        assert inventory[str(path)]['status'] == 'partial'
        assert inventory[str(path)]['sha256'] is None
    assert 'DO_NOT_IMPORT_HISTORICAL_HOST' not in json.dumps(bundle)
    assert not any(row.get('value', {}).get('value') in {'97G', '98G', '99G'}
                   for row in bundle['facts'] if isinstance(row.get('value'), dict))


def test_metadata_backup_policy_is_not_hidden_with_historical_payloads(tmp_path):
    config = tmp_path / 'Level Grey'
    policy = put(config, 'SASMeta/MetadataServer/Backups/MetadataServerBackupConfiguration.xml',
                 '<Backup><Property name="backup.retention" value="14"/></Backup>\n')
    dropzone = put(config, 'Backup/dropzone/config/BackupConfiguration.xml',
                   '<Backup><Property name="backup.schedule" value="daily"/></Backup>\n')
    snapshot = put(config, 'Backup/Results/2026-10-22T11_46_47/backup/config/sasv9.cfg',
                   '-METASERVER SNAPSHOT_IS_NOT_CURRENT_CONFIGURATION\n')
    result, output = run(tmp_path, '--offline', '--config-root', config)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    assert inventory[str(policy)]['status'] == 'completed'
    assert inventory[str(dropzone)]['status'] == 'completed'
    assert str(snapshot) not in inventory
    assert 'SNAPSHOT_IS_NOT_CURRENT_CONFIGURATION' not in json.dumps(bundle)
    assert any(row.get('detail') == 'historical_candidate_subtree_not_inspected'
               for row in records(directory / 'validation/events.jsonl'))
    assert not any(row.get('source') in {str(policy.parent), str(dropzone.parent)} and 'subtree' in row.get('detail', '')
                   for row in records(directory / 'validation/events.jsonl'))

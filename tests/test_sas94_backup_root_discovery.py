"""Current local-vault evidence survives parent configuration root selection."""
import hashlib
import json
from pathlib import Path

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('content_mode', ['extracts', 'original'])
@pytest.mark.parametrize('root_selection', ['level', 'parent'])
def test_local_backup_projection_under_selected_or_nested_configuration_root(
        tmp_path, content_mode, root_selection):
    config = tmp_path / 'Custom Configuration'
    levels = [config / 'Lev27']
    if root_selection == 'parent':
        levels.append(config / 'Deployment Blue')
    sources = {}
    for number, level in enumerate(levels):
        values = {
            'backupserver.vault.dir': '/custom/vault-{}'.format(number),
            'backupserver.workspace.dir': str(level / 'Backup'),
            'backupserver.tier.name': 'tier-{}'.format(number),
            'backupserver.host.alias': 'fixture-node',
        }
        source = put(level, 'Backup/BackupServer.ini',
                     ''.join('{}={}\n'.format(key, value) for key, value in values.items())
                     + 'scs.jdbc.password=PRIVATE_INI_SENTINEL\n'
                     + 'pg.backup.list.db.names=PRIVATE_DATABASE_SENTINEL\n')
        sources[str(source)] = values
        # A filename match never makes retained configuration or payload active.
        for relative in (
                'Backup/Vault/2026-11-04T01_00_00/computeserver/Backup/BackupServer.ini',
                'SASMeta/MetadataServer/Backups/2026-11-04T01_00_00/Backup/BackupServer.ini',
                'Retained.old/Backup/BackupServer.ini',
                'Web/Temp/Backup/BackupServer.ini',
                'Other/BackupServer.ini',
                'MyBackup/BackupServer.ini'):
            put(level, relative, 'backupserver.vault.dir=/PRIVATE_EXCLUDED_SENTINEL\n')
        put(level, 'Backup/Vault/2026-11-04T01_00_00/private.bin', 'PRIVATE_PAYLOAD_SENTINEL')

    selected = levels[0] if root_selection == 'level' else config
    result, output = run(tmp_path, '--offline', '--config-root', selected,
                         '--file-content', content_mode, '--scan-seconds', '30',
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(output)
    assert archives
    facts = [fact for fact in bundle['facts'] if fact['key'] == 'sas.deployment_backup']
    assert len(facts) == len(sources) * 4
    for source, expected in sources.items():
        selected_facts = [fact for fact in facts if fact['source']['path'] == source]
        assert {fact['value']['property']: fact['value']['value'] for fact in selected_facts} == expected
        sha = hashlib.sha256(Path(source).read_bytes()).hexdigest()
        assert {fact['source']['sha256'] for fact in selected_facts} == {sha}
        assert {fact['source']['line'] for fact in selected_facts} == {1, 2, 3, 4}
        assert all(fact['evidence_class'] == 'file_configuration' for fact in selected_facts)

    inventory = records(directory / 'evidence/files.jsonl')
    local_files = [row for row in inventory if row.get('rule') == 'deployment_backup_local']
    assert {row['path'] for row in local_files} == set(sources)
    assert all(row['status'] == 'completed' for row in local_files)
    originals = records(directory / 'evidence/original-files.jsonl')
    assert not any(row.get('source', {}).get('file') in sources for row in originals)
    assert 'PRIVATE_' not in json.dumps(bundle)
    for file in directory.rglob('*'):
        if file.is_file():
            assert b'PRIVATE_' not in file.read_bytes(), file


@pytest.mark.parametrize('content_mode', ['extracts', 'original'])
def test_nested_local_backup_discovery_preserves_depth_limit(tmp_path, content_mode):
    config = tmp_path / 'Custom Configuration'
    source = put(config, 'Lev27/Backup/BackupServer.ini',
                 'backupserver.vault.dir=/PRIVATE_TOO_DEEP_SENTINEL\n')
    result, output = run(tmp_path, '--offline', '--config-root', config,
                         '--file-content', content_mode, '--max-depth', '1',
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert not any(fact['key'] == 'sas.deployment_backup' for fact in bundle['facts'])
    inventory = records(directory / 'evidence/files.jsonl')
    assert not any(row['path'] == str(source) for row in inventory)
    assert any(row.get('rule') == 'deployment_backup_local' and row['status'] == 'not_available'
               for row in inventory)
    assert any(row.get('detail') == 'depth_limit'
               for row in records(directory / 'validation/events.jsonl'))

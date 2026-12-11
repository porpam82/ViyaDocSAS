"""Vendor WAR backups remain visible boundaries, without runtime payload claims."""
import json
import shlex
import subprocess

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import ROOT, package, run


LIBRARY = ROOT / 'collectors/sas94/discovery_sas94.sh'
HISTORICAL = 'HISTORICAL_WAR_CONTENT_MUST_NOT_BE_READ'


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_timestamped_war_backups_are_pruned_while_active_configs_and_backup_policies_survive(tmp_path, content):
    config = tmp_path / 'Synthetic Level'
    instance = 'Web/WebAppServer/Blue01'
    backup = config / instance / 'sas_webapps/Backup'
    for snapshot in ['2025-09-25-10.20.30', '2026-11-04-15.21.50']:
        for number in range(90):
            put(backup, snapshot + '/sas.example.war/WEB-INF/classes/config-{}.xml'.format(number),
                '<Property name="hostname" value="' + HISTORICAL + '"/>\n')
    active = [
        put(config, instance + '/conf/server.xml',
            '<Server><Service><Connector port="8543" protocol="HTTP/1.1"/></Service></Server>\n'),
        put(config, instance + '/sas_webapps/current.war/META-INF/context.xml',
            '<Context><Parameter name="port" value="9443"/></Context>\n'),
        put(config, instance + '/sas_webapps/BackupService.war/META-INF/context.xml',
            '<Context><Parameter name="port" value="9444"/></Context>\n'),
        put(config, 'CustomService/Backup/sasv9.cfg', '-MEMSIZE 7G\n'),
        put(config, 'SASMeta/MetadataServer/Backups/MetadataServerBackupConfiguration.xml',
            '<Backup><Property name="backup.retention" value="14"/></Backup>\n'),
        put(config, 'Backup/dropzone/config/BackupConfiguration.xml',
            '<Backup><Property name="backup.schedule" value="daily"/></Backup>\n'),
    ]
    result, output = run(tmp_path, '--offline', '--roles', 'metadata,middle-tier',
                         '--config-root', config, '--file-content', content,
                         '--additional', backup / '2026-11-04-15.21.50/sas.example.war',
                         '--max-files', '80', '--scan-seconds', '20', timeout=60)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    for path in active:
        assert inventory[str(path)]['status'] == 'completed'
    assert not any(path.startswith(str(backup) + '/') for path in inventory)
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail') == 'historical_candidate_subtree_not_inspected'
               and row.get('source') == str(backup) for row in events)
    assert not any(row.get('detail') in {'entry_limit', 'active_scan_time_limit'} for row in events)
    assert HISTORICAL not in json.dumps(bundle)
    assert all(HISTORICAL.encode() not in path.read_bytes()
               for path in directory.rglob('*') if path.is_file())
    assert backup.is_dir() and len(list(backup.rglob('*.xml'))) == 180


@pytest.mark.parametrize('path,expected', [
    ('/site/Web/WebAppServer/Blue01/sas_webapps/Backup', 'historical_candidate'),
    ('/site/Web/WebAppServer/Blue01/sas_webapps/Backup/2026-11-04/sas.example.war/META-INF/context.xml', 'historical_candidate'),
    ('/site/WEB/WEBAPPSERVER/Custom Instance/SAS_WEBAPPS/BACKUP/retained.war', 'historical_candidate'),
    ('/site/Web/WebAppServer/Blue01/sas_webapps/current.war/Backup/context.xml', 'runtime'),
    ('/site/Web/WebAppServer/Blue01/sas_webapps/BackupService.war/META-INF/context.xml', 'runtime'),
    ('/site/Web/WebAppServer/Blue01/custom/sas_webapps/Backup/context.xml', 'runtime'),
    ('/site/Web/WebAppServer//sas_webapps/Backup/context.xml', 'runtime'),
    ('/site/Backup/sasv9.cfg', 'runtime'),
    ('/site/SASMeta/MetadataServer/Backups/MetadataServerBackupConfiguration.xml', 'runtime'),
])
def test_war_backup_lifecycle_is_narrow_and_also_applies_to_explicit_nested_roots(path, expected):
    source = LIBRARY.read_text()
    function = source[source.index('discovery_lifecycle() {'):source.index('discovery_scan_directory() {')]
    script = function + '\ndiscovery_lifecycle ' + shlex.quote(path) + ' || exit 5\nprintf "%s\\n" "$DISCOVERY_LIFECYCLE"\n'
    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, check=True)
    assert result.stdout.strip() == expected

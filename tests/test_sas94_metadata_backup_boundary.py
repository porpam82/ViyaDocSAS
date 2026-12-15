"""Metadata configuration retained in backups cannot create live servers."""
import json
import shlex
import subprocess

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import ROOT, package, run


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_metadata_backup_snapshot_is_inventory_boundary_and_keeps_policy(tmp_path, content):
    config = tmp_path / 'Synthetic Level'
    server = config / 'SASMeta/MetadataServer'
    retained = server / 'Backups/2026-11-04T01_00_00-06_00'
    put(retained, 'ConfigurationFiles/omaconfig.xml', '<OMA PORT="9999"/>\n')
    put(retained, 'ConfigurationFiles/sasv9_usermods.cfg', '-MEMSIZE 99G\n')
    current = put(server, 'omaconfig.xml', '<OMA PORT="8561"/>\n')
    policy = put(server, 'Backups/MetadataServerBackupConfiguration.xml', '<Backup><Property name="backup.retention" value="14"/></Backup>\n')
    custom = put(config, 'CustomEngine/Current/sasv9.cfg', '-MEMSIZE 4G\n')
    archived = put(config, 'CustomEngine/Backups/2026-11-04T01_00_00-06_00/sasv9.cfg', '-MEMSIZE 98G\n')
    result, output = run(tmp_path, '--offline', '--config-root', config,
                         '--additional', retained / 'ConfigurationFiles', '--file-content', content)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {r['path']: r for r in records(directory / 'evidence/files.jsonl')}
    assert all(inventory[str(path)]['status'] == 'completed' for path in (current, policy, custom))
    assert str(archived) not in inventory
    assert not any(b'-MEMSIZE 98G' in p.read_bytes() for p in directory.rglob('*') if p.is_file())
    assert not any(path.startswith(str(retained) + '/') for path in inventory)
    found = [r['value'] for r in records(directory / 'collection/sas_configuration/components.jsonl')
             if r.get('key') == 'sas.components' and r['value']['type'] == 'metadata_server']
    assert len(found) == 1 and found[0]['paths']['root'] == str(server)
    assert not any(f.get('value') == '9999' for f in bundle['facts'])


def test_explicit_observed_runtime_reference_preserves_snapshot_path(tmp_path):
    private = tmp_path / 'private'
    private.mkdir()
    root = '/fixture/SASMeta/MetadataServer/Backups/2026-11-04T01_00_00-06_00'
    (private / 'discovery-observations').write_text(
        'link\t' + root + '/ConfigurationFiles/sasv9.cfg\tprocess\tpid=1;name=sas\tcommand\t/proc/1/cmdline\tconfig\tconfirmed\n')
    script = '. ' + shlex.quote(str(ROOT / 'collectors/sas94/discovery_sas94.sh')) + '\n'
    script += 'S94_PRIVATE=' + shlex.quote(str(private)) + '\nTAB="\t"\n'
    script += 'discovery_lifecycle ' + shlex.quote(root) + '\nprintf "%s\\n" "$DISCOVERY_LIFECYCLE"\n'
    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, check=True)
    assert result.stdout.strip() == 'runtime'

"""A current product directory name is not proof of a retained backup copy."""
import shlex
import subprocess

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import ROOT, package, run


def test_selected_active_backup_product_directory_keeps_configuration(tmp_path):
    home = tmp_path / 'Synthetic SASHome'
    component = home / 'sas.svcs.admin.backup/9.4'
    current = put(component, 'conf/sasv9.cfg', '-MEMSIZE 5G\n')
    put(home, 'deploymntreg/registry.xml', '<Registry/>\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home,
                         '--additional', component)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    assert str(current) in inventory
    assert inventory[str(current)]['status'] == 'completed'
    assert any(fact['key'] == 'configuration.MEMSIZE' and fact['value'] == '5G'
               and fact['source']['path'] == str(current) for fact in bundle['facts'])
    assert not any(row.get('source') == str(component)
                   and row.get('detail') == 'historical_candidate_subtree_not_inspected'
                   for row in records(directory / 'validation/events.jsonl'))


def test_retained_configuration_backup_file_stays_metadata_only(tmp_path):
    config = tmp_path / 'Synthetic Level'
    current = put(config, 'SASApp/WorkspaceServer/sasv9.cfg', '-MEMSIZE 5G\n')
    retained = put(config, 'SASApp/WorkspaceServer/sasv9_old.cfg',
                   '-MEMSIZE 99G\n-METAPASS SYNTHETIC_RETAINED_SECRET\n')
    noncandidate = put(config, 'SASApp/WorkspaceServer/sasv9.cfg.backup',
                       '-MEMSIZE 98G\n-METAPASS SYNTHETIC_RETAINED_SECRET\n')
    # The candidate filter does not select .cfg.backup. Its lifecycle still
    # excludes the retained file if another caller checks it explicitly.
    script = '. ' + shlex.quote(str(ROOT / 'collectors/sas94/discovery_sas94.sh')) + '\n'
    script += 'discovery_lifecycle ' + shlex.quote(str(noncandidate))
    script += '\nprintf "%s\\n" "$DISCOVERY_LIFECYCLE"\n'
    classified = subprocess.run(['/bin/sh'], input=script, text=True,
                                capture_output=True, check=True)
    assert classified.stdout.strip() == 'historical_candidate'
    result, output = run(tmp_path, '--offline', '--config-root', config)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    assert inventory[str(current)]['status'] == 'completed'
    assert inventory[str(retained)]['lifecycle'] == 'historical_candidate'
    assert inventory[str(retained)]['original_content'] is None
    assert inventory[str(retained)]['collected_content'] is None
    assert str(noncandidate) not in inventory
    assert not any(fact.get('source', {}).get('path') in {str(retained), str(noncandidate)}
                   and fact['key'] == 'configuration.MEMSIZE' for fact in bundle['facts'])
    assert not any(b'SYNTHETIC_RETAINED_SECRET' in path.read_bytes()
                   for path in directory.rglob('*') if path.is_file())

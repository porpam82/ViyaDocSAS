"""Historical Metadata settings stay in diagnostics, not current Word rows."""
from copy import deepcopy
from pathlib import PurePosixPath

import pytest

from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import Resolver


ROOT = '/synthetic/Lev1/SASMeta/MetadataServer'
SNAPSHOTS = [ROOT + '/Backups/2026-12-01T01_02_03-06_00',
             '/synthetic/Lev1/Backup/Vault/2026-12-01T01_02_03/metadataserver']


def model(paths, *, components=(), host='node-a'):
    configuration = []
    references = []
    for index, path in enumerate(paths):
        source = {'path': path, 'sha256': 'a' * 64, 'line': index + 1}
        configuration.append({'key': 'MEMSIZE', 'value': '4G', 'status': 'confirmed',
                              'evidence_class': 'file_configuration',
                              'scope': {'host': host}, 'source': source})
        references.append({'path': path, 'status': 'confirmed', 'scope': {'host': host},
                           'source': {'path': '/synthetic/inventory.json', 'sha256': 'b' * 64,
                                      'line': index + 1}, 'evidence_class': 'filesystem_inventory'})
    bundle = {'hosts': [{'hostname': 'node-a', 'fqdn': 'node-a.example'},
                        {'hostname': 'node-b', 'fqdn': 'node-b.example'}], 'facts': [],
              'inventories': {'configuration': configuration,
                              'configuration_file_references': references,
                              'discovered_components': list(components)}}
    return RemainingData(Resolver(bundle, {}))


def component(root, *, process_path=None, host='node-a'):
    source = {'path': root + '/sasv9_local.cfg', 'sha256': 'c' * 64, 'line': 1}
    return {'status': 'confirmed', 'evidence_class': 'component_discovery',
            'identification_status': 'identified', 'locality': 'local',
            'scope': {'host': host}, 'paths': {'root': root}, 'source': source,
            'files': [{'path': source['path'], 'sha256': source['sha256'],
                       'kind': 'file', 'lifecycle': 'runtime'}],
            'processes': [] if process_path is None else [
                {'status': 'confirmed', 'association': 'longest_path_prefix',
                 'matched_path': process_path,
                 'source': {'command': ['ps', '-eo', 'args'], 'sha256': 'd' * 64}}]}


@pytest.mark.parametrize('root', SNAPSHOTS)
def test_retained_settings_leave_current_table_but_keep_exact_source_in_mapping(root):
    current = ROOT + '/sasv9_local.cfg'
    retained = root + '/sasv9_local.cfg'
    data = model([current, retained])
    original = deepcopy(data.r.bundle)
    nodes, mapping = render('custom', data, 'node-a')
    assert len(mapping['cells']) == 5
    assert next(c for c in mapping['cells'] if c['field'].endswith('.directory'))['value'] == ROOT
    candidate = data.issues[0]['candidate']
    assert candidate['source_path'] == retained
    assert candidate['source_sha256'] == 'a' * 64
    assert candidate['current_settings']['MEMSIZE']['value'] == '4G'
    assert candidate['current_settings']['MEMSIZE']['sources'][0]['line'] == 2
    assert candidate['selection']['status'] == 'retained_metadata_snapshot'
    assert not candidate['selection']['included_in_current_configuration']
    assert retained in candidate['selection']['unqualified_paths']
    assert data.r.bundle == original
    data.custom('node-a')
    assert len(data.issues) == 1


@pytest.mark.parametrize('root', SNAPSHOTS)
def test_parent_runtime_process_does_not_promote_retained_descendants(root):
    # Vault's timestamp directory is itself the exact snapshot boundary, so
    # use its installation parent rather than a process inside that snapshot.
    parent = ROOT if root.startswith(ROOT + '/') else '/synthetic/Lev1'
    data = model([root + '/sasv9_local.cfg'], components=[component(parent, process_path=parent)])
    assert data.custom('node-a') == []
    assert len(data.custom_candidates('node-a')) == 1


@pytest.mark.parametrize('root', SNAPSHOTS)
@pytest.mark.parametrize('use_parent', [False, True])
def test_exact_snapshot_runtime_binding_is_preserved_in_current_word_mapping(root, use_parent):
    owner = str(PurePosixPath(root).parent) if use_parent else root
    data = model([root + '/sasv9_local.cfg'], components=[component(owner, process_path=root + '/sasv9_local.cfg')])
    _, mapping = render('custom', data, 'node-a')
    change = next(c for c in mapping['cells'] if c['field'].endswith('.change_text'))
    assert change['value'] == '-MEMSIZE 4G'
    selection = change['configuration_selection']
    assert selection['status'] == 'runtime_bound_snapshot'
    assert selection['included_in_current_configuration']
    binding, = selection['runtime_bindings']
    assert binding['component_root'] == owner
    assert binding['processes'][0]['source']['sha256'] == 'd' * 64
    assert not data.issues


@pytest.mark.parametrize('change', [
    'foreign_host', 'absent_host', 'remote', 'unidentified', 'conflict',
    'unhashed_process', 'invalid_hash', 'no_command', 'unconfirmed_process',
    'unattributed_process', 'adjacent_snapshot', 'no_process',
])
def test_unqualified_runtime_evidence_cannot_activate_a_snapshot(change):
    root = SNAPSHOTS[0]
    row = component(root, process_path=root)
    if change == 'foreign_host': row['scope']['host'] = 'node-b'
    if change == 'absent_host': row['scope'] = {}
    if change == 'remote': row['locality'] = 'remote'
    if change == 'unidentified': row['identification_status'] = 'candidate'
    if change == 'conflict': row['status'] = 'conflict'
    if change == 'unhashed_process': row['processes'][0]['source'].pop('sha256')
    if change == 'invalid_hash': row['processes'][0]['source']['sha256'] = 'not-a-hash'
    if change == 'no_command': row['processes'][0]['source'].pop('command')
    if change == 'unconfirmed_process': row['processes'][0]['status'] = 'candidate'
    if change == 'unattributed_process': row['processes'][0]['association'] = 'unconfirmed'
    if change == 'adjacent_snapshot': row['processes'][0]['matched_path'] = root + '-other/sasv9_local.cfg'
    if change == 'no_process': row['processes'] = []
    data = model([root + '/sasv9_local.cfg'], components=[row])
    assert data.custom('node-a') == []
    assert data.issues[0]['kind'] == 'retained_configuration_evidence'


@pytest.mark.parametrize('directory', [
    ROOT, ROOT + '/Backups/current', ROOT + '/Backups/2026-12-01',
    '/synthetic/Lev1/Backup/Vault/current/metadataserver',
    '/synthetic/Lev1/Backup/Vault/2026-12-01/metadataserver',
    '/synthetic/configuration-backup/2026-12-01T01_02_03',
])
def test_ordinary_active_configuration_and_ambiguous_folder_names_are_retained(directory):
    data = model([directory + '/sasv9_local.cfg'])
    row, = data.custom('node-a')
    assert row['directory']['value'] == directory
    assert row['type']['value'] == 'Current setting'
    assert row['reason']['value'] is None
    assert not data.issues


def test_offline_copy_bound_to_a_snapshot_is_not_promoted_by_its_staging_name():
    copy = '/synthetic/staging/sasv9_local.cfg'
    original = SNAPSHOTS[0] + '/sasv9_local.cfg'
    data = model([copy])
    data.r.inventory['configuration_file_references'] = []
    data.r.inventory['configuration_source_bindings'] = [
        {'copy_path': copy, 'copy_sha256': 'a' * 64, 'original_path': original,
         'status': 'confirmed', 'scope': {'host': 'node-a'}, 'evidence_class': 'operator_assertion',
         'source': {'path': '/synthetic/owner.json', 'sha256': 'e' * 64, 'line': 1}}]
    assert data.custom('node-a') == []
    assert data.issues[0]['candidate']['directory']['value'] == SNAPSHOTS[0]
    assert data.issues[0]['candidate']['selection']['unqualified_paths'] == [original]


def test_explicit_manual_history_keeps_precedence_without_automatic_reclassification():
    data = model([SNAPSHOTS[0] + '/sasv9_local.cfg'])
    data.r.facts.append({'key': 'report.custom_changes',
        'value': 'Modification | ' + SNAPSHOTS[0] + ' | sasv9_local.cfg | Reviewed restoration | Owner confirmed',
        'status': 'provided', 'scope': {'host': 'node-a'}, 'evidence_class': 'manual_user',
        'source': {'path': '/synthetic/owner.json', 'sha256': 'e' * 64, 'line': 1}})
    row, = data.custom('node-a')
    assert row['change']['value'] == 'Reviewed restoration'
    assert row['change']['status'] == 'provided'
    assert row['reason']['value'] == 'Owner confirmed'
    assert not data.custom('node-b')


def test_configuration_and_runtime_evidence_stay_on_their_recorded_host():
    root = SNAPSHOTS[0]
    data = model([root + '/sasv9_local.cfg'], components=[component(root, process_path=root, host='node-b')], host='node-b')
    assert not data.custom('node-a')
    assert len(data.custom('node-b')) == 1
    assert len(data.custom('node-b.example')) == 1


def test_vault_timestamp_process_does_not_activate_a_different_snapshot():
    first = SNAPSHOTS[1]
    second = first.replace('01_02_03', '01_02_04')
    boundary = str(PurePosixPath(first).parent)
    owner = '/synthetic/Lev1'
    data = model([first + '/sasv9_local.cfg', second + '/sasv9_local.cfg'],
                 components=[component(owner, process_path=boundary)])
    row, = data.custom('node-a')
    assert row['directory']['value'] == first
    assert data.issues[0]['candidate']['source_path'] == second + '/sasv9_local.cfg'


def test_environment_manager_upgrade_backup_is_not_an_active_configuration():
    parent = '/srv/Lev1/Web/SASEnvironmentManager'
    paths = [parent + '/' + root + '/agent/conf/sasv9_local.cfg'
             for root in ('agent-backup_2026-07-02-7-36-16', 'agent-5.8.0-EE')]
    rows = model(paths).custom('node-a')
    assert [row['directory']['value'] for row in rows] == [paths[1].rsplit('/',1)[0]]


@pytest.mark.parametrize('folder', ['ORIGINAL', 'backup', 'Backups', 'history', 'bak', 'old', 'archive-2025'])
def test_existing_archive_retains_history_only_in_diagnostics(folder):
    active = '/site/Lev2/SASApp/sasv9_usermods.cfg'
    retained = '/site/Lev2/' + folder + '/SASApp/sasv9_usermods.cfg'
    data = model([active, retained])
    row, = data.custom('node-a')
    assert row['directory']['value'] == '/site/Lev2/SASApp'
    assert data.issues[0]['candidate']['source_path'] == retained

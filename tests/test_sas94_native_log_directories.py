"""Keep observed log directories without reading operational-log contents."""
import hashlib
import shlex
import shutil

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path


def log_directories(directory):
    return {row['value']['path']: row for row in records(
        directory / 'collection/sas_configuration/web-inventory.jsonl')
        if row['key'] == 'sas.log_directory_inventory'}


def assert_no_log_content(directory, originals):
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == digest
               for path, digest in originals.items())
    for path in directory.rglob('*'):
        if path.is_file():
            assert b'UNREAD_OPERATIONAL_LOG_SENTINEL' not in path.read_bytes()


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_native_and_portable_keep_log_directories_without_candidate_files(tmp_path, content):
    home = tmp_path / 'SAS Home'
    expected = set()
    for name in ['Logs', 'logs']:
        folder = home / "Product's literal $(not-executed)" / '9.4' / name
        folder.mkdir(parents=True)
        expected.add(str(folder))
    other_case = [home / 'Distribution' / name for name in ['LOGS', 'LoGs']]
    for folder in other_case:
        folder.mkdir(parents=True)
    logfile = put(home, "Product's literal $(not-executed)/9.4/logs/runtime.log.1",
                  'UNREAD_OPERATIONAL_LOG_SENTINEL\n')
    originals = {logfile: hashlib.sha256(logfile.read_bytes()).hexdigest()}
    snapshots = []
    for label, native in [('native', True), ('portable', False)]:
        workspace = tmp_path / label
        workspace.mkdir()
        tools = tools_path(workspace)
        if not native:
            (tools / 'find').unlink()
            (tools / 'find').write_text('#!/bin/sh\ncase $1 in */discovery-find-probe) exit 2;; esac\nexec '
                                        + shlex.quote(shutil.which('find')) + ' "$@"\n')
            (tools / 'find').chmod(0o700)
        result, output = run(workspace, '--offline', '--sas-home', home,
                             '--file-content', content, '--scan-seconds', '10', tools=tools)
        assert result.returncode == 0, result.stderr
        directory, _, _ = package(output)
        current = log_directories(directory)
        assert expected <= current.keys()
        assert not {str(folder) for folder in other_case} & current.keys()
        for path in expected:
            assert current[path]['evidence_class'] == 'filesystem_inventory'
            assert current[path]['value'] == {
                'path': path, 'directory': True, 'listed_log_directory': True,
                'existence_verified': False, 'scan_status': 'completed'}
        events = records(directory / 'validation/events.jsonl')
        assert any(event.get('detail') == 'native_sas_home_name_discovery_completed'
                   for event in events) == native
        # A home-only view does not make operational log files content sources.
        assert not any(row['path'] == str(logfile) for row in records(directory / 'evidence/files.jsonl'))
        assert_no_log_content(directory, originals)
        snapshots.append({path: current[path]['value'] for path in expected})
    assert snapshots[0] == snapshots[1]
    assert not (tmp_path / 'not-executed').exists()


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_native_log_directory_candidates_keep_pruning_symlinks_and_depth_limits(tmp_path, content):
    home = tmp_path / 'SAS Home'
    safe = home / 'Product/9.4/Logs'
    safe.mkdir(parents=True)
    hidden = [
        home / 'Lev1/Backup/Vault/2026-11-01T01_00_00/Logs',
        home / 'Web/WebAppServer/Instance/sas_webapps/fixture.war/WEB-INF/lib/logs',
        home / 'Deep/a/b/c/d/e/f/g/h/i/j/k/l/Logs',
    ]
    originals = {}
    for folder in hidden:
        source = put(folder, 'runtime.log', 'UNREAD_OPERATIONAL_LOG_SENTINEL\n')
        originals[source] = hashlib.sha256(source.read_bytes()).hexdigest()
    outside = tmp_path / 'outside/Logs'
    outside.mkdir(parents=True)
    (home / 'Product/9.4/logs').symlink_to(outside, target_is_directory=True)
    result, output = run(tmp_path, '--offline', '--sas-home', home,
                         '--file-content', content, '--max-depth', '12', '--scan-seconds', '10')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    current = log_directories(directory)
    assert str(safe) in current
    assert not ({str(path) for path in hidden} | {str(outside), str(home / 'Product/9.4/logs')}) & current.keys()
    events = records(directory / 'validation/events.jsonl')
    assert any(event.get('detail') == 'native_sas_home_name_discovery_completed' for event in events)
    assert any(event.get('detail') == 'historical_candidate_subtree_not_inspected' for event in events)
    assert any(event.get('detail') == 'payload_subtree_not_inspected' for event in events)
    assert any(event.get('detail') == 'depth_limit' for event in events)
    assert any(event.get('detail') == 'unsafe_path_or_symlink'
               and event.get('source') == str(home / 'Product/9.4/logs') for event in events)
    assert_no_log_content(directory, originals)


@pytest.mark.parametrize('view', ['nested', 'equal', 'ancestor'])
@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_overlapping_views_preserve_log_directories_and_metadata_only_files(tmp_path, view, content):
    inputs = tmp_path / 'inputs'
    home = inputs / 'SAS Home'
    nested = home / 'Custom Runtime'
    log = put(nested, 'Logs/runtime.log.2', 'UNREAD_OPERATIONAL_LOG_SENTINEL\n')
    empty = home / 'Distribution/9.4/logs'
    empty.mkdir(parents=True)
    original = {log: hashlib.sha256(log.read_bytes()).hexdigest()}
    selected = {'nested': nested, 'equal': home, 'ancestor': inputs}[view]
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--additional', selected,
                         '--file-content', content, '--scan-seconds', '10')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    facts = [row for row in records(directory / 'collection/sas_configuration/web-inventory.jsonl')
             if row['key'] == 'sas.log_directory_inventory']
    for path in [log.parent, empty]:
        assert sum(row['value']['path'] == str(path) for row in facts) == 1
    inventory = [row for row in records(directory / 'evidence/files.jsonl') if row['path'] == str(log)]
    assert len(inventory) == 1
    row = inventory[0]
    assert row['rule'] == 'operational_log_inventory'
    assert row['content_read'] is False
    assert row['sha256'] is None
    assert row['collected_content'] is None and row['original_content'] is None
    events = records(directory / 'validation/events.jsonl')
    assert any(event.get('detail') == 'native_sas_home_name_discovery_completed'
               for event in events) == (view == 'nested')
    assert_no_log_content(directory, original)

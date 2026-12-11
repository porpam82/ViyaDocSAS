"""Bounded discovery must reach configuration among irrelevant application assets."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import ROOT, package, run, tools_path


LIBRARY = ROOT / 'collectors/sas94/discovery_sas94.sh'


def test_flat_binary_directory_does_not_consume_one_clock_process_per_ignored_file(tmp_path):
    config = tmp_path / 'Synthetic Level'
    library = config / 'CustomEngine/lib'
    library.mkdir(parents=True)
    for number in range(1600):
        suffix = ('jar', 'CLASS', 'js', 'PNG')[number % 4]
        (library / f'asset-{number:04d}.{suffix}').write_bytes(b'not configuration')
    expected = put(config, 'CustomEngine/lib/zz_runtime.properties', 'hostname=runtime.fixture.example\n')
    tools = tools_path(tmp_path)
    calls = tmp_path / 'date-calls'
    real_date = shutil.which('date')
    (tools / 'date').unlink()
    (tools / 'date').write_text('#!/bin/sh\nprintf "x\\n" >> ' + shlex.quote(str(calls))
                              + '\nexec ' + shlex.quote(real_date) + ' "$@"\n')
    (tools / 'date').chmod(0o700)
    result, output = run(tmp_path, '--offline', '--config-root', config,
                         '--scan-seconds', '5', '--max-files', '30', tools=tools, timeout=40)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = records(directory / 'evidence/files.jsonl')
    assert any(row['path'] == str(expected) and row['status'] == 'completed' for row in inventory)
    assert not any(row['path'].endswith(('.jar', '.CLASS', '.js', '.PNG')) for row in inventory)
    assert 'runtime.fixture.example' in json.dumps(bundle)
    assert not any(row.get('detail') in {'active_scan_time_limit', 'entry_limit'}
                   for row in records(directory / 'validation/events.jsonl'))
    assert len(calls.read_text().splitlines()) < 250


def test_clock_limit_still_stops_directory_before_configuration_read(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    put(root, 'sasv9.cfg', '-MEMSIZE 5G\n')
    private = tmp_path / 'private'
    private.mkdir()
    script = '. ' + shlex.quote(str(LIBRARY)) + '\n' + '''
event() { printf '%s|%s|%s|%s\\n' "$1" "$2" "$3" "$4"; }
readable_dir() { [ -d "$1" ]; }
date() { printf '12\\n'; }
dscan_start=10 dscan_spent=0 SCAN_SECONDS=2 dscan_id=7 dscan_offset=0
'''
    script += 'S94_PRIVATE=' + shlex.quote(str(private)) + '\n'
    script += 'dscan_root=' + shlex.quote(str(root)) + '\ndscan_dir=$dscan_root\n'
    script += 'discovery_scan_directory\n'
    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, check=True)
    assert result.stdout.strip() == f'component_discovery|partial|active_scan_time_limit|{root}'
    assert (private / 'discovery-timeout-7').is_file()
    assert not (private / 'discovery-observations').exists()


def test_case_cache_does_not_hide_replaced_symlink(tmp_path):
    config = tmp_path / 'Synthetic Level'
    target = put(config, 'Current/sasv9.cfg', '-MEMSIZE 5G\n')
    outside = put(tmp_path, 'outside/sasv9.cfg', '-MEMSIZE 99G\n')
    # Replacing an already classified pathname must still fail the live safety
    # check; caching a lowercase string must never cache filesystem authority.
    collector = (ROOT / 'collectors/sas94/collect_sas94.sh').read_text()
    helpers = collector[collector.index('clean_text() {'):collector.index('readable_dir() {')]
    script = '. ' + shlex.quote(str(LIBRARY)) + '\n' + helpers
    script += '\nNL="\n"\nTAB="\t"\n'
    script += 'path=' + shlex.quote(str(target)) + '\n'
    script += 'report_file_allowed "$path" || exit 3\nabsolute_safe "$path" || exit 4\n'
    script += 'rm "$path"\nln -s ' + shlex.quote(str(outside)) + ' "$path"\n'
    script += 'report_file_allowed "$path" || exit 5\n'
    script += 'if absolute_safe "$path"; then exit 6; fi\nprintf "symlink rejected\\n"\n'
    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, check=True)
    assert result.stdout.strip() == 'symlink rejected'
    assert outside.read_text() == '-MEMSIZE 99G\n'


def test_inherited_cache_values_cannot_turn_credentials_into_configuration():
    script = '. ' + shlex.quote(str(LIBRARY)) + '\n'
    script += 'if report_file_allowed /fixture/credentials.properties; then exit 9; fi\n'
    script += 'printf "credential store rejected\\n"\n'
    environment = dict(os.environ, DISCOVERY_LOWER_INPUT='/fixture/credentials.properties',
                       DISCOVERY_LOWER_VALUE='/fixture/runtime.properties',
                       DISCOVERY_CATALOG_DIRECTORY='/untrusted/catalog')
    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True,
                            env=environment, check=True)
    assert result.stdout.strip() == 'credential store rejected'

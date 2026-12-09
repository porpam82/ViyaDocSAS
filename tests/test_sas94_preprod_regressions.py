"""Regressions from the December Pre-Production collection; no live SAS/PM."""
import copy
import json
import shlex

import pytest

from app.platforms.sas94 import raw_sas_results, shell_collection
from tests.test_sas94_raw_sas_results import query_group, replace_member, package_data
from tests.test_sas94_shell_package import digest, directory
from tests.test_sas94_raw_capture import raw_helper
from tests.test_sas94_original_export import SOURCE, records, result_directory
from tests.test_sas94_shell_entry import run, tools_path, make_fake_sas


def batch_log(data, entries, raw):
    name = 'gerados/sas-metadata/batch.log'
    entry = copy.deepcopy(next(iter(entries.values())))
    entry.update(path=name, parser='none', bytes=len(raw), sha256=digest(raw))
    entry['source'].update(output_file=entry['source']['cwd'] + '/batch.log', sha256=digest(raw))
    data[name], entries[name] = raw, entry
    return entry


@pytest.mark.parametrize('message', [b'ERROR: Invalid PRX expression.\n', b'  ERROR 22-322: Syntax error.\n'])
def test_zero_exit_with_batch_errors_is_partial_through_verified_import(tmp_path, message):
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    batch_log(data, entries, message + b'PRIVATE_LOG_SENTINEL\n')
    collected, provenance = shell_collection.read_shell_collection(
        directory(tmp_path / 'package', package_data(data, entries)))
    assert provenance['integrity_verified']
    parsed = [f for f in collected['facts'] if f.get('validation', {}).get('query_validation')]
    assert parsed and all(f['validation']['query_validation'] == 'partial' for f in parsed)
    endpoints = [f for f in parsed if f['key'] == 'inventory.shell_endpoints']
    assert endpoints and not any(f['value']['query_completed'] for f in endpoints)
    assert any(e.get('detail') == 'sas_batch_log_contains_errors' for e in collected['events'])
    assert 'PRIVATE_LOG_SENTINEL' not in json.dumps(collected)


@pytest.mark.parametrize('mismatch', ['command', 'host', 'cwd', 'collected_utc', 'hash', 'missing_index'])
def test_batch_errors_from_another_or_unverified_invocation_do_not_taint_query(tmp_path, mismatch):
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    log = batch_log(data, entries, b'ERROR: Another execution.\n')
    if mismatch == 'host':
        log['host'] = 'other.example'
    elif mismatch == 'hash':
        log['sha256'] = '0' * 64
    elif mismatch == 'missing_index':
        del entries[log['path']]
    else:
        log['source'][mismatch] = 'other'
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    assert facts and all(f['validation']['query_validation'] == 'completed' for f in facts)
    assert all(e['status'] == 'completed' for e in events)


def test_metadata_expansion_beyond_16_mib_is_retained_in_normal_import(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    name = next(n for n in data if n.endswith('/metadata-attributes.csv'))
    # Small raw CSV expands past the former 16 MiB subprocess output bound.
    count = 34000
    prefix = '2026-11-02T03:04:05,query.fixture.example,Synthetic SAS query,'
    rows = ''.join(prefix + f'Property,A.Property{i},Name,property-{i},0,ok\n' for i in range(count))
    replace_member(data, entries, 'metadata-attributes.csv', data[name] + rows.encode())
    collected, _ = shell_collection.read_shell_collection(
        directory(tmp_path / 'package', package_data(data, entries)))
    metadata = [f for f in collected['facts'] if f['key'] == 'sas.metadata']
    assert len(metadata) >= count
    assert len(json.dumps(metadata).encode()) > 16 * 1024 * 1024
    assert not any(e.get('probe', '').endswith('_parser') and e['status'] == 'partial'
                   for e in collected['events'])


def test_metadata_source_contract_avoids_m9_regex_and_boolean_option_errors():
    metadata = (SOURCE / 'Collect-SAS94-Metadata.sas').read_text()
    assert "prxmatch('/^[@].*[@]$/',value)" in metadata
    assert 'max_per_type' not in metadata
    assert 'max_objects=20000;' in metadata
    assert 'do object_index=1 to available;' in metadata
    assert "call symputx('_s94m_data_error',1,'L');" in metadata
    assert "if input(symget('_s94m_data_error'),best32.) then return_code=max(8,return_code);" in metadata
    for phase in ('Metadata', 'Runtime'):
        assert ',keyword)' not in (SOURCE / ('Collect-SAS94-' + phase + '.sas')).read_text()


def test_metadata_connections_beyond_5000_objects_remain_available(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    name = next(n for n in data if n.endswith('/metadata-objects.csv'))
    header, body = data[name].split(b'\n', 1)
    prefix = '2026-11-02T03:04:05,query.fixture.example,Synthetic SAS query,'
    objects = ''.join(prefix + f'Property,A.Early{i}\n' for i in range(6000)).encode()
    replace_member(data, entries, 'metadata-objects.csv', header + b'\n' + objects + body)
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    assert any(f['key'] == 'sas.endpoints' for f in facts)
    assert any(f['key'] == 'sas.components' and f['value']['uri'] == 'A.Component' for f in facts)
    assert all(e['status'] == 'completed' for e in events)


@pytest.mark.parametrize('mode', ['original', 'extracts'])
def test_collector_marks_zero_exit_sas_errors_partial_without_echoing_log(tmp_path, mode):
    tools = tools_path(tmp_path)
    fake, _ = make_fake_sas(tmp_path, mode='clean_success')
    before, after = fake.read_text().rsplit('exit 0', 1)
    fake.write_text(before + 'printf "ERROR: PRIVATE_BATCH_SENTINEL\\n" >> "$log"\nexit 0' + after)
    result, destination = run(tmp_path, '--roles', 'workspace', '--sas-executable', fake,
        '--file-content', mode, tools=tools, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    output = result_directory(destination)
    validations = [e for e in records(output / 'validation/events.jsonl')
                   if e.get('probe') == 'sas_runtime_validation']
    assert validations and all(e['status'] in {'partial', 'failed'} for e in validations)
    assert any(e['outcome'] == 'FAILED' and e['detail'] == 'sas_batch_log_contains_errors' for e in validations)
    assert any(e['detail'] == 'sas_batch_log_contains_errors' for e in validations)
    reports = ''.join(p.read_text() for p in (output / 'reports').glob('*.txt'))
    assert 'PRIVATE_BATCH_SENTINEL' not in reports + result.stdout + result.stderr


def test_discovery_keeps_late_processes_and_good_units_after_a_failed_unit(tmp_path):
    config = tmp_path / 'pm/conf'
    config.mkdir(parents=True)
    (config / 'js.conf').write_text('JS_PORT=1966\n')
    actions = 'PM_ROOT=' + shlex.quote(str(config)) + '\n' + r'''
OFFLINE=no COMMAND_TIMEOUT=1
readable_executable() { [ -f "$1" ] && [ -r "$1" ] && [ -x "$1" ]; }
discovery_signal() { printf '%s\n' "$*" >> "$S94_PRIVATE/signals"; }
discovery_unlocated() { printf '%s\n' "$*" >> "$S94_PRIVATE/unlocated"; }
run_bounded() {
  probe=$1
  CMD_OUT=$S94_PRIVATE/command.out CMD_STATE=completed CMD_RC=0
  : > "$CMD_OUT"
  case $probe in
    discovery_processes)
      awk 'BEGIN {for(i=1;i<=600;i++) print 900000+i,"1 root unrelated"; print "999998 1 sas jfd";print "999997 1 sas sas"}' > "$CMD_OUT";;
    discovery_service_units)
      awk 'BEGIN {print "autovt@.service enabled";print "sas-vanished.service enabled";for(i=1;i<=300;i++)printf "sas-%04d.service enabled\n",i}' > "$CMD_OUT";;
    discovery_service_properties)
      shift 4
      for unit do
        case $unit in
          autovt@.service) printf template-was-queried >> "$S94_PRIVATE/errors"; CMD_STATE=failed; CMD_RC=1;;
          sas-vanished.service) CMD_STATE=failed; CMD_RC=1;;
          *.service) printf 'Id=%s\nActiveState=active\nWorkingDirectory=%s\n\n' "$unit" "$PM_ROOT" >> "$CMD_OUT";;
        esac
      done;;
    discovery_process_executable) printf unreadable-process-was-queried >> "$S94_PRIVATE/errors";;
  esac
}
discovery_runtime
'''
    _, private, completed = raw_helper(tmp_path, actions, discovery=True)
    assert not completed.stderr
    assert not (private / 'errors').exists()
    assert len((private / 'discovery-pids').read_text().splitlines()) == 602
    assert (private / 'discovery-pids').read_text().splitlines()[:2] == ['999998\tjfd', '999997\tsas']
    assert 'process sas 999997 observed' in (private / 'unlocated').read_text()
    signals = (private / 'signals').read_text()
    assert 'process_manager process pid=999998;name=jfd' in signals
    assert signals.count('unit=sas-') == 300
    assert 'unit=sas-0300.service' in signals


@pytest.mark.parametrize('offline,advertises_status', [(False, True), (False, False), (True, True)])
def test_pm_sibling_configuration_and_read_only_queries(tmp_path, offline, advertises_status):
    tools = tools_path(tmp_path, optional=('sha256sum', 'cmp'))
    grid = tmp_path / 'pss/lsf/conf'
    pm = tmp_path / 'pss/pm'
    grid.mkdir(parents=True)
    (grid / 'lsf.conf').write_text('LSF_CLUSTER_NAME=fixture\n')
    (pm / 'conf').mkdir(parents=True)
    (pm / 'bin').mkdir()
    config = pm / 'conf/js.conf'
    config.write_text('JS_PORT=1966\nJS_SERVER=grid.fixture.example\nJS_ADMINS=sas\n')
    trace = tmp_path / 'pm-invocations'
    jadmin = pm / 'bin/jadmin'
    jadmin.write_text('#!/bin/sh\n' + 'printf "%s|%s\\n" "$*" "$JS_ENVDIR" >> ' + shlex.quote(str(trace)) + '\n' +
                     'case "$*" in\n-V) echo "IBM Spectrum LSF Process Manager 10.1";;\n' +
                     '-h) echo "Usage: jadmin ' + ('showstatus' if advertises_status else '-V') + '"; exit 1;;\n' +
                     'showstatus) echo "Process Manager is running";;\n*) exit 91;;\nesac\n')
    jadmin.chmod(0o700)
    result, destination = run(tmp_path, '--roles', 'grid', '--grid-config', grid,
        '--skip-sas', '--file-content', 'original', *(['--offline'] if offline else []), tools=tools, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    output = result_directory(destination)
    indexed = records(output / 'evidence/original-files.jsonl')
    assert any(row['source'].get('file') == str(config) and row['parser'] == 'grid' for row in indexed)
    collected, _ = shell_collection.read_shell_collection(output)
    assert any(f['key'] == 'sas.components' and f['value']['type'] == 'process_manager' for f in collected['facts'])
    assert any(f['key'] == 'inventory.grid_observations' and f['value'].get('key') == 'JS_PORT' for f in collected['facts'])
    if offline:
        assert not trace.exists()
    else:
        argv = ['-V', '-h'] + (['showstatus'] if advertises_status else [])
        assert trace.read_text().splitlines() == [arg + '|' + str(config.parent) for arg in argv]
        assert any(f['key'] == 'inventory.grid_observations' and f['value'].get('probe') == 'pm_version' for f in collected['facts'])
        assert any(f['key'] == 'inventory.grid_observations' and f['value'].get('probe') == 'pm_status' for f in collected['facts']) == advertises_status

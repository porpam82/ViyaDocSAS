"""The collector preserves bytes; report interpretation runs on the workstation."""
import json
import os
from pathlib import Path
import select
import shlex
import subprocess
import sys

import pytest

from app.platforms.sas94.shell_collection import read_shell_collection
from tests.test_sas94_original_export import SOURCE, helper_script, records, result_directory
from tests.test_sas94_registry_refresh import installed_home, collect as registry_collect
from tests.test_sas94_shell_entry import SCRIPT, make_fake_sas, run, tools_path


def raw_helper(tmp_path, actions, *, system=False, discovery=False):
    private, output = tmp_path / 'private', tmp_path / 'output'
    private.mkdir(mode=0o700)
    (output / 'evidence').mkdir(parents=True, mode=0o700)
    (output / 'evidence/original-files.jsonl').write_bytes(b'')
    for name in ['original-directories', 'seen']:
        (private / name).write_bytes(b'')
    main = SCRIPT.read_text()
    assignments = dict(OUT=str(output), S94_PRIVATE=str(private), JSON_AWK=str(SOURCE / 'sas94_json.awk'),
        FILE_CONTENT='original', HASH_TOOL='sha256sum', FACT_HOST='fixture.example',
        STARTED='2026-11-16T00:00:00Z', MAX_FILE_BYTES='8388608', MAX_TOTAL_BYTES='67108864',
        ORIGINAL_COUNT='0', ORIGINAL_BYTES='0', ORIGINAL_INDEX_BYTES='0', ORIGINAL_DIR_COUNT='0',
        TOTAL_BYTES='0', TICKS='100', SLEEP_STEP='0.01')
    script = '\n'.join(f'{key}={shlex.quote(value)}' for key, value in assignments.items()) + '\n'
    script += helper_script() + '\n'
    script += main[main.index('registry_quote() {'):main.index('registry_result() {')]
    script += main[main.index('capture_command_outputs() {'):main.index('system_parse() {')]
    if system:
        script += 'inventory() { printf "%s\\n" "$*" >> "$S94_PRIVATE/inventory"; }\n'
        script += main[main.index('system_parse() {'):main.index('collect_linux() {')]
    if discovery:
        script = script.replace('run_bounded() {', 'capturing_run_bounded() {')
        library = (SOURCE / 'discovery_sas94.sh').read_text()
        script += library[library.index('discovery_runtime() {'):library.index('discovery_lookup_file() {')]
        script += '''
discovery_path_in_roots() { return 1; }
discovery_add_root() { :; }
discovery_signal() { :; }
discovery_unlocated() { :; }
run_bounded() {
  case $1 in
    discovery_process_executable|discovery_process_arguments) capturing_run_bounded "$@";;
    discovery_processes)
      CMD_OUT=$S94_PRIVATE/command.out CMD_STATE=completed CMD_RC=0
      printf '%s 1 fixture sas\\n' "$RAW_PID" > "$CMD_OUT";;
    *) CMD_OUT=$S94_PRIVATE/command.out CMD_STATE=not_available CMD_RC=127; : > "$CMD_OUT";;
  esac
}
'''
    script += '\n' + actions + '\n'
    completed = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, timeout=30)
    assert completed.returncode == 0, completed.stderr
    return output, private, completed


def render_raw(output):
    (output / 'reports').mkdir(exist_ok=True)
    (output / 'collection.json').write_text(json.dumps(dict(file_content='original')) + '\n')
    files = [output / 'collection.json', output / 'evidence/original-files.jsonl']
    result = subprocess.run(['awk', '-f', str(SOURCE / 'render_sas94_report.awk'), *map(str, files)],
        env={**os.environ, 'LC_ALL': 'C', 'S94_REPORT_DIR': str(output / 'reports'),
             'S94_COLLECTION_DIR': str(output)}, text=True, capture_output=True, check=True)
    return result.stdout


def test_command_streams_preserve_argv_cwd_bytes_failure_empty_missing_and_no_stale_metadata(tmp_path):
    program = tmp_path / "capture 'fixture"
    program.write_text('#!/bin/sh\nprintf "raw\\000stdout\\r\\n"\nprintf "RAW_STDERR_SENTINEL\\n" >&2\nexit 7\n')
    program.chmod(0o700)
    cwd = tmp_path / "cwd with ' quote"
    cwd.mkdir()
    arguments = [str(program), "O'Brien", '$(never-executed)', 'a b', '']
    actions = '\n'.join([
        'COMMAND_CWD=' + shlex.quote(str(cwd)),
        'run_bounded fixture 3 ' + ' '.join(map(shlex.quote, arguments)),
        'COMMAND_CWD=',
        'run_bounded empty 3 /bin/true',
        'run_bounded missing 3 absent-sas94-fixture-command',
    ])
    output, private, completed = raw_helper(tmp_path, actions)
    indexed = records(output / 'evidence/original-files.jsonl')
    assert len(indexed) == 6
    first, err, empty, emptyerr, missing, missingerr = indexed
    assert shlex.split(first['source']['command'][0]) == arguments
    assert first['source']['cwd'] == str(cwd)
    assert first['status'] == 'failed' and first['exit_code'] == 7
    assert (output / first['path']).read_bytes() == b'raw\x00stdout\r\n'
    assert (output / err['path']).read_bytes() == b'RAW_STDERR_SENTINEL\n'
    assert empty['source']['cwd'] == str(private)
    assert empty['status'] == 'completed' and empty['exit_code'] == 0
    assert missing['status'] == 'not_available' and missing['exit_code'] == 127
    for row in [empty, emptyerr, missing, missingerr]:
        assert row['bytes'] == 0 and (output / row['path']).read_bytes() == b''
        assert 'output_file' not in row['source']
    original = {row['path']: (output / row['path']).read_bytes() for row in indexed}
    main = render_raw(output)
    view = (output / 'reports/COMANDOS.txt').read_text()
    assert 'Comandos registados: 3' in main
    assert first['source']['command'][0] in view and str(cwd) in view
    assert 'Código de saída: 7' in view and 'Código de saída: 127' in view
    assert all(row['path'] in view for row in indexed)
    assert 'RAW_STDERR_SENTINEL' not in main + view + completed.stdout + completed.stderr
    render_raw(output)
    assert view == (output / 'reports/COMANDOS.txt').read_text()
    assert original == {path: (output / path).read_bytes() for path in original}


@pytest.mark.parametrize('command_length', [6306, 8192])
def test_long_failed_command_keeps_both_streams_and_imports_with_exact_argv(tmp_path, command_length):
    from tests.test_sas94_shell_package import directory, payloads, seal

    program = tmp_path / 'long-command'
    program.write_text('#!/bin/sh\nprintf "long stdout\\n"\nprintf "long stderr\\n" >&2\nexit 1\n')
    program.chmod(0o700)
    quoted_program = "'" + str(program).replace("'", "'\\''") + "'"
    argument = 'x' * (command_length - len(quoted_program) - 3)
    output, _, _ = raw_helper(tmp_path,
        'run_bounded long_fixture 3 ' + shlex.quote(str(program)) + ' ' + shlex.quote(argument))
    indexed = records(output / 'evidence/original-files.jsonl')
    assert len(indexed) == 2
    for row in indexed:
        assert len(row['source']['command'][0]) == command_length
        assert shlex.split(row['source']['command'][0]) == [str(program), argument]
        assert row['status'] == 'failed' and row['exit_code'] == 1
    assert (output / indexed[0]['path']).read_bytes() == b'long stdout\n'
    assert (output / indexed[1]['path']).read_bytes() == b'long stderr\n'
    render_raw(output)
    assert indexed[0]['source']['command'][0] in (output / 'reports/COMANDOS.txt').read_text()
    data = payloads(host='fixture.example', facts=[], inventory=[])
    for file in output.rglob('*'):
        if file.is_file() and (file.is_relative_to(output / 'gerados') or file.name == 'original-files.jsonl'):
            data[file.relative_to(output).as_posix()] = file.read_bytes()
    imported = directory(tmp_path / 'imported', seal(data))
    _, provenance = read_shell_collection(imported)
    assert provenance['verification']['verified']
    assert (imported / indexed[0]['path']).read_bytes() == b'long stdout\n'


def test_command_beyond_application_text_limit_is_explicitly_not_exported(tmp_path):
    argument = 'x' * 8193
    output, private, _ = raw_helper(tmp_path,
        'if clean_text ' + shlex.quote(argument[:4097]) + '; then exit 8; fi\n'
        'run_bounded too_long 3 /bin/true ' + shlex.quote(argument))
    assert not records(output / 'evidence/original-files.jsonl')
    events = (private / 'events').read_text()
    assert events.count('command_source_text_limit_8192') == 2
    assert events.count('command_output_not_exported') == 2
    assert not (output / 'gerados').exists()


def test_proc_system_file_uses_actual_bytes_when_stat_reports_zero(tmp_path):
    source = Path('/proc/sys/kernel/ostype')
    if not source.exists():
        pytest.skip('Linux procfs required')
    assert source.stat().st_size == 0
    output, private, _ = raw_helper(tmp_path,
        'system_file os system /proc/sys/kernel/ostype\nsystem_file os system /proc/sys/kernel/ostype', system=True)
    row, = records(output / 'evidence/original-files.jsonl')
    assert row['parser'] == 'system:os'
    assert row['path'] == 'ficheiros/proc/sys/kernel/ostype'
    assert row['bytes'] > 0 and (output / row['path']).read_bytes() == source.read_bytes()
    assert 'original_copy_complete_parse_in_application' in (private / 'inventory').read_text()


def test_unexpected_password_field_does_not_leave_private_capture(tmp_path):
    account = tmp_path / 'account'
    account.write_text('user:PRIVATE_HASH:100:100::/:/bin/sh\n')
    output, private, _ = raw_helper(tmp_path, 'run_bounded os_account 2 cat ' + shlex.quote(str(account)))
    assert not any(b'PRIVATE_HASH' in p.read_bytes() for p in output.rglob('*') if p.is_file())
    assert 'confidentiality_screen_failed' in (private / 'events').read_text()
    assert not list(output.rglob('stdout.txt'))


def test_process_arguments_stay_private_while_discovery_control_is_bounded(tmp_path):
    # A real /proc cmdline exceeds the private 64 KiB control-reader limit.
    process = subprocess.Popen([sys.executable, '-c',
        'import time; print("ready", flush=True); time.sleep(30)', 'x' * 70000], stdout=subprocess.PIPE)
    try:
        assert select.select([process.stdout], [], [], 5)[0]
        assert process.stdout.readline() == b'ready\n'
        source = Path(f'/proc/{process.pid}/cmdline')
        expected = source.read_bytes()
        assert len(expected) > 65536 and b'\x00' in expected
        output, private, _ = raw_helper(tmp_path,
            f'RAW_PID={process.pid}\nOFFLINE=no COMMAND_TIMEOUT=3\ndiscovery_runtime', discovery=True)
        assert not any(row.get('probe') == 'discovery_process_arguments'
                       for row in records(output / 'evidence/original-files.jsonl'))
        assert (private / 'discovery-argv').read_bytes() == expected[:65536]
    finally:
        process.terminate()
        process.wait(timeout=5)
        process.stdout.close()


@pytest.mark.parametrize('exit_code', [0, 8])
def test_sas_all_results_and_diagnostics_are_raw_even_on_failure(tmp_path, exit_code):
    executable, trace = make_fake_sas(tmp_path, mode='clean_success')
    text = executable.read_text()
    text = text.rsplit('exit 0', 1)[0] + '\n'.join([
        'cp -R "$output/$phase-fixture" "$output/$phase-second"',
        ': > "$output/$phase-second/$phase-status.csv"',
        'printf "RAW_SAS_STDOUT_SENTINEL_%s\\n" "$phase"',
        'printf "RAW_SAS_STDERR_SENTINEL_%s\\n" "$phase" >&2',
        f'exit {exit_code}\n',
    ])
    executable.write_text(text)
    config = tmp_path / 'config/Lev1/SASMeta/MetadataServer'
    config.mkdir(parents=True)
    (config / 'metaparms.sas').write_text("options metaserver='fixture.example' metaport=8561 "
        "metauser='sasadm@saspw' metapass='RAW_CREDENTIAL_FILE_SENTINEL' metarepository='Foundation';\n")
    tools = tools_path(tmp_path, optional=('sha256sum',))
    completed, destination = run(tmp_path, '--roles', '1,2', '--config-root', config.parents[1],
        '--sas-executable', executable, '--file-content', 'original', tools=tools, timeout=90)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    output = result_directory(destination)
    indexed = records(output / 'evidence/original-files.jsonl')
    assert trace.joinpath('invocations.txt').read_text().splitlines() == ['runtime', 'metadata']
    for phase in ['runtime', 'metadata']:
        rows = [row for row in indexed if row['parser'] == 'sas:' + phase]
        source_files = list((tmp_path / 'sas-fixtures' / phase).iterdir())
        assert len(rows) == len(source_files) * 2
        for row in rows:
            assert row['status'] == ('completed' if exit_code == 0 else 'failed')
            assert row['exit_code'] == exit_code
            assert row['source']['output_file'].endswith('/' + Path(row['path']).name)
            assert Path(row['source']['cwd']).name == phase
            expected = (tmp_path / 'sas-fixtures' / phase / Path(row['path']).name).read_bytes()
            if '/resultado-0002/' in row['path'] and row['path'].endswith('-status.csv'):
                expected = b''
            assert (output / row['path']).read_bytes() == expected
        for name in ['stdout.txt', 'stderr.txt', 'batch.log']:
            assert (output / f'gerados/sas-{phase}/{name}').exists()
        for stream in ['stdout', 'stderr']:
            relative = f'gerados/sas-{phase}/{stream}.txt'
            assert (output / relative).read_bytes() == f'RAW_SAS_{stream.upper()}_SENTINEL_{phase}\n'.encode()
            row = next(row for row in indexed if row['path'] == relative)
            assert 'output_file' not in row['source']
    all_facts = [row for file in output.glob('collection/*/*.jsonl') for row in records(file)]
    assert not any(row.get('key', '').startswith(('sas.runtime.', 'sas.metadata.')) for row in all_facts)
    events = records(output / 'validation/events.jsonl')
    assert not any(row['probe'] in ['sas_runtime_validation', 'sas_metadata_validation'] for row in events)
    assert not any(Path(row['path']).name in ['driver.sas', 'query.sas', 'connection.secret'] for row in indexed)
    assert not any('metaparms.sas' in row['path'] for row in indexed)
    reports = '\n'.join(file.read_text() for file in output.glob('reports/*.txt'))
    assert 'RAW_SAS_STDOUT_SENTINEL' not in reports
    assert 'RAW_SAS_STDERR_SENTINEL' not in reports
    assert 'RAW_CREDENTIAL_FILE_SENTINEL' not in reports + completed.stdout + completed.stderr
    assert 'analisados e validados na aplicação' in reports
    parsed, provenance = read_shell_collection(output)
    assert provenance['verification']['verified']


def test_failed_registry_keeps_txt_and_empty_html_with_failure_metadata(tmp_path):
    fixture = installed_home(tmp_path)
    fixture['java'].write_text(fixture['java'].read_text() + '\n: > "$output/DeploymentRegistry.html"\nexit 7\n')
    completed, destination = registry_collect(tmp_path, fixture, content='original')
    assert completed.returncode == 0, completed.stdout + completed.stderr
    output = result_directory(destination)
    indexed = records(output / 'evidence/original-files.jsonl')
    rows = [row for row in indexed if row['path'].startswith('gerados/registry-')]
    assert len(rows) == 4
    assert all(row['status'] == 'failed' and row['exit_code'] == 7 for row in rows)
    for row in rows:
        expected = b'' if row['path'].endswith('.html') else fixture[
            'history_text' if '-all/' in row['path'] else 'current_text'].encode()
        assert (output / row['path']).read_bytes() == expected
    _, provenance = read_shell_collection(output)
    assert provenance['verification']['verified']


def test_discovery_preserves_original_enumerated_names_and_control_inputs(tmp_path):
    config = tmp_path / 'config/Lev1/SASApp'
    config.mkdir(parents=True)
    path = config / 'sasv9.cfg'
    path.write_text('-MEMSIZE 4G\n')
    excluded = config / 'library.jar'
    excluded.write_bytes(b'NOT_COLLECTED')
    tools = tools_path(tmp_path, optional=('sha256sum',))
    completed, destination = run(tmp_path, '--offline', '--config-root', config.parents[0],
        '--file-content', 'original', tools=tools)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    output = result_directory(destination)
    indexed = records(output / 'evidence/original-files.jsonl')
    discovery = {row['path'] for row in indexed if row['path'].startswith('gerados/descoberta/')}
    assert discovery == {'gerados/descoberta/' + name for name in [
        'observations.tsv', 'roots.tsv', 'outcomes.tsv', 'endpoints.tsv', 'plan.tsv', 'entries.nul']}
    entries = (output / 'gerados/descoberta/entries.nul').read_bytes().split(b'\x00')
    assert str(path).encode() in entries and str(excluded).encode() in entries
    assert not (output / ('ficheiros' + str(excluded))).exists()
    assert str(path) in (output / 'gerados/descoberta/observations.tsv').read_text()
    _, provenance = read_shell_collection(output)
    assert provenance['verification']['verified']

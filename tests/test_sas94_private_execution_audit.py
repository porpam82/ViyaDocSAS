"""Exercise private JVM execution and secret-safe command evidence with fake tools."""
from datetime import datetime
import hashlib
import json
import shlex

import pytest

from tests.test_sas94_original_export import records
from tests.test_sas94_raw_capture import raw_helper
from tests.test_sas94_registry_refresh import (
    assert_source_unchanged, collect, collected_rows, installed_home,
)
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('behavior,exit_code', [('success', 0), ('fail', 7), ('timeout', 124)])
def test_registry_auxiliary_writes_are_isolated_and_extracts_audit_imports(tmp_path, behavior, exit_code):
    fixture = installed_home(tmp_path, behavior=behavior)
    before = {key: fixture[key].read_bytes() for key in ('java', 'jar', 'registry', 'stale')}
    result, destination = collect(tmp_path, fixture)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = collected_rows(destination)
    assert bundle['package_verification']['verified']
    audit_file = directory / 'reports/command-audit.json'
    audit = json.loads(audit_file.read_text())
    assert audit['schema'] == 'sas94-command-audit-v1'
    commands = {row['probe']: row for row in audit['commands']}
    for scope in ('current', 'all'):
        argv = fixture['trace'].joinpath(scope + '.argv').read_text().splitlines()
        private_output = argv[argv.index('-out') + 1]
        assert '-Djava.io.tmpdir=' + private_output in argv
        assert '-Duser.home=' + private_output in argv
        assert '-XX:-UsePerfData' in argv
        assert '-XX:ErrorFile=' + private_output + '/hs_err_pid%p.log' in argv
        assert argv.index('-XX:-UsePerfData') < argv.index('-jar')
        row = commands['viewregistry_' + scope + '_command']
        assert row['command_status'] == 'recorded'
        actual = shlex.split(row['command'])
        assert actual[actual.index(str(fixture['java'])) + 1:] == argv
        assert 'HOME=' + str(tmp_path) in actual
        assert row['cwd'] == str(fixture['home'] / 'deploymntreg')
        assert row['exit_code'] == exit_code
        assert row['status'] == {0: 'completed', 7: 'failed', 124: 'partial'}[exit_code]
        started = datetime.fromisoformat(row['started_utc'])
        finished = datetime.fromisoformat(row['finished_utc'])
        assert row['elapsed_seconds'] == (finished - started).total_seconds()
        assert row['elapsed_seconds'] >= 0
        assert row['timeout_seconds'] == 1
    assert_source_unchanged(fixture, before)
    assert audit_file.stat().st_mode & 0o777 == 0o600
    assert any(row['path'] == 'reports/command-audit.json'
               for row in records(directory / 'manifest/files.jsonl'))


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_audit_preserves_quoted_argv_cwd_failures_and_missing_command_without_streams(tmp_path, content):
    program = tmp_path / "audit ' program"
    program.write_text('#!/bin/sh\nprintf "PRIVATE_STDOUT_SENTINEL"\n'
                       'printf "PRIVATE_STDERR_SENTINEL" >&2\nexit 7\n')
    program.chmod(0o700)
    cwd = tmp_path / "working ' directory"
    cwd.mkdir()
    arguments = [str(program), "O'Brien", '$(never-executed)', 'a b', '']
    actions = '\n'.join([
        'FILE_CONTENT=' + content,
        'COMMAND_CWD=' + shlex.quote(str(cwd)),
        'run_bounded fixture 3 ' + ' '.join(map(shlex.quote, arguments)),
        'COMMAND_CWD=',
        'run_bounded empty 3 /bin/true',
        'run_bounded missing 3 absent-sas94-audit-fixture-command',
    ])
    output, private, _ = raw_helper(tmp_path, actions)
    audit_text = (private / 'command-audit.jsonl').read_text()
    failed, empty, missing = [json.loads(line) for line in audit_text.splitlines()]
    assert shlex.split(failed['command']) == arguments
    assert failed['cwd'] == str(cwd)
    assert failed['status'] == 'failed' and failed['exit_code'] == 7
    assert failed['stdout_bytes'] == len('PRIVATE_STDOUT_SENTINEL')
    assert failed['stderr_bytes'] == len('PRIVATE_STDERR_SENTINEL')
    assert empty['cwd'] == str(private)
    assert empty['status'] == 'completed' and empty['exit_code'] == 0
    assert missing['status'] == 'not_available' and missing['exit_code'] == 127
    assert 'PRIVATE_STDOUT_SENTINEL' not in audit_text
    assert 'PRIVATE_STDERR_SENTINEL' not in audit_text
    if content == 'extracts':
        assert not records(output / 'evidence/original-files.jsonl')


@pytest.mark.parametrize('secret', ['AUDIT_PRIVATE_SYNTHETIC_91', "AUDIT_PRIVATE_91'QUOTED"])
def test_audit_omits_sensitive_command_and_loaded_secret_in_paths(tmp_path, secret):
    secret_file = tmp_path / 'test-secret'
    secret_file.write_text(secret + '\n')
    cwd = tmp_path / secret
    cwd.mkdir()
    actions = '\n'.join([
        'FILE_CONTENT=extracts',
        'S94_SECRET_FILE=' + shlex.quote(str(secret_file)) + '; export S94_SECRET_FILE',
        'COMMAND_CWD=' + shlex.quote(str(cwd)),
        'run_bounded secret 3 /bin/true ' + shlex.quote(secret),
        'COMMAND_CWD=',
        'run_bounded pattern 3 /bin/true ' + shlex.quote('password=UNRELATED_PRIVATE_92'),
        'run_bounded flag 3 /bin/true --password UNRELATED_PRIVATE_93',
    ])
    _, private, _ = raw_helper(tmp_path, actions)
    audit_text = (private / 'command-audit.jsonl').read_text()
    loaded, pattern, flag = [json.loads(line) for line in audit_text.splitlines()]
    assert loaded['cwd'] is None
    for row in (loaded, pattern, flag):
        assert row['command'] is None
        assert row['command_status'] == 'omitted_sensitive_or_invalid'
        assert row['exit_code'] == 0 and row['status'] == 'completed'
    assert secret not in audit_text
    assert 'UNRELATED_PRIVATE_92' not in audit_text
    assert 'UNRELATED_PRIVATE_93' not in audit_text


def test_audit_budget_records_omission_without_affecting_command_result(tmp_path):
    actions = '\n'.join([
        'FILE_CONTENT=extracts',
        'run_bounded accepted 3 /bin/true',
        'printf "16777215\\n" > "$S94_PRIVATE/command-audit-bytes"',
        'run_bounded omitted 3 /bin/true',
        '[ "$CMD_RC" = 0 ] && [ "$CMD_STATE" = completed ] || exit 9',
    ])
    _, private, _ = raw_helper(tmp_path, actions)
    assert [row['probe'] for row in records(private / 'command-audit.jsonl')] == ['accepted']
    assert 'partial:command_audit_byte_limit' in (private / 'events').read_text()


@pytest.mark.parametrize('content,first_failure', [
    ('extracts', False), ('extracts', True), ('original', False), ('original', True),
])
def test_original_fqdn_capture_is_independent_of_discovery_and_short_hostname(tmp_path, content, first_failure):
    tools = tools_path(tmp_path, optional=('sha256sum',))
    counter = tmp_path / 'hostname-calls'
    arguments = tmp_path / 'hostname-arguments'
    hostname = tools / 'hostname'
    hostname.write_text('#!/bin/sh\n'
                        'counter=' + shlex.quote(str(counter)) + '\n'
                        'printf "%s\\n" "$1" >> ' + shlex.quote(str(arguments)) + '\n'
                        'n=0; [ ! -f "$counter" ] || n=$(cat "$counter")\n'
                        'n=$((n+1)); printf "%s\\n" "$n" > "$counter"\n'
                        + ('[ "$n" != 1 ] || exit 7\n' if first_failure else '')
                        + 'case "$1" in\n'
                          '-s) printf "audit-host\\n";;\n'
                          '-f) printf "audit-host.validation.example\\n";;\n'
                          '*) exit 9;;\nesac\n')
    hostname.chmod(0o700)
    result, destination = run(tmp_path, '--skip-sas', '--file-content', content, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(destination)
    assert int(counter.read_text()) == 3
    assert arguments.read_text().splitlines() == ['-f', '-s', '-f']
    assert any(row['key'] == 'system.fqdn' and row['value'] == 'audit-host.validation.example'
               for row in bundle['facts'])
    assert any(row['key'] == 'system.short_hostname' and row['value'] == 'audit-host'
               for row in bundle['facts'])
    commands = json.loads((directory / 'reports/command-audit.json').read_text())['commands']
    assert sum(row['probe'] in {'fqdn', 'discovery_fqdn'} for row in commands) == 2
    assert sum(row['probe'] == 'hostname_short' for row in commands) == 1
    discovery = next(row for row in commands if row['probe'] == 'discovery_fqdn')
    assert discovery['exit_code'] == (7 if first_failure else 0)
    assert next(row for row in commands if row['probe'] == 'fqdn')['exit_code'] == 0
    originals = records(directory / 'evidence/original-files.jsonl')
    fqdn = [row for row in originals if row.get('probe') == 'fqdn' and row['parser'] == 'command:stdout']
    assert len(fqdn) == 1
    raw = (directory / fqdn[0]['path']).read_bytes()
    assert raw == b'audit-host.validation.example\n'
    assert fqdn[0]['sha256'] == hashlib.sha256(raw).hexdigest()
    assert fqdn[0]['source']['command'] == ["'hostname' '-f'"]
    if content == 'extracts':
        assert len(originals) == 3
        assert {row['probe'] for row in originals} == {'hostname', 'hostname_short', 'fqdn'}

"""Exercise SAS batch orchestration with a fake executable, never a real SAS server."""

import getpass
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time
from types import SimpleNamespace
import warnings
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'collectors/sas94/collect_sas94.py'
SPEC = importlib.util.spec_from_file_location('sas94_single_entry_under_test', SCRIPT)
collector = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(collector)

OUTPUT_NAMES = {
    'runtime-context.csv', 'runtime-options.csv', 'runtime-libraries.csv',
    'runtime-status.csv', 'product-status.log', 'setinit.log',
    'metadata-context.csv', 'metadata-objects.csv', 'metadata-attributes.csv',
    'metadata-associations.csv', 'metadata-status.csv',
}


FAKE_SAS = r'''
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

mode = __MODE__
trace_path = Path(__TRACE__)
driver_path = Path(sys.argv[sys.argv.index('-sysin') + 1])
driver = driver_path.read_text(encoding='utf-8')
literal = r"'((?:[^']|'')*)'"
output_match = re.search(r"call\s+symputx\s*\(\s*'SAS94_OUTPUT_DIR'\s*,\s*" + literal, driver, re.I)
if not output_match:
    raise RuntimeError('No literal output directory in the generated driver')
output = Path(output_match.group(1).replace("''", "'"))

def option(name):
    match = re.search(r'\b' + name + r'\s*=\s*' + literal, driver, re.I)
    return match.group(1).replace("''", "'") if match else ''

password = option('metapass')
username = option('metauser')
credential_statement = re.search(r'\boptions\s+metaserver\s*=', driver, re.I)
trace = {
    'argv': sys.argv,
    'environment': dict(os.environ),
    'pid': os.getpid(),
    'cwd': os.getcwd(),
    'driver': str(driver_path),
    'driver_mode': stat.S_IMODE(driver_path.stat().st_mode),
    'private_mode': stat.S_IMODE(driver_path.parent.stat().st_mode),
    'output': str(output),
    'output_mode': stat.S_IMODE(output.stat().st_mode),
    'password_sha256': hashlib.sha256(password.encode('utf-8')).hexdigest(),
    'username_sha256': hashlib.sha256(username.encode('utf-8')).hexdigest(),
    'trusted_programs': [name for name in ('Collect-SAS94-Runtime.sas', 'Collect-SAS94-Metadata.sas') if name in driver],
    'precredential_code': driver[:credential_statement.start()] if credential_statement else '',
}
if mode == 'timeout':
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(90)'])
    trace['child_pid'] = child.pid
trace_path.write_text(json.dumps(trace), encoding='utf-8')

# Deliberately leak credentials from the child. The launcher must never publish
# raw SAS stdout, stderr or its main batch log, even after failure.
print(password, flush=True)
print(username + ':' + password, file=sys.stderr, flush=True)
if '-log' in sys.argv:
    Path(sys.argv[sys.argv.index('-log') + 1]).write_text(password, encoding='utf-8')
if mode == 'timeout':
    time.sleep(90)
if mode == 'no_outputs':
    sys.exit(0)

runtime = output / 'runtime-fixture'
metadata = output / 'metadata-fixture'
runtime.mkdir()
metadata.mkdir()

def write_csv(path, fields, rows):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        writer.writerows(rows)

context_fields = ['timestamp', 'host', 'source', 'key', 'value', 'status']
prefix = ['2026-10-29T01:02:03', 'batch.fixture.example', 'Fixture']
write_csv(runtime / 'runtime-context.csv', context_fields, [prefix + ['SYSVER', '9.4', 'ok']])
write_csv(runtime / 'runtime-options.csv', context_fields, [
    prefix + ['MEMSIZE', '4G', 'ok'],
    prefix + ['LOCALE', 'prefix_' + password + '_suffix', 'ok'],
])
write_csv(runtime / 'runtime-libraries.csv',
          ['timestamp', 'host', 'source', 'libref', 'engine', 'path', 'status'],
          [prefix + ['WORK', 'V9', '/private/session/work', 'ok']])
probes = ['runtime_context_and_options', 'assigned_libraries',
          'product_status_log_routing', 'product_status',
          'licence_status_log_routing', 'licence_status']
write_csv(runtime / 'runtime-status.csv',
          ['timestamp', 'host', 'probe', 'source', 'return_code', 'status', 'detail'],
          [[prefix[0], prefix[1], probe, 'Fixture', '0', 'ok', ''] for probe in probes])
(runtime / 'product-status.log').write_text('For Base SAS Software ...\nCustom version information: 9.4_M8\n' + password, encoding='utf-8')
(runtime / 'setinit.log').write_text("Site name: 'Fixture'.\nExpiration: 27FEB2027.\n" + password, encoding='utf-8')
write_csv(metadata / 'metadata-context.csv', context_fields,
          [prefix + ['METASERVER', 'metadata.fixture.example', 'ok'],
           prefix + ['METAREPOSITORY', 'Foundation', 'ok']])
write_csv(metadata / 'metadata-objects.csv',
          ['timestamp', 'host', 'source', 'query_type', 'uri'],
          [prefix + ['Machine', 'omsobj:Machine/fixture']])
write_csv(metadata / 'metadata-attributes.csv',
          ['timestamp', 'host', 'source', 'query_type', 'uri', 'attribute', 'value', 'return_code', 'status'],
          [prefix + ['Machine', 'omsobj:Machine/fixture', 'Name', 'batch.fixture.example', '0', 'ok']])
write_csv(metadata / 'metadata-associations.csv',
          ['timestamp', 'host', 'source', 'query_type', 'uri', 'association', 'target_uri'], [])
meta_status = 'partial_connection_error' if mode == 'metadata_error' else 'completed_allowlisted_queries_review_rows'
write_csv(metadata / 'metadata-status.csv',
          ['timestamp', 'host', 'phase', 'query_type', 'uri', 'probe', 'return_code', 'status', 'detail'],
          [[prefix[0], prefix[1], 'summary', '', '', 'allowlisted_visible_inventory',
            '-1' if mode == 'metadata_error' else '0', meta_status, '']])

# A directory scan must never promote these unrelated files to evidence.
(runtime / 'foreign.csv').write_text('PRIVATE_FOREIGN_FILE_86\n' + password, encoding='utf-8')
(runtime / 'autoexec.sas').write_text('PRIVATE_FOREIGN_PROGRAM_86\n' + password, encoding='utf-8')
(output / 'sas-batch.log').write_text('PRIVATE_BATCH_LOG_86\n' + password, encoding='utf-8')
if mode == 'missing_status':
    (runtime / 'runtime-status.csv').unlink()
if mode == 'missing_product_log':
    (runtime / 'product-status.log').unlink()
if mode == 'empty_product_log':
    (runtime / 'product-status.log').write_text('', encoding='utf-8')
if mode == 'empty_setinit_log':
    (runtime / 'setinit.log').write_text('   \n', encoding='utf-8')
if mode == 'symlink':
    (runtime / 'runtime-options.csv').unlink()
    (runtime / 'runtime-options.csv').symlink_to(trace_path)
if mode == 'nonzero':
    sys.exit(7)
'''


def fake_sas(tmp_path, mode='success'):
    trace = tmp_path / 'fake-sas-trace.json'
    executable = tmp_path / 'fake sas'
    program = FAKE_SAS.replace('__MODE__', repr(mode)).replace('__TRACE__', repr(str(trace)))
    executable.write_text('#!' + sys.executable + '\n' + program, encoding='utf-8')
    executable.chmod(0o700)
    return executable, trace


def arguments(tmp_path, executable, **overrides):
    values = dict(
        output_root=str(tmp_path / 'chosen output'),
        sas_executable=str(executable), sas_config=None,
        metadata_host='metadata.fixture.example', metadata_port=8561,
        metadata_user='fixture_metadata_user_86',
        metadata_password='PRIVATE_SESSION_PASSWORD_86',
        metadata_repository='Foundation', sas_timeout=5,
        max_total_bytes=4 * 1024 * 1024, max_file_bytes=1024 * 1024,
        max_files=200,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def receiver():
    received = []

    def consume(path):
        item = Path(path)
        received.append({
            'name': item.name, 'path': str(item), 'data': item.read_bytes(),
            'mode': stat.S_IMODE(item.stat().st_mode),
        })

    return received, consume


def assert_cleaned(args, received=()):
    assert args.metadata_password is None
    root = Path(args.output_root)
    assert not root.exists() or not list(root.iterdir())
    assert all(not Path(item['path']).exists() for item in received)


@pytest.mark.parametrize('value, expected', [
    ('', "''"),
    ('ordinary', "'ordinary'"),
    ("O'Brien", "'O''Brien'"),
    ("&user%put hello;'end", "'&user%put hello;''end'"),
])
def test_sas_literals_preserve_punctuation_without_macro_interpolation(value, expected):
    assert collector.sas_quote(value) == expected


@pytest.mark.parametrize('control', ['\x00', '\n', '\r', '\t', '\x1f', '\x7f'])
def test_sas_literals_reject_control_characters(control):
    with pytest.raises(ValueError):
        collector.sas_quote('before' + control + 'after')


def test_hidden_password_preserves_value_and_refuses_getpass_echo_fallback():
    password = "  don't strip &punctuation%;  "
    assert collector.hidden_password(lambda prompt: password) == password

    def echo_fallback(prompt):
        warnings.warn('Echo cannot be disabled', getpass.GetPassWarning)
        return 'WOULD_HAVE_BEEN_ECHOED_86'

    with pytest.raises((ValueError, RuntimeError, OSError, getpass.GetPassWarning)):
        collector.hidden_password(echo_fallback)


def test_success_launches_both_collectors_privately_and_sanitizes_selected_outputs(tmp_path, capfd):
    executable, trace_path = fake_sas(tmp_path)
    password = "PRIVATE_CSV_SECRET_86_'\"&percent%; put 'INJECTED'; /*"
    username = "domain\\user'&metadata%86"
    args = arguments(tmp_path, executable, metadata_password=password, metadata_user=username,
                     output_root=str(tmp_path / "operator's chosen output"))
    received, consume = receiver()

    previous_umask = os.umask(0)
    try:
        summary = collector.run_sas_session(args, consume)
    finally:
        resulting_umask = os.umask(previous_umask)
    assert resulting_umask == 0, 'The runner must restore the caller\'s umask'

    assert summary['status'] == 'completed'
    assert summary['runtime'] == summary['metadata'] == 'completed'
    assert {item['name'] for item in received} == OUTPUT_NAMES
    assert all(item['mode'] == 0o600 for item in received)
    trace = json.loads(trace_path.read_text(encoding='utf-8'))
    assert trace['driver_mode'] == 0o600
    assert trace['private_mode'] == trace['output_mode'] == 0o700
    assert set(trace['trusted_programs']) == {'Collect-SAS94-Runtime.sas', 'Collect-SAS94-Metadata.sas'}
    assert trace['password_sha256'] == hashlib.sha256(password.encode('utf-8')).hexdigest()
    assert trace['username_sha256'] == hashlib.sha256(username.encode('utf-8')).hexdigest()
    public_process_data = '\n'.join(trace['argv'] + list(trace['environment']) + list(trace['environment'].values()))
    assert password not in public_process_data and username not in public_process_data
    assert 'METAPASS' not in ' '.join(trace['argv']).upper()
    assert trace['argv'][trace['argv'].index('-logconfigloc') + 1] == 'basic:INFO'
    guard_code = trace['precredential_code']
    assert re.search(r"getoption\('LOGCONFIGLOC'\).*?ne 'basic:info' then abort abend 12;", guard_code)
    for option in ('source', 'source2', 'mprint', 'mlogic', 'symbolgen'):
        assert '-no' + option in trace['argv']
        assert re.search(r"getoption\('%s','keyword'\).*?ne 'NO%s' then abort abend 12;" %
                         (option, option.upper()), guard_code)
    assert guard_code.count('then abort abend 12;') == 6
    assert guard_code.index('run;') > guard_code.rindex('then abort abend 12;')
    public_output = b'\n'.join(item['data'] for item in received).decode('utf-8')
    public_output += json.dumps(summary) + ''.join(capfd.readouterr())
    assert password not in public_output
    assert 'PRIVATE_CSV_SECRET_86' not in public_output
    assert 'PRIVATE_FOREIGN_FILE_86' not in public_output
    assert 'PRIVATE_FOREIGN_PROGRAM_86' not in public_output
    assert 'PRIVATE_BATCH_LOG_86' not in public_output
    assert_cleaned(args, received)
    assert not Path(trace['driver']).exists()


def test_missing_local_sas_records_gap_without_requiring_credentials_or_outputs(tmp_path, capfd):
    args = arguments(tmp_path, tmp_path / 'sas-does-not-exist')
    received, consume = receiver()
    summary = collector.run_sas_session(args, consume)
    assert summary['status'] == 'not_run'
    assert summary['reason'] == 'executable_unavailable'
    assert not received
    assert 'PRIVATE_SESSION_PASSWORD_86' not in ''.join(capfd.readouterr()) + json.dumps(summary)
    assert_cleaned(args)


@pytest.mark.parametrize('mode', ['no_outputs', 'missing_status', 'nonzero', 'metadata_error',
                                  'missing_product_log', 'empty_product_log', 'empty_setinit_log'])
def test_failed_or_incomplete_sas_runs_never_claim_completion(tmp_path, mode, capfd):
    executable, trace_path = fake_sas(tmp_path, mode)
    args = arguments(tmp_path, executable)
    received, consume = receiver()
    summary = collector.run_sas_session(args, consume)
    assert trace_path.exists(), 'The fake executable must actually have run'
    assert summary['status'] == 'partial'
    if mode == 'no_outputs':
        assert not received
        assert summary['runtime'] != 'completed'
        assert summary['metadata'] != 'completed'
    elif mode == 'metadata_error':
        assert summary['runtime'] == 'completed'
        assert summary['metadata'] == 'partial'
        assert 'runtime-context.csv' in {item['name'] for item in received}
    elif mode in ('missing_status', 'missing_product_log', 'empty_product_log', 'empty_setinit_log'):
        assert summary['runtime'] != 'completed'
    public_output = b'\n'.join(item['data'] for item in received).decode('utf-8')
    assert 'PRIVATE_SESSION_PASSWORD_86' not in public_output + json.dumps(summary) + ''.join(capfd.readouterr())
    assert_cleaned(args, received)


def process_running(pid):
    try:
        state = Path('/proc/{}/stat'.format(pid)).read_text().split(') ', 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state not in ('Z', 'X')


def test_sas_timeout_kills_process_group_and_cleans_private_material(tmp_path, capfd):
    executable, trace_path = fake_sas(tmp_path, 'timeout')
    args = arguments(tmp_path, executable, sas_timeout=0.5)
    received, consume = receiver()
    started = time.monotonic()
    summary = collector.run_sas_session(args, consume)
    assert time.monotonic() - started < 8
    assert summary['status'] == 'partial'
    assert 'timeout' in summary['reason']
    trace = json.loads(trace_path.read_text(encoding='utf-8'))
    assert not process_running(trace['pid'])
    deadline = time.monotonic() + 2
    while process_running(trace['child_pid']) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not process_running(trace['child_pid'])
    assert not received
    assert 'PRIVATE_SESSION_PASSWORD_86' not in ''.join(capfd.readouterr()) + json.dumps(summary)
    assert_cleaned(args)


def test_symlink_output_is_not_ingested(tmp_path):
    executable, trace_path = fake_sas(tmp_path, 'symlink')
    args = arguments(tmp_path, executable)
    received, consume = receiver()
    summary = collector.run_sas_session(args, consume)
    assert summary['status'] == 'partial'
    assert 'runtime-options.csv' not in {item['name'] for item in received}
    assert trace_path.is_file()
    assert_cleaned(args, received)


def test_consumer_failure_still_removes_launch_files_and_password(tmp_path):
    executable, trace_path = fake_sas(tmp_path)
    args = arguments(tmp_path, executable)

    def interrupted_consumer(path):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        collector.run_sas_session(args, interrupted_consumer)
    trace = json.loads(trace_path.read_text(encoding='utf-8'))
    assert not Path(trace['driver']).exists()
    assert_cleaned(args)


def test_cleanup_preserves_existing_files_in_selected_output_folder(tmp_path):
    executable, trace_path = fake_sas(tmp_path, 'no_outputs')
    args = arguments(tmp_path, executable)
    output = Path(args.output_root)
    output.mkdir()
    existing = output / 'previous-collection.zip'
    existing.write_bytes(b'PREVIOUS_COLLECTOR_OUTPUT_86')
    received, consume = receiver()
    summary = collector.run_sas_session(args, consume)
    assert trace_path.exists()
    assert summary['status'] == 'partial'
    assert existing.read_bytes() == b'PREVIOUS_COLLECTOR_OUTPUT_86'
    assert list(output.iterdir()) == [existing]
    assert args.metadata_password is None


def test_session_results_flow_through_existing_collector_into_secret_free_zip(tmp_path):
    executable, trace_path = fake_sas(tmp_path)
    session_args = arguments(tmp_path, executable,
                             metadata_password='PRIVATE_PACKAGE_CSV_PASSWORD_86_"quoted"')
    package_args = collector.prepare_arguments(collector.argument_parser().parse_args([
        '--non-interactive', '--offline', '--client', 'Fixture Client',
        '--environment', 'TEST', '--roles', 'metadata,compute',
        '--output-root', session_args.output_root,
    ]))
    instance = collector.Collector(package_args)
    summary = collector.run_sas_session(
        session_args, lambda path: instance.inspect_file(str(path), 'sas_results'))
    assert summary['status'] == 'completed'
    result = instance.write()
    with zipfile.ZipFile(result['archive']) as archive:
        payload = '\n'.join(archive.read(name).decode('utf-8') for name in archive.namelist())
        assert 'collection.json' in archive.namelist()
        assert not any(name.endswith('.sas') for name in archive.namelist())
        collection = json.loads(archive.read('collection.json'))
    assert any(fact['key'] == 'sas.runtime' for fact in collection['facts'])
    assert any(fact['key'] == 'sas.metadata' for fact in collection['facts'])
    locale_rows = [fact['value'] for fact in collection['facts']
                   if fact['key'] == 'sas.runtime' and isinstance(fact['value'], dict)
                   and fact['value'].get('key') == 'LOCALE']
    assert locale_rows and all(row.get('value') is None for row in locale_rows)
    assert 'PRIVATE_PACKAGE_CSV_PASSWORD_86' not in payload
    assert 'fixture_metadata_user_86' not in payload
    assert 'PRIVATE_FOREIGN_FILE_86' not in payload
    assert 'PRIVATE_BATCH_LOG_86' not in payload
    assert session_args.metadata_password is None
    trace = json.loads(trace_path.read_text(encoding='utf-8'))
    assert not Path(trace['driver']).exists()


def interactive_inputs(tmp_path, executable, monkeypatch):
    output = tmp_path / 'operator selected output'
    config = tmp_path / 'selected sasv9.cfg'
    config.write_text('-MEMSIZE 4G\n', encoding='utf-8')
    prompts, messages, hidden_prompts = [], [], []
    answers = {
        'Selection:': '7',
        'Client / project:': 'Fixture Interactive Client',
        'Environment (': 'TEST',
        'Output directory [': str(output),
        'SASHome path [': '-',
        'SAS configuration level [': '-',
        'SAS Software Depot path [': '-',
        'SAS Plan File path [': '-',
        'Additional log directory [': '-',
        'Public certificate directory [': '-',
        'SAS executable [': str(executable) if executable else '-',
        'SAS configuration file (': str(config),
        'Metadata server [': 'metadata.fixture.example',
        'Metadata port [': '8561',
        'Metadata repository [': 'Foundation',
        'Metadata user:': 'fixture_metadata_user_86',
    }

    def read(prompt):
        prompts.append(prompt)
        matches = [value for prefix, value in answers.items() if prompt.startswith(prefix)]
        assert len(matches) == 1, 'Unexpected or ambiguous interactive prompt: ' + prompt
        assert 'password' not in prompt.lower(), 'Passwords must use hidden input'
        return matches[0]

    def secret_read(prompt):
        hidden_prompts.append(prompt)
        return 'INTERACTIVE_PRIVATE_PASSWORD_86_"quoted"'

    def linux_probe(instance):
        instance.fact('system.hostname', 'linux.fixture.example',
                      {'probe': 'mocked_read_only_linux_query'}, evidence_class='live_system')

    monkeypatch.setattr(collector, 'discover_paths', lambda: {
        name: [] for name in ('sas_home', 'config_root', 'depot', 'plan', 'logs',
                             'certificates', 'grid_config', 'sas_results')})
    monkeypatch.setattr(collector, 'sas_suggestions', lambda args: ([], [], {}))
    monkeypatch.setattr(collector.Collector, 'system', linux_probe)
    monkeypatch.setattr(collector.Collector, 'grid', lambda instance: None)
    return output, config, prompts, messages, hidden_prompts, read, secret_read


def test_default_interactive_entry_collects_and_packages_without_manual_sas_steps(tmp_path, monkeypatch, capfd):
    executable, trace_path = fake_sas(tmp_path)
    output, config, prompts, messages, hidden_prompts, read, secret_read = interactive_inputs(
        tmp_path, executable, monkeypatch)

    args = collector.prepare_arguments(collector.argument_parser().parse_args([]),
                                       reader=read, writer=messages.append, secret_reader=secret_read)
    assert args.run_sas is True
    assert args.output_root == str(output)
    assert args.sas_executable == str(executable)
    assert args.sas_config == str(config)
    assert args.metadata_host == 'metadata.fixture.example'
    assert args.metadata_port == 8561
    assert args.metadata_repository == 'Foundation'
    assert args.sas_results == []
    assert len(hidden_prompts) == 1
    assert not any('existing sas query' in prompt.lower() for prompt in prompts)

    result = collector.Collector(args).run()

    assert trace_path.exists(), 'Default interactive mode must launch the selected SAS executable'
    assert Path(result['directory']).parent == output
    assert Path(result['archive']).parent == output
    assert Path(result['archive']).is_file()
    assert set(output.iterdir()) == {Path(result['directory']), Path(result['archive'])}
    with zipfile.ZipFile(result['archive']) as archive:
        collection = json.loads(archive.read('collection.json'))
        package_text = '\n'.join(archive.read(name).decode('utf-8') for name in archive.namelist())
    session = next(fact['value'] for fact in collection['facts'] if fact['key'] == 'collection.sas_session')
    assert session['status'] == session['runtime'] == session['metadata'] == 'completed'
    assert session['scope'] == 'fresh_local_batch_session'
    assert any(fact['key'] == 'system.hostname' for fact in collection['facts'])
    assert any(fact['key'] == 'sas.runtime' for fact in collection['facts'])
    assert any(fact['key'] == 'sas.metadata' for fact in collection['facts'])
    assert args.metadata_password is None
    assert 'INTERACTIVE_PRIVATE_PASSWORD_86' not in package_text + '\n'.join(messages) + ''.join(capfd.readouterr())


def test_interactive_missing_executable_skips_password_but_still_packages_linux_evidence(tmp_path, monkeypatch):
    output, config, prompts, messages, hidden_prompts, read, secret_read = interactive_inputs(
        tmp_path, None, monkeypatch)
    args = collector.prepare_arguments(collector.argument_parser().parse_args([]),
                                       reader=read, writer=messages.append, secret_reader=secret_read)
    assert not hidden_prompts
    assert not any(prompt.startswith('Metadata ') for prompt in prompts)
    result = collector.Collector(args).run()
    assert Path(result['archive']).parent == output
    assert Path(result['archive']).is_file()
    with zipfile.ZipFile(result['archive']) as archive:
        collection = json.loads(archive.read('collection.json'))
    session = next(fact['value'] for fact in collection['facts'] if fact['key'] == 'collection.sas_session')
    assert session['status'] == 'not_run'
    assert session['reason'] == 'executable_unavailable'
    assert any(fact['key'] == 'system.hostname' for fact in collection['facts'])
    assert collection['validation']['status'] == 'partial'
    assert args.metadata_password is None


def test_offline_mode_rejects_request_to_execute_sas_before_any_prompt():
    def unexpected_prompt(prompt):
        pytest.fail('Offline/run-SAS conflict must be rejected before prompting')

    args = collector.argument_parser().parse_args(['--offline', '--run-sas'])
    with pytest.raises(ValueError):
        collector.prepare_arguments(args, reader=unexpected_prompt, secret_reader=unexpected_prompt)


@pytest.mark.parametrize('conflicting_host', [False, True])
def test_real_discovery_reads_configuration_and_suggests_only_unambiguous_metadata(tmp_path, monkeypatch, conflicting_host):
    home = tmp_path / 'SASHome'
    foundation = home / 'SASFoundation/9.4'
    foundation.mkdir(parents=True)
    executable = foundation / 'sas'
    executable.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
    executable.chmod(0o700)
    foundation_config = foundation / 'sasv9.cfg'
    foundation_config.write_text(
        '-MEMSIZE 4G\n' + ('-METASERVER different.fixture.example\n' if conflicting_host else ''),
        encoding='utf-8')
    config_root = tmp_path / 'config/Lev1'
    batch = config_root / 'SASApp/BatchServer'
    batch.mkdir(parents=True)
    batch_config = batch / 'sasv9.cfg'
    batch_config.write_text(
        '/* -METASERVER ignored-comment.fixture.example */\n'
        '-METASERVER metadata.fixture.example\n-METAPORT 8561\n'
        '-METAPASS DISCOVERY_PASSWORD_MUST_BE_OMITTED_86\n', encoding='utf-8')
    usermods = batch / 'sasv9_usermods.cfg'
    usermods.write_text('-METAREPOSITORY Foundation\n', encoding='utf-8')
    args = SimpleNamespace(sas_home=[str(home)], config_root=[str(config_root)])
    monkeypatch.setattr(collector.shutil, 'which', lambda name: None)

    def execution_forbidden(*args, **kwargs):
        pytest.fail('Discovery must read configurations without executing SAS')

    monkeypatch.setattr(collector.subprocess, 'Popen', execution_forbidden)
    executables, configs, metadata = collector.sas_suggestions(args)
    assert executables == [str(executable)]
    assert configs[0] == str(batch_config)
    assert str(foundation_config) in configs
    assert str(usermods) not in configs, 'A usermods fragment is not a complete launch configuration'
    assert metadata['metaport'] == '8561'
    assert metadata['metarepository'] == 'Foundation'
    if conflicting_host:
        assert 'metaserver' not in metadata
    else:
        assert metadata['metaserver'] == 'metadata.fixture.example'
    assert 'DISCOVERY_PASSWORD_MUST_BE_OMITTED_86' not in json.dumps(metadata)


def test_sigterm_to_main_removes_credentials_and_stops_sas_descendants(tmp_path):
    executable, trace_path = fake_sas(tmp_path, 'timeout')
    session_args = arguments(tmp_path, executable, sas_timeout=30)
    cleanup_trace = tmp_path / 'main-cleanup.json'
    helper = tmp_path / 'invoke-main.py'
    helper.write_text('''
import importlib.util
import json
from pathlib import Path
import signal
import sys
spec = importlib.util.spec_from_file_location('sas94_sigterm_test', {script})
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)
args = collector.argument_parser().parse_args([
    '--non-interactive', '--client', 'Fixture Client', '--environment', 'TEST',
    '--roles', 'metadata,compute', '--run-sas'])
vars(args).update({arguments})
args.roles = ['metadata', 'compute']
collector.prepare_arguments = lambda parsed: args
collector.Collector.system = lambda instance: None
collector.Collector.source_files = lambda instance: None
collector.Collector.grid = lambda instance: None
previous = signal.getsignal(signal.SIGTERM)
try:
    result = collector.main([])
finally:
    Path({cleanup}).write_text(json.dumps({{
        'password_cleared': args.metadata_password is None,
        'signal_handler_restored': signal.getsignal(signal.SIGTERM) == previous,
    }}), encoding='utf-8')
sys.exit(result)
'''.format(script=repr(str(SCRIPT)), arguments=repr(vars(session_args)),
           cleanup=repr(str(cleanup_trace))), encoding='utf-8')
    helper.chmod(0o600)
    process = subprocess.Popen([sys.executable, str(helper)], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True)
    trace = None
    try:
        deadline = time.monotonic() + 8
        while not trace_path.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert trace_path.exists(), 'The collector must reach the running SAS subprocess'
        trace = json.loads(trace_path.read_text(encoding='utf-8'))
        process.send_signal(signal.SIGTERM)
        stdout, stderr = process.communicate(timeout=8)
        assert process.returncode == 130
        assert b'PRIVATE_SESSION_PASSWORD_86' not in stdout + stderr
        cleanup = json.loads(cleanup_trace.read_text(encoding='utf-8'))
        assert cleanup == {'password_cleared': True, 'signal_handler_restored': True}
        assert not Path(trace['driver']).exists()
        assert not list(Path(session_args.output_root).iterdir())
        deadline = time.monotonic() + 2
        while process_running(trace['child_pid']) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert not process_running(trace['pid'])
        assert not process_running(trace['child_pid'])
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        if trace is not None and (process_running(trace['pid']) or process_running(trace['child_pid'])):
            try:
                os.killpg(trace['pid'], signal.SIGKILL)
            except ProcessLookupError:
                pass
        for stream in (process.stdout, process.stderr):
            stream.close()

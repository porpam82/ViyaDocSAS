"""Execute the actual POSIX-shell collector, including a simulated SAS engine.

Python is only the test harness. Child PATHs deliberately contain no Python,
jq or xmlstarlet, and the fake SAS executable itself is a POSIX shell program.
"""
import hashlib
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import shlex
import shutil
import stat
import struct
import subprocess
import tarfile
import termios
import time

import pytest

from app.platforms.sas94.evidence import load_collection, validate_bundle
from tests.test_sas94_shell_sas import runtime_files, metadata_files


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'collectors/sas94/collect_sas94.sh'
CORE = ('awk', 'sed', 'grep', 'cat', 'wc', 'mkdir', 'chmod', 'rm', 'rmdir', 'cp', 'mv', 'date',
        'uname', 'tr', 'sort', 'dirname', 'ls', 'dd', 'find', 'env', 'ps', 'df', 'sleep')
PASSWORD = "SHELL_PRIVATE_93_'\"%&;spaces"


def tools_path(tmp_path, *, optional=(), tar=True):
    directory = tmp_path / 'tools'
    directory.mkdir()
    for name in (*CORE, *(('tar',) if tar else ()), *optional):
        source = shutil.which(name)
        if not source:
            pytest.skip('Missing test-harness Linux command: ' + name)
        (directory / name).symlink_to(source)
    assert not any(shutil.which(name, path=str(directory))
                   for name in ('python', 'python3', 'jq', 'xmlstarlet'))
    return directory


def environment(path, tmp_path):
    return {'PATH': str(path), 'HOME': str(tmp_path), 'USER': 'shell_test_operator',
            'LOGNAME': 'shell_test_operator', 'LANG': 'C', 'LC_ALL': 'C', 'TERM': 'dumb'}


def run(tmp_path, *args, tools=None, timeout=45, cwd=None):
    tools = tools or tools_path(tmp_path)
    destination = tmp_path / 'chosen results'
    command = ['/bin/sh', str(SCRIPT), '--non-interactive', '--yes', '--client', 'Fixture Shell',
               '--environment', 'TEST', '--roles', '1,3,4', '--output-root', str(destination),
               '--command-timeout', '1', '--scan-seconds', '5', '--file-content', 'extracts', *map(str, args)]
    result = subprocess.run(command, env=environment(tools, tmp_path), cwd=cwd or tmp_path,
                            capture_output=True, text=True, timeout=timeout)
    return result, destination


def package(destination):
    directories = [p for p in destination.iterdir() if p.is_dir() and p.name.startswith('sas94-')]
    assert len(directories) == 1
    directory = directories[0]
    archives = sorted(destination.glob('sas94-*.tar*'))
    bundle = load_collection(archives[0] if archives else directory)
    assert validate_bundle(bundle)['passed']
    assert not list(destination.glob('.sas94-private-*'))
    return directory, archives, bundle


def assert_restricted_modes(destination):
    """Check actual filesystem modes, including the published archive members."""
    for path in (destination, *destination.rglob('*')):
        assert not path.is_symlink()
        assert stat.S_IMODE(path.stat().st_mode) == (0o700 if path.is_dir() else 0o600), path
        if path.name.endswith(('.tar', '.tar.gz')):
            with tarfile.open(path) as archive:
                for member in archive:
                    assert member.mode & 0o777 == (0o700 if member.isdir() else 0o600), member.name


def events(directory):
    return [json.loads(line) for line in (directory / 'validation/events.jsonl').read_text().splitlines() if line]


def assert_no_secret(directory, transcript=''):
    text = '\n'.join(p.read_text() for p in directory.rglob('*') if p.is_file())
    assert PASSWORD not in text + transcript
    assert 'SHELL_PRIVATE_93_' not in text + transcript
    assert 'FOREIGN_SECRET_94' not in text + transcript
    assert not any(p.suffix in {'.sas', '.cfg', '.key', '.log'} for p in directory.rglob('*'))


def assert_log_metadata_only(record, size):
    """An observed log inode may identify a destination, never its contents."""
    assert record['rule'] == 'operational_log_inventory'
    assert record['bytes'] == size
    assert record['content_read'] is False
    assert record['sha256'] is None
    assert record['collected_content'] is None and record['original_content'] is None
    assert record['content_status'] == 'not_exported'
    assert record['reason'] == 'metadata_only_not_read_or_executed'


def fixture_config(tmp_path):
    root = tmp_path / 'configuration'
    server = root / 'SASApp/WorkspaceServer'
    server.mkdir(parents=True)
    (server / 'sasv9.cfg').write_text('-MEMSIZE 4G\n-METASERVER metadata.fixture.example\n-METAPASS FOREIGN_SECRET_94\n')
    (server / 'autoexec.sas').write_text('libname risk "/sas/risk";\n'
                                       'data _null_; call system("touch MUST_NOT_EXECUTE"); run;\n')
    logs = server / 'Logs'
    logs.mkdir()
    (logs / 'WorkspaceServer.log').write_text('NOTE: fixture\nERROR: password=FOREIGN_SECRET_94\nWARNING: fixture\n')
    return root


def test_entrypoint_uses_bin_sh_without_python_or_optional_tools(tmp_path):
    config = fixture_config(tmp_path)
    result, destination = run(tmp_path, '--config-root', config, '--skip-sas')
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(destination)
    assert len(archives) == 1 and archives[0].suffix == '.tar'
    envelope = json.loads((directory / 'collection.json').read_text())
    assert {'metadata', 'workspace', 'object-spawner'} <= set(envelope['roles'])
    policy = next(row['value'] for row in bundle['facts'] if row['key'] == 'collection.discovery.policy')
    assert policy['selected_roles'] == 'metadata,workspace,object-spawner'
    assert policy['include_additional'] == 'yes'
    assert envelope['hash_algorithm'] is None and envelope['hash_status'] == 'not_available'
    assert bundle['package_verification']['hash_verification'] == 'not_available'
    assert any(f['key'] == 'system.memory.bytes' and f['value'] for f in bundle['facts'])
    missing = [e for e in events(directory) if e['status'] == 'not_available']
    assert any(e.get('detail') == 'command_missing' and e.get('source') == 'ip' for e in missing)
    assert any(f['key'] == 'configuration.MEMSIZE' and f['value'] == '4G' for f in bundle['facts'])
    assert not (tmp_path / 'MUST_NOT_EXECUTE').exists()
    assert_no_secret(directory, result.stdout + result.stderr)
    assert_restricted_modes(destination)


def test_offline_collection_inventory_and_hash_manifest_import(tmp_path):
    tools = tools_path(tmp_path, optional=('sha256sum', 'gzip'))
    config = fixture_config(tmp_path)
    result, destination = run(tmp_path, '--offline', '--config-root', config, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(destination)
    assert archives[0].name.endswith('.tar.gz')
    assert bundle['package_verification']['verified'] is True
    assert not bundle['hosts']
    assert not any(row['key'].startswith('system.') for row in bundle['facts'])
    files = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    source = next(row for row in files if row['path'].endswith('/WorkspaceServer/sasv9.cfg'))
    assert source['sha256'] == hashlib.sha256((config / 'SASApp/WorkspaceServer/sasv9.cfg').read_bytes()).hexdigest()
    assert any(row['status'] == 'not_available' and row.get('rule') == 'metadata_oma' for row in files)
    assert_no_secret(directory)


def test_missing_tar_retains_an_importable_directory(tmp_path):
    tools = tools_path(tmp_path, tar=False)
    result, destination = run(tmp_path, '--offline', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, archives, _ = package(destination)
    assert not archives
    assert any(e['status'] == 'not_available' and e.get('probe') == 'packaging' for e in events(directory))


def test_missing_sas_does_not_discard_linux_observations(tmp_path):
    result, destination = run(tmp_path, '--sas-executable', tmp_path / 'missing-sas')
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(destination)
    assert any(f['key'] == 'system.hostname' and f['status'] == 'confirmed' for f in bundle['facts'])
    assert any(e.get('probe') == 'sas_session' and e['status'] == 'not_available' for e in events(directory))
    assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'


def test_unreadable_large_old_and_linked_sources_are_recorded_without_raw_contents(tmp_path):
    if hasattr(os, 'geteuid') and os.geteuid() == 0:
        pytest.skip('root can read chmod 000 fixtures, so unreadable-file behavior needs an unprivileged runner')
    config = fixture_config(tmp_path)
    workspace = config / 'SASApp/WorkspaceServer'
    unreadable = workspace / 'sasv9_usermods.cfg'
    unreadable.write_text('-MEMSIZE 8G\n')
    unreadable.chmod(0)
    large = workspace / 'Logs/large.log'
    large.write_text('ERROR: FOREIGN_SECRET_94\n' * 100)
    old = workspace / 'Logs/old.log'
    old.write_text('ERROR: FOREIGN_SECRET_94\n')
    os.utime(old, (time.time() - 10 * 86400,) * 2)
    (workspace / 'Logs/linked.log').symlink_to(large)
    try:
        result, destination = run(tmp_path, '--offline', '--config-root', config, '--max-log-bytes', '100')
    finally:
        unreadable.chmod(0o600)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(destination)
    rows = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    indexed = {row['path']: row for row in rows}
    assert indexed[str(unreadable)]['status'] == 'not_available'
    assert indexed[str(unreadable)]['collected_content'] is None
    # Directory/inode observations support section 4.n.6 even when log payloads
    # are old or large. Neither their contents nor their content hashes belong
    # in the collection. A refused link remains an explicit diagnostic.
    for logfile in (large, old):
        assert sum(row['path'] == str(logfile) for row in rows) == 1
        assert_log_metadata_only(indexed[str(logfile)], logfile.stat().st_size)
    linked = indexed[str(workspace / 'Logs/linked.log')]
    assert linked['status'] == 'not_available' and linked['reason'] == 'unsafe_path_or_link'
    assert linked['sha256'] is None and linked['bytes'] is None
    assert linked['collected_content'] is None and linked['original_content'] is None
    assert_no_secret(directory)


@pytest.mark.parametrize('flag', ['--config-root', '--logs', '--additional'])
def test_output_cannot_be_inside_a_selected_source_directory(tmp_path, flag):
    tools = tools_path(tmp_path)
    result, destination = run(tmp_path, '--offline', flag, tmp_path, tools=tools)
    assert result.returncode != 0
    assert not destination.exists()


def test_role_globs_are_not_interpreted_as_working_directory_filenames(tmp_path):
    tools = tools_path(tmp_path)
    cwd = tmp_path / 'working'
    cwd.mkdir()
    (cwd / 'metadata').write_text('not a role selection')
    result, destination = run(tmp_path, '--offline', '--roles', '*', tools=tools, cwd=cwd)
    assert result.returncode != 0
    assert not destination.exists()


def make_fake_sas(tmp_path, *, mode='success'):
    fixture = tmp_path / 'sas-fixtures'
    runtime_files(fixture / 'runtime')
    metadata_files(fixture / 'metadata')
    if mode == 'metadata_failure':
        path = fixture / 'metadata/metadata-status.csv'
        path.write_text(path.read_text().replace('0,completed_allowlisted_queries_review_rows', '-1,partial_connection_error'))
    trace = tmp_path / 'sas-trace'
    trace.mkdir()
    executable = tmp_path / 'fake sas'
    program = r'''#!/bin/sh
fixture=__FIXTURE__
trace=__TRACE__
mode=__MODE__
driver= log=
for argument do printf '%s\n' "$argument"; done > "$trace/last-argv.txt"
while [ "$#" -gt 0 ]; do
 case $1 in
  -sysin) driver=$2; shift;;
  -log) log=$2; shift;;
  -config|-sslcalistloc) shift;;
  -*) ;;
  *) [ -n "$driver" ] || driver=$1;;
 esac
 shift
done
driver_directory=${driver%/*}
phase=${driver_directory##*/}
printf '%s\n' "$phase" >> "$trace/invocations.txt"
cp "$trace/last-argv.txt" "$trace/$phase-argv.txt"
cp "$driver_directory/query.sas" "$trace/$phase-query.sas"
env > "$trace/$phase-env.txt"
printf '%s\n' "$$" > "$trace/$phase-pid"
ls -ldn "$driver" "$(dirname "$driver")" > "$trace/$phase-modes.txt"
[ ! -f "$driver_directory/../connection.secret" ] || ls -ldn "$driver_directory/../connection.secret" >> "$trace/$phase-modes.txt"
awk 'index($0,"metapass=")==0 {print}' "$driver" > "$trace/$phase-public-driver.txt"
awk '
function literal(s,w,    i,c,quoted,n,v) {
 for(i=1;i<=length(s);i++) {
  c=substr(s,i,1)
  if(c==sprintf("%c",39)) {
   if(quoted && substr(s,i+1,1)==c) {v=v c; i++}
   else if(quoted) {if(++n==w)return v; quoted=0; v=""}
   else {quoted=1; v=""}
  } else if(quoted) v=v c
 }
 return ""
}
index($0,"call symputx(" sprintf("%c",39) "SAS94_OUTPUT_DIR") {print literal($0,2) > (FILENAME ".output")}
index($0,"options metaserver=") {
 s=$0; sub(/^.*metaserver=/,"",s); print literal(s,1) > (FILENAME ".connection")
 s=$0; sub(/^.*metaport=/,"",s); sub(/[[:space:]].*/,"",s); print s >> (FILENAME ".connection")
 s=$0; sub(/^.*metarepository=/,"",s); print literal(s,1) >> (FILENAME ".connection")
}
index($0,"metapass=") {s=$0; sub(/^.*metapass=/,"",s); p=literal(s,1); if(p!="") print p > (FILENAME ".secret")}
' "$driver"
[ ! -f "$driver.connection" ] || cp "$driver.connection" "$trace/$phase-connection.txt"
output=$(cat "$driver.output")
password=
[ ! -f "$driver.secret" ] || password=$(cat "$driver.secret")
if command -v sha256sum >/dev/null 2>&1; then
 printf '%s' "$password" | sha256sum > "$trace/$phase-secret-sha.txt"
fi
if [ "$mode" = startup_code17 ]; then
 printf 'Synthetic SAS startup ended before the query.\n'
 printf 'Unclassified synthetic stderr diagnostic (code 17).\n' >&2
 printf 'Synthetic SAS batch startup message.\n' > "$log"
 exit 17
fi
if [ "$mode" = startup_no_query ]; then
 printf 'Synthetic SAS command returned without query results.\n'
 printf 'Synthetic query output directory was not produced.\n' >&2
 printf 'Synthetic SAS batch finished without query output.\n' > "$log"
 exit 0
fi
if [ "$mode" = clean_success ]; then
 printf 'Synthetic SAS query executed.\n' > "$log"
else
 printf '%s\n' "$password"
 printf '%s\n' "$password" > "$log"
fi
case "$mode" in
 startup_option) printf 'ERROR: Unrecognized SAS option name.\n' >> "$log"; exit 17;;
 startup_license) printf 'ERROR: The SAS license has expired.\n' >&2; exit 17;;
 startup_unknown) printf 'Unclassified synthetic startup failure.\n' >&2; exit 17;;
esac
if [ "$mode" = timeout ] && [ "$phase" = runtime ]; then
 sleep 60 &
 printf '%s\n' "$!" > "$trace/child-pid"
 wait
fi
mkdir "$output/$phase-fixture"
cp "$fixture/$phase/"* "$output/$phase-fixture/"
printf 'FOREIGN_SECRET_94\n' > "$output/$phase-fixture/foreign.txt"
if [ "$phase" = metadata ] && [ -n "$password" ] && [ "$mode" != clean_success ]; then
 # Deliberately leak the supplied synthetic credential inside CSV quoting.
 awk 'NR==1 {gsub(/"/,"\"\""); printf "2026-11-02T03:04:05,query.fixture.example,Fixture,Person,A.Person,Name,\"%s\",0,ok\n",$0}' "$driver.secret" >> "$output/$phase-fixture/metadata-attributes.csv"
fi
[ "$mode" != metadata_failure ] || [ "$phase" != metadata ] || exit 8
exit 0
'''
    program = program.replace('__FIXTURE__', shlex.quote(str(fixture)))
    program = program.replace('__TRACE__', shlex.quote(str(trace))).replace('__MODE__', shlex.quote(mode))
    executable.write_text(program)
    executable.chmod(0o700)
    return executable, trace


def interactive(tmp_path, *, fake=None, confirm='s', timeout=50, mode=None, interrupt_after=None,
                metadata_defaults=None, tools=None, output=None, include_additional='',
                expect_early_failure=False, config_setup=None, roles='metadata,workspace,object-spawner',
                sas_home_setup=None, executable_answer=None, metadata_answer=None, batch_config_answer=None,
                environment_answer='TEST', terminal='dumb', output_answer=None, cli_args=(),
                expect_batch_prompt=False, config_answer=None, metadata_prompt=False,
                metadata_user_answer='fixture_tech',
                metadata_port_answer=None, metadata_repository_answer=None, automatic_metadata=False,
                sas_home_answer=None, tier_menu_keys=None, env_overrides=None, bare=False):
    tools = tools or tools_path(tmp_path, optional=('sha256sum', 'gzip', 'stty', 'setsid', 'basename'))
    config = fixture_config(tmp_path)
    if config_setup:
        config_setup(config)
    if not any(p.is_dir() and p.name.startswith('Lev') and p.name[3:].isdigit() for p in config.iterdir()):
        (config / 'Lev1').mkdir()
    if metadata_defaults:
        host, port, repository = metadata_defaults
        (config / 'SASApp/WorkspaceServer/sasv9.cfg').write_text(
            '-MEMSIZE 4G\n-METASERVER "{}"\n-METAPORT {}\n-METAREPOSITORY "{}"\n'.format(
                host, port, repository))
    sas_home = tmp_path / 'SASHome'
    sas_home.mkdir()
    (sas_home / 'SASDeploymentManager/9.4').mkdir(parents=True)
    if sas_home_setup:
        sas_home_setup(sas_home)
    output = output or tmp_path / "operator's results"
    selected = {value.strip() for value in roles.splitlines()[-1].split(',')}
    metadata_tier = bool(selected & {'1', 'metadata', '7', 'all-in-one'})
    sas_required = metadata_tier or bool(selected & {'2', '5', '6', 'compute', 'workspace',
                           'object-spawner', 'stored-process', 'grid-execution', 'grid-node',
                           'visual-analytics', 'vaar', 'lasr'})
    sequence = []
    if terminal != 'dumb':
        sequence.append(('Selecione um ou varios tiers; Enter confirma.', '0' if tier_menu_keys is None else tier_menu_keys))
    if terminal == 'dumb' or tier_menu_keys is None:
        sequence.append(('Tiers deste servidor (', roles))
    sequence.append(('Ambiente (' if terminal == 'dumb' else 'Selecione apenas um ambiente. Nenhum esta marcado ainda.', environment_answer))
    if metadata_tier:
        sequence += [('Cliente: ', 'Fixture Shell'), ('Website oficial do cliente (', 'https://www.example.com/'),
                     ('Autor do documento (', 'Fixture Report Author')]
    sequence += [('Diretoria de resultados [', str(output) if output_answer is None else output_answer)]
    sequence += [
        ('SASHome ', str(sas_home) if sas_home_answer is None else str(sas_home_answer)),
        ('SASConfig/SASCFG (', str(config) if config_answer is None else str(config_answer)),
    ]
    launcher = sas_home / 'SASFoundation/9.4/sas'
    if sas_required and '--sas-executable' not in cli_args and '--skip-sas' not in cli_args and not os.access(launcher, os.X_OK):
        sequence.append(('Executável SAS (', executable_answer if executable_answer is not None else str(fake) if fake else ''))
    if batch_config_answer not in (None, '') and not expect_batch_prompt:
        cli_args = (*cli_args, '--sas-config', batch_config_answer)
    if fake and expect_batch_prompt:
        sequence.append(('Configuração batch (sasv9.cfg)', batch_config_answer or ''))
    if metadata_answer == '-':
        cli_args = (*cli_args, '--skip-metadata')
    if fake and '--skip-metadata' not in cli_args and metadata_tier and not automatic_metadata:
        if metadata_prompt:
            sequence.append(('Metadata Server (', metadata_answer if metadata_answer is not None else 'metadata.fixture.example'))
        elif metadata_answer:
            cli_args = (*cli_args, '--metadata-server', metadata_answer)
        if not (metadata_prompt and metadata_answer == ''):
            sequence += [('Porta Metadata [', metadata_port_answer if metadata_port_answer is not None else '' if metadata_defaults else '8561'),
                         ('Repositório Metadata [', metadata_repository_answer if metadata_repository_answer is not None else '' if metadata_defaults else 'Foundation'), ('Tipo de conta (', 'technical'),
                         ('Utilizador Metadata ', metadata_user_answer)]
            if metadata_user_answer not in ('', '-'):
                sequence += [('Ficheiro CA ', '-'), ('Password Metadata (oculta): ', PASSWORD)]
    sequence += [('Iniciar a recolha? [S/n]: ', answer)
                 for answer in (confirm if isinstance(confirm, (list, tuple)) else [confirm])]
    optional_dialogue = {
        'Configuração Grid/LSF (': '-',
        'Configuração Grid/LSF [': '-',
        'Incluir também esses ficheiros? [S/n]: ': include_additional,
    }
    optional_positions = {prompt: 0 for prompt in optional_dialogue}
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
    original = termios.tcgetattr(slave)
    process_env = environment(tools, tmp_path)
    process_env['TERM'] = terminal
    process_env.update(env_overrides or {})
    flags = [] if bare else ['--command-timeout', '1', '--scan-seconds', '5',
                             '--sas-timeout', '2' if mode == 'timeout' else '8',
                             '--file-content', 'extracts', *map(str, cli_args)]
    proc = subprocess.Popen(['/bin/sh', str(SCRIPT), *flags],
                            stdin=slave, stdout=slave, stderr=slave, cwd=tmp_path,
                            env=process_env, start_new_session=True)
    received = bytearray()
    position, cursor, query_position = 0, 0, 0
    deadline = time.monotonic() + timeout
    password_was_hidden = None
    interrupted = False
    try:
        while time.monotonic() < deadline:
            ready, _, _ = select.select([master], [], [], 0.1)
            if ready:
                try:
                    chunk = os.read(master, 65536)
                except OSError:
                    chunk = b''
                received.extend(chunk)
            text = received.decode('utf-8', errors='replace')
            query = text.find('\x1b[6n', query_position)
            if query >= 0:
                os.write(master, b'\x1b[24;1R')
                query_position = query + len('\x1b[6n')
            optional_answered = False
            for prompt, answer in optional_dialogue.items():
                found = text.find(prompt, optional_positions[prompt])
                if found >= 0:
                    os.write(master, answer.encode() + b'\n')
                    optional_positions[prompt] = found + len(prompt)
                    optional_answered = True
                    break
            if not optional_answered and position < len(sequence):
                prompt, answer = sequence[position]
                found = text.find(prompt, cursor)
                if found >= 0:
                    if prompt.startswith('Password'):
                        password_was_hidden = not bool(termios.tcgetattr(slave)[3] & termios.ECHO)
                    if callable(answer):
                        answer(proc, slave)
                    else:
                        os.write(master, answer if isinstance(answer, bytes) else answer.encode() + b'\n')
                    cursor = found + len(prompt)
                    position += 1
            if interrupt_after and interrupt_after.exists() and not interrupted:
                proc.terminate()
                interrupted = True
            if proc.poll() is not None:
                while select.select([master], [], [], 0)[0]:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    received.extend(chunk)
                break
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=8)
            pytest.fail('Interactive shell timed out; last output: ' + received.decode(errors='replace')[-1000:])
        restored = termios.tcgetattr(slave)
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait(timeout=5)
        os.close(master); os.close(slave)
    early_expected = expect_early_failure and proc.returncode != 0 and position == len(sequence) - 1
    assert position == len(sequence) or early_expected, (position, sequence[position:], received.decode(errors='replace')[-1000:])
    assert bool(original[3] & termios.ECHO) == bool(restored[3] & termios.ECHO)
    return proc.returncode, received.decode('utf-8', errors='replace'), output, password_was_hidden


@pytest.mark.parametrize('destination_choice', ['default', 'cli', 'prompt'])
def test_output_directory_default_is_next_to_script_and_overrides_remain_optional(tmp_path, monkeypatch, destination_choice):
    copied = tmp_path / 'Collector with spaces'
    shutil.copytree(SCRIPT.parent, copied)
    monkeypatch.setitem(globals(), 'SCRIPT', copied / 'collect_sas94.sh')
    default = copied / 'SAS94-RESULTADOS_Metadata_Compute'
    cli_output = tmp_path / 'CLI results'
    prompt_output = tmp_path / 'Chosen results'
    expected = {'default': default, 'cli': cli_output, 'prompt': prompt_output}[destination_choice]
    args = () if destination_choice == 'default' else ('--output-root', cli_output)
    answer = str(prompt_output) if destination_choice == 'prompt' else ''
    code, transcript, _, _ = interactive(tmp_path, output=expected, output_answer=answer, cli_args=args)
    assert code == 0, transcript
    suggested = default if destination_choice == 'default' else cli_output
    assert f'Diretoria de resultados [{suggested}]' in transcript
    assert f'Resultados: {expected}' in transcript
    directory, archives, bundle = package(expected)
    assert archives and bundle['package_verification']['verified']
    assert_no_secret(directory, transcript)
    assert_restricted_modes(expected)
    assert not (tmp_path / 'SAS94-RESULTADOS').exists(), 'The default must not depend on cwd'
    for unused in {default, cli_output, prompt_output} - {expected}:
        assert not unused.exists()


def test_unattended_collection_also_defaults_to_directory_next_to_script(tmp_path, monkeypatch):
    copied = tmp_path / 'Collector with spaces'
    shutil.copytree(SCRIPT.parent, copied)
    monkeypatch.setitem(globals(), 'SCRIPT', copied / 'collect_sas94.sh')
    path = tools_path(tmp_path, optional=('sha256sum', 'gzip'))
    result = subprocess.run(
        ['/bin/sh', str(SCRIPT), '--non-interactive', '--yes', '--client', 'Default fixture',
         '--environment', 'TEST', '--roles', '2', '--config-root', str(fixture_config(tmp_path)),
         '--offline', '--command-timeout', '1', '--scan-seconds', '5', '--file-content', 'extracts'],
        cwd=tmp_path, env=environment(path, tmp_path), capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stderr
    _, archives, bundle = package(copied / 'SAS94-RESULTADOS_Compute')
    assert archives and bundle['package_verification']['verified']
    assert not (tmp_path / 'SAS94-RESULTADOS').exists()


def test_default_interactive_dialog_launches_both_sas_programs_and_hides_credentials(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, confirm='')
    assert code == 0, transcript
    assert hidden is True, 'Echo must be disabled before the password prompt is shown'
    assert transcript.count('Iniciar a recolha?') == 1
    assert 'Iniciar a recolha? [S/n]:' in transcript
    assert 'Recolha cancelada' not in transcript
    directory, archives, bundle = package(output)
    assert archives and bundle['package_verification']['verified']
    for phase in ('runtime', 'metadata'):
        args = (trace / (phase + '-argv.txt')).read_text()
        env = (trace / (phase + '-env.txt')).read_text()
        assert PASSWORD not in args + env
        assert 'fixture_tech' not in args + env
        argv = args.splitlines()
        assert len(argv) == 3 and argv[1] == '-log'
        assert Path(argv[0]).name == 'driver.sas' and Path(argv[2]).name == 'batch.log'
        modes = (trace / (phase + '-modes.txt')).read_text().splitlines()
        assert any(line.startswith('-rw-------') and line.endswith('/driver.sas') for line in modes)
        assert any(line.startswith('drwx------') and line.endswith('/' + phase) for line in modes)
        assert any(line.startswith('-rw-------') and line.endswith('/connection.secret') for line in modes)
        assert not Path(argv[0]).exists()
    assert (trace / 'metadata-secret-sha.txt').read_text().split()[0] == hashlib.sha256(PASSWORD.encode()).hexdigest()
    assert any(e.get('probe') == 'sas_runtime_validation' and e['status'] == 'completed' for e in events(directory))
    # The malicious synthetic metadata cell is omitted; it must not become data.
    assert any(f['key'] == 'inventory.shell_endpoints' for f in bundle['facts'])
    assert_no_secret(directory, transcript)
    assert_restricted_modes(output)


def default_permissive_acl(directory):
    """Use optional installed Linux libacl in the harness; never on the target."""
    import ctypes
    import ctypes.util

    library = ctypes.util.find_library('acl')
    if not library:
        pytest.skip('Optional Linux libacl is unavailable for the actual inherited-ACL test')
    acl = ctypes.CDLL(library, use_errno=True)
    acl.acl_from_text.argtypes = [ctypes.c_char_p]
    acl.acl_from_text.restype = ctypes.c_void_p
    acl.acl_set_file.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p]
    acl.acl_set_file.restype = ctypes.c_int
    acl.acl_free.argtypes = [ctypes.c_void_p]
    acl.acl_free.restype = ctypes.c_int
    value = acl.acl_from_text(b'user::rwx,user:65534:rwx,group::rwx,mask::rwx,other::rwx')
    assert value, 'Cannot parse the fixture default ACL'
    try:
        code = acl.acl_set_file(os.fsencode(directory), 0x4000, value)  # Linux ACL_TYPE_DEFAULT
        if code:
            pytest.skip('Test filesystem cannot apply a default POSIX ACL: errno={}'.format(ctypes.get_errno()))
    finally:
        acl.acl_free(value)
    previous = os.umask(0o077)
    probe = directory / 'acl-inheritance-probe'
    try:
        probe.write_text('Fixture only: demonstrates umask is insufficient with this inherited ACL')
    finally:
        os.umask(previous)
    assert stat.S_IMODE(probe.stat().st_mode) & 0o077, 'Fixture did not reproduce permissive ACL inheritance'
    probe.unlink()


def test_inherited_default_acl_is_restricted_for_sas_credentials_and_final_outputs(tmp_path):
    output = tmp_path / 'results-with-inherited-default-acl'
    output.mkdir(mode=0o700)
    default_permissive_acl(output)
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, actual_output, hidden = interactive(tmp_path, fake=executable, output=output)
    assert code == 0, transcript
    assert hidden is True
    directory, _, _ = package(actual_output)
    for phase in ('runtime', 'metadata'):
        recorded = (trace / (phase + '-modes.txt')).read_text().splitlines()
        assert any(line.startswith('-rw-------') and line.endswith('/driver.sas') for line in recorded)
        assert any(line.startswith('drwx------') and line.endswith('/' + phase) for line in recorded)
        assert any(line.startswith('-rw-------') and line.endswith('/connection.secret') for line in recorded)
    assert_no_secret(directory, transcript)
    assert_restricted_modes(output)


@pytest.mark.parametrize('behavior', ['refused', 'ineffective_success'])
@pytest.mark.parametrize('target_kind', ['private_directory', 'credential_file'])
def test_inability_to_enforce_private_modes_stops_before_saving_credentials(tmp_path, behavior, target_kind):
    tools = tools_path(tmp_path, optional=('sha256sum', 'gzip', 'stty', 'setsid', 'basename'))
    chmod = tools / 'chmod'
    chmod.unlink()
    audit = tmp_path / 'chmod-audit.txt'
    program = '''#!/bin/sh
target=
for argument do target=$argument; done
case __TARGET_KIND__:$target in
 private_directory:*/.sas94-private-*|credential_file:*/connection.secret)
   if [ -s "$target/connection.secret" ] || { [ -f "$target" ] && [ -s "$target" ]; }; then
     printf 'credential_data_already_present\\n' >> __AUDIT__
   fi
   printf 'restriction_attempted\\n' >> __AUDIT__
   if [ __BEHAVIOR__ = refused ]; then exit 1; fi
   if [ -d "$target" ]; then __CHMOD__ 0777 "$target"; else __CHMOD__ 0666 "$target"; fi
   exit 0;;
esac
exec __CHMOD__ "$@"
'''
    program = program.replace('__AUDIT__', shlex.quote(str(audit)))
    program = program.replace('__BEHAVIOR__', shlex.quote(behavior))
    program = program.replace('__TARGET_KIND__', shlex.quote(target_kind))
    program = program.replace('__CHMOD__', shlex.quote(shutil.which('chmod')))
    chmod.write_text(program)
    chmod.chmod(0o700)
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, tools=tools, expect_early_failure=True)
    assert code != 0, 'Collector must refuse an output filesystem that cannot enforce private modes'
    assert hidden is True
    assert audit.read_text().splitlines() == ['restriction_attempted']
    assert not list(trace.glob('*pid'))
    assert not list(output.glob('.sas94-private-*'))
    assert not list(output.glob('*.tar*'))
    assert not list(output.rglob('connection.secret'))
    assert_no_secret(output, transcript)


def test_metadata_prompts_detect_selected_configuration_values_and_accept_enter(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    values = ('detected.metadata.fixture.example', '18561', 'DetectedRepository')
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, metadata_defaults=values)
    assert code == 0, transcript
    assert hidden is True
    assert 'Metadata Server (' not in transcript and 'Metadata Server [' not in transcript
    assert 'Consulta Metadata: ' + values[0] in transcript
    for prompt, value in zip(('Porta Metadata', 'Repositório Metadata'), values[1:]):
        assert '{} [{}]'.format(prompt, value) in transcript
    assert (trace / 'metadata-connection.txt').read_text().splitlines() == list(values)
    summary = transcript.split('--- Confirmar recolha ---', 1)[1].split('Iniciar a recolha?', 1)[0]
    assert 'Servidor Metadata: ' + values[0] in summary
    assert 'Repositório' not in summary and values[2] not in summary
    assert 'Configurações SAS/Web (incluindo a configuração dos logs).' in summary
    assert 'localizações dos logs' not in summary
    directory, _, _ = package(output)
    assert_no_secret(directory, transcript)


def test_dialogue_omits_report_details_and_uses_automatically_detected_server(tmp_path):
    code, transcript, output, _ = interactive(tmp_path, environment_answer='4')
    assert code == 0, transcript
    assert 'Detalhes opcionais' not in transcript and 'Preencher participantes' not in transcript
    assert 'Participantes do cliente:' not in transcript and 'Alterações nesta máquina:' not in transcript
    assert 'Servidor detetado automaticamente:' in transcript
    assert 'Referência da recolha [' not in transcript and 'Nome do servidor [' not in transcript
    directory, _, bundle = package(output)
    envelope = json.loads((directory / 'collection.json').read_text())
    assert envelope['server_label'] == envelope['hostname'] == os.uname().nodename
    assert envelope['environment'] == 'Production'
    assert not any(f['key'] in {'engagement.customer_contacts', 'report.custom_changes'} for f in bundle['facts'])


def test_invalid_final_confirmation_reprompts_before_accepting_explicit_no(tmp_path):
    code, transcript, output, _ = interactive(tmp_path, confirm=['maybe', 'NÃO'])
    assert code == 0, transcript
    assert transcript.count('Iniciar a recolha? [S/n]:') == 2
    assert 'Resposta inválida.' in transcript and 'Recolha cancelada' in transcript
    assert not output.exists()


@pytest.mark.parametrize('termination,expected_code', [('eof', 2), ('sigterm', 130)])
def test_final_confirmation_eof_or_signal_does_not_accept_default_yes(tmp_path, termination, expected_code):
    executable, trace = make_fake_sas(tmp_path)
    action = b'\x04' if termination == 'eof' else lambda process, slave: process.terminate()
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, confirm=action)
    assert code == expected_code, transcript
    assert transcript.count('Iniciar a recolha? [S/n]:') == 1
    assert hidden is True and PASSWORD not in transcript
    if termination == 'eof':
        assert 'Entrada terminada antes da confirmação.' in transcript
    # Abrupt termination retains the read-only preview diagnostics, but must
    # neither start the collection nor publish a completed/validated package.
    assert not list(output.glob('*.tar*'))
    assert not list(output.glob('.sas94-private-*'))
    assert not list(output.rglob('collection.json'))
    assert_no_secret(output, transcript)
    assert_restricted_modes(output)
    assert not list(trace.glob('runtime*pid'))
    assert all(not running(int(path.read_text().strip())) for path in trace.glob('*pid'))


@pytest.mark.parametrize('batch_answer', ['', '-'])
def test_batch_automatic_default_and_explicit_cli_skip_keep_sas_running(tmp_path, batch_answer):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, batch_config_answer=batch_answer, metadata_answer='-')
    assert code == 0, transcript
    args = (trace / 'runtime-argv.txt').read_text().splitlines()
    assert '-config' not in args
    assert len(args) == 3 and args[1] == '-log'
    assert 'Metadata Server [' not in transcript
    assert 'Consulta Metadata:' not in transcript
    assert 'Password Metadata (oculta):' not in transcript
    assert not (trace / 'metadata-argv.txt').exists()
    _, _, bundle = package(output)
    assert bundle['package_verification']['verified']
    assert 'sas.paths.batch_config' not in {f['key'] for f in bundle['facts']}


def test_enter_without_metadata_suggestion_skips_query_and_keeps_local_evidence(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    def without_metadata(config):
        (config / 'SASApp/WorkspaceServer/sasv9.cfg').write_text('-MEMSIZE 4G\n')
    code, transcript, output, hidden = interactive(
        tmp_path, fake=executable, config_setup=without_metadata, metadata_answer='', metadata_prompt=True)
    assert code == 0, transcript
    assert 'Metadata Server (Enter para saltar)' in transcript
    assert 'Sem consulta Metadata.' in transcript
    assert hidden is None and 'Password Metadata (oculta):' not in transcript
    assert not (trace / 'metadata-argv.txt').exists()
    assert (trace / 'runtime-argv.txt').exists()
    _, _, bundle = package(output)
    assert any(f['key'] == 'system.hostname' for f in bundle['facts'])


def test_referenced_certificates_keep_configuration_paths_without_reading_material(tmp_path):
    openssl = shutil.which('openssl')
    if not openssl:
        pytest.skip('OpenSSL is optional, required for this certificate integration test')
    tools = tools_path(tmp_path, optional=('openssl', 'sha256sum'))
    config = fixture_config(tmp_path)
    external = tmp_path / 'external-public-certificates'
    external.mkdir()
    certificates = []
    keys = []
    for index in (1, 2):
        cert, key = external / 'cert-{}.pem'.format(index), external / 'key-{}.pem'.format(index)
        subprocess.run([openssl, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-keyout', str(key), '-out', str(cert), '-days', '1',
                        '-subj', '/CN=collector-fixture-{}.example'.format(index)],
                       check=True, capture_output=True, timeout=15)
        certificates.append(cert.read_text())
        keys.append(key.read_text())
    chain = external / 'referenced-chain.pem'
    chain.write_text(certificates[0] + keys[0] + certificates[1])
    der = external / 'referenced-cert.der'
    subprocess.run([openssl, 'x509', '-in', str(external / 'cert-2.pem'),
                    '-outform', 'DER', '-out', str(der)], check=True, capture_output=True, timeout=10)
    (config / 'SASApp/WorkspaceServer/sasv9.cfg').write_text(
        '-SSLCALISTLOC "{}"\n-SSLCERTLOC "{}"\n'.format(chain, der))
    result, destination = run(tmp_path, '--offline', '--config-root', config, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(destination)
    rows = [json.loads(line) for line in (directory / 'collection/security/facts.jsonl').read_text().splitlines()]
    observed = [row for row in rows if row['key'] == 'security.certificates']
    assert observed == []
    source_paths = {source['path'] for source in bundle['sources']}
    assert str(chain) not in source_paths and str(der) not in source_paths
    cfg = [json.loads(line) for line in (directory / 'collection/sas_configuration/facts.jsonl').read_text().splitlines()]
    evidence = json.dumps(cfg)
    assert str(chain) in evidence and str(der) in evidence
    exported = '\n'.join(path.read_text() for path in directory.rglob('*') if path.is_file())
    for private_key in keys:
        assert 'PRIVATE KEY-----' not in exported
        assert private_key.splitlines()[1] not in exported
    assert 'BEGIN CERTIFICATE' not in exported


def test_real_development_linux_hardware_has_actual_host_and_file_provenance(tmp_path):
    result, destination = run(tmp_path, '--client', 'Development host validation', '--environment', 'LOCAL',
                              '--roles', 'custom', '--server-label', 'Local development host; not BIC', '--skip-sas')
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(destination)
    envelope = json.loads((directory / 'collection.json').read_text())
    hostname = os.uname().nodename
    assert envelope['mode'] == 'live_linux_host'
    assert envelope['client'] == 'Development host validation'
    assert envelope['hostname'] == hostname
    assert envelope['server_label'] == 'Local development host; not BIC'
    assert {row['hostname'] for row in bundle['hosts']} == {hostname}
    sources = {row['id']: row for row in bundle['sources']}
    memory = next(row for row in bundle['facts'] if row['key'] == 'system.memory.bytes')
    memory_kib = int(next(line for line in Path('/proc/meminfo').read_text().splitlines()
                          if line.startswith('MemTotal:')).split()[1])
    assert memory['value'] == memory_kib * 1024
    assert memory['status'] == 'confirmed' and memory['scope']['host'] == hostname
    assert memory['evidence_class'] == 'live_system'
    memory_source = sources[memory['source']['source_id']]
    assert memory_source['path'] == '/proc/meminfo'
    assert memory_source['collection_host'] == hostname
    assert memory['source']['locator'] == 'MemTotal' and memory['source']['line'] > 0
    logical = next(row for row in bundle['facts'] if row['key'] == 'system.cpu.logical')
    expected = sum(1 for line in Path('/proc/cpuinfo').read_text().splitlines()
                   if line.split(':', 1)[0].strip() == 'processor')
    assert logical['value'] == expected
    assert sources[logical['source']['source_id']]['path'] == '/proc/cpuinfo'
    assert_no_secret(directory, result.stdout + result.stderr)


def test_operator_can_cancel_after_read_only_preview_without_runtime_or_published_output(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, confirm='n')
    assert code == 0 and 'cancelada' in transcript
    assert hidden is True
    assert PASSWORD not in transcript
    assert not output.exists()
    assert not list(trace.glob('runtime*pid'))
    for path in trace.glob('*pid'):
        assert not running(int(path.read_text().strip()))


def test_interactive_missing_sas_skips_password_and_still_saves_package(tmp_path):
    code, transcript, output, hidden = interactive(tmp_path)
    assert code == 0, transcript
    assert hidden is None and 'Password Metadata' not in transcript
    directory, _, _ = package(output)
    assert any(e.get('probe') == 'sas_session' and e['outcome'] == 'SKIPPED' for e in events(directory))


def running(pid):
    try:
        state = Path('/proc/{}/stat'.format(pid)).read_text().split(') ', 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state not in {'Z', 'X'}


@pytest.mark.parametrize('mode', ['metadata_failure', 'timeout'])
def test_sas_failures_preserve_linux_package_and_clean_private_processes(tmp_path, mode):
    executable, trace = make_fake_sas(tmp_path, mode=mode)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, mode=mode)
    assert code == 0, transcript
    assert hidden is True
    directory, _, bundle = package(output)
    assert any(row['key'] == 'system.hostname' for row in bundle['facts'])
    assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'
    assert any(e['status'] in {'partial', 'failed'} and e.get('probe', '').startswith('sas_')
               for e in events(directory))
    for path in trace.glob('*pid'):
        assert not running(int(path.read_text().strip()))
    assert_no_secret(directory, transcript)


def test_sigterm_removes_private_credentials_and_sas_descendants(tmp_path):
    executable, trace = make_fake_sas(tmp_path, mode='timeout')
    code, transcript, output, hidden = interactive(tmp_path, fake=executable,
                                                interrupt_after=trace / 'child-pid')
    assert code == 130, transcript
    assert hidden is True
    assert not list(output.glob('.sas94-private-*'))
    for path in trace.glob('*pid'):
        assert not running(int(path.read_text().strip()))
    directories = [p for p in output.iterdir() if p.is_dir()]
    assert len(directories) == 1
    assert not list(output.glob('*.tar*'))
    assert_no_secret(directories[0], transcript)


def test_timeout_without_setsid_or_hash_tools_still_cleans_known_descendants(tmp_path):
    executable, trace = make_fake_sas(tmp_path, mode='timeout')
    tools = tools_path(tmp_path)
    assert not shutil.which('setsid', path=str(tools))
    started = time.monotonic()
    result, output = run(tmp_path, '--sas-executable', executable, '--sas-timeout', '1', tools=tools)
    assert result.returncode == 0, result.stderr
    assert time.monotonic() - started < 15
    directory, _, bundle = package(output)
    assert bundle['package_verification']['verified'] is False
    for path in trace.glob('*pid'):
        assert not running(int(path.read_text().strip()))
    assert any(e.get('probe') == 'sas_runtime' and e['status'] == 'partial' for e in events(directory))

"""Real /bin/sh entrypoint tests with synthetic SAS launchers, never real SAS.

SAS distributions can expose their batch launcher through a symbolic link.
Allowing that explicitly selected executable must not allow linked evidence or
output directories. The restricted child PATH has no Python or readlink.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from tests.test_sas94_shell_entry import (
    assert_no_secret,
    environment,
    events,
    interactive,
    make_fake_sas,
    package,
    run,
    SCRIPT,
    tools_path,
)


def traced_sas(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    program = executable.read_text()
    program = program.replace(
        'phase=${driver_directory##*/}',
        'phase=${driver_directory##*/}\nprintf \'%s\\n\' "$0" > "$trace/$phase-launcher.txt"',
    )
    executable.write_text(program)
    return executable, trace


def assert_batch_completed(directory, trace, launcher, phase='runtime'):
    assert (trace / (phase + '-launcher.txt')).read_text().strip() == str(launcher)
    facts = [json.loads(line) for line in
             (directory / 'collection/sas_installation/facts.jsonl').read_text().splitlines()]
    assert any(row['key'] == 'sas.paths.executable' and row['value'] == str(launcher)
               and row['source']['file'] == str(launcher) for row in facts)
    assert any(row.get('probe') == 'sas_' + phase
               and row['status'] == 'completed' for row in events(directory))
    if phase == 'runtime':
        assert any(row.get('probe') == 'sas_runtime_validation'
                   and row['status'] == 'completed' for row in events(directory))


@pytest.mark.parametrize('target_kind', ['relative', 'absolute'])
def test_sashome_automatically_uses_linked_launcher_and_runs_both_queries(tmp_path, target_kind):
    executable, trace = traced_sas(tmp_path)
    tools = tools_path(tmp_path, optional=('stty',))
    for absent in ('python', 'python3', 'readlink', 'realpath', 'jq', 'xmlstarlet'):
        assert shutil.which(absent, path=str(tools)) is None
    launcher = tmp_path / 'SASHome/SASFoundation/9.4/sas'

    def setup(home):
        launcher.parent.mkdir(parents=True)
        target = os.path.relpath(executable, launcher.parent) if target_kind == 'relative' else executable
        launcher.symlink_to(target)

    code, transcript, output, hidden = interactive(
        tmp_path, fake=launcher, tools=tools, sas_home_setup=setup, executable_answer='',
    )
    assert code == 0, transcript
    assert hidden is True
    assert 'Executável SAS: {}'.format(launcher) in transcript
    assert 'Executável SAS (' not in transcript
    assert 'Configuração batch (sasv9.cfg)' not in transcript
    assert 'Caminho indisponível, sem permissão ou com links simbólicos' not in transcript
    directory, archives, bundle = package(output)
    assert archives and bundle['facts']
    for phase in ('runtime', 'metadata'):
        assert_batch_completed(directory, trace, launcher, phase)
    # This shared fake injects a malicious credential-bearing metadata row;
    # validation must remain partial while valid endpoints are still parsed.
    assert any(row.get('probe') == 'sas_metadata_validation' and row['status'] == 'partial'
               for row in events(directory))
    assert any(row['key'] == 'inventory.shell_endpoints' for row in bundle['facts'])
    assert_no_secret(directory, transcript)


@pytest.mark.parametrize('layout', ['absolute', 'relative', 'chain', 'linked_parent'])
def test_explicit_cli_launcher_links_preserve_original_invocation_path(tmp_path, layout):
    executable, trace = traced_sas(tmp_path)
    launchers = tmp_path / 'launchers with spaces'
    launchers.mkdir()
    launcher = launchers / 'sas'
    if layout == 'linked_parent':
        actual = tmp_path / 'real launcher directory'
        actual.mkdir()
        executable.rename(actual / 'sas')
        linked = tmp_path / 'linked directory'
        linked.symlink_to(actual, target_is_directory=True)
        launcher = linked / 'sas'
    elif layout == 'chain':
        intermediate = launchers / 'sas-release'
        intermediate.symlink_to(executable)
        launcher.symlink_to('sas-release')
    else:
        launcher.symlink_to(os.path.relpath(executable, launchers) if layout == 'relative' else executable)
    result, output = run(tmp_path, '--sas-executable', launcher)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert_batch_completed(directory, trace, launcher)
    assert_no_secret(directory, result.stdout + result.stderr)


@pytest.mark.parametrize('linked', [False, True])
def test_noninteractive_sashome_discovers_executable_without_explicit_option(tmp_path, linked):
    executable, trace = traced_sas(tmp_path)
    home = tmp_path / 'SAS Home'
    launcher = home / 'SASFoundation/9.4/sas'
    launcher.parent.mkdir(parents=True)
    if linked:
        launcher.symlink_to(executable)
    else:
        executable.rename(launcher)
    result, output = run(tmp_path, '--sas-home', home)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert_batch_completed(directory, trace, launcher)


@pytest.mark.parametrize('kind', ['missing', 'dangling', 'loop', 'nonexecutable', 'directory', 'relative'])
def test_unavailable_explicit_launcher_keeps_linux_results(tmp_path, kind):
    launcher = tmp_path / 'sas'
    if kind == 'dangling':
        launcher.symlink_to(tmp_path / 'no-such-target')
    elif kind == 'loop':
        launcher.symlink_to('sas')
    elif kind == 'nonexecutable':
        launcher.write_text('#!/bin/sh\nexit 99\n')
        launcher.chmod(0o600)
    elif kind == 'directory':
        launcher.mkdir()
    elif kind == 'relative':
        launcher.write_text('#!/bin/sh\nexit 99\n')
        launcher.chmod(0o700)
        launcher = Path('sas')
    result, output = run(tmp_path, '--sas-executable', launcher)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert any(row['key'] == 'system.hostname' and row['status'] == 'confirmed'
               for row in bundle['facts'])
    assert any(row.get('probe') == 'sas_session' and row['status'] == 'not_available'
               for row in events(directory))
    assert json.loads((directory / 'validation/report.json').read_text())['status'] == 'partial'


@pytest.mark.parametrize('flag', ['--skip-sas', '--offline'])
def test_discoverable_sas_launcher_is_never_run_when_explicitly_skipped(tmp_path, flag):
    executable, trace = traced_sas(tmp_path)
    home = tmp_path / 'SASHome'
    launcher = home / 'SASFoundation/9.4/sas'
    launcher.parent.mkdir(parents=True)
    launcher.symlink_to(executable)
    result, output = run(tmp_path, '--sas-home', home, flag)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert not list(trace.glob('*-launcher.txt'))
    assert any(row.get('probe') == 'sas_session' and row['status'] == 'not_applicable'
               for row in events(directory))


def test_unattended_sashome_never_substitutes_an_unrelated_path_installation(tmp_path):
    executable, trace = traced_sas(tmp_path)
    tools = tools_path(tmp_path)
    (tools / 'sas').symlink_to(executable)
    home = tmp_path / 'selected-home-without-foundation'
    home.mkdir()
    result, output = run(tmp_path, '--sas-home', home, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert not list(trace.glob('*-launcher.txt'))
    assert any(row.get('probe') == 'sas_session' and row['status'] == 'not_available'
               for row in events(directory))


def test_interactive_invalid_executable_messages_allow_retry_and_omission(tmp_path):
    tools = tools_path(tmp_path)
    output = tmp_path / 'results'
    missing = tmp_path / 'missing'
    dangling = tmp_path / 'dangling'
    dangling.symlink_to(missing)
    directory = tmp_path / 'directory'
    directory.mkdir()
    nonexecutable = tmp_path / 'nonexecutable'
    nonexecutable.write_text('#!/bin/sh\nexit 99\n')
    nonexecutable.chmod(0o600)
    # The server is detected; the local tier is the only scope question.
    answers = ['Fixture Shell', '', 'TEST', '', str(output), '2', '-', '-',
               'relative/sas', str(missing), str(dangling), str(directory), str(nonexecutable), '-',
               '-', '-', '-', '-', '', '-', 's']
    result = subprocess.run(
        ['/bin/sh', str(SCRIPT), '--command-timeout', '1', '--scan-seconds', '5'],
        input='\n'.join(answers) + '\n', text=True, capture_output=True,
        env=environment(tools, tmp_path), cwd=tmp_path, timeout=45,
    )
    transcript = result.stdout + result.stderr
    assert result.returncode == 0, transcript
    for detail in ('caminho absoluto do executável SAS', 'Executável inexistente',
                   'O link do executável', 'não é um ficheiro regular', 'Sem permissão de execução'):
        assert detail in transcript
    assert 'Caminho indisponível, sem permissão ou com links simbólicos' not in transcript
    package(output)


@pytest.mark.parametrize('kind', ['sas_config', 'config_root', 'output_root'])
def test_executable_exception_does_not_allow_linked_configuration_or_output(tmp_path, kind):
    target = tmp_path / 'target'
    linked = tmp_path / 'linked'
    if kind == 'sas_config':
        target.write_text('-MEMSIZE 4G\n')
    else:
        target.mkdir()
    linked.symlink_to(target, target_is_directory=kind != 'sas_config')
    option = {'sas_config': '--sas-config', 'config_root': '--config-root', 'output_root': '--output-root'}[kind]
    result, output = run(tmp_path, '--offline', option, linked)
    assert result.returncode != 0
    assert not output.exists()
    if target.is_dir():
        assert list(target.iterdir()) == []


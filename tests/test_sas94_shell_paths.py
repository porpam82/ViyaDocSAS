"""Short path dialogue with real shell selection and simulated SAS execution."""
import shutil

import pytest

from tests.test_sas94_shell_entry import interactive, make_fake_sas, package, tools_path


def levels(root):
    first = root / 'Lev1'
    first.mkdir()
    shutil.move(root / 'SASApp', first / 'SASApp')
    second = root / 'Lev2/SASApp/WorkspaceServer'
    second.mkdir(parents=True)
    (second / 'sasv9.cfg').write_text('-MEMSIZE 8G\n')


def foundation(home, executable, *, config=True):
    directory = home / 'SASFoundation/9.4'
    directory.mkdir(parents=True)
    (directory / 'sas').symlink_to(executable)
    if config:
        (directory / 'sasv9.cfg').write_text('-MEMSIZE 1G\n')


@pytest.mark.parametrize('scope', ['root', 'Lev1'])
def test_foundation_paths_are_automatic_and_config_root_or_level_controls_collection(tmp_path, scope):
    executable, trace = make_fake_sas(tmp_path)
    launcher = tmp_path / 'SASHome/SASFoundation/9.4/sas'
    config = tmp_path / 'configuration'
    chosen = config if scope == 'root' else config / scope
    code, transcript, output, _ = interactive(
        tmp_path, fake=launcher, config_setup=levels, config_answer=chosen,
        sas_home_setup=lambda home: foundation(home, executable), metadata_answer='-')
    assert code == 0, transcript
    base_config = launcher.parent / 'sasv9.cfg'
    args = (trace / 'runtime-argv.txt').read_text().splitlines()
    assert len(args) == 3 and args[1] == '-log' and '-config' not in args
    assert 'Executável SAS:' not in transcript
    assert 'Configuração batch:' not in transcript
    assert 'Executável SAS (' not in transcript and 'Configuração batch (sasv9.cfg)' not in transcript
    assert 'SAS Software Depot (Enter para saltar):' not in transcript
    assert 'Deployment Plan (pasta ou plan.xml) (Enter para saltar):' not in transcript
    assert 'Omitir não apaga' not in transcript and 'Contém as configurações dos serviços' not in transcript
    _, _, bundle = package(output)
    assert bundle['package_verification']['verified']
    assert not any(f['key'] == 'sas.paths.batch_config' for f in bundle['facts'])
    assert any(f['key'] == 'sas.paths.foundation_config' and f['value'] == str(base_config) for f in bundle['facts'])
    paths = {s['path'] for s in bundle['sources']}
    assert str(config / 'Lev1/SASApp/WorkspaceServer/sasv9.cfg') in paths
    assert (str(config / 'Lev2/SASApp/WorkspaceServer/sasv9.cfg') in paths) == (scope == 'root')


@pytest.mark.parametrize('answer', ['select', 'skip'])
def test_multiple_batch_candidates_require_a_choice_or_allow_sas_defaults(tmp_path, answer):
    executable, trace = make_fake_sas(tmp_path)
    launcher = tmp_path / 'SASHome/SASFoundation/9.4/sas'
    chosen = tmp_path / 'configuration/Lev2/SASApp/WorkspaceServer/sasv9.cfg'
    code, transcript, output, _ = interactive(
        tmp_path, fake=launcher, config_setup=levels,
        sas_home_setup=lambda home: foundation(home, executable, config=False),
        expect_batch_prompt=True, batch_config_answer=str(chosen) if answer == 'select' else '',
        metadata_answer='-')
    assert code == 0, transcript
    assert 'Várias configurações batch encontradas:' in transcript
    args = (trace / 'runtime-argv.txt').read_text().splitlines()
    if answer == 'select':
        assert args[args.index('-config') + 1] == str(chosen)
    else:
        assert '-config' not in args and 'Configuração batch:' not in transcript
    _, _, bundle = package(output)
    batch = [f for f in bundle['facts'] if f['key'] == 'sas.paths.batch_config']
    assert bool(batch) == (answer == 'select')
    if batch:
        assert 'operator-selected' in batch[0]['source']['locator']


def test_missing_batch_configuration_can_be_skipped(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, expect_batch_prompt=True, metadata_answer='-',
        config_setup=lambda root: (root / 'SASApp/WorkspaceServer/sasv9.cfg').unlink())
    assert code == 0, transcript
    assert 'Várias configurações' not in transcript
    assert '-config' not in (trace / 'runtime-argv.txt').read_text().splitlines()
    package(output)


def test_explicit_batch_configuration_overrides_detected_foundation_default(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    launcher = tmp_path / 'SASHome/SASFoundation/9.4/sas'
    override = tmp_path / 'operator.cfg'
    override.write_text('-MEMSIZE 2G\n')
    code, transcript, output, _ = interactive(
        tmp_path, fake=launcher, sas_home_setup=lambda home: foundation(home, executable),
        cli_args=('--sas-config', override), metadata_answer='-')
    assert code == 0, transcript
    args = (trace / 'runtime-argv.txt').read_text().splitlines()
    assert args[args.index('-config') + 1] == str(override)
    assert 'Configuração batch (sasv9.cfg)' not in transcript
    package(output)


def test_missing_selected_home_launcher_does_not_use_another_sas_on_path(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    path = tools_path(tmp_path)
    (path / 'sas').symlink_to(executable)
    code, transcript, output, _ = interactive(tmp_path, tools=path)
    assert code == 0, transcript
    assert 'Executável SAS não encontrado automaticamente.' in transcript
    assert not list(trace.glob('*-pid'))
    package(output)

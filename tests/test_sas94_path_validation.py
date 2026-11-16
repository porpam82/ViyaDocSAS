"""Reject the wrong existing SAS directory before attempting any SAS query."""
import pytest

from tests.test_sas94_shell_entry import interactive, make_fake_sas, package
from tests.test_sas94_shell_paths import foundation


def test_sasconfig_is_rejected_as_sashome_and_correct_home_launches_sas(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    home = tmp_path / 'SASHome'
    wrong = tmp_path / 'configuration'
    launcher = home / 'SASFoundation/9.4/sas'
    code, text, output, _ = interactive(
        tmp_path, fake=launcher, sas_home_setup=lambda p: foundation(p, executable),
        sas_home_answer=f'{tmp_path / "missing"}\n{wrong}\n{home}', metadata_answer='-')
    assert code == 0, text
    assert 'Caminho inexistente:' in text
    assert 'Pasta não reconhecida como SASHome.' in text
    assert 'Executável SAS não encontrado automaticamente.' not in text
    assert (trace / 'runtime-argv.txt').exists()
    _, _, bundle = package(output)
    assert next(f['value'] for f in bundle['facts'] if f['key'] == 'sas.paths.executable') == str(launcher)


@pytest.mark.parametrize('invalid', ['home', 'empty', 'non_numeric_level'])
def test_config_requires_a_numbered_level_and_retries(tmp_path, invalid):
    bad = tmp_path / 'bad_config'
    bad.mkdir()
    if invalid == 'non_numeric_level':
        (bad / 'LevABC').mkdir()
        (bad / 'Lev2backup').mkdir()
    wrong = tmp_path / 'SASHome' if invalid == 'home' else bad
    code, text, output, _ = interactive(tmp_path, config_answer=f'{wrong}\n{tmp_path / "configuration"}')
    assert code == 0, text
    assert 'Pasta de configuração inválida: deve conter Lev1, Lev2, etc.' in text
    package(output)


@pytest.mark.parametrize('direct', [False, True])
def test_any_numbered_config_level_is_accepted(tmp_path, direct):
    selected = tmp_path / 'configuration'
    if direct:
        selected /= 'Lev123'
    code, text, output, _ = interactive(
        tmp_path, config_setup=lambda p: (p / 'Lev123').mkdir(), config_answer=selected)
    assert code == 0, text
    assert 'Pasta de configuração inválida' not in text
    package(output)


def test_web_only_sashome_does_not_require_foundation(tmp_path):
    def web_home(home):
        (home / 'SASDeploymentManager/9.4').rmdir()
        (home / 'SASWebApplicationServer/9.4').mkdir(parents=True)
    code, text, output, _ = interactive(tmp_path, roles='3', sas_home_setup=web_home)
    assert code == 0, text
    assert 'Pasta não reconhecida como SASHome' not in text
    package(output)


@pytest.mark.parametrize('kind,expected', [
    ('file', 'Este caminho não é uma pasta:'),
    ('symlink', 'O caminho contém um link simbólico:'),
    ('permission', 'Sem permissão para aceder à pasta:'),
])
def test_directory_failures_have_specific_messages(tmp_path, kind, expected):
    bad = tmp_path / 'bad'
    if kind == 'file':
        bad.write_text('not a directory')
    elif kind == 'symlink':
        bad.symlink_to(tmp_path / 'SASHome')
    else:
        bad.mkdir()
        bad.chmod(0)
    try:
        code, text, output, _ = interactive(tmp_path, sas_home_answer=f'{bad}\n{tmp_path / "SASHome"}')
    finally:
        if kind == 'permission':
            bad.chmod(0o700)
    assert code == 0, text
    assert expected in text
    package(output)

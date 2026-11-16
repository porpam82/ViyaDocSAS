"""Short setup prompts still resolve files and real connection arguments."""
import shutil

import pytest

from tests.test_sas94_shell_entry import interactive, make_fake_sas, package, run, assert_no_secret
from tests.test_sas94_shell_paths import foundation


@pytest.mark.parametrize('kind', ['folder', 'file', 'folder_slash'])
def test_plan_prompt_resolves_a_folder_or_accepts_the_file(tmp_path, kind):
    folder = tmp_path / 'Plan SID'
    folder.mkdir()
    plan = folder / 'plan.xml'
    plan.write_text('<Plan/>\n')
    answer = str(plan) if kind == 'file' else str(folder) + ('/' if kind == 'folder_slash' else '')
    code, transcript, output, _ = interactive(tmp_path, plan_answer=answer)
    assert code == 0, transcript
    assert 'Caminho indisponível' not in transcript
    assert 'Diretoria adicional de logs (' not in transcript
    assert 'Diretoria adicional de configurações/certificados (' not in transcript
    assert 'Outra raiz SAS (' not in transcript
    _, _, bundle = package(output)
    chosen = next(f for f in bundle['facts'] if f['key'] == 'sas.plan_file')
    assert chosen['value'] == str(plan) and chosen['status'] == 'confirmed'


def test_plan_folder_without_readable_plan_retries_then_accepts_valid_folder(tmp_path):
    empty = tmp_path / 'empty'
    empty.mkdir()
    folder = tmp_path / 'valid'
    folder.mkdir()
    (folder / 'plan.xml').write_text('<Plan/>\n')
    code, transcript, output, _ = interactive(tmp_path, plan_answer=f'{empty}\n{folder}')
    assert code == 0, transcript
    assert 'Não foi encontrado um plan.xml legível nessa pasta.' in transcript
    package(output)


def test_plan_folder_also_works_with_explicit_cli(tmp_path):
    folder = tmp_path / 'Plan SID'
    folder.mkdir()
    (folder / 'plan.xml').write_text('<Plan/>\n')
    result, output = run(tmp_path, '--plan', folder, '--skip-sas')
    assert result.returncode == 0, result.stderr
    _, _, bundle = package(output)
    assert next(f['value'] for f in bundle['facts'] if f['key'] == 'sas.plan_file') == str(folder / 'plan.xml')


def metadata_tree(root, *, conflicting=False):
    # Model the parent SASConfig path used by the operator, with the actual
    # connection held in SASMeta rather than Foundation's base configuration.
    first = root / 'Lev1'
    first.mkdir()
    shutil.move(root / 'SASApp', first / 'SASApp')
    (first / 'SASApp/WorkspaceServer/sasv9.cfg').write_text('-MEMSIZE 4G\n')
    meta = first / 'SASMeta'
    meta.mkdir()
    text = '-METASERVER metadata-alias.fixture.example\n-METAPORT 18561\n-METAREPOSITORY "Repository A"\n'
    (meta / 'sasv9.cfg').write_text(text)
    if conflicting:
        second = root / 'Lev2/SASMeta'
        second.mkdir(parents=True)
        (second / 'sasv9.cfg').write_text(text.replace('metadata-alias.fixture.example', 'another.fixture.example'))


@pytest.mark.parametrize('scope', ['root', 'Lev1'])
def test_metadata_connection_is_read_from_config_without_server_question(tmp_path, scope):
    executable, trace = make_fake_sas(tmp_path)
    launcher = tmp_path / 'SASHome/SASFoundation/9.4/sas'
    selected = tmp_path / 'configuration'
    if scope != 'root':
        selected /= scope
    code, transcript, output, hidden = interactive(
        tmp_path, fake=launcher, roles='1,2', config_setup=metadata_tree, config_answer=selected,
        sas_home_setup=lambda home: foundation(home, executable),
        metadata_defaults=None, metadata_port_answer='', metadata_repository_answer='')
    assert code == 0 and hidden is True, transcript
    assert 'Metadata Server (' not in transcript and 'Metadata Server [' not in transcript
    assert 'Executável SAS:' not in transcript and 'Configuração batch:' not in transcript
    assert (trace / 'metadata-connection.txt').read_text().splitlines() == [
        'metadata-alias.fixture.example', '18561', 'Repository A']
    directory, _, bundle = package(output)
    assert bundle['package_verification']['verified']
    assert_no_secret(directory, transcript)


def test_conflicting_metadata_hosts_require_explicit_connection(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, config_setup=lambda root: metadata_tree(root, conflicting=True),
        metadata_prompt=True, metadata_answer='chosen.fixture.example')
    assert code == 0, transcript
    assert 'Ligação Metadata ambígua' in transcript and 'Metadata Server (Enter para saltar)' in transcript
    assert (trace / 'metadata-connection.txt').read_text().splitlines() == [
        'chosen.fixture.example', '8561', 'Foundation']
    package(output)


@pytest.mark.parametrize('problem', ['conflict_in_file', 'linked_file', 'scan_limit'])
def test_incomplete_or_ambiguous_metadata_scan_does_not_use_a_partial_connection(tmp_path, problem):
    executable, trace = make_fake_sas(tmp_path)
    def setup(root):
        other = root / 'SASMeta'
        other.mkdir()
        if problem == 'conflict_in_file':
            (other / 'sasv9.cfg').write_text('-metaserver one.example\n-metaserver two.example\n')
        elif problem == 'linked_file':
            (other / 'sasv9.cfg').symlink_to(root / 'SASApp/WorkspaceServer/sasv9.cfg')
        else:
            for index in range(65):
                context = root / f'Context{index}'
                context.mkdir()
                (context / 'sasv9.cfg').write_text('-metaserver metadata.fixture.example\n')
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, config_setup=setup, metadata_prompt=True,
        metadata_answer='chosen.fixture.example')
    assert code == 0, transcript
    assert 'Ligação Metadata ambígua' in transcript
    assert (trace / 'metadata-connection.txt').read_text().splitlines()[0] == 'chosen.fixture.example'
    package(output)


def test_metadata_tier_alone_does_not_invent_connection_hostname(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    def no_connection(root):
        (root / 'SASApp/WorkspaceServer/sasv9.cfg').write_text('-MEMSIZE 4G\n')
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, roles='1', config_setup=no_connection,
        metadata_prompt=True, metadata_answer='')
    assert code == 0, transcript
    assert 'Metadata Server (Enter para saltar)' in transcript
    assert not (trace / 'metadata-argv.txt').exists()
    package(output)


def test_enter_at_metadata_user_skips_query_but_keeps_runtime_and_package(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, metadata_user_answer='')
    assert code == 0 and hidden is None, transcript
    assert 'Password Metadata' not in transcript and not (trace / 'metadata-argv.txt').exists()
    assert (trace / 'runtime-argv.txt').exists()
    package(output)

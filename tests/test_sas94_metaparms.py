"""Literal connection loading and automatic SAS execution in the shipped shell."""
import hashlib
import subprocess

import pytest

from tests.test_sas94_shell_entry import (
    ROOT, assert_no_secret, assert_restricted_modes, events, interactive,
    make_fake_sas, package, run,
)

SECRET = '{sas002}SYNTHETIC_PRIVATE_48'
SOURCE = """/* Connection fixture, never execute this file. */
options metaserver='metadata.fixture.example'
metaport=18561
metaprotocol='bridge'
metauser='fixture_admin@saspw'
metapass='{secret}'
metarepository='Repository A'
metaconnect='NONE'
;
"""


def parse(text, mode='public'):
    return subprocess.run(['awk', '-v', 'mode=' + mode, '-f',
                           str(ROOT / 'collectors/sas94/parse_metaparms.awk')],
                          input=text, capture_output=True, text=True, timeout=5)


@pytest.mark.parametrize('secret', [SECRET, "quotes'\"%&;spaces", 'plain-local-fixture'])
def test_literal_parser_separates_connection_fields_from_password(secret):
    text = SOURCE.format(secret=secret.replace("'", "''"))
    public = parse(text)
    assert public.returncode == 0 and secret not in public.stdout
    assert public.stdout.splitlines() == [
        'metaserver\tmetadata.fixture.example', 'metaport\t18561',
        'metarepository\tRepository A', 'metauser\tfixture_admin@saspw']
    private = parse(text, 'secret')
    assert private.returncode == 0 and private.stdout == secret + '\n'


@pytest.mark.parametrize('change', [
    lambda s: s + '%include "untrusted.sas";\n',
    lambda s: s + 'data _null_; call system("touch forbidden"); run;\n',
    lambda s: s + "options metaserver='other.example';\n",
    lambda s: s.replace('18561', '99999'),
    lambda s: s.replace("'metadata.fixture.example'", '"&metadata_host"'),
    lambda s: s.replace("'metadata.fixture.example'", '"%resolve()"'),
    lambda s: s.replace("metapass='" + SECRET + "'", ''),
    lambda s: s.replace("'Repository A'", "'broken\nvalue'"),
    lambda s: s.rstrip().removesuffix(';'),
    lambda s: s + '/* unclosed comment',
    lambda s: s + (' ' * 65536),
    lambda s: s.replace("'bridge'", "'unsupported'"),
])
def test_invalid_or_executable_content_has_no_public_or_secret_output(change):
    text = change(SOURCE.format(secret=SECRET))
    for mode in ('public', 'secret'):
        result = parse(text, mode)
        assert result.returncode != 0 and not result.stdout and not result.stderr


def connection_tree(root, *, level='Lev2', text=None):
    path = root / level / 'SASMeta/MetadataServer/metaparms.sas'
    path.parent.mkdir(parents=True)
    path.write_text(text if text is not None else SOURCE.format(secret=SECRET))
    return path


@pytest.mark.parametrize('roles,scope', [('1', 'root'), ('1,2', 'Lev2'), ('7', 'root')])
def test_metaparms_runs_metadata_and_runtime_without_connection_questions(tmp_path, roles, scope):
    executable, trace = make_fake_sas(tmp_path)
    selected = tmp_path / 'configuration'
    if scope != 'root':
        selected /= scope
    code, transcript, output, hidden = interactive(
        tmp_path, fake=executable, roles=roles, config_setup=connection_tree,
        config_answer=selected, automatic_metadata=True, batch_config_answer='-')
    assert code == 0 and hidden is None, transcript
    for question in ('Metadata Server (', 'Porta Metadata [', 'Repositório Metadata [',
                     'Utilizador Metadata ', 'Password Metadata', 'Tipo de conta ('):
        assert question not in transcript
    assert 'Ligação Metadata obtida de metaparms.sas:' in transcript
    assert (trace / 'metadata-connection.txt').read_text().splitlines() == [
        'metadata.fixture.example', '18561', 'Repository A']
    assert (trace / 'metadata-secret-sha.txt').read_text().split()[0] == hashlib.sha256(SECRET.encode()).hexdigest()
    assert (trace / 'runtime-argv.txt').exists()
    args = (trace / 'metadata-argv.txt').read_text().splitlines()
    assert len(args) == 3 and args[0].endswith('/driver.sas') and args[1] == '-log'
    directory, archives, bundle = package(output)
    assert archives and bundle['package_verification']['verified']
    assert any(f['key'] == 'inventory.shell_endpoints' for f in bundle['facts'])
    assert any(e['probe'] == 'sas_metadata' and e['status'] == 'completed' for e in events(directory))
    # The fake engine deliberately echoes the password inside a CSV cell:
    # accepted endpoints survive, but the query must remain explicitly partial.
    assert any(e['probe'] == 'sas_metadata_validation' and e['status'] == 'partial' for e in events(directory))
    exported = '\n'.join(p.read_text() for p in directory.rglob('*') if p.is_file())
    assert SECRET not in exported + transcript
    assert SECRET not in (trace / 'metadata-env.txt').read_text() + (trace / 'metadata-argv.txt').read_text()
    assert_no_secret(directory, transcript)
    assert_restricted_modes(output)
    assert not list(output.glob('.sas94-private-*'))
    assert (tmp_path / 'configuration/Lev2/SASMeta/MetadataServer/metaparms.sas').read_text() == SOURCE.format(secret=SECRET)


@pytest.mark.parametrize('roles', ['2', '3', '2,4,5,6'])
def test_other_tiers_keep_runtime_without_metadata_even_if_file_exists(tmp_path, roles):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, roles=roles, config_setup=connection_tree)
    assert code == 0, transcript
    assert 'Consulta Metadata' not in transcript and 'Password Metadata' not in transcript
    assert not (trace / 'metadata-argv.txt').exists()
    assert (trace / 'runtime-argv.txt').exists() == (roles != '3')
    directory, _, _ = package(output)
    assert any(e.get('detail') == 'outside_selected_metadata_tier' for e in events(directory))


@pytest.mark.parametrize('problem', ['multiple', 'invalid', 'symlink'])
def test_unusable_metaparms_falls_back_to_manual_credentials(tmp_path, problem):
    executable, trace = make_fake_sas(tmp_path)
    def setup(root):
        path = connection_tree(root)
        if problem == 'multiple':
            connection_tree(root, level='Lev3')
        elif problem == 'invalid':
            path.write_text(SOURCE.format(secret=SECRET) + 'data _null_; run;\n')
        else:
            copy = root / 'connection.sas'
            path.rename(copy)
            path.symlink_to(copy)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable, config_setup=setup)
    assert code == 0 and hidden is True, transcript
    assert 'metaparms.sas indisponível, inválido ou ambíguo' in transcript
    assert (trace / 'metadata-secret-sha.txt').read_text().split()[0] != hashlib.sha256(SECRET.encode()).hexdigest()
    directory, _, _ = package(output)
    assert_no_secret(directory, transcript)


def test_explicit_connection_does_not_reuse_another_connections_secret(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, hidden = interactive(
        tmp_path, fake=executable, config_setup=connection_tree, metadata_answer='chosen.example')
    assert code == 0 and hidden is True, transcript
    assert (trace / 'metadata-connection.txt').read_text().splitlines()[0] == 'chosen.example'
    assert (trace / 'metadata-secret-sha.txt').read_text().split()[0] != hashlib.sha256(SECRET.encode()).hexdigest()
    package(output)


def test_skip_metadata_disables_automatic_connection(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, config_setup=connection_tree, cli_args=('--skip-metadata',))
    assert code == 0, transcript
    assert not (trace / 'metadata-argv.txt').exists() and (trace / 'runtime-argv.txt').exists()
    package(output)


def test_noninteractive_approved_collection_uses_metaparms(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    root = tmp_path / 'configuration'
    connection_tree(root)
    result, output = run(tmp_path, '--roles', 'metadata', '--config-root', root, '--sas-executable', executable)
    assert result.returncode == 0, result.stderr
    assert (trace / 'metadata-connection.txt').read_text().splitlines()[1] == '18561'
    package(output)


def test_failed_metadata_query_keeps_local_runtime_and_marks_partial(tmp_path):
    executable, trace = make_fake_sas(tmp_path, mode='metadata_failure')
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, config_setup=connection_tree, automatic_metadata=True)
    assert code == 0, transcript
    directory, _, _ = package(output)
    assert (trace / 'runtime-argv.txt').exists()
    assert any(e['probe'] == 'sas_metadata_validation' and e['status'] == 'partial' for e in events(directory))
    assert_no_secret(directory, transcript)


def test_automatic_credentials_are_removed_on_cancellation(tmp_path):
    executable, _ = make_fake_sas(tmp_path)
    code, transcript, output, _ = interactive(
        tmp_path, fake=executable, config_setup=connection_tree, automatic_metadata=True, confirm='n')
    assert code == 0 and 'Recolha cancelada' in transcript
    assert not list(output.glob('.sas94-private-*')) and not list(output.glob('*.tar*'))

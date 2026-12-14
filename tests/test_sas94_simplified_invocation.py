"""The collector invokes SAS like the operator's normal positional command."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import tarfile

from app.platforms.sas94.shell_collection import read_shell_collection
from tests import test_sas94_shell_entry as shell


def argv_for(trace, phase):
    return (trace / (phase + '-argv.txt')).read_text().splitlines()


def assert_positional_invocation(argv):
    assert len(argv) == 3
    assert Path(argv[0]).name == 'driver.sas'
    assert argv[1] == '-log'
    assert Path(argv[2]).name == 'batch.log'
    assert Path(argv[0]).parent == Path(argv[2]).parent


def assert_driver_not_exported(directory, archives):
    assert not any(path.name == 'driver.sas' for path in directory.rglob('*'))
    for archive in archives:
        with tarfile.open(archive) as stream:
            assert not any(Path(member.name).name == 'driver.sas' for member in stream.getmembers())


def test_default_invocation_inherits_site_environment_and_includes_each_query_once(tmp_path, monkeypatch):
    original_environment = shell.environment

    def inherited_environment(tools, home):
        return {**original_environment(tools, home), 'SAS_LAUNCH_FIXTURE': 'normal-site-environment'}

    monkeypatch.setattr(shell, 'environment', inherited_environment)
    executable, trace = shell.make_fake_sas(tmp_path, mode='clean_success')
    code, transcript, output, hidden = shell.interactive(
        tmp_path, fake=executable, bare=True)
    assert code == 0, transcript
    assert hidden is True
    directory, archives, bundle = shell.package(output)
    assert bundle['package_verification']['verified']
    assert json.loads((directory / 'collection.json').read_text())['file_content'] == 'original'
    assert 'Mantenha-o privado.' in transcript
    assert Counter((trace / 'invocations.txt').read_text().splitlines()) == {'runtime': 1, 'metadata': 1}
    for phase, name in [('runtime', 'Collect-SAS94-Runtime.sas'), ('metadata', 'Collect-SAS94-Metadata.sas')]:
        argv = argv_for(trace, phase)
        assert_positional_invocation(argv)
        assert not Path(argv[0]).exists(), 'The private driver must be cleaned after the collection'
        inherited = (trace / (phase + '-env.txt')).read_text()
        assert 'SAS_LAUNCH_FIXTURE=normal-site-environment' in inherited
        assert shell.PASSWORD not in '\n'.join(argv) + inherited
        assert 'fixture_tech' not in '\n'.join(argv) + inherited
        driver = (trace / (phase + '-public-driver.txt')).read_text()
        assert driver.splitlines()[0] == 'options nosource nosource2 nomprint nomlogic nosymbolgen;'
        includes = [line for line in driver.splitlines() if line.lower().startswith('%include ')]
        assert len(includes) == 1 and '/query.sas' in includes[0]
        assert 'basic:info' not in driver.lower() and 'abort abend 12' not in driver.lower()
        assert (trace / (phase + '-query.sas')).read_bytes() == (shell.SCRIPT.parent / name).read_bytes()
    assert (trace / 'metadata-secret-sha.txt').read_text().split()[0] == hashlib.sha256(shell.PASSWORD.encode()).hexdigest()
    assert_driver_not_exported(directory, archives)
    assert shell.PASSWORD not in transcript
    assert all(shell.PASSWORD not in path.read_text() for path in directory.rglob('*') if path.is_file())
    events = shell.events(directory)
    assert all(any(event.get('probe') == 'sas_' + phase and event['status'] == 'completed'
                   for event in events) for phase in ('metadata', 'runtime'))
    assert not any(event.get('probe') in ['sas_runtime_validation', 'sas_metadata_validation'] for event in events)
    indexed = [json.loads(line) for line in (directory / 'evidence/original-files.jsonl').read_text().splitlines()]
    for phase in ['runtime', 'metadata']:
        outputs = [row for row in indexed if row['parser'] == 'sas:' + phase]
        fixtures = list((tmp_path / 'sas-fixtures' / phase).iterdir())
        assert len(outputs) == len(fixtures)
        for row in outputs:
            assert (directory / row['path']).read_bytes() == (
                tmp_path / 'sas-fixtures' / phase / Path(row['path']).name).read_bytes()
    # Query validation belongs to the application, after verifying originals.
    collected, _ = read_shell_collection(directory)
    assert any(event.get('probe') == 'sas_runtime_validation' and event['status'] == 'completed'
               for event in collected['events'])
    assert any(event.get('probe') == 'sas_metadata_validation' for event in collected['events'])


def test_only_explicit_config_and_tls_overrides_are_added(tmp_path):
    executable, trace = shell.make_fake_sas(tmp_path)
    config = tmp_path / 'explicit batch.cfg'
    config.write_text('-MEMSIZE 4G\n')
    ca = tmp_path / 'explicit CA.pem'
    ca.write_text('SYNTHETIC_CA_NOT_USED_BY_FAKE_SAS\n')
    result, output = shell.run(tmp_path, '--roles', 'compute', '--skip-metadata',
                               '--sas-executable', executable, '--sas-config', config,
                               '--tls-ca', ca, '--file-content', 'original',
                               tools=shell.tools_path(tmp_path, optional=('sha256sum', 'setsid')))
    assert result.returncode == 0, result.stderr
    directory, archives, _ = shell.package(output)
    argv = argv_for(trace, 'runtime')
    assert_positional_invocation(argv[:3])
    assert argv[3:] == ['-config', str(config), '-sslcalistloc', str(ca)]
    assert (trace / 'invocations.txt').read_text().splitlines() == ['runtime']
    assert_driver_not_exported(directory, archives)


def test_exit17_preserves_startup_diagnostics_in_original_mode_without_the_driver(tmp_path):
    executable, trace = shell.make_fake_sas(tmp_path, mode='startup_code17')
    code, transcript, output, hidden = shell.interactive(
        tmp_path, fake=executable, cli_args=('--file-content', 'original'))
    assert code == 0, transcript
    assert hidden is True
    directory, archives, bundle = shell.package(output)
    assert bundle['package_verification']['verified']
    index = [json.loads(line) for line in (directory / 'evidence/original-files.jsonl').read_text().splitlines()]
    indexed = {row['path']: row for row in index}
    events = shell.events(directory)
    assert Counter((trace / 'invocations.txt').read_text().splitlines()) == {'runtime': 1, 'metadata': 1}
    expected = {
        'stdout.txt': 'Synthetic SAS startup ended before the query.\n',
        'stderr.txt': 'Unclassified synthetic stderr diagnostic (code 17).\n',
        'batch.log': 'Synthetic SAS batch startup message.\n',
    }
    for phase in ('metadata', 'runtime'):
        assert_positional_invocation(argv_for(trace, phase))
        assert any(event.get('probe') == 'sas_' + phase and event.get('detail') == 'command_exit_17' for event in events)
        assert any(event.get('probe') == 'sas_' + phase and event.get('detail') == 'no_query_output_directory' for event in events)
        assert not any(event.get('probe') == 'sas_' + phase + '_diagnostic'
                       and event.get('detail', '').startswith('sas_diagnostic_') for event in events)
        for name, content in expected.items():
            relative = 'gerados/sas-' + phase + '/' + name
            raw = (directory / relative).read_bytes()
            assert raw == content.encode()
            row = indexed[relative]
            assert row['parser'] == 'none' and row['bytes'] == len(raw)
            assert row['sha256'] == hashlib.sha256(raw).hexdigest()
            assert row['source'].get('command') and not row['source'].get('file')
            assert row['status'] == 'failed' and row['exit_code'] == 17
    assert_driver_not_exported(directory, archives)
    assert shell.PASSWORD not in transcript
    assert all(shell.PASSWORD not in path.read_text() for path in directory.rglob('*') if path.is_file())
    assert 'Unclassified synthetic stderr diagnostic' not in transcript
    assert 'Unclassified synthetic stderr diagnostic' not in (directory / 'reports/RELATORIO_RECOLHA.txt').read_text()


def test_legacy_extracts_mode_keeps_license_diagnostic_category(tmp_path):
    executable, _ = shell.make_fake_sas(tmp_path, mode='startup_license')
    result, output = shell.run(tmp_path, '--roles', 'compute', '--skip-metadata',
                               '--sas-executable', executable)
    assert result.returncode == 0, result.stderr
    directory, _, _ = shell.package(output)
    assert json.loads((directory / 'collection.json').read_text())['file_content'] == 'extracts'
    assert any(event.get('probe') == 'sas_runtime_diagnostic' and event.get('detail') == 'sas_diagnostic_license'
               for event in shell.events(directory))
    assert not (directory / 'gerados/sas-runtime').exists()


def test_zero_exit_without_query_results_still_preserves_original_startup_diagnostic(tmp_path):
    executable, trace = shell.make_fake_sas(tmp_path, mode='startup_no_query')
    result, output = shell.run(tmp_path, '--roles', 'compute', '--skip-metadata',
                               '--sas-executable', executable, '--file-content', 'original',
                               tools=shell.tools_path(tmp_path, optional=('sha256sum', 'setsid')))
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = shell.package(output)
    assert bundle['package_verification']['verified']
    assert_positional_invocation(argv_for(trace, 'runtime'))
    events = shell.events(directory)
    assert any(event.get('probe') == 'sas_runtime' and event.get('detail') == 'command_returned_zero' for event in events)
    assert any(event.get('probe') == 'sas_runtime' and event.get('detail') == 'no_query_output_directory' for event in events)
    assert not any(event.get('probe') == 'sas_runtime_validation' and event['status'] == 'completed' for event in events)
    relative = 'gerados/sas-runtime/stderr.txt'
    raw = (directory / relative).read_bytes()
    assert raw == b'Synthetic query output directory was not produced.\n'
    index = [json.loads(line) for line in (directory / 'evidence/original-files.jsonl').read_text().splitlines()]
    row = next(row for row in index if row['path'] == relative)
    assert row['parser'] == 'none' and row['sha256'] == hashlib.sha256(raw).hexdigest()
    assert row['source'].get('command')
    assert_driver_not_exported(directory, archives)

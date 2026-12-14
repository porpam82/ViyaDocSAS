"""Execute ViewRegistry refresh through fake installed Java, never a SAS runtime."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

import pytest

from tests.test_sas94_discovery import write
from tests.test_sas94_shell_entry import SCRIPT, environment, package, tools_path


SECRET = 'REGISTRY_PRIVATE_SENTINEL_71'


def registry_text(product):
    return ('SAS Installed Software And Components\n'
            'Host: Linux for x64\nProduct: ' + product + '\nVersion: 9.4\n'
            'Display Name: Synthetic Product\nDisplay Version: 9.4M8\n'
            'Hot Fix Entry: Synthetic Fix ' + product + '\n')


def installed_home(tmp_path, label='primary', behavior='success'):
    home = tmp_path / ('SAS Home ' + label)
    trace = tmp_path / ('java trace ' + label)
    trace.mkdir()
    registry = write(home, 'deploymntreg/registry.xml',
                     '<Registry><Key name="Machine"><Key name="COMMON">'
                     '<Value name="sashome" data="/fixture/independent-xml-home"/>'
                     '</Key></Key></Registry>\n')
    jar = write(home, 'deploymntreg/sas.tools.viewregistry.jar', 'SYNTHETIC_JAR_NOT_EXECUTABLE\n')
    stale = write(home, 'deploymntreg/DeploymentRegistry.txt',
                  registry_text('STALE_' + label) + 'Password: ' + SECRET + '\n')
    current = registry_text('CURRENT_' + label)
    historical = registry_text('HISTORY_' + label)
    script = '\n'.join([
        '#!/bin/sh',
        'trace=' + shlex.quote(str(trace)),
        'behavior=' + shlex.quote(behavior),
        'scope=current',
        'for arg do [ "$arg" != -all ] || scope=all; done',
        'printf "%s\\n" "$scope" >> "$trace/calls"',
        'printf "%s\\n" "$PWD" > "$trace/$scope.cwd"',
        'printf "%s\\n" "$@" > "$trace/$scope.argv"',
        'if [ -n "${JAVA_TOOL_OPTIONS:-}${_JAVA_OPTIONS:-}${CLASSPATH:-}" ]; then',
        '  printf "%s\\n" inherited_environment > "$trace/environment-leak"',
        'fi',
        'output=; previous=',
        'for arg do [ "$previous" != -out ] || output=$arg; previous=$arg; done',
        '[ -n "$output" ] || exit 90',
        'case $behavior in',
        ' fail) printf "%s\\n" ' + shlex.quote(SECRET) + ' >&2; exit 7;;',
        ' no_output) exit 0;;',
        ' timeout) exec /bin/sleep 10;;',
        ' unsupported_all) [ "$scope" != all ] || exit 2;;',
        'esac',
        'if [ "$scope" = all ]; then',
        '  /bin/cat > "$output/DeploymentRegistry.txt" <<\'SYNTHETIC_HISTORY\'',
        historical.rstrip('\n'),
        'SYNTHETIC_HISTORY',
        'else',
        '  /bin/cat > "$output/DeploymentRegistry.txt" <<\'SYNTHETIC_CURRENT\'',
        current.rstrip('\n'),
        'SYNTHETIC_CURRENT',
        'fi',
        '',
    ])
    java = write(home, 'SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java', script)
    java.chmod(0o700)
    return {'home': home, 'java': java, 'jar': jar, 'registry': registry, 'stale': stale,
            'trace': trace, 'label': label, 'current_text': current, 'history_text': historical}


def collect(tmp_path, fixture, *extra, offline=False, confirm=True, content="extracts"):
    tools = tools_path(tmp_path, optional=('sha256sum', 'setsid'))
    destination = tmp_path / 'chosen results'
    command = ['/bin/sh', str(SCRIPT), '--non-interactive', '--client', 'Registry fixture',
               '--environment', 'TEST', '--roles', 'compute', '--skip-sas',
               '--sas-home', str(fixture['home']), '--output-root', str(destination),
               '--command-timeout', '1', '--scan-seconds', '20', '--file-content', content]
    if confirm:
        command.append('--yes')
    if offline:
        command.append('--offline')
    command += list(map(str, extra))
    env = environment(tools, tmp_path)
    env.update(JAVA_TOOL_OPTIONS=SECRET, _JAVA_OPTIONS=SECRET, CLASSPATH=SECRET)
    result = subprocess.run(command, env=env, cwd=tmp_path, text=True,
                            capture_output=True, timeout=60)
    return result, destination


def collected_rows(destination):
    directory, _, bundle = package(destination)
    rows = [json.loads(line) for path in directory.glob('collection/*/*.jsonl')
            for line in path.read_text().splitlines() if line]
    return directory, rows, bundle


def generations(rows, fixture):
    return {row['value']['scope']: row['value'] for row in rows
            if row.get('key') == 'sas.registry_generation'
            and row['value']['sas_home'] == str(fixture['home'])}


def product_ids(rows, key='sas.products'):
    return {row['value']['product_id'] for row in rows if row.get('key') == key}


def assert_source_unchanged(fixture, before):
    for name in ('java', 'jar', 'registry', 'stale'):
        assert fixture[name].read_bytes() == before[name]
    assert not fixture['trace'].joinpath('environment-leak').exists()


def assert_private_output(directory, transcript):
    assert SECRET not in transcript
    assert all(SECRET not in path.read_text() for path in directory.rglob('*') if path.is_file())


def test_refresh_uses_installed_java_exact_jar_cwd_private_output_and_command_provenance(tmp_path):
    fixture = installed_home(tmp_path)
    before = {key: fixture[key].read_bytes() for key in ('java', 'jar', 'registry', 'stale')}
    result, destination = collect(tmp_path, fixture)
    assert result.returncode == 0, result.stderr
    directory, rows, _ = collected_rows(destination)
    assert fixture['trace'].joinpath('calls').read_text().splitlines() == ['current', 'all']
    generated = generations(rows, fixture)
    assert set(generated) == {'current', 'all'}
    for scope in ('current', 'all'):
        assert fixture['trace'].joinpath(scope + '.cwd').read_text().strip() == str(fixture['home'] / 'deploymntreg')
        argv = fixture['trace'].joinpath(scope + '.argv').read_text().splitlines()
        assert argv.count('-jar') == argv.count('-out') == 1
        assert Path(argv[argv.index('-jar') + 1]).name == 'sas.tools.viewregistry.jar'
        assert ('-all' in argv) == (scope == 'all')
        output = Path(argv[argv.index('-out') + 1])
        assert output.is_absolute() and '.sas94-private-' in str(output)
        assert not output.is_relative_to(fixture['home'])
        value = generated[scope]
        assert value['status'] == 'completed' and value['exit_code'] == 0
        assert value['java'] == str(fixture['java']) and value['jar'] == str(fixture['jar'])
        assert value['registry'] == str(fixture['registry'])
        assert value['jar_sha256'] == hashlib.sha256(before['jar']).hexdigest()
        assert value['registry_sha256'] == hashlib.sha256(before['registry']).hexdigest()
        expected = fixture['current_text' if scope == 'current' else 'history_text'].encode()
        assert value['output_sha256'] == hashlib.sha256(expected).hexdigest()
        assert value['output_bytes'] == len(expected) and value['generated_at']
    assert product_ids(rows) == {'CURRENT_primary'}
    assert {'HISTORY_primary', 'STALE_primary'} <= product_ids(rows, 'sas.registry_history.products')
    for key in ('sas.products', 'sas.hotfixes'):
        current = [row for row in rows if row.get('key') == key]
        assert current and all(row['source'].get('command') for row in current)
        assert all(not row['source'].get('file') for row in current)
    assert any(row.get('key') == 'sas.paths.home' and row['value'] == '/fixture/independent-xml-home'
               and row['source'].get('file') == str(fixture['registry']) for row in rows)
    assert_source_unchanged(fixture, before)
    assert_private_output(directory, result.stdout + result.stderr)


@pytest.mark.parametrize('behavior,exit_code', [('fail', 7), ('no_output', 0), ('timeout', 124)])
def test_failed_empty_or_timed_out_refresh_never_promotes_stale_text_to_current(tmp_path, behavior, exit_code):
    fixture = installed_home(tmp_path, behavior=behavior)
    before = {key: fixture[key].read_bytes() for key in ('java', 'jar', 'registry', 'stale')}
    result, destination = collect(tmp_path, fixture)
    assert result.returncode == 0, result.stderr
    directory, rows, _ = collected_rows(destination)
    generated = generations(rows, fixture)
    assert set(generated) == {'current', 'all'}
    assert all(value['status'] != 'completed' and value['detail'] for value in generated.values())
    assert generated['current']['exit_code'] == exit_code
    assert not product_ids(rows)
    assert 'STALE_primary' in product_ids(rows, 'sas.registry_history.products')
    assert any(row.get('key') == 'sas.paths.home' and row['source'].get('file') == str(fixture['registry']) for row in rows)
    assert_source_unchanged(fixture, before)
    assert_private_output(directory, result.stdout + result.stderr)


def test_unsupported_all_does_not_discard_successful_current_inventory(tmp_path):
    fixture = installed_home(tmp_path, behavior='unsupported_all')
    result, destination = collect(tmp_path, fixture)
    assert result.returncode == 0, result.stderr
    directory, rows, _ = collected_rows(destination)
    generated = generations(rows, fixture)
    assert generated['current']['status'] == 'completed'
    assert generated['all']['status'] != 'completed' and generated['all']['exit_code'] == 2
    assert product_ids(rows) == {'CURRENT_primary'}
    assert 'HISTORY_primary' not in product_ids(rows, 'sas.registry_history.products')
    assert_private_output(directory, result.stdout + result.stderr)


def test_multiple_homes_with_spaces_are_refreshed_once_despite_overlapping_views(tmp_path):
    primary = installed_home(tmp_path, 'primary')
    secondary = installed_home(tmp_path, 'secondary')
    discovered = installed_home(tmp_path, 'discovered')
    result, destination = collect(tmp_path, primary, '--sas-home', secondary['home'],
                                  '--additional', primary['home'], '--additional', secondary['home'],
                                  '--additional', discovered['home'])
    assert result.returncode == 0, result.stderr
    directory, rows, _ = collected_rows(destination)
    assert product_ids(rows) == {'CURRENT_primary', 'CURRENT_secondary', 'CURRENT_discovered'}
    for fixture in (primary, secondary, discovered):
        assert fixture['trace'].joinpath('calls').read_text().splitlines() == ['current', 'all']
        assert set(generations(rows, fixture)) == {'current', 'all'}
    assert_private_output(directory, result.stdout + result.stderr)


def test_offline_mode_does_not_invoke_java_and_keeps_legacy_text_import(tmp_path):
    fixture = installed_home(tmp_path)
    result, destination = collect(tmp_path, fixture, offline=True)
    assert result.returncode == 0, result.stderr
    _, rows, _ = collected_rows(destination)
    assert not fixture['trace'].joinpath('calls').exists()
    assert product_ids(rows) == {'STALE_primary'}
    assert not generations(rows, fixture)


def test_registry_command_is_not_run_without_collection_confirmation(tmp_path):
    fixture = installed_home(tmp_path)
    result, _ = collect(tmp_path, fixture, confirm=False)
    assert result.returncode != 0
    assert not fixture['trace'].joinpath('calls').exists()


def test_original_registry_outputs_are_parsed_on_application_and_keep_complete_bytes(tmp_path):
    from app.platforms.sas94.shell_collection import read_shell_collection
    fixture = installed_home(tmp_path)
    result, destination = collect(tmp_path, fixture, content='original')
    assert result.returncode == 0, result.stderr
    directory, raw_rows, bundle = collected_rows(destination)
    assert not product_ids(raw_rows)
    index = [json.loads(line) for line in (directory / 'evidence/original-files.jsonl').read_text().splitlines()]
    generated = [row for row in index if row['path'].startswith('gerados/registry-')]
    assert len(generated) == 2
    for row in generated:
        expected = fixture['history_text' if '-all/' in row['path'] else 'current_text'].encode()
        assert (directory / row['path']).read_bytes() == expected
        assert row['source']['command'] and row['sha256'] == hashlib.sha256(expected).hexdigest()
    collected, _ = read_shell_collection(directory)
    assert product_ids(collected['facts']) == {'CURRENT_primary'}
    historical = [row for row in collected['facts'] if row['key'].startswith('inventory.registry_history')]
    assert historical and all(row['status'] != 'conflict' for row in historical)
    assert SECRET not in json.dumps(bundle)
    assert SECRET not in (directory / 'reports/RELATORIO_RECOLHA.txt').read_text()
    stale = directory / ('ficheiros' + str(fixture['stale']))
    original = fixture['stale'].read_bytes()
    protected = stale.read_bytes()
    assert SECRET.encode() in original and SECRET.encode() not in protected
    assert protected == registry_text('STALE_primary').encode() + b'\n'
    row, = [r for r in index if r['path'] == stale.relative_to(directory).as_posix()]
    assert row['sanitized_from'] == {'sha256': hashlib.sha256(original).hexdigest(), 'bytes': len(original)}
    assert row['sha256'] == hashlib.sha256(protected).hexdigest() and row['bytes'] == len(protected)

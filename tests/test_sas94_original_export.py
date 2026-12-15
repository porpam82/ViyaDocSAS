"""Complete source bytes are collected once; application parsing happens later."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess

import pytest

from app.platforms.sas94.shell_collection import read_shell_collection
from tests.test_sas94_shell_entry import SCRIPT, environment, run, tools_path, assert_restricted_modes

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'collectors/sas94'
SECRET = 'ORIGINAL_CONFIGURATION_VALUE_2026'


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def result_directory(destination):
    result, = [path for path in destination.iterdir() if path.is_dir() and path.name.startswith('sas94-')]
    return result


def test_explicit_original_mode_copies_exact_configs_including_unexported_local_cfg(tmp_path):
    tools = tools_path(tmp_path, optional=('sha256sum', 'gzip', 'cmp'))
    home = tmp_path / "João's SASHome"
    foundation = home / 'SASFoundation/9.4'
    foundation.mkdir(parents=True)
    local = foundation / 'sasv9_local.cfg'
    body = ('/* local configuration; spacing retained */\r\n'
            '-MEMSIZE 2G\r\n'
            '-UNRECOGNIZED_SITE_OPTION "literal value"').encode()
    local.write_bytes(body)
    environment_file = foundation / 'bin/sasenv_local'
    environment_file.parent.mkdir()
    environment_body = b'# Local settings\nSITE_CUSTOM="never interpreted"\nprintf SHOULD_NOT_RUN\n'
    environment_file.write_bytes(environment_body)
    config = tmp_path / 'config/Lev1/SASApp'
    config.mkdir(parents=True)
    startup = config / 'appserver_autoexec.sas'
    startup.write_bytes(b'/* complete script */\nlibname risk "/sas/risk";\n')
    for name in ['metaparms.sas', 'tomcat-users.xml', 'keystore.pem']:
        (config / name).write_text('DEDICATED_STORE_EXCLUDED\n')
    collected, destination = run(tmp_path, '--offline', '--sas-home', home,
        '--config-root', config.parent, '--file-content', 'original', tools=tools, timeout=60)
    assert collected.returncode == 0, collected.stdout + collected.stderr
    path = result_directory(destination)
    assert json.loads((path / 'collection.json').read_text())['file_content'] == 'original'
    originals = records(path / 'evidence/original-files.jsonl')
    by_source = {row['source'].get('file'): row for row in originals}
    for source in [local, environment_file, startup]:
        row = by_source[str(source)]
        assert row['path'] == 'ficheiros' + str(source)
        assert (path / row['path']).read_bytes() == source.read_bytes()
        assert row['sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
        assert row['source']['sha256'] == row['sha256']
        assert row['host'] is None
    assert by_source[str(local)]['parser'] == 'cfg'
    inventory = next(row for row in records(path / 'evidence/files.jsonl') if row['path'] == str(local))
    assert inventory['content_status'] == 'original' and inventory['collected_content'] is None
    assert inventory['original_content'] == dict(path='ficheiros' + str(local), format='original',
                                                 original_copy=True, status='completed', parser='cfg')
    assert not list((path / 'evidence/configuration').glob('*.jsonl'))
    assert not records(path / 'evidence/source-tree.jsonl')
    for name in ['metaparms.sas', 'tomcat-users.xml', 'keystore.pem']:
        assert str(config / name) not in by_source
    all_facts = [row for source in (path / 'collection').glob('*/*.jsonl') for row in records(source)]
    assert not any(row['key'] == 'collection.file_parse' for row in all_facts)
    human = (path / 'reports/RELATORIO_RECOLHA.txt').read_text()
    assert 'cópia integral original; análise posterior na aplicação' in human
    assert 'ficheiros' + str(local) in human
    assert 'serão analisados na aplicação' in human
    assert SECRET not in collected.stdout + collected.stderr
    assert not any(SECRET in report.read_text() for report in (path / 'reports').glob('*.txt'))
    before = (path / ('ficheiros' + str(local))).read_bytes()
    parsed, provenance = read_shell_collection(path)
    assert provenance['verification']['verified']
    assert before == (path / ('ficheiros' + str(local))).read_bytes() == body
    assert SECRET not in json.dumps(parsed)
    assert_restricted_modes(destination)


def test_legacy_extracts_and_original_both_protect_credentials(tmp_path):
    source = tmp_path / 'config/Lev1/SASApp/sasv9.cfg'
    source.parent.mkdir(parents=True)
    source.write_text('-MEMSIZE 4G\n-METAPASS ' + SECRET + '\n')
    (source.parent / 'service.properties').write_text(
        'service.name=synthetic-service\napi.token=SYNTHETIC_TOKEN_MUST_NOT_EXPORT\n')
    (source.parent / 'private.pem').write_text(
        '-----BEGIN PRIVATE KEY-----\nSYNTHETIC_PRIVATE_KEY_MUST_NOT_EXPORT\n-----END PRIVATE KEY-----\n')
    tools = tools_path(tmp_path, optional=('sha256sum',))
    # Invoke the entrypoint directly so compatibility defaults in old test
    # harnesses cannot mask a regression of the actual CLI default.
    destination = tmp_path / 'extract-results'
    command = ['/bin/sh', str(SCRIPT), '--non-interactive', '--yes', '--offline',
        '--client', 'Original Fixture', '--environment', 'TEST', '--roles', 'all',
        '--config-root', str(source.parents[1]), '--output-root', str(destination),
        '--scan-seconds', '5', '--command-timeout', '1']
    completed = subprocess.run(command + ['--file-content', 'extracts'], env=environment(tools, tmp_path), capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stderr
    extracted = result_directory(destination)
    assert not records(extracted / 'evidence/original-files.jsonl')
    assert list((extracted / 'evidence/configuration').glob('*.jsonl'))
    assert not (extracted / ('ficheiros' + str(source))).exists()
    payload = b''.join(p.read_bytes() for p in extracted.rglob('*') if p.is_file()).decode()
    assert all(secret not in payload for secret in (
        SECRET, 'SYNTHETIC_TOKEN_MUST_NOT_EXPORT', 'SYNTHETIC_PRIVATE_KEY_MUST_NOT_EXPORT'))
    original_destination = tmp_path / 'original-results'
    command[command.index(str(destination))] = str(original_destination)
    completed = subprocess.run(command + ['--file-content', 'original'], env=environment(tools, tmp_path),
                               capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stderr
    original = result_directory(original_destination)
    assert (original / ('ficheiros' + str(source))).read_bytes() == b'-MEMSIZE 4G\n\n'
    raw = b''.join(p.read_bytes() for p in original.rglob('*') if p.is_file())
    assert all(value.encode() not in raw for value in (
        SECRET, 'SYNTHETIC_TOKEN_MUST_NOT_EXPORT', 'SYNTHETIC_PRIVATE_KEY_MUST_NOT_EXPORT'))
    read_shell_collection(original)
    read_shell_collection(extracted)


def helper_script():
    main = SCRIPT.read_text()
    discovery = (SOURCE / 'discovery_sas94.sh').read_text()
    return '\n'.join([
        'umask 077', "LC_ALL=C; export LC_ALL", "NL='\n'", "TAB=$(printf '\\t')",
        'fail() { exit 2; }', 'has() { command -v "$1" >/dev/null 2>&1; }',
        'event() { printf "%s:%s\\n" "$2" "$3" >> "$S94_PRIVATE/events"; }',
        main[main.index('clean_text() {'):main.index('# The selected SAS launcher')],
        main[main.index('protect_dir() {'):main.index('section() {')],
        main[main.index('bytes() {'):main.index('inventory() {')],
        discovery[discovery.index('discovery_lower_path() {'):discovery.index('report_file_allowed() {')],
        discovery[discovery.index('report_file_allowed() {'):discovery.index('discovery_report_candidate() {')],
        main[main.index('export_original_file() {'):main.index('export_file_content() {')],
    ])


def invoke_helper(tmp_path, *, source='/sas/config/sasv9.cfg', relative=None, parser='cfg', kind='file',
                  content=b'raw\x00bytes\r\nlast', hashed=True, counters=None, setup=None):
    output, private = tmp_path / 'output', tmp_path / 'private'
    output.mkdir(mode=0o700)
    private.mkdir(mode=0o700)
    (output / 'evidence').mkdir(mode=0o700)
    (output / 'evidence/original-files.jsonl').write_bytes(b'')
    (private / 'original-directories').write_bytes(b'')
    snapshot = private / 'input'
    snapshot.write_bytes(content)
    if setup:
        setup(output)
    assignments = dict(OUT=str(output), S94_PRIVATE=str(private), JSON_AWK=str(SOURCE / 'sas94_json.awk'),
        HASH_TOOL='sha256sum' if hashed else '', FACT_HOST='fixture.example', STARTED='2026-11-16T00:00:00Z',
        MAX_FILE_BYTES='8388608', MAX_TOTAL_BYTES='67108864', ORIGINAL_COUNT='0', ORIGINAL_BYTES='0',
        ORIGINAL_INDEX_BYTES='0', ORIGINAL_DIR_COUNT='0')
    assignments.update(counters or {})
    script = '\n'.join(f'{key}={shlex.quote(value)}' for key, value in assignments.items()) + '\n' + helper_script()
    script += '\nexport_original_file ' + ' '.join(shlex.quote(value) for value in
        [str(snapshot), relative if relative is not None else 'ficheiros' + source, parser, source, kind]) + '\n'
    result = subprocess.run(['sh'], input=script, text=True, capture_output=True, timeout=15)
    return result, output, private


@pytest.mark.parametrize('hashed', [False, True])
def test_helper_exports_snapshot_without_reopening_source_or_decoding_bytes(tmp_path, hashed):
    source = '/not-a-real-installation/João "A"/sasv9.cfg'
    result, output, _ = invoke_helper(tmp_path, source=source, hashed=hashed)
    assert result.returncode == 0, result.stderr
    row, = records(output / 'evidence/original-files.jsonl')
    assert (output / row['path']).read_bytes() == b'raw\x00bytes\r\nlast'
    assert row['source']['file'] == source
    assert row['sha256'] == (digest(b'raw\x00bytes\r\nlast') if hashed else None)
    assert row['sha256'] == row['source']['sha256']
    assert stat.S_IMODE((output / row['path']).stat().st_mode) == 0o600
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o700 for p in (output / 'ficheiros').rglob('*') if p.is_dir())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize('source', ['/sas/../escape.cfg', '/sas/a\\b.cfg', '/sas/metaparms.sas', '/sas/key.pem',
                                    '/sas/credentials.xml', '/sas/passwords.properties', '/sas/service.keytab'])
def test_helper_rejects_unsafe_paths_and_dedicated_stores(tmp_path, source):
    result, output, _ = invoke_helper(tmp_path, source=source)
    assert result.returncode != 0
    assert not records(output / 'evidence/original-files.jsonl')
    assert not (output / 'ficheiros').exists()


@pytest.mark.parametrize('counter', ['ORIGINAL_COUNT', 'ORIGINAL_BYTES', 'ORIGINAL_INDEX_BYTES', 'ORIGINAL_DIR_COUNT'])
def test_helper_limits_are_explicit_and_never_publish_partial_originals(tmp_path, counter):
    limit = {'ORIGINAL_COUNT': '20000', 'ORIGINAL_BYTES': '67108864',
             'ORIGINAL_INDEX_BYTES': '16777216', 'ORIGINAL_DIR_COUNT': '20000'}[counter]
    result, output, private = invoke_helper(tmp_path, counters={counter: limit})
    assert result.returncode != 0
    assert not records(output / 'evidence/original-files.jsonl')
    assert 'limit' in (private / 'events').read_text()
    assert not list(output.rglob('sasv9.cfg'))


def test_helper_does_not_follow_output_links_or_overwrite_existing_bytes(tmp_path):
    outside = tmp_path / 'outside'
    outside.mkdir()
    def link(output):
        (output / 'ficheiros').mkdir()
        (output / 'ficheiros/sas').symlink_to(outside, target_is_directory=True)
    result, output, _ = invoke_helper(tmp_path, setup=link)
    assert result.returncode != 0 and not list(outside.iterdir())
    other = tmp_path / 'other'
    other.mkdir()
    def existing(output):
        target = output / 'ficheiros/sas/config/sasv9.cfg'
        target.parent.mkdir(parents=True)
        target.write_bytes(b'KEEP ME')
    result, output, _ = invoke_helper(other, setup=existing)
    assert result.returncode != 0
    assert (output / 'ficheiros/sas/config/sasv9.cfg').read_bytes() == b'KEEP ME'


@pytest.mark.parametrize('relative,parser', [
    ('gerados/registry-0001-current/DeploymentRegistry.txt', 'registry_text'),
    ('gerados/registry-0001-all/DeploymentRegistry.html', 'none'),
    ('gerados/sas-metadata/batch.log', 'none'),
    ('gerados/sas-runtime/stderr.txt', 'none'),
])
def test_generated_artifacts_have_command_provenance_without_invented_source_file(tmp_path, relative, parser):
    command = '/opt/java -jar /opt/sas.tools.viewregistry.jar -out /private/output'
    result, output, _ = invoke_helper(tmp_path, source=command, kind='command', relative=relative, parser=parser)
    assert result.returncode == 0, result.stderr
    row, = records(output / 'evidence/original-files.jsonl')
    assert row['source']['command'] == [command] and 'file' not in row['source']
    assert row['parser'] == parser
    assert (output / relative).read_bytes() == b'raw\x00bytes\r\nlast'


@pytest.mark.parametrize('hashed', [False, True])
def test_helper_rejects_same_size_copy_corruption_before_indexing(tmp_path, monkeypatch, hashed):
    import shutil
    original_cp = shutil.which('cp')
    fake_bin = tmp_path / 'fake-bin'
    fake_bin.mkdir()
    corrupt = fake_bin / 'cp'
    corrupt.write_text('#!/bin/sh\n' + shlex.quote(original_cp) + ' "$@" || exit $?\n'
                       'printf X | dd of="$2" bs=1 count=1 conv=notrunc 2>/dev/null\n')
    corrupt.chmod(0o700)
    monkeypatch.setenv('PATH', str(fake_bin) + os.pathsep + os.environ['PATH'])
    result, output, private = invoke_helper(tmp_path, hashed=hashed)
    assert result.returncode != 0
    assert not records(output / 'evidence/original-files.jsonl')
    assert not (output / 'ficheiros/sas/config/sasv9.cfg').exists()
    assert ('original_copy_hash_mismatch' if hashed else 'original_copy_mismatch') in (private / 'events').read_text()


def test_renderer_lists_generated_artifacts_without_reading_their_raw_content(tmp_path):
    from tests.test_sas94_shell_package import payloads
    relative = 'gerados/sas-metadata/batch.log'
    raw = ('ERROR: original diagnostic\n' + SECRET + '\n').encode()
    result, output, _ = invoke_helper(tmp_path, source='sas -sysin collector-driver', kind='command',
                                      relative=relative, parser='none', content=raw)
    assert result.returncode == 0, result.stderr
    data = payloads(host='fixture.example', facts=[], inventory=[])
    for name, content in data.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    inputs = [output / name for name in ['collection.json', 'validation/report.json',
              'validation/events.jsonl', 'evidence/files.jsonl', 'evidence/original-files.jsonl']]
    command = ['awk', '-f', str(SOURCE / 'render_sas94_report.awk'), *map(str, inputs)]
    env = {**os.environ, 'LC_ALL': 'C', 'S94_COLLECTION_DIR': str(output), 'S94_REPORT_DIR': str(output / 'reports')}
    first = subprocess.run(command, env=env, text=True, capture_output=True, check=True)
    second = subprocess.run(command, env=env, text=True, capture_output=True, check=True)
    assert first.stdout == second.stdout
    assert 'ARTEFACTOS GERADOS NESTA RECOLHA: 1' in first.stdout
    assert relative in first.stdout
    assert SECRET not in first.stdout + first.stderr
    assert (output / relative).read_bytes() == raw
    assert not records(output / 'evidence/source-tree.jsonl')


def test_renderer_never_overwrites_raw_original_even_if_legacy_projection_is_present(tmp_path):
    from tests.test_sas94_source_tree import projected, render
    from tests.test_sas94_shell_package import directory, jsonl
    source = '/sas/sasv9_usermods.cfg'
    raw = b'EXACT ORIGINAL BYTES\r\n'
    data = projected([(source, b'-MEMSIZE 4G\n', 'complete')])
    data['ficheiros' + source] = raw
    data['evidence/original-files.jsonl'] = jsonl([dict(path='ficheiros' + source, bytes=len(raw),
        sha256=digest(raw), parser='cfg', source=dict(file=source, sha256=digest(raw),
        collected_utc='2026-11-16T00:00:00Z'), host='host-a.example')])
    path = directory(tmp_path / 'package', data)
    # This deliberately inconsistent envelope is only supplied to the renderer,
    # never to the importer. Even so, an indexed raw original must remain intact.
    inputs = [path / name for name in ['collection.json', 'validation/report.json', 'validation/events.jsonl',
        'evidence/files.jsonl', 'evidence/original-files.jsonl', 'evidence/configuration/000001-source.jsonl']]
    inputs[-1] = next((path / 'evidence/configuration').glob('*.jsonl'))
    subprocess.run(['awk', '-f', str(SOURCE / 'render_sas94_report.awk'), *map(str, inputs)],
        env={**os.environ, 'LC_ALL': 'C', 'S94_COLLECTION_DIR': str(path), 'S94_REPORT_DIR': str(path / 'reports')},
        text=True, capture_output=True, check=True)
    assert (path / ('ficheiros' + source)).read_bytes() == raw


@pytest.mark.parametrize('name,parser,body', [
    ('order.xml','commercial',b'<order number="FIRST" installation_key="PRIVATE_VALUE" custom="keep"/>'),
    ('ordersummary.html','order_summary',b'<tr><td>Installation Key</td>\n<td>PRIVATE_VALUE</td></tr>\n<tr><td>keep</td></tr>'),
    ('soi.html','order_summary',b'<tr><td>Installation Key</td><td>PRIVATE_VALUE</td></tr><p>keep</p>'),
    ('soi.html','order_summary',b'<td><b>Installation&nbsp;Key:</b></td><td>PRIVATE_VALUE</td><td>keep</td>'),
    ('order_ext.xml','commercial',b'<order_ext key="PRIVATE_VALUE" extra="keep"/>'),
    ('server.xml','xml',b'<Resource password="PRIVATE_VALUE" type="keep"/>'),
    ('server.xml','xml',b'<Server><Property name="db.password" value="PRIVATE_VALUE"/><keep/></Server>'),
    ('test.properties','properties',b'clientSecret=PRIVATE_VALUE\ncustom=keep\n'),
    ('sasv9.cfg','cfg',b'-METAPASS PRIVATE_VALUE\n-UNKNOWN keep\n'),
    ('test.sid','sid',b'PASSWORD=PRIVATE_VALUE;\n$_Filename=tletter.txt\nkeep\n'),
])
def test_protected_derivative_keeps_context_and_separate_digest(tmp_path,name,parser,body):
    result,output,_=invoke_helper(tmp_path,source='/config/'+name,parser=parser,content=body)
    assert result.returncode==0
    row,=records(output/'evidence/original-files.jsonl')
    raw=(output/row['path']).read_bytes()
    assert b'keep' in raw and b'PRIVATE_VALUE' not in raw
    assert row['sanitized_from']==dict(sha256=digest(body),bytes=len(body))
    assert row['sha256']==digest(raw) and row['bytes']==len(raw)


@pytest.mark.parametrize('raw', [b'password="split\nPRIVATE_VALUE"', b'-----BEGIN PRIVATE KEY-----\nPRIVATE_VALUE',
                                 b'password=\\\nPRIVATE_VALUE'])
def test_prohibited_or_ambiguous_sensitive_block_is_omitted(tmp_path,raw):
    result,output,private=invoke_helper(tmp_path,content=raw)
    assert result.returncode and not records(output/'evidence/original-files.jsonl')
    assert 'confidentiality_screen_failed' in (private/'events').read_text()


@pytest.mark.parametrize('parser,raw,expected', [
    ('cfg', b'-MEMSIZE 4G -METAPASS PRIVATE_VALUE', b'-MEMSIZE 4G'),
    ('cfg', b'-METAPASS="PRIVATE_VALUE space" -SORTSIZE 1G', b'-SORTSIZE 1G'),
    ('shell_env', b'export CERT_HOME="/site/certs"; export DB_PASSWORD=PRIVATE_VALUE',
     b'export CERT_HOME="/site/certs"'),
    ('service_control', b"TOKEN='x; PRIVATE_VALUE'; SERVERUSER=griduser; PASSWORD=PRIVATE_VALUE",
     b'SERVERUSER=griduser'),
    ('shell_env', b'PASSWORD=PRIVATE_VALUE; echo unparsed', b''),
    ('cfg', b'-METAPASS PRIVATE_VALUE ambiguous -MEMSIZE 4G', b''),
])
def test_mixed_secret_line_requires_unambiguous_boundaries(tmp_path,parser,raw,expected):
    result, output, _ = invoke_helper(tmp_path, parser=parser, content=b'# before\n'+raw+b'\n# after\n')
    assert result.returncode == 0
    row, = records(output/'evidence/original-files.jsonl')
    assert (output/row['path']).read_bytes() == b'# before\n'+expected+b'\n# after\n'

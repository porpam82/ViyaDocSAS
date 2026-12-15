"""Normal Collector invocation is sanitized and preserves identity originals."""
import hashlib
import json
import subprocess

from app.platforms.sas94.evidence import load_collection
from tests.test_sas94_shell_entry import SCRIPT, environment, tools_path


def test_default_preserves_sources_and_validated_identity_captures(tmp_path):
    tools = tools_path(tmp_path, optional=('sha256sum',))
    (tools/'uname').unlink()
    (tools/'uname').write_text('#!/bin/sh\nif [ "$1" = -n ]; then echo synthetic-node.example; else exec /bin/uname "$@"; fi\n')
    (tools/'uname').chmod(0o700)
    (tools/'hostname').write_text('#!/bin/sh\ncase "$1" in -s) echo synthetic-node;; -f) echo synthetic-node.example;; *) exit 1;; esac\n')
    (tools/'hostname').chmod(0o700)
    config = tmp_path/'config/Lev9/SASApp'
    config.mkdir(parents=True)
    source = config/'sasv9.cfg'
    source.write_text('-MEMSIZE 4G\n-METAPASS PRIVATE_PASSWORD_SENTINEL\n')
    (config/'service.properties').write_text('service.name=synthetic-service\napi.token=PRIVATE_TOKEN_SENTINEL\n')
    (config/'private.pem').write_text('-----BEGIN PRIVATE KEY-----\nPRIVATE_KEY_SENTINEL\n-----END PRIVATE KEY-----\n')
    (config/'binary.properties').write_bytes(b'host=test\x00password=PRIVATE_BINARY_SENTINEL\n')
    usermods = config/'sasv9_usermods.cfg'
    usermods.write_text('-MEMSIZE 2G\n-METAPASS PRIVATE_PASSWORD_SENTINEL\n')
    destination = tmp_path/'results'
    command = ['/bin/sh', str(SCRIPT), '--non-interactive', '--yes', '--skip-sas',
        '--client', 'Synthetic default fixture', '--environment', 'TEST', '--roles', 'compute',
        '--config-root', str(config.parents[0]), '--output-root', str(destination),
        '--scan-seconds', '5', '--command-timeout', '1']
    result = subprocess.run(command, env=environment(tools, tmp_path), capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    directory, = [p for p in destination.iterdir() if p.is_dir() and p.name.startswith('sas94-')]
    assert json.loads((directory/'collection.json').read_text())['file_content'] == 'original'
    originals = [json.loads(line) for line in (directory/'evidence/original-files.jsonl').read_text().splitlines()]
    copy, = [e for e in originals if e['source'].get('file') == str(source)]
    assert copy['sanitized_from']['sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert copy['sha256'] != copy['sanitized_from']['sha256']
    assert (directory/copy['path']).read_bytes() == b'-MEMSIZE 4G\n\n'
    originals = [e for e in originals if e.get('probe') in {'hostname','hostname_short','fqdn'}
                 and e['parser']=='command:stdout']
    assert len(originals)==3
    expected = {'hostname': b'synthetic-node.example\n', 'hostname_short': b'synthetic-node\n',
                'fqdn': b'synthetic-node.example\n'}
    for entry in originals:
        raw = (directory/entry['path']).read_bytes()
        assert raw == expected[entry['probe']]
        assert entry['sha256'] == hashlib.sha256(raw).hexdigest()
        assert entry['parser'] == 'command:stdout' and entry['source']['sha256'] == entry['sha256']
    for path in directory.rglob('*'):
        if path.is_file():
            assert b'PRIVATE_' not in path.read_bytes()
    archive, = destination.glob('*.tar')
    bundle = load_collection(archive)
    assert not any(row['source']['path']==str(usermods)
                   for row in bundle['inventories'].get('configuration_source_text', []))
    assert any(s.get('sanitized_from') == copy['sanitized_from'] and s['sha256'] == copy['sha256']
               for s in bundle['sources'])
    observed = {fact['key']: fact for fact in bundle['facts'] if fact['key'] in {
        'system.hostname', 'system.short_hostname', 'system.fqdn'}}
    assert {key: row['value'] for key, row in observed.items()} == {
        'system.hostname': 'synthetic-node.example', 'system.short_hostname': 'synthetic-node',
        'system.fqdn': 'synthetic-node.example'}
    assert all(row['source']['sha256'] in {entry['sha256'] for entry in originals}
               and row['source']['line'] == 1 for row in observed.values())


def test_short_hostname_parser_requires_its_exact_command_and_success():
    from app.platforms.sas94.raw_system import parse_system_sources
    raw = b'synthetic-node\n'
    name = 'gerados/comandos/000001-hostname_short/stdout.txt'
    entry = {'path': name, 'parser': 'command:stdout', 'probe': 'hostname_short',
        'status': 'completed', 'exit_code': 0, 'host': 'synthetic-node.example',
        'source': {'command': ["'hostname' '-s'"], 'sha256': hashlib.sha256(raw).hexdigest(),
                   'collected_utc': '2026-12-11T00:00:00Z'}}
    facts, _ = parse_system_sources({name: raw}, {name: entry})
    assert any(row['key'] == 'system.short_hostname' and row['value'] == 'synthetic-node' for row in facts)
    entry['source']['command'] = ["'hostname' '-f'"]
    facts, _ = parse_system_sources({name: raw}, {name: entry})
    assert not any(row['key'] == 'system.short_hostname' for row in facts)


def test_unrecognized_current_sources_survive_without_fields(tmp_path):
    from tests.test_sas94_shell_entry import package, run
    config=tmp_path/'config'
    home=tmp_path/'home'
    home.mkdir()
    level=config/'Lev3'
    instance=level/'Web/WebAppServer/Example_2/conf'
    instance.mkdir(parents=True)
    sources={instance/'startup.prerequisites':b'# future syntax\nunknown assertion\n',
             level/'level_env_usermods.sh':b'# preserve exact bytes\r\nexport NEW_SITE_POLICY=active'}
    for path,raw in sources.items():
        path.write_bytes(raw)
    result, output=run(tmp_path,'--roles','middle-tier','--config-root',config,
                       '--sas-home',home,'--skip-sas','--file-content','original',
                       tools=tools_path(tmp_path,optional=('sha256sum',)))
    assert result.returncode==0
    directory,_,bundle=package(output)
    for path,raw in sources.items():
        assert (directory/('ficheiros'+str(path))).read_bytes()==raw
        assert any(s['path']==str(path) and s['sha256']==hashlib.sha256(raw).hexdigest()
                   for s in bundle['sources'])


def test_current_sources_survive_mixed_lines_without_retained_copies(tmp_path):
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.report import Resolver
    from tests.test_sas94_shell_entry import package

    level = tmp_path / 'config/Lev2'
    level.mkdir(parents=True)
    env = level / 'level_env_usermods.sh'
    cfg = level / 'SASApp/sasv9_usermods.cfg'
    cfg.parent.mkdir()
    env.write_text('export CERT_HOME=/lab; export PASSWORD="PRIVATE_TEST; masked"\n')
    cfg.write_text('-METAPASS PRIVATE_TEST -MEMSIZE 4G\n')
    for folder in ('backup', 'ORIGINAL', 'history', 'archive', 'backup-2024', 'Lev2.ORIGINAL'):
        for name in (env.name, 'SASApp/sasv9_usermods.cfg', 'ObjectSpawner/ObjectSpawner.sh',
                     'Web/WebAppServer/Example/conf/server.xml', 'Utilities/configuration.properties'):
            path = level / folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('export CERT_HOME=/RETAINED_TEST\n')
    for name in ('level_env_usermods.original.sh', 'level_env_usermods_20261201.sh',
                 'level_env_usermods_2026-12-01.sh', 'level_env_usermods.history.sh'):
        (level/name).write_text('export CERT_HOME=/RETAINED_TEST\n')
    output = tmp_path / 'out'
    result = subprocess.run(['/bin/sh', str(SCRIPT), '--non-interactive', '--yes', '--skip-sas',
        '--client', 'Fixture', '--environment', 'TEST', '--roles', 'compute',
        '--config-root', str(level.parent), '--output-root', str(output),
        '--command-timeout', '1'], env=environment(tools_path(tmp_path, optional=('sha256sum',)), tmp_path),
        capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert bundle['package_verification']['verified']
    for path in directory.rglob('*'):
        if path.is_file():
            raw = path.read_bytes()
            assert b'PRIVATE_TEST' not in raw and b'RETAINED_TEST' not in raw
    expected = {env: 'export CERT_HOME=/lab', cfg: '-MEMSIZE 4G'}
    records = [json.loads(line) for line in (directory/'evidence/original-files.jsonl').read_text().splitlines()]
    assert {row['source']['file'] for row in records if row['source'].get('file','').startswith(str(level))} == set(map(str,expected))
    for source, value in expected.items():
        row, = [r for r in records if r['source'].get('file') == str(source)]
        assert row['path'] == 'ficheiros' + str(source)
        protected = (directory / row['path']).read_bytes()
        assert protected == (value+'\n').encode()
        assert row['sha256'] == hashlib.sha256(protected).hexdigest()
        assert row['sanitized_from']['sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
    resolver = Resolver(bundle, {})
    rows = RemainingData(resolver).custom(resolver.hosts[0]['hostname'])
    assert {row['change']['value'] for row in rows} == set(expected.values())

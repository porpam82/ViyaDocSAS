"""Normal Collector invocation is sanitized and preserves identity originals."""
import hashlib
import json
import subprocess

from app.platforms.sas94.evidence import load_collection
from tests.test_sas94_shell_entry import SCRIPT, environment, tools_path


def test_default_projected_collection_keeps_only_validated_identity_captures(tmp_path):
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
    destination = tmp_path/'results'
    command = ['/bin/sh', str(SCRIPT), '--non-interactive', '--yes', '--skip-sas',
        '--client', 'Synthetic default fixture', '--environment', 'TEST', '--roles', 'compute',
        '--config-root', str(config.parents[0]), '--output-root', str(destination),
        '--scan-seconds', '5', '--command-timeout', '1']
    result = subprocess.run(command, env=environment(tools, tmp_path), capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    directory, = [p for p in destination.iterdir() if p.is_dir() and p.name.startswith('sas94-')]
    assert json.loads((directory/'collection.json').read_text())['file_content'] == 'extracts'
    originals = [json.loads(line) for line in (directory/'evidence/original-files.jsonl').read_text().splitlines()]
    assert {entry['probe'] for entry in originals} == {'hostname', 'hostname_short', 'fqdn'}
    assert len(originals) == 3
    expected = {'hostname': b'synthetic-node.example\n', 'hostname_short': b'synthetic-node\n',
                'fqdn': b'synthetic-node.example\n'}
    for entry in originals:
        raw = (directory/entry['path']).read_bytes()
        assert raw == expected[entry['probe']]
        assert entry['sha256'] == hashlib.sha256(raw).hexdigest()
        assert entry['parser'] == 'command:stdout' and entry['source']['sha256'] == entry['sha256']
    assert not (directory/('ficheiros'+str(source))).exists()
    for path in directory.rglob('*'):
        if path.is_file():
            assert b'PRIVATE_' not in path.read_bytes()
    archive, = destination.glob('*.tar')
    bundle = load_collection(archive)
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

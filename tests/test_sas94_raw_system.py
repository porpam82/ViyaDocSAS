"""Raw command captures are interpreted only by trusted workstation parsers."""
import json
import shlex

import pytest

from app.platforms.sas94 import shell_collection
from app.platforms.sas94.evidence import consolidate, validate_bundle, load_collection, write_bundle, _adapt_collection
from tests.test_sas94_original_import import STAMP, originals
from tests.test_sas94_shell_package import archive, digest, directory, jsonl, seal


def command(data, probe, argv, raw, *, status='completed', rc=0, stderr=b'', argv_array=False):
    rows = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    number = 1 + sum(row['path'].startswith('gerados/comandos/') and row['path'].endswith('/stdout.txt') for row in rows)
    parent = f'gerados/comandos/{number:06d}-{probe}'
    for stream, content in [('stdout', raw), ('stderr', stderr)]:
        name = parent + '/' + stream + '.txt'
        rows.append(dict(path=name, bytes=len(content), sha256=digest(content),
                         parser='command:stdout' if stream == 'stdout' else 'none',
                         source=dict(command=argv if argv_array else [shlex.join(argv)], cwd='/private/session',
                                     sha256=digest(content), collected_utc=STAMP),
                         host='host-a.example', probe=probe, status=status, exit_code=rc))
        data[name] = content
    data[shell_collection.ORIGINAL_INDEX] = jsonl(rows)
    return seal(data)


def test_linux_identity_memory_network_processes_and_services_have_raw_provenance(tmp_path):
    data = originals([('/proc/meminfo', 'system:memory', b'MemTotal: 4194304 kB\n'),
                      ('/etc/os-release', 'system:os', b'NAME="Example Linux"\nVERSION_ID="9"\n'),
                      ('/sys/devices/virtual/dmi/id/product_name', 'system:model', b'Synthetic VM\n')])
    captures = [
        ('hostname', ['uname', '-n'], b'host-a.example\n'),
        ('kernel', ['uname', '-r'], b'5.14.0\n'),
        ('architecture', ['uname', '-m'], b'x86_64\n'),
        ('fqdn', ['hostname', '-f'], b'host-a.example\n'),
        ('cpu_platform', ['lscpu'], b'Model name: Synthetic CPU\nHypervisor vendor: KVM\n'),
        ('network_links', ['ip', '-o', 'link', 'show'], b'2: eth0: <UP> mtu 1500 state UP link/ether aa:bb:cc:dd:ee:ff brd ff:ff:ff:ff:ff:ff\n'),
        ('addresses', ['ip', '-o', 'address', 'show'], b'2: eth0 inet 192.0.2.4/24 scope global eth0\n'),
        ('processes', ['ps', '-eo', 'pid=,ppid=,user=,comm='], b'77 1 sas sas\n90 1 root unrelated\n'),
        ('process_executable', ['readlink', '/proc/77/exe'], b'/sas/SASFoundation/9.4/sas\n'),
        ('service', ['systemctl', 'show', 'sas.service', '--no-pager'], b'Id=sas.service\nActiveState=active\nUser=sas\nExecStart={ path=/sas/sas.servers ; argv[]=/sas/sas.servers start ; }\n'),
    ]
    for probe, argv, raw in captures:
        data = command(data, probe, argv, raw)
    path = directory(tmp_path / 'package', data)
    collected, _ = shell_collection.read_shell_collection(path)
    rows = collected['facts']
    assert any(row['key'] == 'system.memory_bytes' and row['value'] == 4 * 1024 ** 3 for row in rows)
    assert any(row['key'] == 'system.model' and row['value'] == 'Synthetic VM' for row in rows)
    network = next(row for row in rows if row['key'] == 'system.interfaces')
    assert network['value'][0]['mac_address'] == 'aa:bb:cc:dd:ee:ff'
    assert network['source']['related_sources'][0]['sha256']
    processes = next(row for row in rows if row['key'] == 'system.processes')
    assert len(processes['value']) == 1 and processes['value'][0]['executable'] == '/sas/SASFoundation/9.4/sas'
    assert processes['source']['related_sources'][0]['command'] == ['readlink /proc/77/exe']
    assert any(row['key'] == 'sas.services' and row['value']['ActiveState'] == 'active' for row in rows)
    hostname = next(row for row in rows if row['key'] == 'system.hostname')
    assert hostname['source']['command'] == ['uname -n']
    assert hostname['source']['sha256'] == digest(b'host-a.example\n')
    assert hostname['validation']['shell_payload'].endswith('-hostname/stdout.txt')
    assert validate_bundle(consolidate([path]))['passed']


def test_selected_accounts_groups_and_memberships_form_one_attributed_snapshot(tmp_path):
    data = originals()
    for account, uid, gid in [('sas', 1001, 100), ('sasdemo', 1002, 101)]:
        for probe, argv, raw in [
            ('os_account', ['getent', 'passwd', account], f'{account}:PRIVATE_HASH:{uid}:{gid}:Private GECOS:/home/{account}:/bin/bash\n'.encode()),
            ('os_account_uid', ['id', '-u', account], f'{uid}\n'.encode()),
            ('os_account_primary_group', ['id', '-g', account], f'{gid}\n'.encode()),
            ('os_account_all_groups', ['id', '-G', account], f'{gid} 200\n'.encode()),
            ('os_group', ['getent', 'group', str(gid)], f'group{gid}:PRIVATE_HASH:{gid}:sas\n'.encode()),
        ]:
            data = command(data, probe, argv, raw, argv_array=True)
    path = archive(tmp_path / 'package.tar', data)
    collected, _ = shell_collection.read_shell_collection(path)
    accounts = [row for row in collected['facts'] if row['key'] == 'system.accounts']
    assert len(accounts) == 1 and len(accounts[0]['value']) == 2
    assert len(accounts[0]['source']['related_sources']) == 1
    memberships = [row for row in collected['facts'] if row['key'].startswith('system.account_groups.')]
    assert len(memberships) == 2 and all(row['value']['groups_complete'] for row in memberships)
    assert all(len(row['source']['related_sources']) == 2 for row in memberships)
    assert 'PRIVATE_HASH' not in json.dumps(collected) and 'Private GECOS' not in json.dumps(collected)
    bundle = consolidate([path])
    assert not bundle['validation']['conflicts']


def test_aggregate_input_provenance_survives_final_bundle_and_json_round_trip(tmp_path):
    data = originals()
    for probe, argv, raw in [
        ('network_links', ['ip', '-o', 'link', 'show'], b'2: eth0: <UP> state UP link/ether aa:bb:cc:dd:ee:ff\n'),
        ('addresses', ['ip', '-o', 'address', 'show'], b'2: eth0 inet 192.0.2.4/24 scope global eth0\n'),
        ('os_account', ['getent', 'passwd', 'sas'], b'sas:x:1001:100::/home/sas:/bin/bash\n'),
        ('os_account', ['getent', 'passwd', 'sasdemo'], b'sasdemo:x:1002:101::/home/sasdemo:/bin/bash\n'),
        ('os_account_uid', ['id', '-u', 'sas'], b'1001\n'),
        ('os_account_primary_group', ['id', '-g', 'sas'], b'100\n'),
        ('os_account_all_groups', ['id', '-G', 'sas'], b'100 200\n'),
    ]:
        data = command(data, probe, argv, raw)
    bundle = consolidate([archive(tmp_path / 'package.tar', data)])
    index = {row['path']: row for row in map(json.loads, data[shell_collection.ORIGINAL_INDEX].splitlines())}
    sources = {source['id']: source for source in bundle['sources']}
    for key, expected_count in [('system.network', 2), ('system.accounts', 2), ('system.account_groups.sas', 3)]:
        fact = next(row for row in bundle['facts'] if row['key'] == key)
        inputs = fact['source']['input_sources']
        assert len(inputs) == expected_count
        assert sources[fact['source']['source_id']]['input_sources'] == inputs
        for item in inputs:
            original = index[item['payload']]
            assert item['sha256'] == original['sha256']
            assert item['command'] == original['source']['command']
            assert item['cwd'] == original['source']['cwd']
            assert item['collected_utc'] == original['source']['collected_utc']
    assert validate_bundle(bundle)['passed']
    write_bundle(bundle, tmp_path / 'normalized')
    restored = load_collection(tmp_path / 'normalized' / 'collection.json')
    assert validate_bundle(restored)['passed']
    expected = [(row['id'], row['source']) for row in bundle['facts']]
    assert [(row['id'], row['source']) for row in restored['facts']] == expected


def test_sources_without_aggregate_inputs_keep_their_existing_reference_shape(tmp_path):
    data = originals()
    data = command(data, 'hostname', ['uname', '-n'], b'host-a.example\n')
    collected, package = shell_collection.read_shell_collection(directory(tmp_path / 'package', data))
    bundle = _adapt_collection(collected, package)
    fact = next(row for row in bundle['facts'] if row['key'] == 'system.hostname')
    assert set(fact['source']) == {'source_id', 'path', 'relative_path', 'sha256', 'locator',
                                  'line', 'command', 'collected_at', 'hash_basis'}
    assert fact['source']['hash_basis'] == 'source_content'
    assert all('input_sources' not in source for source in bundle['sources'])


def test_failed_missing_membership_and_discovery_probes_do_not_become_confirmed_facts(tmp_path):
    data = originals()
    data = command(data, 'fqdn', ['hostname', '-f'], b'', status='failed', rc=1, stderr=b'PRIVATE_SENSITIVE_DIAGNOSTIC')
    data = command(data, 'discovery_hostname', ['uname', '-n'], b'wrong-discovery.example\n')
    data = command(data, 'os_account_uid', ['id', '-u', 'sas'], b'1001\n')
    data = command(data, 'os_account_primary_group', ['id', '-g', 'sas'], b'100\n')
    data = command(data, 'os_account_all_groups', ['id', '-G', 'sas'], b'', status='failed', rc=1)
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', data))
    fqdn = next(row for row in collected['facts'] if row['key'] == 'system.fqdn')
    assert fqdn['status'] == 'not_found'
    member = next(row for row in collected['facts'] if row['key'] == 'system.account_groups.sas')
    assert member['value']['groups_complete'] is False
    assert 'PRIVATE_SENSITIVE_DIAGNOSTIC' not in json.dumps(collected)
    assert not any(row['key'] == 'system.hostname' for row in collected['facts'])


def test_filesystems_depot_and_lsf_are_parsed_without_reexecuting_capture_argv(tmp_path):
    data = originals()
    for probe, argv, raw in [
        ('filesystems', ['df', '-P', '-T', '-k'], b'Filesystem Type 1024-blocks Used Available Capacity Mounted on\n/dev/vda1 xfs 100000 10000 90000 10% /\n'),
        ('depot_size', ['du', '-sk', '/sas/depot'], b'2048\t/sas/depot\n'),
        ('depot_size_human', ['du', '-sh', '/sas/depot'], b'2.0M\t/sas/depot\n'),
        ('lsid', ['/sas/lsf/bin/lsid'], b'IBM Spectrum LSF 10.1\nMy cluster name is GRID\n'),
        ('bhosts', ['bhosts', '-w'], b'HOST_NAME STATUS\nworker1 ok\n'),
    ]:
        data = command(data, probe, argv, raw)
    marker = tmp_path / 'executed'
    data = command(data, 'hostname', ['/bin/sh', '-c', 'touch ' + str(marker)], b'false.example\n')
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', data))
    assert not marker.exists()
    assert any(row['key'] == 'system.filesystems' for row in collected['facts'])
    assert any(row['key'] == 'sas.paths.depot_size_bytes' and row['value']['allocated_bytes'] == 2097152 for row in collected['facts'])
    assert any(row['key'] == 'inventory.grid_observations' and row['value']['probe'] == 'bhosts' for row in collected['facts'])


def test_large_filesystem_aggregate_keeps_other_captures_configs_and_sas_results(tmp_path):
    from tests.test_sas94_raw_sas_results import query_group

    data = originals([('/sas/sasv9.cfg', 'cfg', b'-MEMSIZE 4G\n'),
                      ('/proc/meminfo', 'system:memory', b'MemTotal: 4194304 kB\n')])
    raw = ('Filesystem Type 1024-blocks Used Available Capacity Mounted on\n' + ''.join(
        f'/dev/v{i} xfs 100000 10000 90000 10% /mnt/volume{i}\n' for i in range(6500))).encode()
    assert len(raw) < shell_collection.MAX_LINE_BYTES
    data = command(data, 'filesystems', ['df', '-P', '-T', '-k'], raw)
    sas_payloads, sas_entries = query_group(tmp_path / 'query', host='host-a.example')
    data.update(sas_payloads)
    entries = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    data[shell_collection.ORIGINAL_INDEX] = jsonl([*entries, *sas_entries.values()])
    collected, provenance = shell_collection.read_shell_collection(directory(tmp_path / 'package', seal(data)))
    assert provenance['integrity_verified']
    assert any(row['key'] == 'sas.configuration' for row in collected['facts'])
    assert any(row['key'] == 'system.memory_bytes' for row in collected['facts'])
    assert any(row['key'] == 'sas.runtime' for row in collected['facts'])
    assert not any(row['key'] == 'system.filesystems' for row in collected['facts'])
    assert any(event.get('probe') == 'system_df_parser' and event['status'] == 'partial'
               and event['source'].endswith('/stdout.txt') for event in collected['events'])
    assert any(event.get('probe') == 'sas_runtime_validation' and event['status'] == 'completed'
               for event in collected['events'])


@pytest.mark.parametrize('mutation', ['probe', 'cwd', 'status', 'exit-code', 'stream-command', 'stream-hash', 'mode'])
def test_command_capture_metadata_rejected_before_parser(tmp_path, monkeypatch, mutation):
    data = command(originals(), 'hostname', ['uname', '-n'], b'host-a.example\n')
    rows = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    stdout, stderr = rows[-2:]
    if mutation == 'probe': stdout['probe'] = 'kernel'
    elif mutation == 'cwd': stdout['source']['cwd'] = '/private/../outside'
    elif mutation == 'status': stdout['status'] = 'failed'
    elif mutation == 'exit-code': stdout['exit_code'] = '0'
    elif mutation == 'stream-command': stderr['source']['command'] = ['uname -r']
    elif mutation == 'stream-hash': stderr['source']['sha256'] = 'a' * 64
    elif mutation == 'mode': stdout['parser'] = 'system:os'
    data[shell_collection.ORIGINAL_INDEX] = jsonl(rows)
    monkeypatch.setattr(shell_collection, 'parse_original', lambda *a, **k: pytest.fail('Parsed before validation'))
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(directory(tmp_path / 'invalid', seal(data)))

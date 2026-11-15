"""Portable Linux evidence parser tests; fixtures are not SAS host observations."""
import json
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
COLLECTORS = ROOT / 'collectors/sas94'


def parse(mode, data, **source_environment):
    result = subprocess.run(
        ['awk', '-v', 'mode=' + mode, '-f', str(COLLECTORS / 'sas94_json.awk'),
         '-f', str(COLLECTORS / 'parse_sas94_system.awk')],
        input=data, text=True, capture_output=True,
        env={**dict(os.environ, LC_ALL='C', S94_HOST='fixture.local',
                 S94_SOURCE='synthetic-fixture', S94_COLLECTED_AT='2026-11-02T00:00:00Z',
                 S94_SECRET_FILE=''), **source_environment}, check=True,
    )
    return {row['key']: row for row in map(json.loads, result.stdout.splitlines())}


def test_physical_core_counts_require_complete_topology_and_never_use_sas_cpucount():
    raw = '\n\n'.join('processor: %d\nphysical id: %d\ncore id: %d\nmodel name: Fixture CPU' %
                        (i, i // 4, (i % 4) // 2) for i in range(8))
    rows = parse('cpu', raw)
    assert rows['system.cpu_count']['value'] == 2
    assert rows['system.cores']['value'] == 4
    assert rows['system.logical_cpus']['value'] == 8
    assert rows['system.cores_per_socket']['value'] == {'0': 2, '1': 2}
    incomplete = parse('cpu', raw.replace('core id: 1', 'unsupported key: 1', 1))
    assert incomplete['system.cores']['value'] is None
    assert incomplete['system.cores']['status'] == 'not_found'
    assert incomplete['system.logical_cpus']['value'] == 8


def test_memory_uses_memtotal_in_kib_only():
    row = parse('memory', 'MemAvailable: 9999999 kB\nMemTotal: 1024 kB\n')['system.memory_bytes']
    assert row['value'] == 1048576
    assert row['source']['locator'] == 'MemTotal'
    assert parse('memory', 'MemAvailable: 1024 kB\n')['system.memory_bytes']['value'] is None


@pytest.mark.parametrize('header,line,kind', [
    ('Filesystem 1024-blocks Used Available Capacity Mounted on', '/dev/vda 100 40 60 40% /sas work', None),
    ('Filesystem Type 1024-blocks Used Available Capacity Mounted on', '/dev/vda ext4 100 40 60 40% /sas', 'ext4'),
])
def test_filesystem_sizes_and_paths(header, line, kind):
    row = parse('df', header + '\n' + line + '\n')['system.filesystems']['value'][0]
    assert row['size_bytes'] == 102400 and row['available_bytes'] == 61440
    assert row['filesystem_type'] == kind
    assert row['capacity_percent'] == '40%'
    assert row['mount_point'] in ('/sas work', '/sas')


def test_nss_password_columns_and_service_arguments_never_exported():
    users = parse('passwd', 'sas:PRIVATE_HASH:1001:1002:Comment:/home/sas:/bin/sh\n')
    assert 'PRIVATE_HASH' not in json.dumps(users)
    assert users['system.accounts']['value'][0]['uid'] == 1001
    service = parse('service', 'Id=sas.service\nUser=sas\nExecStart={ path=/sas/start; argv[]=/sas/start --password PRIVATE_VALUE ; }\n')
    assert 'PRIVATE_VALUE' not in json.dumps(service)
    assert service['sas.services']['value']['executable'] == '/sas/start'


def test_network_fallback_does_not_invent_addresses():
    row = parse('interfaces', 'eth0: 1 2 3 4\n')['system.interfaces']['value'][0]
    assert row == {'interface': 'eth0', 'address': None}
    ip = parse('ip', '2: eth0 inet 192.0.2.7/24 brd 192.0.2.255 scope global eth0\n')
    assert ip['system.interfaces']['value'][0]['address'] == '192.0.2.7'


def test_os_release_is_data_and_does_not_evaluate_shell(tmp_path):
    marker = tmp_path / 'must-not-exist'
    row = parse('os', 'PRETTY_NAME="Fixture $(touch %s)"\nVERSION_ID="9.4"\n' % marker)
    assert '$(touch ' in row['system.os']['value']
    assert not marker.exists()


def test_network_link_join_keeps_command_provenance_and_unknown_values(tmp_path):
    links = tmp_path / 'links.txt'
    links.write_text('2: eth0@if7: <UP> mtu 1500 state UP link/ether 02:00:00:00:00:07\n')
    row = parse('ip', '2: eth0@if7 inet 192.0.2.7/24 scope global eth0\n'
                '3: eth1 inet6 2001:db8::1/64 scope global eth1\n',
                S94_LINKS_FILE=str(links), S94_SOURCE_KIND='command',
                S94_SOURCE='ip -o address show; ip -o link show')['system.interfaces']
    assert row['source']['command'] == ['ip -o address show; ip -o link show']
    assert 'file' not in row['source']
    assert row['value'][0]['mac_address'] == '02:00:00:00:00:07'
    assert row['value'][0]['state'] == 'UP'
    assert row['value'][1]['mac_address'] is None
    assert row['value'][1]['state'] is None
    memory = parse('memory', 'MemTotal: 1024 kB\n', S94_SOURCE='/proc/meminfo',
                   S94_SOURCE_KIND='file')['system.memory_bytes']
    assert memory['source']['file'] == '/proc/meminfo'
    assert 'command' not in memory['source']


def test_depot_allocated_bytes_are_not_required_or_logical_space():
    row = parse('depot', '1024\t/synthetic/depot\n')['sas.paths.depot_size_bytes']
    assert row['value'] == {'allocated_bytes': 1048576, 'logical_bytes': None, 'complete': True}
    assert 'not minimum required' in row['source']['locator']


@pytest.mark.parametrize('raw,expected', [('20G\t/sas/depot with spaces\n','20G'),
    ('1.5M\t/sas/depot\n','1.5M'), ('0\t/sas/depot\n','0'),
    ('20G\t/sas/one\n21G\t/sas/two\n',None), ('not-a-size\t/sas/depot\n',None), ('',None)])
def test_depot_human_output_validation_and_provenance(raw, expected):
    row = parse('depot_human', raw, S94_SOURCE_KIND='command',
                S94_SOURCE='du -sh /sas/depot with spaces')['sas.paths.depot_size_human']
    assert row['value'] == expected
    assert row['status'] == ('confirmed' if expected is not None else 'not_found')
    assert row['source']['command'] == ['du -sh /sas/depot with spaces']


@pytest.mark.parametrize('human_supported', [True, False])
def test_shell_depot_usage_and_portable_fallback_without_python(tmp_path, human_supported):
    from tests.test_sas94_shell_entry import run, package, tools_path
    from app.platforms.sas94.software_order import SoftwareOrderData
    from app.platforms.sas94.report import Resolver
    tools = tools_path(tmp_path)
    du = tools / 'du'
    du.write_text('#!/bin/sh\ncase "$1" in\n'
                  '-sh) '+('printf "20G\\t%s\\n" "$2"' if human_supported else 'exit 1')+';;\n'
                  '-sk) printf "20971520\\t%s\\n" "$2";;\n*) exit 2;;\nesac\n')
    du.chmod(0o755)
    depot = tmp_path / 'depot with spaces'; depot.mkdir()
    result, destination = run(tmp_path, '--depot', depot, '--skip-sas', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, archives, data = package(destination)
    bykey = {f['key']:f for f in data['facts'] if f['key'].startswith('sas.paths.depot_size')}
    assert bykey['sas.paths.depot_size_bytes']['value']['allocated_bytes'] == 21474836480
    human = bykey['sas.paths.depot_size_human']
    assert human['value'] == ('20G' if human_supported else '')
    assert human['source']['command'] == ['du -sh '+str(depot)]
    field = SoftwareOrderData(Resolver(data, {})).resolve('software_order.depot_space_required')
    assert field['value'] == ('20G (occupied)' if human_supported else '20.00 GiB (occupied)')
    assert archives


def test_missing_explicit_source_roots_still_produce_valid_package(tmp_path):
    from app.platforms.sas94.evidence import load_collection, validate_bundle
    output = tmp_path / 'results'
    missing = tmp_path / 'missing-installation'
    result = subprocess.run(
        ['/bin/sh', str(COLLECTORS / 'collect_sas94.sh'), '--non-interactive', '--yes',
         '--offline', '--client', 'Synthetic missing paths', '--environment', 'TEST',
         '--roles', 'metadata', '--output-root', str(output), '--config-root', str(missing),
         '--logs', str(missing / 'logs'), '--plan', str(missing / 'plan.xml')],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    archive, = output.glob('*.tar*')
    bundle = load_collection(archive)
    assert validate_bundle(bundle)['passed']
    directory, = (p for p in output.iterdir() if p.is_dir())
    events = [json.loads(row) for row in (directory / 'validation/events.jsonl').read_text().splitlines()]
    assert any(row['probe'] == 'source_root' and row['status'] == 'not_available' for row in events)
    assert not list(output.glob('.sas94-private-*'))

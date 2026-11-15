"""Contract between standalone Linux collection, import and Word generation."""
import hashlib
import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

from app.platforms.sas94.cli import publish
from app.platforms.sas94.evidence import load_collection, validate_bundle


def test_linux_scalar_file_evidence_reaches_report_with_source_coordinates(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / 'collectors/sas94/collect_sas94.py'
    spec = importlib.util.spec_from_file_location('sas94_collection_report_fixture', script)
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    contents = {
        '/etc/os-release': b'PRETTY_NAME="Fixture Linux"\nVERSION_ID="1"\n',
        '/sys/devices/virtual/dmi/id/sys_vendor': b'Fixture Manufacturer\n',
        '/sys/devices/virtual/dmi/id/product_name': b'Fixture Machine Model\n',
        '/proc/cpuinfo': b'processor : 0\nphysical id : 0\ncore id : 0\nmodel name : Fixture CPU Model\ncpu MHz : 2000\n',
        '/proc/meminfo': b'MemTotal: 1048576 kB\n',
    }
    fixture_paths = {}
    for number, (name, payload) in enumerate(contents.items()):
        path = tmp_path / ('linux-source-' + str(number))
        path.write_bytes(payload)
        fixture_paths[name] = path
    real_read = collector.Collector.read

    def fixture_read(self, path, virtual=False, limit=None):
        if path not in fixture_paths:
            raise FileNotFoundError(path)
        payload, source = real_read(self, str(fixture_paths[path]), limit=limit)
        return payload, dict(source, file=path)

    def fixture_command(self, name, argv, input_bytes=None):
        output = {
            'filesystems': 'Filesystem Type 1B-blocks Used Available Capacity Mounted on\n/dev/example ext4 10737418240 3221225472 7516192768 30% /sas\n',
            'network_addresses': json.dumps([{'ifname': 'eth0', 'operstate': 'UP',
                'addr_info': [{'family': 'inet', 'local': '192.0.2.40', 'prefixlen': 24},
                              {'family': 'inet6', 'local': '2001:db8::40', 'prefixlen': 64}]}]),
        }.get(name)
        source = {'command': argv, 'collected_utc': self.started,
                  'sha256': hashlib.sha256((output or '').encode()).hexdigest()}
        return output or '', source, 'collected' if output is not None else 'not_found'

    monkeypatch.setattr(collector.socket, 'gethostname', lambda: 'fixture-linux-host')
    monkeypatch.setattr(collector.Collector, 'read', fixture_read)
    monkeypatch.setattr(collector.Collector, 'command', fixture_command)
    monkeypatch.setattr(collector.Collector, 'processes_and_services', lambda self: None)
    monkeypatch.setattr(collector.Collector, 'dependencies', lambda self: None)
    args = collector.prepare_arguments(collector.argument_parser().parse_args([
        '--non-interactive', '--client', 'Fixture Client', '--environment', 'TEST',
        '--roles', 'metadata', '--output-root', str(tmp_path / 'packages'),
    ]))
    package = collector.Collector(args).run()
    bundle = load_collection(package['archive'])
    assert validate_bundle(bundle)['passed']
    delivery = publish(bundle, tmp_path / 'delivery')
    provenance = json.loads((tmp_path / 'delivery/provenance.json').read_text())
    model, = [row for row in provenance['substitutions']
              if row['normalized_field'] == 'servers[].summary.manufacturer_model']
    assert model['status'] == 'confirmed' and model['value'] == 'Fixture Manufacturer / Fixture Machine Model'
    assert {s['path'] for s in model['sources']} == {'/sys/devices/virtual/dmi/id/sys_vendor','/sys/devices/virtual/dmi/id/product_name'}
    for source in model['sources']:
        assert source['sha256'] == hashlib.sha256(contents[source['path']]).hexdigest()
        assert source['locator'] == 'whole-file scalar' and source['line'] == 1
        assert source['source_id'] in {item['id'] for item in bundle['sources']}
    fields = {row['normalized_field']: row for row in provenance['substitutions']}
    storage = fields['servers[].summary.disk_storage']
    assert storage['value'].startswith('/dev/example -> /sas\nSize: 10.00 GiB | Used: 3.00 GiB | Available: 7.00 GiB | Use: ')
    assert storage['value'].endswith(' | Type: ext4')
    assert storage['raw_value'][0]['size_bytes'] == 10737418240
    assert storage['sources'][0]['command'] == ['df', '-PT', '-B1']
    network = fields['servers[].summary.ip_addresses']
    assert network['value'] == 'eth0: 192.0.2.40/24, 2001:db8::40/64'
    assert network['raw_value'][0]['interface'] == 'eth0'
    assert fields['servers[].summary.processor_speed']['value'] == 'Fixture CPU Model'
    assert fields['servers[].summary.processor_speed']['sources'][0]['locator']=='model name'
    cpu = fields['servers[].summary.cpu_count']
    assert cpu['value'] == '1 core'
    assert {item['locator'] for item in cpu['sources']} == {'physical id/core id'}
    with ZipFile(delivery['document']) as report:
        root = etree.fromstring(report.read('word/document.xml'))
        text = ''.join(root.itertext())
        assert 'Fixture Machine Model' in text
    validation = json.loads((tmp_path / 'delivery/Validation_Report.json').read_text())
    assert validation['document']['status'] == 'passed'
    assert validation['document']['populated_source_references_checked'] > 0


def test_cpu_units_and_counts_are_not_guessed_for_other_source_semantics():
    from app.platforms.sas94.report import Resolver
    source = {'source_id': 'example', 'path': 'observations.csv', 'locator': 'line:2', 'sha256': 'a' * 64}
    bundle = {'facts': [
        {'id': 'speed', 'key': 'system.cpu.speed', 'value': '2.5', 'scope': {'host': 'example'}, 'source': source},
        {'id': 'count', 'key': 'system.cpu.count', 'value': 4, 'scope': {'host': 'example'}, 'source': source},
    ]}
    resolver = Resolver(bundle, {})
    speed = resolver.resolve('servers[example].summary.processor_speed', {'host': 'example'})
    count = resolver.resolve('servers[example].summary.cpu_count', {'host': 'example'})
    assert speed['value'] is None and count['value'] is None
    assert speed['status'] == count['status'] == 'not_found'
    assert bundle['facts'][0]['value']=='2.5' and bundle['facts'][1]['value']==4


def test_configuration_tables_exclude_path_controls_and_separate_log_destinations():
    from app.platforms.sas94.report import Resolver
    settings = [
        ('iomsrv.metadatasrv.backup.dir.user_specified', 'no'),
        ('svrbakupevm.shared.vault.dir.user_specified', '/not-a-path-property'),
        ('server.dsbatchsrv.jobs.dir.name', 'Batch Jobs'),
        ('component.path', 'true'),
        ('component.file', '1234'),
        ('service.url.path', 'https://example.test/endpoint'),
        ('iomsrv.metadatasrv.repository.dir', 'MetadataRepositories'),
        ('component.config.file', '/opt/sas/config/sasv9.cfg'),
        ('iomsrv.metadatasrv.log.file.name', 'MetadataServer_%d_%S{pid}.log'),
        ('config.logs.dir', '/opt/sas/config/Lev1/Logs'),
        ('logconfigloc', '/opt/sas/config/logconfig.xml'),
        ('component.log.file', '/opt/sas/config/custom/logconfig-scheduled.xml'),
    ]
    rows = [{'key': key, 'value': value, 'scope': {'host': 'example'},
             'source': {'source_id': 'fixture', 'path': 'example.response', 'locator': f'line:{index}', 'sha256': 'a' * 64}}
            for index, (key, value) in enumerate(settings, 1)]
    resolver = Resolver({'inventories': {'configuration': rows}}, {})
    config = resolver.row_items({'table': 14, 'kind': 'configuration_groups'}, {'host': 'example'})
    logs = resolver.row_items({'table': 16, 'kind': 'logs'}, {'host': 'example'})
    config_values = [row['servers[].configuration_files.item.path']['value'] for row in config]
    log_values = [row['servers[].logs.item.location']['value'] for row in logs]
    assert config_values == ['MetadataRepositories', '/opt/sas/config/sasv9.cfg',
                             '/opt/sas/config/logconfig.xml', '/opt/sas/config/custom/logconfig-scheduled.xml']
    assert log_values == ['MetadataServer_%d_%S{pid}.log', '/opt/sas/config/Lev1/Logs']
    assert not set(config_values) & set(log_values)
    assert config[0]['servers[].configuration_files.item.path']['sources'][0]['locator'] == 'line:7'

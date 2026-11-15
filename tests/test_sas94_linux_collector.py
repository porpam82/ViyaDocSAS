"""Actual standalone Linux collector behavior; fixtures contain no client data."""
import ast
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'collectors/sas94/collect_sas94.py'
spec = importlib.util.spec_from_file_location('sas94_linux_collector_under_test', SCRIPT)
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def arguments(tmp_path, *extra):
    argv = ['--non-interactive', '--offline', '--client', 'Fixture Client', '--environment', 'TEST',
            '--roles', 'metadata,compute,middle-tier', '--output-root', str(tmp_path / 'output')]
    return collector.prepare_arguments(collector.argument_parser().parse_args(argv + list(extra)))


def hashes(path):
    return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in path.rglob('*') if p.is_file() and not p.is_symlink()}


@pytest.fixture
def installation(tmp_path):
    home = tmp_path / 'SAS Home'
    registry = home / 'deploymntreg'
    config = tmp_path / 'configuration' / 'Lev1'
    registry.mkdir(parents=True)
    config.mkdir(parents=True)
    (registry / 'registry.xml').write_text('''<Registry><Key name="Machine">
<Key name="COMMON"><Value name="sashome" data="/opt/fixture/sasbin"/>
<Value name="password" data="REGISTRY_SECRET_51"/></Key>
<Key name="INSTALL"><Key name="lax"><Key name="base"><Key name="9.4">
<Value name="displayname" data="Base SAS Fixture"/><Value name="location" data="/opt/fixture/SASFoundation/9.4"/>
<Key name="maintenance"><Key name="1"><Value name="id" data="FIX051"/>
<Value name="displayname" data="Hotfix FIX051"/></Key></Key>
</Key></Key></Key></Key></Key></Registry>''')
    (config / 'sasv9.cfg').write_text('''/* -WORK "COMMENT_SECRET_51" */
-MEMSIZE 4G
-SORTSIZE 512M /* COMMENT_TAIL_SECRET_51 */
-WORK "/work/fixture sas"
-METAPASS "CONFIG_SECRET_51"
-UNKNOWN "UNKNOWN_SECRET_51"
''')
    (config / 'server.properties').write_text('server.port=8591\nweb.path=https://fixture.example/SASLogon\npassword=PROPERTY_SECRET_51\ndb.path=jdbc:mysql://u:CREDENTIAL_SECRET_51@host/db\n')
    (config / 'Instructions.html').write_text('INSTRUCTIONS_SECRET_51')
    (config / 'autoexec.sas').write_text('''/* %include "COMMENT_INCLUDE_SECRET_51"; */
%let metapass=SAS_SOURCE_SECRET_51;
%include "/opt/fixture/autoexec_usermods.sas";
libname EXAMPLE base "/opt/fixture/library";
x "never-execute-this-program";
''')
    (config / 'install.log').write_text('ERROR: RAW_LOG_SECRET_51\nWARNING: another secret\n')
    return home, config


def test_numbered_menu_supports_multiple_and_combined_roles():
    lines = []
    answers = iter(['unknown', '1,2,3,10'])
    assert collector.choose_roles(lambda prompt: next(answers), lines.append) == ['metadata', 'compute', 'middle-tier', 'visual-analytics']
    assert collector.parse_roles('4,5,6') == ['metadata', 'compute', 'middle-tier', 'grid-controller', 'grid-node']
    assert any('Unknown role' in line for line in lines)
    with pytest.raises(SystemExit) as exc:
        collector.parse_roles('0')
    assert exc.value.code == 0


def test_python36_grammar_and_no_shell_execution_contract():
    tree = ast.parse(SCRIPT.read_text(), feature_version=(3, 6))
    forbidden = {'eval', 'exec', 'system'}
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in forbidden for node in ast.walk(tree))
    assert not any(isinstance(node, ast.keyword) and node.arg == 'shell' and isinstance(node.value, ast.Constant) and node.value.value for node in ast.walk(tree))


def test_prompts_never_assume_nonexistent_paths(tmp_path, monkeypatch):
    actual = tmp_path / 'actual'; actual.mkdir()
    monkeypatch.setenv('SAS_HOME', str(actual))
    found = collector.discover_paths()
    assert str(actual) in found['sas_home']
    assert all(Path(p).exists() for paths in found.values() for p in paths)
    answers = iter([str(tmp_path / 'missing'), ''])
    messages = []
    assert collector.prompt_path('SASHome', [str(actual)], reader=lambda prompt: next(answers), writer=messages.append) == str(actual)
    assert any('Path unavailable' in message for message in messages)
    assert collector.prompt_path('No suggestion', [], reader=lambda prompt: '') is None


def test_noninteractive_requires_case_scope_and_rejects_bad_paths(tmp_path):
    parser = collector.argument_parser()
    with pytest.raises(ValueError):
        collector.prepare_arguments(parser.parse_args(['--non-interactive', '--roles', '1']))
    with pytest.raises((ValueError, OSError)):
        arguments(tmp_path, '--sas-home', 'relative/path')
    with pytest.raises((ValueError, OSError)):
        arguments(tmp_path, '--sas-home', str(tmp_path / 'missing'))
    config = tmp_path / 'Lev1'; config.mkdir()
    with pytest.raises(ValueError, match='outside'):
        arguments(tmp_path, '--config-root', str(config), '--output-root', str(config / 'output'))


def test_offline_package_preserves_sources_and_contains_only_selected_evidence(tmp_path, installation):
    home, config = installation
    before = (hashes(home), hashes(config))
    args = arguments(tmp_path, '--sas-home', str(home), '--config-root', str(config))
    result = collector.Collector(args).run()
    package = Path(result['directory'])
    data = json.loads((package / 'collection.json').read_text())
    assert result['mode'] == 'offline_files_only'
    assert data['client'] == 'Fixture Client' and data['environment'] == 'TEST'
    assert all(fact['host'] is None for fact in data['facts'])
    text = '\n'.join(path.read_text() for path in package.rglob('*') if path.is_file())
    for secret in ['REGISTRY_SECRET_51', 'COMMENT_SECRET_51', 'COMMENT_TAIL_SECRET_51', 'CONFIG_SECRET_51',
                   'UNKNOWN_SECRET_51', 'PROPERTY_SECRET_51', 'CREDENTIAL_SECRET_51', 'INSTRUCTIONS_SECRET_51',
                   'COMMENT_INCLUDE_SECRET_51', 'SAS_SOURCE_SECRET_51', 'RAW_LOG_SECRET_51']:
        assert secret not in text
    assert 'Base SAS Fixture' in text and 'FIX051' in text and '4G' in text and '512M' in text
    assert any(f['key'] == 'sas.libraries' and f['value']['libref'] == 'EXAMPLE' for f in data['facts'])
    assert not list(package.rglob('*.cfg')) and not list(package.rglob('*.log'))
    assert before == (hashes(home), hashes(config))
    assert any(source['sha256'] == before[0]['deploymntreg/registry.xml'] for source in json.loads((package / 'evidence/sources.json').read_text()))
    manifest = json.loads((package / 'manifest.json').read_text())
    for entry in manifest['files']:
        payload = (package / entry['path']).read_bytes()
        assert len(payload) == entry['bytes']
        assert hashlib.sha256(payload).hexdigest() == entry['sha256']
    for line in (package / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ', 1)
        assert hashlib.sha256((package / name).read_bytes()).hexdigest() == expected
    with zipfile.ZipFile(result['archive']) as archive:
        assert archive.testzip() is None
        assert 'collection.json' in archive.namelist()
        assert all(not name.startswith('/') and '..' not in Path(name).parts for name in archive.namelist())
    second = collector.Collector(args).run()
    assert second['directory'] != result['directory']
    assert Path(result['archive']).is_file()


@pytest.mark.parametrize('value', [
    'postgresql://user:URI_SECRET_51@host/path',
    'jdbc:mysql://user:URI_SECRET_51@host/path',
    'jdbc:oracle:thin:fixture/URI_SECRET_51@host:1521/db',
    'prefix odbc:driver=fixture;password=URI_SECRET_51',
    'https://host/path?opaque=URI_SECRET_51',
    '{sas002}URI_SECRET_51',
])
def test_allowed_path_properties_do_not_bypass_secret_filter(tmp_path, value):
    config = tmp_path / 'Lev1'; config.mkdir()
    (config / 'site.properties').write_text('component.path=' + value)
    result = collector.Collector(arguments(tmp_path, '--config-root', str(config))).run()
    data = Path(result['directory']) / 'collection.json'
    assert 'URI_SECRET_51' not in data.read_text()


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-16', 'utf-32'])
def test_xml_declarations_are_rejected_before_entity_expansion(tmp_path, encoding):
    config = tmp_path / 'Lev1'; config.mkdir()
    (config / 'server.xml').write_bytes(('<?xml version="1.0"?><!DOCTYPE root [<!ENTITY hidden "ENTITY_SECRET_51">]>'
                                       '<root><param name="work" value="&hidden;"/></root>').encode(encoding))
    result = collector.Collector(arguments(tmp_path, '--config-root', str(config))).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    assert data['validation']['status'] == 'partial'
    assert 'ENTITY_SECRET_51' not in json.dumps(data)
    assert any(e['name'] == 'source_file' and e['status'] == 'partial' for e in data['validation']['events'])


def test_symlink_source_and_ancestor_are_rejected(tmp_path):
    actual = tmp_path / 'actual'; actual.mkdir()
    (actual / 'server.properties').write_text('component.path=LINK_SECRET_51')
    link = tmp_path / 'link'; link.symlink_to(actual, target_is_directory=True)
    with pytest.raises(ValueError, match='Symbolic'):
        arguments(tmp_path, '--config-root', str(link))
    with pytest.raises(ValueError, match='Symbolic'):
        collector.checked_path(str(link / 'server.properties'), directory=False)
    config = tmp_path / 'Lev1'; config.mkdir()
    (config / 'external').symlink_to(actual, target_is_directory=True)
    result = collector.Collector(arguments(tmp_path, '--config-root', str(config))).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    assert 'LINK_SECRET_51' not in json.dumps(data)
    assert any(e['status'] == 'skipped_link' for e in data['validation']['events'])


def test_file_and_depth_limits_remain_explicit(tmp_path):
    home = tmp_path / 'SASHome'; (home / 'deploymntreg').mkdir(parents=True)
    (home / 'deploymntreg/registry.xml').write_text('<Registry>DEPTH_SECRET_51</Registry>')
    (home / 'big.cfg').write_text('-WORK SIZE_SECRET_51\n' + 'x' * 1000)
    result = collector.Collector(arguments(tmp_path, '--sas-home', str(home), '--max-depth', '0', '--max-file-bytes', '512')).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    assert 'DEPTH_SECRET_51' not in json.dumps(data) and 'SIZE_SECRET_51' not in json.dumps(data)
    assert data['validation']['status'] == 'partial'
    assert any(e.get('reason') == 'depth_limit' for e in data['validation']['events'])
    assert any(e['name'] == 'source_file' for e in data['validation']['events'])


def test_command_output_timeout_and_stdin_are_bounded():
    before = time.monotonic()
    record, output = collector.bounded_command([sys.executable, '-c', 'import time; time.sleep(5)'], timeout=0.15)
    assert record['status'] == 'timeout'
    assert time.monotonic() - before < 2
    record, output = collector.bounded_command([sys.executable, '-c', 'print("X"*100000)'], max_bytes=128)
    assert record['status'] == 'output_limit' and len(output) <= 128
    before = time.monotonic()
    record, output = collector.bounded_command([sys.executable, '-c', 'import time; time.sleep(5)'], timeout=0.15, input_bytes=b'X' * 64000)
    assert record['status'] == 'timeout' and time.monotonic() - before < 2


def test_missing_command_does_not_claim_empty_success():
    record, output = collector.bounded_command(['sas94-this-command-does-not-exist'])
    assert record['status'] == 'command_unavailable'
    assert output == b''


def test_system_dmi_values_have_field_level_source_locators(tmp_path, monkeypatch):
    args = arguments(tmp_path)
    args.offline = False
    instance = collector.Collector(args)
    values = {'/sys/devices/virtual/dmi/id/sys_vendor': b'Fixture Vendor\n',
              '/sys/devices/virtual/dmi/id/product_name': b'Fixture Model\n'}
    def read(path, **kwargs):
        if path not in values:
            raise OSError('Synthetic source unavailable')
        return values[path], {'file': path, 'sha256': hashlib.sha256(values[path]).hexdigest()}
    monkeypatch.setattr(instance, 'read', read)
    monkeypatch.setattr(instance, 'command', lambda *args, **kwargs: ('', {'command': ['fixture']}, 'command_unavailable'))
    for name in ('filesystems', 'network', 'processes_and_services', 'dependencies'):
        monkeypatch.setattr(instance, name, lambda: None)
    instance.system()
    dmi = [fact for fact in instance.facts if fact['key'] in {'system.model', 'system.manufacturer'}]
    assert len(dmi) == 2
    assert all(fact['status'] == 'confirmed' and fact['source']['locator'] and fact['source']['line'] == 1 for fact in dmi)
    assert {fact['value'] for fact in dmi} == {'Fixture Vendor', 'Fixture Model'}


def test_partial_depot_size_is_a_lower_bound(tmp_path):
    depot = tmp_path / 'depot'; depot.mkdir()
    for number in range(4):
        (depot / str(number)).write_bytes(b'x' * 10)
    result = collector.Collector(arguments(tmp_path, '--depot', str(depot), '--max-files', '2')).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    size, = [f for f in data['facts'] if f['key'] == 'sas.paths.depot_size_bytes']
    assert size['value']['logical_bytes'] == 20 and size['value']['complete'] is False
    assert size['status'] == 'inferred' and size['validation']['status'] == 'lower_bound_partial_scan'


def test_existing_sas_csv_keeps_recorded_session_host(tmp_path):
    results = tmp_path / 'session'; results.mkdir()
    (results / 'runtime-options.csv').write_text('timestamp,host,source,key,value,status\n2026-01-01T12:00:00,workspace.example,GETOPTION,MEMSIZE,4G,ok\n')
    result = collector.Collector(arguments(tmp_path, '--sas-results', str(results))).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    fact, = [f for f in data['facts'] if f['key'] == 'sas.runtime']
    assert fact['host'] == 'workspace.example' and fact['value']['value'] == '4G'
    assert fact['source']['line'] == 2 and fact['source']['sha256']


def test_sas_csv_missing_or_unsafe_host_never_becomes_collection_host(tmp_path):
    args = arguments(tmp_path)
    args.offline = False
    instance = collector.Collector(args)
    source = {'file': '/synthetic/runtime-context.csv'}
    instance.sas_csv(b'host,key,value,status\npassword=CSV_HOST_SECRET_51,SYSVER,9.4,password=CSV_STATUS_SECRET_51\n', source)
    instance.sas_csv(b'key,value,status\nSYSVER,9.4,ok\n', source)
    assert all(fact['host'] is None for fact in instance.facts)
    assert instance.facts[-1]['value']['value'] == '9.4'
    serialized = json.dumps({'facts': instance.facts, 'events': instance.events})
    assert 'CSV_HOST_SECRET_51' not in serialized
    assert 'CSV_STATUS_SECRET_51' not in serialized
    assert len([event for event in instance.events if event['name'] == 'sas_session_host']) == 2


def test_supplied_sid_exports_only_selected_fields_and_tletter_products(tmp_path):
    depot = tmp_path / 'depot'; (depot / 'sid_files').mkdir(parents=True)
    license_path = depot / 'sid_files/SAS94_fixture.txt'
    license_path.write_text("""Order=ORDER123
Release=9.4
$_Filename=setinit.sss
$_Stream=BEGIN
PROC SETINIT RELEASE='9.4';
SITEINFO NAME='Fixture Customer' SITE=12345678
OSNAME='LIN X64' BIRTHDAY='01JAN2026'D EXPIRE='28FEB2027'D;
CPU MODEL=SID_CPU_NOT_HARDWARE SERIAL=SID_AUTHORIZATION_SECRET_51;
PASSWORD=SID_PASSWORD_SECRET_51;
$_Stream=END
$_Filename=tletter.txt
$_Stream=-------------------- BEGIN --------------------
Base SAS\t28FEB2027
SAS/STAT\t28FEB2027
CPU SID_MODEL_SECRET_51\t28FEB2027
password=SID_PRODUCT_SECRET_51\t28FEB2027
$_Stream=-------------------- END --------------------
IGNORED_AUTHORIZATION_SECRET_51\t28FEB2027
""")
    before = hashlib.sha256(license_path.read_bytes()).hexdigest()
    result = collector.Collector(arguments(tmp_path, '--depot', str(depot))).run()
    folder = Path(result['directory'])
    data = json.loads((folder / 'collection.json').read_text())
    fact, = [fact for fact in data['facts'] if fact['key'] == 'sas.supplied_license']
    value = fact['value']
    assert fact['evidence_class'] == 'supplied_license' and fact['host'] is None
    assert value['site_number'] == '12345678' and value['site_name'] == 'Fixture Customer'
    assert value['expiry_date'] == '2027-02-28' and value['order_number'] == 'ORDER123'
    assert value['applied_to_host'] is None and 'reported_session_host' not in value
    assert [product['name'] for product in value['products']] == ['Base SAS', 'SAS/STAT']
    assert all(product['line'] and product['field_lines']['name'] == product['line'] for product in value['products'])
    assert fact['source']['sha256'] == before and value['field_lines']['site_number'] == 6
    exported = '\n'.join(path.read_text() for path in folder.rglob('*') if path.is_file())
    assert not any(marker in exported for marker in ['SID_CPU_NOT_HARDWARE', 'SID_AUTHORIZATION_SECRET_51',
                   'SID_PASSWORD_SECRET_51', 'SID_MODEL_SECRET_51', 'SID_PRODUCT_SECRET_51', 'IGNORED_AUTHORIZATION_SECRET_51'])
    assert not list(folder.rglob('*.sss')) and not list(folder.rglob('*.sid'))
    assert hashlib.sha256(license_path.read_bytes()).hexdigest() == before
    # Copied/licence media remain unbound even when imported on a live host.
    live_args = arguments(tmp_path)
    live_args.offline = False
    instance = collector.Collector(live_args)
    instance.inspect_file(str(license_path), 'depot')
    assert instance.facts[0]['host'] is None


def test_supplied_sid_conflicting_labels_and_utf16_are_explicit(tmp_path):
    path = tmp_path / 'fixture.sid'
    path.write_text("SITEINFO NAME='Fixture' SITE=11111111;\nSITEINFO NAME='Fixture' SITE=22222222;\nEXPIRE='31FEB2027'D;\n", encoding='utf-16')
    instance = collector.Collector(arguments(tmp_path))
    instance.inspect_file(str(path), 'sas_results')
    fact, = instance.facts
    assert fact['status'] == 'inferred' and fact['host'] is None
    assert 'site_number' not in fact['value'] and 'expiry_date' not in fact['value']
    assert fact['validation']['conflicts']['site_number'] == ['11111111', '22222222']
    assert fact['validation']['encoding'] == 'utf-16'


def test_plan_semantics_do_not_become_physical_installation_evidence(tmp_path):
    path = tmp_path / 'plan.xml'
    path.write_text('''<Metadata><Group Name="Fixture Plan">
<Properties><Property Name="CustomerName" DefaultValue="Fixture"/>
<Property Name="OrderNumber" DefaultValue="ORDER123"/>
<Property Name="Password" DefaultValue="PLAN_ROOT_SECRET_51"/></Properties>
<Members><Machine Id="M1" Name="Planned Metadata">
<Properties><Property Name="Purpose" DefaultValue="Metadata Server"/>
<Property Name="Platform" DefaultValue="lax"/><Property Name="CPUCount" DefaultValue="16"/>
<Property Name="RAM" DefaultValue="64"/><Property Name="Password" DefaultValue="PLAN_MACHINE_SECRET_51"/></Properties>
<DeployedComponents><DeployedComponent Id="$ODBC:1" Name="Metadata" ClassIdentifier="$WEBINFDJDBC:1"/></DeployedComponents>
</Machine><SoftwareComponent Id="C1" Name="Metadata" ProductName="SAS Metadata Server" ProductIdentifier="metasrv" SoftwareVersion="9.4" Password="PLAN_COMPONENT_SECRET_51"/>
</Members></Group></Metadata>''')
    args = arguments(tmp_path)
    args.offline = False
    instance = collector.Collector(args)
    instance.inspect_file(str(path), 'config_root')
    families = {key: [fact for fact in instance.facts if fact['key'] == key] for key in
                ('sas.planned_machines', 'sas.planned_components', 'sas.planned_deployments')}
    assert all(len(facts) == 1 for facts in families.values())
    assert all(fact['host'] is None and fact['evidence_class'] == 'planned_configuration' and fact['source']['locator'] for fact in instance.facts)
    assert families['sas.planned_machines'][0]['value']['properties']['CPUCount'] == ['16']
    assert families['sas.planned_deployments'][0]['value']['machine_id'] == 'M1'
    assert families['sas.planned_deployments'][0]['value']['id'] == '$ODBC:1'
    assert families['sas.planned_deployments'][0]['value']['class_identifier'] == '$WEBINFDJDBC:1'
    assert families['sas.planned_components'][0]['value']['product_id'] == 'metasrv'
    assert not any(fact['key'].startswith('system.') for fact in instance.facts)
    assert 'SECRET_51' not in json.dumps(instance.facts)


def test_sas_query_logs_retain_selected_licence_version_and_session_context(tmp_path):
    results = tmp_path / 'session'; results.mkdir()
    (results / 'runtime-context.csv').write_text('timestamp,host,source,key,value,status\n2026-01-01T12:00:00,remote-workspace.example,SAS,SYSVER,9.4,ok\n')
    (results / 'setinit.log').write_text("""Original site validation data
Current version: 9.04.01M9P01012026
Site name: 'SYNTHETIC FIXTURE'.
Site number: 12345678.
Expiration: 27FEB2027.
CPU A MODEL=LICENCE_CPU_IS_NOT_HARDWARE SERIAL=AUTHORIZATION_SECRET_51
PASSWORD=QUERY_SECRET_51
""")
    (results / 'product-status.log').write_text('''For Base SAS Software ...
   Custom version information: 9.4_M9
   Image version information: 9.04.01M9P01012026
For SAS/STAT ...
   Custom version information: 15.4
''')
    result = collector.Collector(arguments(tmp_path, '--sas-results', str(results))).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    licence, = [f for f in data['facts'] if f['key'] == 'sas.license' and f['value']]
    assert licence['host'] == 'remote-workspace.example'
    assert licence['value']['site_number'] == '12345678'
    assert licence['value']['expiry_date'] == '27FEB2027'
    products = [f for f in data['facts'] if f['key'] == 'sas.runtime' and f['value'].get('kind') == 'product_status']
    assert len(products) == 2
    assert products[0]['value']['custom_version'] == '9.4_M9'
    assert products[0]['value']['image_version'] == '9.04.01M9P01012026'
    assert all(f['host'] == 'remote-workspace.example' for f in products)
    assert not any(f['key'].startswith('system.cpu') for f in data['facts'])
    text = json.dumps(data)
    assert 'AUTHORIZATION_SECRET_51' not in text and 'QUERY_SECRET_51' not in text
    assert 'LICENCE_CPU_IS_NOT_HARDWARE' not in text


def test_unrecognized_sas_query_logs_remain_an_explicit_gap(tmp_path):
    results = tmp_path / 'session'; results.mkdir()
    (results / 'setinit.log').write_text('Unsupported query output\nUNRECOGNIZED_SECRET_51\n')
    result = collector.Collector(arguments(tmp_path, '--sas-results', str(results))).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    licence, = [f for f in data['facts'] if f['key'] == 'sas.license']
    assert licence['status'] == 'not_found'
    assert 'UNRECOGNIZED_SECRET_51' not in json.dumps(data)
    assert any(event['name'] == 'sas_query_log' and event['status'] == 'not_parsed' for event in data['validation']['events'])


def test_sas_query_log_conflicting_duplicate_labels_never_last_win(tmp_path):
    results = tmp_path / 'session'; results.mkdir()
    (results / 'setinit.log').write_text("Site name: 'Fixture'.\nSite number: 11111111.\nSite number: 22222222.\nSite number: 22222222.\nExpiration: 27FEB2027.\n")
    result = collector.Collector(arguments(tmp_path, '--sas-results', str(results))).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    licence, = [f for f in data['facts'] if f['key'] == 'sas.license']
    assert licence['status'] == 'inferred'
    assert 'site_number' not in licence['value']
    assert licence['validation']['conflicts']['site_number'] == ['11111111', '22222222']
    assert licence['value']['expiry_date'] == '27FEB2027'


def test_certificate_metadata_omits_private_key_even_in_combined_pem(tmp_path):
    if not shutil.which('openssl', path=collector.SAFE_PATH):
        pytest.skip('openssl is required for public certificate metadata validation')
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes as crypto_hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'fixture.example')])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(51).not_valid_before(datetime.datetime(2026, 1, 1)).not_valid_after(datetime.datetime(2027, 1, 1))
            .sign(key, crypto_hashes.SHA256()))
    certs = tmp_path / 'certs'; certs.mkdir()
    private_bytes = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    (certs / 'combined.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM) + private_bytes)
    (certs / 'public.cer').write_bytes(cert.public_bytes(serialization.Encoding.DER))
    result = collector.Collector(arguments(tmp_path, '--certificates', str(certs))).run()
    output = Path(result['directory'])
    text = '\n'.join(p.read_text() for p in output.rglob('*') if p.is_file())
    assert 'BEGIN PRIVATE KEY' not in text
    assert private_bytes.decode().splitlines()[1] not in text
    data = json.loads((output / 'collection.json').read_text())
    certs = [f for f in data['facts'] if f['key'] == 'security.certificates']
    assert len(certs) == 2
    assert {f['value']['encoding'] for f in certs} == {'PEM', 'DER'}
    assert all('fixture.example' in f['value']['subject'] for f in certs)


def test_role_checks_distinguish_scope_and_candidate_files(tmp_path):
    config = tmp_path / 'Lev1'; (config / 'MetadataServer').mkdir(parents=True)
    (config / 'MetadataServer/omaconfig.xml').write_text('<root/>')
    args = arguments(tmp_path, '--config-root', str(config), '--roles', '1,5')
    result = collector.Collector(args).run()
    data = json.loads((Path(result['directory']) / 'collection.json').read_text())
    checks = {row['role']: row for row in data['validation']['role_checks']}
    assert checks['metadata']['status'] == 'candidate_files_observed'
    assert checks['grid-controller']['status'] == 'not_found'
    assert 'middle-tier' not in checks


def test_executable_cli_creates_sealed_collection_without_stdin(tmp_path, installation):
    home, config = installation
    result = subprocess.run([sys.executable, '-B', str(SCRIPT), '--non-interactive', '--offline', '--client', 'Fixture',
                             '--environment', 'TEST', '--roles', '1,2', '--sas-home', str(home), '--config-root', str(config),
                             '--output-root', str(tmp_path / 'delivery')], input='', text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    outcome = json.loads(result.stdout)
    assert outcome['mode'] == 'offline_files_only' and Path(outcome['archive']).is_file()

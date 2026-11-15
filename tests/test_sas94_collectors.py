"""Portable behavior/security checks for the standalone SAS94 collectors.

Set PWSH to a PowerShell executable to run the synthetic collection checks.
They do not execute Windows CIM probes or SAS, and never need a private case.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / 'collectors/sas94/Collect-SAS94.ps1'


@pytest.fixture(scope='module')
def pwsh():
    executable = os.environ.get('PWSH') or shutil.which('pwsh')
    if not executable:
        pytest.skip('PowerShell is required; set PWSH to run the SAS94 collector fixtures')
    return executable


def run_ps(pwsh, code, *, environment=None, timeout=45):
    env = dict(os.environ, SAS94_TEST_COLLECTOR=str(COLLECTOR), TERM='dumb')
    env.update(environment or {})
    return subprocess.run(
        [pwsh, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', code],
        capture_output=True, text=True, timeout=timeout, env=env,
    )


def file_hashes(directory):
    return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*') if p.is_file() and not p.is_symlink()}


def output_text(directory):
    return '\n'.join(p.read_text(encoding='utf-8-sig') for p in directory.rglob('*')
                     if p.is_file() and p.suffix.lower() in {'.json', '.csv', '.txt', '.xml'})


def run_collection(pwsh, output, *, config=None, sas_home=None, extra=()):
    command = [pwsh, '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(COLLECTOR),
               '-OutputRoot', str(output), '-SkipWindowsQueries']
    if config is not None:
        command += ['-ConfigRoot', str(config)]
    if sas_home is not None:
        command += ['-SasHome', str(sas_home)]
    command += list(extra)
    return subprocess.run(command, capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, TERM='dumb'))


@pytest.fixture
def synthetic_installation(tmp_path):
    home = tmp_path / 'SAS Home'
    config = tmp_path / 'Configuration' / 'Lev1'
    registry = home / 'deploymntreg'
    registry.mkdir(parents=True)
    config.mkdir(parents=True)
    (config / 'sasv9.cfg').write_text(
        '-MEMSIZE 4G\n-WORK "D:\\SASWork"\n'
        '-CONFIG "sasv9_usermods.cfg"\n'
        '-METAPASS "CONFIG_SECRET_29"\n'
        '-UNKNOWN "UNKNOWN_VALUE_29"\n', encoding='utf-8')
    (config / 'sasv9_usermods.cfg').write_text('-SORTSIZE 512M\n', encoding='utf-8')
    (config / 'autoexec_usermods.sas').write_text(
        '%let password=SAS_CODE_SECRET_29;\n'
        'x "do-not-execute-this-program";\n', encoding='utf-8')
    (config / 'Instructions.html').write_text(
        '<p>INSTRUCTIONS_MUST_NOT_SUPPLY_FACTS_29</p>', encoding='utf-8')
    (registry / 'registry.xml').write_text('''<?xml version="1.0"?>
<Registry version="3"><Key name="Machine">
  <Key name="COMMON"><Value name="sashome" data="D:\\SASHome"/></Key>
  <Key name="INSTALL"><Key name="wx6"><Key name="base"><Key name="9.4">
    <Value name="displayname" data="Base SAS Fixture"/>
    <Value name="location" data="D:\\SASHome\\SASFoundation\\9.4"/>
    <Value name="password" data="REGISTRY_SECRET_29"/>
    <Key name="maintenance"><Key name="1">
      <Value name="id" data="FIX001"/><Value name="displayname" data="Hotfix Fixture"/>
    </Key></Key>
  </Key></Key></Key></Key>
</Key></Registry>''', encoding='utf-8')
    return home, config


def test_powershell_parses_and_does_not_invoke_mutating_or_remote_commands(pwsh):
    result = run_ps(pwsh, r'''
$tokens = $null; $parseErrors = $null
$tree = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:SAS94_TEST_COLLECTOR, [ref]$tokens, [ref]$parseErrors)
$commands = @($tree.FindAll({ param($node)
    $node -is [System.Management.Automation.Language.CommandAst]
}, $true) | ForEach-Object { $_.GetCommandName() })
$strings = @($tree.FindAll({ param($node)
    $node -is [System.Management.Automation.Language.StringConstantExpressionAst]
}, $true) | ForEach-Object { $_.Value })
[pscustomobject]@{errors=@($parseErrors | ForEach-Object {$_.Message});commands=$commands;strings=$strings} |
    ConvertTo-Json -Depth 6 -Compress
''')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout.lstrip('\ufeff'))
    assert not report['errors']
    forbidden = {'invoke-expression', 'restart-service', 'start-service', 'stop-service',
                 'set-service', 'start-process', 'invoke-webrequest', 'invoke-restmethod',
                 'set-itemproperty', 'new-service', 'remove-service'}
    assert not forbidden.intersection(str(x).lower() for x in report['commands'])
    assert 'Win32_Product' not in report['strings']


def test_dot_source_does_not_collect_or_prompt(pwsh, tmp_path):
    result = run_ps(pwsh, ". $env:SAS94_TEST_COLLECTOR; 'functions-loaded'",
                    environment={'SAS94_OUTPUT_DIR': str(tmp_path / 'must-not-be-created')})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'functions-loaded'
    assert not list(tmp_path.iterdir())


def test_collection_is_read_only_and_exports_only_supported_evidence(pwsh, tmp_path, synthetic_installation):
    home, config = synthetic_installation
    before_home, before_config = file_hashes(home), file_hashes(config)
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, config=config, sas_home=home)
    assert result.returncode == 0, result.stderr + result.stdout
    children = list(output.iterdir())
    assert len(children) == 1 and children[0].is_dir()
    delivery = children[0]
    text = output_text(delivery)
    assert '4G' in text and '512M' in text
    assert 'Base SAS Fixture' in text and 'FIX001' in text
    for value in ['CONFIG_SECRET_29', 'UNKNOWN_VALUE_29', 'SAS_CODE_SECRET_29',
                  'REGISTRY_SECRET_29', 'INSTRUCTIONS_MUST_NOT_SUPPLY_FACTS_29']:
        assert value not in text
    assert before_home == file_hashes(home)
    assert before_config == file_hashes(config)
    assert (delivery / 'manifest.json').is_file()
    assert (delivery / 'status.json').is_file()
    assert before_home['deploymntreg/registry.xml'] in text
    assert before_config['sasv9.cfg'] in text
    assert not list(delivery.rglob('*.cfg')) and not list(delivery.rglob('*.sas'))
    manifest = json.loads((delivery / 'manifest.json').read_text(encoding='utf-8-sig'))
    identity = json.loads((delivery / 'host.json').read_text(encoding='utf-8-sig'))
    assert manifest['collection_id'] == identity['collection_id']
    assert manifest['hostname'] == identity['hostname']
    assert manifest['source_files_not_copied'] is True
    assert identity['windows_queries_skipped'] is True
    for item in manifest['outputs']:
        payload = (delivery / item['name']).read_bytes()
        assert item['bytes'] == len(payload)
        assert item['sha256'] == hashlib.sha256(payload).hexdigest()
    for line in (delivery / 'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
        digest, name = line.split('  ', 1)
        assert digest == hashlib.sha256((delivery / name).read_bytes()).hexdigest()
    registry, = json.loads((delivery / 'deployment-registry.json').read_text(encoding='utf-8-sig'))
    product, = registry['products']
    maintenance, = registry['maintenance']
    assert product['product_id'] == 'base' and product['version'] == '9.4'
    assert maintenance['product_id'] == 'base' and maintenance['id'] == 'FIX001'


def test_repeated_collections_create_distinct_outputs(pwsh, tmp_path, synthetic_installation):
    home, config = synthetic_installation
    output = tmp_path / 'outputs'
    first = run_collection(pwsh, output, config=config, sas_home=home)
    assert first.returncode == 0, first.stderr + first.stdout
    previous = file_hashes(output)
    second = run_collection(pwsh, output, config=config, sas_home=home)
    assert second.returncode == 0, second.stderr + second.stdout
    assert len(list(output.iterdir())) == 2
    after = file_hashes(output)
    assert all(after[name] == digest for name, digest in previous.items())


def test_output_inside_source_is_refused(pwsh, tmp_path, synthetic_installation):
    _, config = synthetic_installation
    before = file_hashes(config)
    result = run_collection(pwsh, config / 'output', config=config)
    assert result.returncode != 0
    assert before == file_hashes(config)
    assert not (config / 'output').exists()


def test_xml_entities_are_not_resolved_or_copied(pwsh, tmp_path):
    home = tmp_path / 'SASHome'
    (home / 'deploymntreg').mkdir(parents=True)
    private = tmp_path / 'external-private.txt'
    private.write_text('ENTITY_SECRET_NEVER_EXPORTED_29')
    (home / 'deploymntreg/registry.xml').write_text(
        f'<!DOCTYPE Registry [<!ENTITY external SYSTEM "{private.as_uri()}">]>'
        '<Registry><Key name="Machine">&external;</Key></Registry>')
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, sas_home=home)
    assert result.returncode in {0, 2}, result.stderr + result.stdout
    text = output_text(output)
    assert 'ENTITY_SECRET_NEVER_EXPORTED_29' not in text
    assert any(word in text.lower() for word in ['xml', 'parse', 'dtd'])
    assert any(word in text.lower() for word in ['error', 'failed', 'denied', 'invalid'])


def test_limits_are_recorded_instead_of_silently_returning_complete(pwsh, tmp_path):
    config = tmp_path / 'Lev1'
    config.mkdir()
    for index in range(5):
        folder = config / str(index)
        folder.mkdir()
        (folder / 'sasv9.cfg').write_text('-MEMSIZE 4G\n')
    (config / 'sasv9.cfg').write_text('-MEMSIZE 4G\n' + '# LARGE_FILE_29\n' * 200)
    deep = config / 'nested' / 'level2' / 'level3'
    deep.mkdir(parents=True)
    (deep / 'sasv9.cfg').write_text('-MEMSIZE 999G\n')
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, config=config,
                            extra=('-MaxFiles', '2', '-MaxDepth', '1', '-MaxFileBytes', '1024'))
    assert result.returncode in {0, 2}, result.stderr + result.stdout
    text = output_text(output)
    assert '999G' not in text and 'LARGE_FILE_29' not in text
    assert any(word in text.lower() for word in ['limit', 'truncat', 'maxdepth', 'maxfiles', 'too_large'])


@pytest.mark.skipif(os.name == 'nt', reason='Portable symlink fixture; Windows junction behavior needs a Windows host')
def test_symlink_children_and_intermediate_roots_are_not_followed(pwsh, tmp_path):
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'sasv9.cfg').write_text('-WORK "SYMLINK_OUTSIDE_VALUE_29"\n')
    config = tmp_path / 'Lev1'
    config.mkdir()
    (config / 'linked').symlink_to(outside, target_is_directory=True)
    (config / 'sasv9.cfg').write_text('-MEMSIZE 4G\n')
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, config=config)
    assert result.returncode in {0, 2}, result.stderr + result.stdout
    assert 'SYMLINK_OUTSIDE_VALUE_29' not in output_text(output)
    delivery, = output.iterdir()
    status = json.loads((delivery / 'status.json').read_text(encoding='utf-8-sig'))
    assert status['status'] == 'partial'
    bridge = tmp_path / 'bridge'
    bridge.symlink_to(tmp_path, target_is_directory=True)
    rejected_output = tmp_path / 'rejected-output'
    rejected = run_collection(pwsh, rejected_output, config=bridge / 'outside')
    if rejected_output.exists():
        assert 'SYMLINK_OUTSIDE_VALUE_29' not in output_text(rejected_output)
    assert rejected.returncode != 0 or any(word in output_text(rejected_output).lower()
                                           for word in ['reparse', 'symlink', 'refus', 'reject'])


def test_argument_sanitizer_keeps_config_paths_but_omits_secret_forms(pwsh):
    command = r'"C:\\SAS\\sas.exe" -CONFIG "D:\\SAS Config\\sasv9.cfg" -METAPASS "SECRET_WITH_SPACES_29 abc" --password=INLINE_SECRET_29 https://login:URL_SECRET_29@host.example/path?token=QUERY_SECRET_29'
    result = run_ps(pwsh, r'''
. $env:SAS94_TEST_COLLECTOR
Get-SAS94SafeArguments -CommandLine $env:SAS94_TEST_ARGUMENTS | ConvertTo-Json -Depth 8 -Compress
''', environment={'SAS94_TEST_ARGUMENTS': command})
    assert result.returncode == 0, result.stderr
    for secret in ['SECRET_WITH_SPACES_29', 'INLINE_SECRET_29', 'URL_SECRET_29', 'QUERY_SECRET_29']:
        assert secret not in result.stdout
    assert 'sasv9.cfg' in result.stdout


def test_configuration_comments_are_not_exported_as_settings(pwsh, tmp_path):
    config = tmp_path / 'Lev1'
    config.mkdir()
    (config / 'sasv9.cfg').write_text(
        '/*\n-MEMSIZE COMMENTED_VALUE_29\n*/\n'
        '-MEMSIZE 4G /* COMMENT_SECRET_29 */\n'
        '-SORTSIZE 512M ; TRAILING_SECRET_29\n'
        '-WORK "D:\\SAS Work" /* PATH_COMMENT_SECRET_29 */\n', encoding='utf-8')
    (config / 'autoexec_usermods.sas').write_text(
        '* libname ignored "COMMENTED_LIBRARY_29";\n'
        '%* libname ignored "MACRO_COMMENT_LIBRARY_29";\n'
        '/* libname ignored "BLOCK_COMMENT_LIBRARY_29"; */\n'
        'libname valid "D:\\SAS Libraries\\Valid";\n', encoding='utf-8')
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, config=config)
    assert result.returncode == 0, result.stderr + result.stdout
    text = output_text(output)
    for marker in ['COMMENTED_VALUE_29', 'COMMENT_SECRET_29', 'TRAILING_SECRET_29',
                   'PATH_COMMENT_SECRET_29', 'COMMENTED_LIBRARY_29',
                   'MACRO_COMMENT_LIBRARY_29', 'BLOCK_COMMENT_LIBRARY_29']:
        assert marker not in text
    delivery, = output.iterdir()
    configuration = json.loads((delivery / 'configuration.json').read_text(encoding='utf-8-sig'))
    settings = {item['key'].lower(): item['value'] for item in configuration['settings']}
    assert settings['memsize'] == '4G' and settings['sortsize'] == '512M'
    assert settings['work'] == 'D:\\SAS Work'
    assert any(item['relation'] == 'literal_base_library' and item['owner'] == 'valid'
               for item in configuration['references'])


@pytest.mark.parametrize('value', [
    'postgresql://fixture:URL_CREDENTIAL_29@host.example/database',
    'jdbc:mysql://fixture:JDBC_CREDENTIAL_29@host.example/database',
    'jdbc:oracle:thin:fixture/ORACLE_CREDENTIAL_29@host.example:1521/db',
    'jdbc:mysql://host.example/database?opaque=QUERY_CREDENTIAL_29',
])
def test_allowlisted_configuration_keys_still_omit_credential_urls(pwsh, tmp_path, value):
    config = tmp_path / 'Lev1'
    config.mkdir()
    (config / 'server.properties').write_text('db.path=' + value + '\n', encoding='utf-8')
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, config=config)
    assert result.returncode == 0, result.stderr + result.stdout
    text = output_text(output)
    assert 'CREDENTIAL_29' not in text
    delivery, = output.iterdir()
    configuration = json.loads((delivery / 'configuration.json').read_text(encoding='utf-8-sig'))
    assert not configuration['settings']


@pytest.mark.parametrize('kind,arguments,expected', [
    ('size', ('-MaxFileBytes', '1024'), 'file_size_limit'),
    ('total', ('-MaxTotalBytes', '1024'), 'total_bytes_limit'),
    ('depth', ('-MaxDepth', '0'), 'depth_limit'),
])
def test_each_resource_limit_marks_the_collection_partial(pwsh, tmp_path, kind, arguments, expected):
    config = tmp_path / 'Lev1'
    config.mkdir()
    if kind == 'size':
        (config / 'sasv9.cfg').write_text('-MEMSIZE OVERSIZE_VALUE_29\n' + '#' * 1600)
    elif kind == 'total':
        (config / 'sasv9.cfg').write_text('-MEMSIZE 4G\n' + '#' * 700)
        (config / 'sasv9_usermods.cfg').write_text('-SORTSIZE 512M\n' + '#' * 700)
    else:
        child = config / 'component'
        child.mkdir()
        (child / 'sasv9.cfg').write_text('-MEMSIZE DEEP_VALUE_29\n')
    output = tmp_path / 'output'
    result = run_collection(pwsh, output, config=config, extra=arguments)
    assert result.returncode in {0, 2}, result.stderr + result.stdout
    delivery, = output.iterdir()
    status = json.loads((delivery / 'status.json').read_text(encoding='utf-8-sig'))
    text = output_text(delivery)
    assert status['status'] == 'partial'
    assert expected in text
    assert 'OVERSIZE_VALUE_29' not in text and 'DEEP_VALUE_29' not in text


def test_windows_probe_adapter_keeps_service_identity_and_reports_denied_queries(pwsh):
    result = run_ps(pwsh, r'''
. $env:SAS94_TEST_COLLECTOR
function Get-CimInstance {
    param([string]$ClassName, [string]$Filter, $ErrorAction)
    if ($ClassName -eq 'Win32_Service') {
        [pscustomobject]@{Name='SASFixture';DisplayName='SAS Fixture';State='Stopped';StartMode='Manual';StartName='DOMAIN\svc-sas';ProcessId=0;
            PathName='"C:\SAS\sas.exe" -CONFIG "D:\SAS Config\sasv9.cfg" -METAPASS "PROBE_SECRET_29"'}
    } elseif ($ClassName -eq 'Win32_Process') {
        [pscustomobject]@{ProcessId=120;ParentProcessId=1;Name='sas.exe';ExecutablePath='C:\SAS\sas.exe';CommandLine='RAW_PROCESS_SECRET_29'}
    } else {
        [pscustomobject]@{Name='fixture-host';Domain='example.test';NumberOfProcessors=2;NumberOfLogicalProcessors=8;TotalPhysicalMemory=17179869184}
    }
}
function Get-Service {
    param($ErrorAction)
    [pscustomobject]@{Name='SASFixture';ServicesDependedOn=@([pscustomobject]@{Name='Tcpip'});DependentServices=@()}
}
function Get-NetIPAddress { param($ErrorAction); throw [UnauthorizedAccessException]::new('DENIED_SECRET_29') }
function Get-NetTCPConnection {
    param($State,$ErrorAction)
    [pscustomobject]@{LocalAddress='127.0.0.1';LocalPort=8561;OwningProcess=120}
}
function Get-NetUDPEndpoint { param($ErrorAction) }
function Get-ScheduledTask { param($ErrorAction) }
Get-SAS94WindowsProbes | ConvertTo-Json -Depth 10 -Compress
''')
    assert result.returncode == 0, result.stderr
    for secret in ['PROBE_SECRET_29', 'RAW_PROCESS_SECRET_29', 'DENIED_SECRET_29']:
        assert secret not in result.stdout
    probes = {p['name']: p for p in json.loads(result.stdout.lstrip('\ufeff'))}
    service, = probes['services']['records']
    assert service['run_as'] == 'DOMAIN\\svc-sas'
    assert service['state'] == 'Stopped' and service['start_mode'] == 'Manual'
    assert service['omitted_arguments'] is True
    assert any(item['name'] == 'config' and item['value'].endswith('sasv9.cfg')
               for item in service['allowed_arguments'])
    assert probes['ip_addresses']['status'] == 'access_denied'
    assert probes['ip_addresses']['records'] == []
    assert probes['tcp_listeners']['records'][0]['OwningProcess'] == 120


def test_sas_sources_require_explicit_output_and_never_embed_credentials():
    sources = [ROOT / 'collectors/sas94/Collect-SAS94-Runtime.sas',
               ROOT / 'collectors/sas94/Collect-SAS94-Metadata.sas']
    for path in sources:
        text = path.read_text(encoding='utf-8-sig').lower()
        assert 'sas94_output_dir' in text
        assert 'dcreate' in text
        assert 'metapass=' not in text and 'metapass =' not in text
    runtime = sources[0].read_text(encoding='utf-8-sig').lower()
    metadata = sources[1].read_text(encoding='utf-8-sig').lower()
    assert 'proc product_status' in runtime and 'proc setinit noalias' in runtime
    assert 'metadata_getnobj' in metadata and 'metadata_getnasn' in metadata
    assert 'metadata_setattr' not in metadata and 'metadata_newobj' not in metadata


def test_metadata_connection_attribute_contract_includes_service_path():
    source = (ROOT / 'collectors/sas94/Collect-SAS94-Metadata.sas').read_text(encoding='utf-8-sig')
    connection = re.search(r"when \('TCPIPConnection','SASClientConnection'\) do;(.*?)end;", source, re.S)
    assert connection, 'The supported connection metadata selection is required.'
    names = re.search(r"attribute_list=catx\(' ',attribute_list,'([^']+)'\)", connection.group(1)).group(1).split()
    assert {'HostName', 'Port', 'Service', 'CommunicationProtocol'} <= set(names)
    assert not any(re.search(r'password|secret|token|credential|private', name, re.I) for name in names)

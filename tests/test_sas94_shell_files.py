"""Portable AWK parsing contracts; no Python is required by the target collector."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'collectors/sas94/sas94_json.awk'
PARSER = ROOT / 'collectors/sas94/parse_sas94_files.awk'
CATALOG = ROOT / 'collectors/sas94/file_catalog.tsv'


def parse(data, mode, *, executable=None, host='observed.example', source='/fixture/input', secret_file=None):
    command = executable or ['awk']
    args = command + ['-f', str(HELPER), '-f', str(PARSER), '-v', 'mode=' + mode]
    if secret_file:
        args += ['-v', 'secret_file=' + str(secret_file)]
    env = dict(os.environ, LC_ALL='C', S94_SOURCE=source, S94_HOST=host,
               S94_COLLECTED_AT='2026-11-02T00:00:00Z', S94_SOURCE_SHA='a' * 64)
    result = subprocess.run(args, input=data.encode() if isinstance(data, str) else data,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    assert rows and rows[-1]['key'] == 'collection.file_parse'
    assert all(row['source'].get('locator') and row['source'].get('line') for row in rows)
    return rows, result.stdout.decode()


def values(rows, key):
    return [row['value'] for row in rows if row['key'] == key]


@pytest.mark.parametrize('engine', ['posix', 'busybox'])
def test_portable_awk_with_safe_configuration_and_exact_source_path(engine):
    if engine == 'posix':
        command = [shutil.which('gawk') or 'awk', '--posix']
        if not shutil.which('gawk'):
            pytest.skip('gawk POSIX verifier unavailable')
    else:
        if not shutil.which('busybox'):
            pytest.skip('BusyBox awk unavailable')
        command = ['busybox', 'awk']
    source = r"/source/operator's folder/back\slash.cfg"
    rows, text = parse('-MEMSIZE 4G\n-metaserver metadata.example\n-metapass OMIT_THIS_SECRET\n',
                       'cfg', executable=command, source=source)
    assert {'key': 'MEMSIZE', 'value': '4G'} in values(rows, 'sas.configuration')
    assert all(row['source']['file'] == source for row in rows)
    assert 'OMIT_THIS_SECRET' not in text
    assert rows[-1]['value']['status'] == 'completed'


def test_properties_continuations_unicode_escaped_secret_key_and_windows_paths():
    rows, text = parse(r'''SAS_HOME=C:\SASHome
metadata.host.name=meta\
    .example
meta\u0070ass=HIDDEN_PROPERTY_SECRET_86
service.name=SAS\ Service
component.path=/srv/\u00e7onfig
''', 'response')
    selected = values(rows, 'sas.configuration')
    assert {'key': 'SAS_HOME', 'value': r'C:\SASHome'} in selected
    assert {'key': 'metadata.host.name', 'value': 'meta.example'} in selected
    assert {'key': 'service.name', 'value': 'SAS Service'} in selected
    assert {'key': 'component.path', 'value': '/srv/çonfig'} in selected
    assert 'HIDDEN_PROPERTY_SECRET_86' not in text


def test_known_credential_is_filtered_before_json_quote_encoding(tmp_path):
    secret = tmp_path / 'credential'
    secret.write_text('known_"quote"_credential_86\n')
    rows, text = parse('service.name=prefix_known_"quote"_credential_86_suffix\nservice.path=/safe\n',
                       'response', secret_file=secret)
    assert 'known_' not in text
    assert values(rows, 'sas.configuration') == [{'key': 'service.path', 'value': '/safe'}]


def test_unfinished_property_continuation_is_not_published_as_a_complete_value():
    rows, _ = parse('service.path=/unfinished\\\n', 'response')
    assert not values(rows, 'sas.configuration')
    assert rows[-1]['value']['status'] == 'partial'


def test_suggestions_emit_only_unambiguous_validated_connection_tsv():
    text = '''/* -metaserver ignored-comment.example */
-metaserver first.example
-metaserver second.example
-metaport 8561
-metarepository "Foundation Repository"
-metapass HIDDEN_SUGGESTION_SECRET_86
-memsize 4G
'''
    result = subprocess.run(['awk', '-f', str(HELPER), '-f', str(PARSER), '-v', 'mode=suggestions'],
                            input=text, text=True, capture_output=True, env=dict(os.environ, LC_ALL='C'), check=True)
    assert result.stdout == 'metaport\t8561\nmetarepository\tFoundation Repository\n'
    assert 'HIDDEN_SUGGESTION_SECRET_86' not in result.stdout + result.stderr
    invalid = '-metaserver https://user:password@example\n-metaport 99999\n-metarepository "unfinished\n'
    portable_command = ['busybox', 'awk'] if shutil.which('busybox') else ['awk']
    result = subprocess.run(portable_command + ['-f', str(HELPER), '-f', str(PARSER), '-v', 'mode=suggestions'],
                            input=invalid, text=True, capture_output=True, env=dict(os.environ, LC_ALL='C'), check=True)
    assert result.stdout == ''


@pytest.mark.parametrize('configuration,state', [
    ('-metaserver one.example\n-metaport 18561\n', 'ok'),
    ('-metaserver one.example\n-metaserver two.example\n', 'ambiguous'),
    ('-metaserver one.example\n-metaport 99999\n', 'ambiguous'),
    ('-metaserver one.example\n-metaserver user:password=PRIVATE_METADATA_SECRET\n', 'ambiguous'),
    ('-metaserver "unfinished\n', 'ambiguous'),
])
def test_automatic_connection_probe_reports_ambiguity_without_secrets(configuration, state):
    result = subprocess.run(
        ['awk', '-f', str(HELPER), '-f', str(PARSER), '-v', 'mode=suggestions', '-v', 'suggestion_status=yes'],
        input=configuration, text=True, capture_output=True, env=dict(os.environ, LC_ALL='C'), check=True)
    assert '_status\t' + state in result.stdout.splitlines()
    assert 'PRIVATE_METADATA_SECRET' not in result.stdout + result.stderr


def test_public_certificate_references_use_private_sidecar_and_never_include_keys(tmp_path, monkeypatch):
    sidecar = tmp_path / 'references'
    monkeypatch.setenv('S94_CERT_REFERENCES', str(sidecar))
    parse('''-sslcalistloc /outside/ca-bundle.pem
-sslcertloc /outside/server.crt
-sslcertloc /outside/private.key
-sslcalistloc &dynamic/path.pem
-sslcalistloc /outside/../private.pem
-config /outside/unrelated.cfg
''', 'cfg')
    parse('<Server><Connector certificateFile="/outside/middle-tier.pem" certificateKeystoreFile="/outside/private.jks"/></Server>', 'xml')
    assert sidecar.read_text().splitlines() == ['/outside/ca-bundle.pem', '/outside/server.crt', '/outside/middle-tier.pem']
    parse('<Server><Connector certificateFile="/outside/not-published.pem"/></bad>', 'xml')
    assert '/outside/not-published.pem' not in sidecar.read_text()


@pytest.mark.parametrize('invalid', [
    '<root><Property name="metaport" value="8561"/></broken>',
    '<!DOCTYPE root [<!ENTITY e SYSTEM "file:///etc/passwd">]><root/>',
    '<root><Property name="service.name" value="&unknown;"/></root>',
    '<root><Property name="service.name" value="safe" value="other"/></root>',
    '<root xmlns="urn:unknown"><Property name="metaport" value="8561"/></root>',
    '<root/><root/>',
    '<root><Property name="metaport" value="8561"/><![CDATA[unsupported]]></root>',
    '<root><Property name="service.name" value="&#0;"/></root>',
])
def test_unsupported_or_invalid_xml_is_atomic_and_explicit(invalid):
    rows, text = parse(invalid, 'xml')
    assert len(rows) == 1
    assert rows[0]['status'] == 'not_found'
    assert rows[0]['value']['status'] == 'not_available'
    assert '8561' not in text
    assert 'file:///etc/passwd' not in text


def test_xml_comments_multiline_attributes_entities_and_real_attribute_locator():
    rows, text = parse('''<?xml version="1.0" encoding="UTF-8"?>
<root>
<!-- <Property name="service.name" value="COMMENT_ONLY"/> -->
<Property
 name='service.name'
 value='A &amp; B &#xE7; &quot;quoted&quot;' />
<Property name="password" value="HIDDEN_XML_SECRET_86"/>
<Connector port="8443" protocol="HTTP/1.1" SSLEnabled="true" keystorePass="HIDDEN_TLS_SECRET_86"/>
</root>''', 'xml')
    row = next(row for row in rows if row['key'] == 'sas.configuration')
    assert row['value'] == {'key': 'service.name', 'value': 'A & B ç "quoted"'}
    assert row['source']['locator'] == '/root[1]/Property[1]/@value'
    assert row['source']['line'] == 4
    assert values(rows, 'security.tls')[0]['port'] == '8443'
    assert all(value not in text for value in ['COMMENT_ONLY', 'HIDDEN_XML_SECRET_86', 'HIDDEN_TLS_SECRET_86'])


def test_xml_uppercase_property_names_and_absent_values_are_distinct():
    rows, _ = parse('<root><Property Name="service.path" DefaultValue="/upper"/><Property name="service.path"/><Property name="service.path" value=""/></root>', 'xml')
    assert values(rows, 'sas.configuration') == [{'key': 'service.path', 'value': '/upper'}, {'key': 'service.path', 'value': ''}]
    assert len(values(rows, 'sas.configuration')) == 2


@pytest.mark.parametrize('payload', [b'\xff\xfeS\x00A\x00S\x00', b'SAS_HOME=/bad\xffvalue\n', b'SAS_HOME=/bad\x00value\n'])
def test_unsupported_encoding_never_silently_changes_source(payload):
    rows, _ = parse(payload, 'response')
    assert len(rows) == 1
    assert rows[0]['value']['reason'] == 'unsupported_text_encoding_or_control_bytes'


def test_autoexec_only_literal_paths_without_executing_macros_or_commands():
    rows, text = parse('''/* libname bogus '/from-comment'; */
%* %include '/other-comment';
libname GOOD '/data/safe';
%include '/config/shared.sas';
libname DYNAMIC "&root/path";
x 'touch /never_execute';
%let metapass=HIDDEN_SAS_SECRET_86;
libname DBA oracle user=admin password=HIDDEN_DB_SECRET_86;
''', 'sas')
    assert values(rows, 'sas.libraries') == [{'libref': 'GOOD', 'engine': 'BASE', 'path': '/data/safe', 'scope': 'literal_source_not_executed'}]
    assert values(rows, 'sas.configuration') == [{'key': 'include', 'value': '/config/shared.sas', 'resolution': 'not_executed'}]
    assert rows[-1]['value']['status'] == 'partial'
    assert all(value not in text for value in ['HIDDEN_SAS_SECRET_86', 'HIDDEN_DB_SECRET_86', 'never_execute', 'from-comment'])


def test_log_counts_line_numbers_and_cap_never_export_message_contents():
    lines = ['INFO normal', 'ERROR: HIDDEN_LOG_SECRET_86', '2026-11-02 12:03:04,123 WARN HIDDEN_LOG_SECRET_86', '[2026-11-02T12:03:04Z] FATAL: HIDDEN_LOG_SECRET_86']
    lines += ['ERROR: HIDDEN_LOG_SECRET_86'] * 1001
    rows, text = parse('\n'.join(lines), 'log')
    row = values(rows, 'sas.installation_logs')[0]
    assert row['severity_line_counts'] == {'error': 1002, 'warning': 1, 'fatal': 1}
    assert len(row['occurrences']) == 1000
    assert row['occurrences'][:3] == [{'severity': 'ERROR', 'line': 2}, {'severity': 'WARNING', 'line': 3}, {'severity': 'FATAL', 'line': 4}]
    assert 'HIDDEN_LOG_SECRET_86' not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_pam_module_inventory_omits_arguments_and_sensitive_values():
    rows, text = parse('auth required pam_krb5.so keytab=HIDDEN_PAM_SECRET_86\naccount required pam_unix.so\n', 'pam')
    assert len(values(rows, 'security.authentication')) == 2
    assert values(rows, 'security.authentication')[0]['module'] == 'pam_krb5.so'
    assert 'HIDDEN_PAM_SECRET_86' not in text


def test_grid_config_projects_read_only_rows_without_executable_hooks():
    rows, text = parse('''LSF_CLUSTER_NAME=fixture
Begin Host
HOST_NAME MXJ
compute.example 8
End Host
Begin Queue
QUEUE_NAME=normal
PRIORITY=30
PRE_EXEC=HIDDEN_GRID_EXEC_86
End Queue
''', 'grid')
    records = values(rows, 'sas.grid')
    assert {'section': 'Host', 'configured_row': {'HOST_NAME': 'compute.example', 'MXJ': '8'}} in records
    assert {'section': 'Queue', 'key': 'QUEUE_NAME', 'value': 'normal'} in records
    assert 'HIDDEN_GRID_EXEC_86' not in text


def test_sid_selected_fields_line_sources_and_license_hardware_separation():
    rows, text = parse('''Order=TEST123
Release=9.4
PROC SETINIT RELEASE='9.4';
SITEINFO NAME='Synthetic Bank' SITE=12345678
OSNAME='LINUX X86-64' BIRTHDAY='01JAN2026'D EXPIRE='27FEB2027'D;
CPU MODEL='HARDWARE_FROM_LICENCE_MUST_NOT_APPEAR' MODNUM='9000';
PASSWORD='HIDDEN_SID_AUTH_86';
$_Filename=tletter.txt
$_Stream=---BEGIN---
Base SAS\t27FEB2027
$_Stream=---END---
''', 'sid')
    row = next(row for row in rows if row['key'] == 'sas.supplied_license')
    assert row['host'] is None
    assert row['value']['site_number'] == '12345678'
    assert row['value']['expiry_date'] == '2027-02-27'
    assert row['value']['field_lines']['site_number'] == 4
    assert row['value']['field_lines']['expiry_date'] == 5
    assert row['value']['products'][0]['name'] == 'Base SAS'
    assert row['value']['products'][0]['line'] == 10
    assert 'HIDDEN_SID_AUTH_86' not in text
    assert 'HARDWARE_FROM_LICENCE_MUST_NOT_APPEAR' not in text
    assert not any(row['key'].startswith('system.') for row in rows)


def test_conflicting_sid_values_do_not_silently_choose_last_value():
    rows, _ = parse("SITEINFO NAME='Synthetic' SITE=12345678;\nEXPIRE='01JAN2027'D;\nEXPIRE='01JAN2028'D;\n", 'sid')
    row = next(row for row in rows if row['key'] == 'sas.supplied_license')
    assert 'expiry_date' not in row['value']
    assert row['status'] == 'inferred'


@pytest.mark.private_fixture
def test_bic_xml_registry_and_plan_parity_without_using_reference_word():
    case = ROOT / 'cases/sas94/bic'
    inputs = [case / 'Meta,CS,MID/registry.xml', case / 'VaaR/registry.xml', case / 'planfile/plan.xml']
    if not all(path.is_file() for path in inputs):
        pytest.skip('BIC source files unavailable')
    total_products = total_hotfixes = 0
    for path in inputs[:2]:
        tree = ET.fromstring(path.read_bytes())
        products = tree.findall("./Key[@name='Machine']/Key[@name='INSTALL']/Key/Key/Key")
        expected_hotfixes = [item for product in products for item in product.findall("Key[@name='maintenance']/Key")
                            if any(value.get('name') == 'displayname' and value.get('data', '').lower().startswith('hotfix') for value in item.findall('Value'))]
        rows, _ = parse(path.read_bytes(), 'xml', host='', source=str(path))
        assert len(values(rows, 'sas.products')) == len(products)
        assert len(values(rows, 'sas.hotfixes')) == len(expected_hotfixes)
        assert rows[-1]['value']['status'] == 'completed'
        total_products += len(products); total_hotfixes += len(expected_hotfixes)
    assert (total_products, total_hotfixes) == (373, 158)
    rows, _ = parse(inputs[2].read_bytes(), 'xml', host='', source=str(inputs[2]))
    assert len(values(rows, 'sas.planned_machines')) == 3
    assert len(values(rows, 'sas.planned_components')) == 73
    assert len(values(rows, 'sas.planned_deployments')) == 156
    assert all(row['host'] is None for row in rows if row['key'].startswith('sas.plan'))


@pytest.mark.private_fixture
def test_all_bic_nonprogram_sources_are_recognized_without_raw_secret_export():
    case = ROOT / 'cases/sas94/bic'
    if not case.is_dir():
        pytest.skip('BIC source files unavailable')
    paths = [path for path in case.rglob('*') if path.is_file() and 'reports' not in path.parts and path.suffix != '.sas']
    assert len(paths) == 13  # The fourteenth original is customer code, never run.
    for path in paths:
        mode = ('xml' if path.suffix == '.xml' else 'response' if path.suffix == '.response' else
                'registry_text' if path.name == 'DeploymentRegistry.txt' else 'log' if path.suffix == '.log' else 'sid')
        rows, _ = parse(path.read_bytes(), mode, host='', source=str(path))
        assert rows[-1]['value']['status'] == 'completed', path.name
        assert rows[-1]['value']['records'] > 0


def test_file_catalog_has_explicit_roles_policies_and_safe_nonrecursive_system_rules():
    lines = CATALOG.read_text().splitlines()
    assert lines[0].split('\t') == ['id', 'roles', 'root', 'pattern', 'mode', 'requirement', 'sensitive', 'purpose']
    records = [dict(zip(lines[0].split('\t'), line.split('\t'))) for line in lines[1:]]
    assert all(len(line.split('\t')) == 8 for line in lines[1:])
    assert len({row['id'] for row in records}) == len(records)
    roles = {role for row in records for role in row['roles'].split(',')}
    assert {'metadata', 'compute', 'workspace', 'stored-process', 'object-spawner', 'middle-tier', 'grid', 'web'} <= roles
    assert all(row['pattern'] in {'etc/krb5.conf', 'etc/pam.d/sas', 'etc/sssd/sssd.conf',
                                 'etc/pam.d/sasauth', 'etc/pam.d/system-auth', 'etc/pam.d/password-auth',
                                 'etc/security/limits.conf', 'etc/security/limits.d/*.conf',
                                 'etc/nsswitch.conf', 'etc/openldap/ldap.conf',
                                 'etc/init.d/*[sS][aA][sS]*', 'etc/init.d/*[lL][sS][fF]*'}
               for row in records if row['root'] == 'system')
    assert all(row['mode'] == 'inventory' for row in records if row['id'].startswith('system_sysv_'))
    assert all(row['mode'] == 'inventory' for row in records if row['pattern'].endswith(('.key', '.jks', '.p12', '.pfx', '.kdb', '.stash')))
    assert all(row['mode'] in {'inventory', 'shell_env', 'service_control'} for row in records if row['pattern'].endswith('.sh'))
    assert all(row['root'] in {'config', 'sas_home'} and
               (row['pattern'].endswith('.sh') or 'sasenv' in row['pattern'] or row['pattern'] in
                {'sas.servers', 'Web/activemq/bin/activemq', 'Web/WebServer/bin/httpdctl'})
               for row in records if row['mode'] == 'shell_env')
    assert all('..' not in row['pattern'].split('/') and not row['pattern'].startswith('/') for row in records)


def test_sasauth_hash_comments_do_not_break_selected_authentication_settings():
    rows,_=parse("# The administrator's settings\nmethods=pam\nmaxtries=5\npassword=PRIVATE_94\n",'cfg',source='/srv/SASFoundation/9.4/utilities/bin/sasauth.conf')
    assert {'key':'methods','value':'pam'} in values(rows,'sas.configuration')
    assert {'key':'maxtries','value':'5'} in values(rows,'sas.configuration')


def test_pam_arguments_are_allowlisted_and_omissions_are_explicit():
    rows,text=parse('auth sufficient pam_sss.so forward_pass password=PRIVATE_94\n','pam',source='/etc/pam.d/sasauth')
    row=values(rows,'security.authentication')[0]
    assert row['arguments']=='forward_pass' and row['arguments_exported'] is False
    assert 'PRIVATE_94' not in text and rows[-1]['value']['status']=='partial'


@pytest.mark.parametrize('arguments', ['preauth silent', 'authfail', 'authsucc'])
def test_pam_faillock_retains_authentication_phase(arguments):
    rows, _ = parse('auth required pam_faillock.so '+arguments+'\n', 'pam', source='/etc/pam.d/sasauth')
    row, = values(rows, 'security.authentication')
    assert row['arguments'] == arguments
    assert row['arguments_exported'] is True


def test_pam_faillock_phase_does_not_allow_arbitrary_arguments():
    rows, text = parse('auth required pam_faillock.so preauth password=PRIVATE_94\n', 'pam')
    row, = values(rows, 'security.authentication')
    assert row['arguments'] == 'preauth' and row['arguments_exported'] is False
    assert 'PRIVATE_94' not in text
    rows, _ = parse('auth required pam_unix.so preauth\n', 'pam')
    row, = values(rows, 'security.authentication')
    assert row['arguments'] == '' and row['arguments_exported'] is False


def test_metadata_compound_option_rejects_unrecognized_secret_tail():
    rows,text=parse('-objectserverparms "port=8562 unknown=PRIVATE_94"\n-sslpvtkeyloc /srv/cert/server.key\n','cfg')
    assert 'PRIVATE_94' not in text
    assert values(rows,'sas.configuration')==[{'key':'sslpvtkeyloc','value':'/srv/cert/server.key'}]


@pytest.mark.parametrize('ending',['\n','', '\r\n'])
def test_complete_usermods_text_preserves_source_bytes(monkeypatch,ending):
    text='/* Header */'+ending+'\n-netencryptalgorithm "SSL"'+ending
    monkeypatch.setenv('S94_SOURCE_BYTES',str(len(text.encode())))
    rows,_=parse(text,'cfg',source='/srv/MetadataServer/sasv9_usermods.cfg')
    snapshot,=values(rows,'sas.configuration.source_text')
    assert snapshot['value']==text and snapshot['bytes']==len(text.encode())
    assert snapshot['complete'] is True


@pytest.mark.parametrize('content',[
 '-metapass PRIVATE_94\n',
 '-MEMSIZE 4G -metapass PRIVATE_94\n',
 '/* password: PRIVATE_94 */\n-MEMSIZE 4G\n',
 '-unrecognized PRIVATE_94\n',
 '-MEMSIZE 4G\n'*900,
])
def test_complete_usermods_snapshot_is_not_exported_when_unsafe_or_incomplete(monkeypatch,content):
    monkeypatch.setenv('S94_SOURCE_BYTES',str(len(content.encode())))
    rows,text=parse(content,'cfg',source='/srv/MetadataServer/sasv9_usermods.cfg')
    assert not values(rows,'sas.configuration.source_text')
    assert 'PRIVATE_94' not in text


def test_complete_usermods_snapshot_requires_actual_source_size(monkeypatch):
    monkeypatch.delenv('S94_SOURCE_BYTES',raising=False)
    rows,_=parse('-netencryptalgorithm "SSL"\n','cfg',source='/srv/MetadataServer/sasv9_usermods.cfg')
    assert not values(rows,'sas.configuration.source_text')

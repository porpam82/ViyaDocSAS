"""Selected SAS XML schemas; synthetic data and no external resource access."""
import pytest

from tests.test_sas94_essential_xml import engine_command
from tests.test_sas94_shell_files import parse, values


BACKUP = '''<MetadataServerBackupConfiguration
 xmlns:schema="http://www.w3.org/2001/XMLSchema-instance"
 schema:noNamespaceSchemaLocation="file:///PRIVATE_SCHEMA_SENTINEL">
 <MetadataServer GUID="A0000001.SYNTHETIC"/>
 <BackupConfiguration BackupLocation="Backups" DaysToRetainBackups="9"
   Password="PRIVATE_PASSWORD_SENTINEL"/>
 <Schedules>
  <Schedule Event="Backup" Weekday2="0100R" Weekday3="0130"/>
  <Schedule Event="Backup" Weekday7=""/>
 </Schedules>
 <Other><BackupConfiguration BackupLocation="/wrong" DaysToRetainBackups="2"/></Other>
</MetadataServerBackupConfiguration>'''

ENVIRONMENTS = '''<environments xmlns="http://www.sas.com/xml/schema/sas-environments-9.4"
 xmlns:schema="http://www.w3.org/2001/XMLSchema-instance"
 schema:schemaLocation="http://www.sas.com/xml/schema/sas-environments-9.4 file:///PRIVATE_SCHEMA_SENTINEL"
 version="2.0">
 <environment name="Primary" default="true" platform-version="9.4">
  <desc>PRIVATE_DESCRIPTION_SENTINEL</desc>
  <service-registry>https://service-alias.example/registry</service-registry>
  <service-registry interface-type="rest">
   https://service-alias.example/registry/rest
  </service-registry>
  <property name="metaserver" value="wrong.example"/>
 </environment>
 <environment name="Secondary" default="false" platform-version="9.4">
  <service-registry interface-type="soap">http://other-alias.example:8080/registry/soap</service-registry>
 </environment>
</environments>'''

LOGGING = '''<logging:configuration xmlns:logging="http://www.sas.com/xml/logging/1.0/">
 <appender name="Sys" class="UNXFacilityAppender">
  <param name="facility" value="local4"/>
  <param name="facilitycode" value="20"/>
  <param name="password" value="PRIVATE_PASSWORD_SENTINEL"/>
 </appender>
 <appender name="Client" class="sLogAppender">
  <param name="LogName" value="SAS"/>
 </appender>
 <appender name="Timing" class="ARMAppender">
  <param name="GetTimes" value="true"/>
  <param name="AppName" value="SAS"/>
  <appender-ref ref="Client"/>
 </appender>
 <logger name="Perf.ARM"><appender-ref ref="Timing"/></logger>
 <root><appender-ref ref="Sys"/></root>
</logging:configuration>'''


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_metadata_backup_policy_is_explicit_scoped_and_does_not_become_global_backup(engine):
    rows, text = parse(BACKUP, 'xml', executable=engine_command(engine),
                       source='/synthetic/Lev9/CustomMeta/MetadataServer/Backups/MetadataServerBackupConfiguration.xml')
    policies = values(rows, 'sas.metadata_backup')
    assert len(policies) == 8
    assert {(r['property'], r['value']) for r in policies if r['record_type'] == 'policy_server'} == {
        ('GUID', 'A0000001.SYNTHETIC')}
    assert {(r['property'], r['value']) for r in policies if r['record_type'] == 'policy'} == {
        ('BackupLocation', 'Backups'), ('DaysToRetainBackups', '9')}
    assert {r['value'] for r in policies if r['property'] == 'Weekday2'} == {'0100R'}
    assert {r['value'] for r in policies if r['property'] == 'Weekday7'} == {''}
    assert all(not r['runtime_verified'] and not r['variables_expanded'] and not r['existence_verified'] for r in policies)
    assert {r['key'] for r in rows} == {'sas.metadata_backup', 'collection.file_parse'}
    assert 'PRIVATE_' not in text and '/wrong' not in text
    assert rows[-1]['value']['status'] == 'completed'
    for row in rows[:-1]:
        assert row['source']['sha256'] == 'a' * 64
        assert row['source']['line'] in {4, 5, 8, 9}
        assert row['source']['locator'] == row['value']['configuration_element'] + '/@' + row['value']['property']


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_nonfile_appenders_and_routes_are_evidence_without_invented_log_paths(tmp_path, monkeypatch, engine):
    sidecar = tmp_path / 'endpoints.tsv'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(sidecar))
    rows, text = parse(LOGGING, 'xml', executable=engine_command(engine))
    appenders = values(rows, 'sas.logging.appenders')
    assert [(r['appender'], r['class'], r['destination_kind']) for r in appenders] == [
        ('Sys', 'UNXFacilityAppender', 'syslog'), ('Client', 'sLogAppender', 'sas_session'),
        ('Timing', 'ARMAppender', 'arm')]
    assert appenders[0]['parameters'] == {'facility': 'local4', 'facilitycode': '20'}
    assert appenders[0]['parameter_sources']['facility'] == {
        'line': 3, 'locator': '/logging:configuration[1]/appender[1]/param[1]/@value'}
    assert all(r['reference_count'] == 1 and r['runtime_verified'] is False and 'path' not in r for r in appenders)
    routes = values(rows, 'sas.logging.references')
    assert [(r['owner_type'], r['owner'], r['target_appender']) for r in routes] == [
        ('appender', 'Timing', 'Client'), ('logger', 'Perf.ARM', 'Timing'), ('root', 'root', 'Sys')]
    assert rows[-1]['value']['status'] == 'completed'
    assert not values(rows, 'sas.log_locations') and not sidecar.exists()
    assert 'PRIVATE_' not in text


def test_unreferenced_nonfile_definition_does_not_claim_enabled_routing():
    rows, _ = parse('<logging:configuration xmlns:logging="http://www.sas.com/xml/logging/1.0/">'
                    '<appender name="Unused" class="UNXFacilityAppender"/></logging:configuration>', 'xml')
    appender, = values(rows, 'sas.logging.appenders')
    assert appender['reference_count'] == 0 and not appender['runtime_verified']
    assert not values(rows, 'sas.logging.references')


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_multiple_environment_references_preserve_aliases_interfaces_and_coordinates(tmp_path, monkeypatch, engine):
    sidecar = tmp_path / 'endpoints.tsv'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(sidecar))
    rows, text = parse(ENVIRONMENTS, 'xml', executable=engine_command(engine),
                       source='/synthetic/Lev9/Web/Common/sas-environment.xml')
    refs = values(rows, 'sas.environment_references')
    assert len(refs) == 3
    assert [r['environment_name'] for r in refs] == ['Primary', 'Primary', 'Secondary']
    assert [r.get('interface_type') for r in refs] == [None, 'rest', 'soap']
    assert [r['environment_default'] for r in refs] == ['true', 'true', 'false']
    assert refs[1]['service_registry_url'] == 'https://service-alias.example/registry/rest'
    assert refs[2]['environment_element'] == '/environments[1]/environment[2]'
    assert refs[0]['field_sources']['environment_name'] == {'line': 5, 'locator': '/environments[1]/environment[1]/@name'}
    assert refs[1]['field_sources']['service_registry_url'] == {'line': 8, 'locator': '/environments[1]/environment[1]/service-registry[2]/text()'}
    assert {r['key'] for r in rows} == {'sas.environment_references', 'collection.file_parse'}
    assert all(not r['runtime_verified'] and not r['availability_verified'] for r in refs)
    assert rows[-1]['value']['status'] == 'completed'
    assert 'PRIVATE_' not in text and 'wrong.example' not in text and not sidecar.exists()


def test_schema_aliases_preserve_literal_xpath_without_stripping_unrelated_namespaces():
    aliased = ENVIRONMENTS.replace('xmlns="', 'xmlns:env="')
    for name in ('environments', 'environment', 'desc', 'service-registry', 'property'):
        aliased = aliased.replace('<' + name, '<env:' + name).replace('</' + name, '</env:' + name)
    rows, _ = parse(aliased, 'xml')
    assert len(values(rows, 'sas.environment_references')) == 3
    assert rows[0]['source']['locator'] == '/env:environments[1]/env:environment[1]/env:service-registry[1]/text()'
    logs, _ = parse(LOGGING.replace('logging:', 'trace:').replace('xmlns:logging', 'xmlns:trace'), 'xml')
    assert len(values(logs, 'sas.logging.appenders')) == 3
    assert values(logs, 'sas.logging.appenders')[0]['parameter_sources']['facility']['locator'].startswith('/trace:configuration[1]/')


@pytest.mark.parametrize('text', [BACKUP, ENVIRONMENTS, LOGGING])
def test_malformed_text_entities_do_not_emit_earlier_facts_or_sidecars(text, tmp_path, monkeypatch):
    sidecar = tmp_path / 'endpoints.tsv'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(sidecar))
    for broken in [text + '</wrong>', '<!DOCTYPE root SYSTEM "file:///private">' + text,
                   text.replace('</', '&unbound;</', 1), text.replace('</', ']]></', 1)]:
        rows, _ = parse(broken, 'xml')
        assert len(rows) == 1 and rows[-1]['value']['status'] == 'not_available'
        assert not sidecar.exists()


@pytest.mark.parametrize('broken', [
    BACKUP.replace('http://www.w3.org/2001/XMLSchema-instance', 'urn:unrelated'),
    BACKUP.replace('<MetadataServer GUID=', '<MetadataServer xmlns:schema="urn:unrelated" GUID='),
    BACKUP.replace('xmlns:schema=', 'xmlns:other="http://www.w3.org/2001/XMLSchema-instance" other:noNamespaceSchemaLocation="duplicate" xmlns:schema='),
    ENVIRONMENTS.replace('http://www.sas.com/xml/schema/sas-environments-9.4', 'urn:unrelated'),
    ENVIRONMENTS.replace('<service-registry>', '<service-registry xmlns="">', 1),
    ENVIRONMENTS.replace('<service-registry>', '<other:service-registry>', 1),
    ENVIRONMENTS.replace('<desc>', '<desc xmlns:x="urn:unrelated">'),
    LOGGING.replace('http://www.sas.com/xml/logging/1.0/', 'urn:unrelated'),
    LOGGING.replace('<param name=', '<logging:param name=', 1),
])
def test_unsupported_or_rebound_namespace_cannot_promote_fields(broken):
    rows, _ = parse(broken, 'xml')
    assert len(rows) == 1 and rows[-1]['value']['status'] == 'not_available'


@pytest.mark.parametrize('url', ['https://user:PRIVATE_SENTINEL@remote.example/registry',
                               'https://remote.example/registry?token=PRIVATE_SENTINEL',
                               'file:///private', '${ENDPOINT}', 'https://remote.example/$(command)'])
def test_environment_urls_exclude_credentials_queries_and_unresolved_values(url):
    rows, text = parse(ENVIRONMENTS.replace('https://service-alias.example/registry</', url + '</'), 'xml')
    assert len(values(rows, 'sas.environment_references')) == 2
    assert rows[-1]['value']['status'] == 'partial' and 'PRIVATE_' not in text


def test_environment_nested_payload_is_not_flattened_into_endpoint():
    rows, _ = parse(ENVIRONMENTS.replace('https://service-alias.example/registry</',
                                        '<other>https://service-alias.example/registry</other></'), 'xml')
    assert len(values(rows, 'sas.environment_references')) == 2
    assert rows[-1]['value']['status'] == 'partial'


def test_duplicate_nonfile_names_and_parameters_do_not_create_ambiguous_routes():
    for addition in ['<appender name="Sys" class="FileAppender"/>',
                     '<appender name="Sys" class="UNXFacilityAppender"/>']:
        rows, _ = parse(LOGGING.replace('</logging:configuration>', addition + '</logging:configuration>'), 'xml')
        assert all(r['appender'] != 'Sys' for r in values(rows, 'sas.logging.appenders'))
        assert all(r['target_appender'] != 'Sys' for r in values(rows, 'sas.logging.references'))
        assert rows[-1]['value']['status'] == 'partial'
    rows, _ = parse(LOGGING.replace('<param name="facilitycode"', '<param name="facility" value="local6"/><param name="facilitycode"'), 'xml')
    assert all(r['appender'] != 'Sys' for r in values(rows, 'sas.logging.appenders'))
    assert rows[-1]['value']['status'] == 'partial'


def test_selected_schema_values_apply_loaded_secret_filter(tmp_path):
    secret = tmp_path / 'secret'
    secret.write_text('PRIVATE_LOADED_VALUE\n')
    cases = [BACKUP.replace('Backups"', 'PRIVATE_LOADED_VALUE"'),
             LOGGING.replace('local4', 'PRIVATE_LOADED_VALUE'),
             ENVIRONMENTS.replace('https://service-alias.example/registry</',
                                  'https://PRIVATE_LOADED_VALUE.example/registry</')]
    for text in cases:
        rows, output = parse(text, 'xml', secret_file=secret)
        assert 'PRIVATE_' not in output
        assert rows[-1]['value']['status'] == 'partial'


def test_nonfile_logging_requires_exact_sas_root_and_appender_scope():
    rows, _ = parse(LOGGING.replace('logging:configuration', 'root').replace(
        ' xmlns:logging="http://www.sas.com/xml/logging/1.0/"', ''), 'xml')
    assert not values(rows, 'sas.logging.appenders')
    assert not values(rows, 'sas.logging.references')
    rows, _ = parse(LOGGING.replace('<appender name="Sys"', '<other><appender name="Sys"').replace('</appender>', '</appender></other>', 1), 'xml')
    assert all(r['appender'] != 'Sys' for r in values(rows, 'sas.logging.appenders'))


def test_backup_invalid_retention_and_executable_path_are_omitted():
    rows, output = parse(BACKUP.replace('DaysToRetainBackups="9"', 'DaysToRetainBackups="9days"').replace('BackupLocation="Backups"', 'BackupLocation="$(PRIVATE_SENTINEL)"'), 'xml')
    assert not [r for r in values(rows, 'sas.metadata_backup') if r['record_type'] == 'policy']
    assert rows[-1]['value']['status'] == 'partial' and 'PRIVATE_' not in output


def test_new_fact_types_survive_import_with_source_identity_and_configuration_class():
    from app.platforms.sas94.evidence import _adapt_collection
    facts = []
    for document in (BACKUP, ENVIRONMENTS, LOGGING):
        rows, _ = parse(document, 'xml', source='/synthetic/configuration.xml')
        facts.extend(row for row in rows if not row['key'].startswith('collection.'))
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Synthetic',
                               'environment': 'TEST', 'hostname': 'observed.example', 'facts': facts},
                              {'path': 'synthetic.json', 'sha256': 'b' * 64})
    keys = {'sas.metadata_backup', 'sas.environment_references', 'sas.logging.appenders', 'sas.logging.references'}
    imported = [row for row in bundle['facts'] if row['key'] in keys]
    assert len(imported) == len(facts)
    assert all(row['source']['path'] == '/synthetic/configuration.xml' and
               row['source']['sha256'] == 'a' * 64 and row['source']['line'] > 0 and
               row['source']['locator'].startswith('/') and
               row['scope']['host'] == 'observed.example' and row['evidence_class'] == 'file_configuration'
               for row in imported)

"""Synthetic Metadata configuration shapes; never run SAS or resolve targets."""
import shutil

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from tests.test_sas94_shell_files import parse, values


REDIRECT = '''<Redirect>
 <LogicalServer Name="Metadata logical server">
  <UsingComponents><ServerComponent Name="Metadata server">
   <SourceConnections>
    <TCPIPConnection HostName="metadata-alias.example" Port="8561"
      ApplicationProtocol="Bridge" CommunicationProtocol="TCP"
      UserID="PRIVATE_USER_SENTINEL" Password="PRIVATE_PASSWORD_SENTINEL"/>
   </SourceConnections>
  </ServerComponent></UsingComponents>
 </LogicalServer>
</Redirect>'''
OMA = '''<OMAconfig>
 <RPOSMGR PATH="MetadataRepositories/rposmgr" Password="PRIVATE_PASSWORD_SENTINEL"/>
 <OMA RETURNPASSWORDS="PRIVATE_POLICY_SENTINEL" STOREPASSWORDS="PRIVATE_POLICY_SENTINEL"/>
 <InternalAuthenticationPolicy HashPasswords="PRIVATE_POLICY_SENTINEL"/>
</OMAconfig>'''
LOGGING = '''<logging:configuration xmlns:logging="http://www.sas.com/xml/logging/1.0/">
 <appender name="MetadataFile">
  <rollingPolicy class="SyntheticRollingPolicy">
   <param name="FileNamePattern" value="${LOG_ROOT}/Metadata_%d_%S{hostname}.log"/>
   <param name="password" value="PRIVATE_PASSWORD_SENTINEL"/>
  </rollingPolicy>
 </appender>
</logging:configuration>'''


def engine_command(engine):
    if engine == 'posix':
        if not shutil.which('gawk'):
            pytest.skip('Optional gawk POSIX verifier unavailable')
        return ['gawk', '--posix']
    if engine == 'busybox':
        if not shutil.which('busybox'):
            pytest.skip('Optional BusyBox awk unavailable')
        return ['busybox', 'awk']
    return ['awk']


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_redirect_collects_only_target_fields_without_local_identity_or_sidecar(tmp_path, monkeypatch, engine):
    sidecar = tmp_path / 'component-observations.tsv'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(sidecar))
    source = '/synthetic/Lev9/metadataConfig.xml'
    rows, text = parse(REDIRECT, 'xml', executable=engine_command(engine), source=source)
    assert values(rows, 'sas.configuration') == [
        {'key': 'metadata.connection.' + key, 'value': value}
        for key, value in [('HostName', 'metadata-alias.example'), ('Port', '8561'),
                           ('ApplicationProtocol', 'Bridge'), ('CommunicationProtocol', 'TCP')]]
    assert values(rows, 'sas.ports') == [{'key': 'metadata.connection.Port', 'value': '8561'}]
    assert {row['key'] for row in rows} == {'sas.configuration', 'sas.ports', 'collection.file_parse'}
    assert not sidecar.exists()
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'completed'
    for row in rows[:-1]:
        assert row['host'] == 'observed.example'
        assert row['source']['file'] == source
        assert row['source']['sha256'] == 'a' * 64
        assert row['source']['line'] == 5
        assert row['source']['locator'] == (
            '/Redirect[1]/LogicalServer[1]/UsingComponents[1]/ServerComponent[1]'
            '/SourceConnections[1]/TCPIPConnection[1]/@' + row['value']['key'].split('.')[-1])
    bundle = _adapt_collection(
        {'schema': 'sas94-collection-v1', 'client': 'Synthetic', 'environment': 'TEST',
         'hostname': 'observed.example', 'facts': rows},
        {'path': 'synthetic.json', 'sha256': 'b' * 64})
    assert {r['key'] for r in bundle['inventories']['configuration']} == {
        'metadata.connection.' + name
        for name in ['HostName', 'Port', 'ApplicationProtocol', 'CommunicationProtocol']}
    assert bundle['inventories']['ports'][0]['value'] == '8561'
    assert not any(f['key'].startswith('topology.relationship') for f in bundle['facts'])


@pytest.mark.parametrize('field,invalid', [
    ('HostName', 'https://user:private@remote.example'), ('HostName', 'bad host'),
    ('HostName', '$(hostname)'), ('Port', '0'), ('Port', '65536'), ('Port', '8561tail'),
    ('ApplicationProtocol', 'secret=PRIVATE_SENTINEL'), ('CommunicationProtocol', 'TCP --command'),
])
def test_redirect_rejects_unsafe_or_invalid_target_values(field, invalid):
    original = dict(HostName='metadata-alias.example', Port='8561',
                    ApplicationProtocol='Bridge', CommunicationProtocol='TCP')[field]
    rows, text = parse(REDIRECT.replace(f'{field}="{original}"', f'{field}="{invalid}"'), 'xml')
    assert not any(v['key'] == 'metadata.connection.' + field for v in values(rows, 'sas.configuration'))
    assert rows[-1]['value']['status'] == 'partial'
    assert 'PRIVATE_' not in text


@pytest.mark.parametrize('host', ['2001:db8::10', '[2001:db8::10]', 'node_a.example', 'node.example.'])
def test_redirect_preserves_literal_host_forms(host):
    rows, _ = parse(REDIRECT.replace('metadata-alias.example', host), 'xml')
    assert {'key': 'metadata.connection.HostName', 'value': host} in values(rows, 'sas.configuration')


def test_redirect_and_repository_attributes_are_scoped_to_supported_paths():
    for text in [REDIRECT.replace('Redirect', 'Other'), REDIRECT.replace('SourceConnections', 'Other'),
                 '<TCPIPConnection HostName="remote.example" Port="8561"/>',
                 OMA.replace('OMAconfig', 'Other'), '<OMAconfig><Other><RPOSMGR PATH="/other"/></Other></OMAconfig>']:
        rows, _ = parse(text, 'xml')
        assert not values(rows, 'sas.configuration')
        assert not values(rows, 'sas.ports')


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_repository_manager_path_remains_relative_and_is_never_a_backup(engine):
    source = '/synthetic/Lev9/SASMeta/MetadataServer/omaconfig.xml'
    rows, text = parse(OMA, 'xml', executable=engine_command(engine), source=source)
    assert values(rows, 'sas.configuration') == [
        {'key': 'repositorymanager.path', 'value': 'MetadataRepositories/rposmgr'}]
    row = rows[0]
    assert row['source']['locator'] == '/OMAconfig[1]/RPOSMGR[1]/@PATH'
    assert row['source']['line'] == 2
    assert row['source']['sha256'] == 'a' * 64
    assert 'PRIVATE_' not in text and 'backup' not in text.lower()
    assert rows[-1]['value']['status'] == 'completed'


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_sas_rolling_policy_preserves_unexpanded_pattern_and_appender(engine):
    source = '/synthetic/Lev9/SASMeta/MetadataServer/logconfig.xml'
    rows, text = parse(LOGGING, 'xml', executable=engine_command(engine), source=source)
    assert values(rows, 'sas.log_locations') == [{
        'appender': 'MetadataFile', 'path': '${LOG_ROOT}/Metadata_%d_%S{hostname}.log',
        'property': 'FileNamePattern', 'record_type': 'rotation_pattern',
        'variables_expanded': False, 'existence_verified': False}]
    row, = [r for r in rows if r['key'] == 'sas.log_locations']
    assert row['source']['locator'] == '/logging:configuration[1]/appender[1]/rollingPolicy[1]/param[1]/@value'
    assert row['source']['line'] == 4
    assert row['source']['sha256'] == 'a' * 64
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'completed'


def test_new_shapes_apply_loaded_secret_filter_before_export(tmp_path):
    secret = tmp_path / 'secret'
    secret.write_text('PRIVATE_LOADED_VALUE\n')
    for text, value in [(REDIRECT, 'metadata-alias.example'), (OMA, 'MetadataRepositories/rposmgr'),
                        (LOGGING, '${LOG_ROOT}/Metadata_%d_%S{hostname}.log')]:
        rows, output = parse(text.replace(value, 'PRIVATE_LOADED_VALUE'), 'xml', secret_file=secret)
        assert 'PRIVATE_' not in output


@pytest.mark.parametrize('text', [REDIRECT, OMA, LOGGING])
def test_new_shapes_do_not_publish_partial_xml_or_external_entities(text, tmp_path, monkeypatch):
    sidecar = tmp_path / 'component-observations.tsv'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(sidecar))
    for invalid in [text + '</broken>', '<!DOCTYPE root SYSTEM "file:///private">' + text]:
        rows, _ = parse(invalid, 'xml')
        assert len(rows) == 1
        assert rows[0]['value']['status'] == 'not_available'
        assert not sidecar.exists()


def test_sas_rolling_policy_does_not_match_unrelated_wrapper():
    for text in [LOGGING.replace('rollingPolicy', 'unrelated'),
                 LOGGING.replace('logging:configuration', 'root').replace(
                     ' xmlns:logging="http://www.sas.com/xml/logging/1.0/"', '')]:
        rows, _ = parse(text, 'xml')
        assert not values(rows, 'sas.log_locations')

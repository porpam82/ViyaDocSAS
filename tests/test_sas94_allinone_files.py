"""Synthetic All-in-One configuration contracts, not live SAS acceptance.

The actual inventory supplies filenames only. None of these fixture values is
asserted to belong to that installation, and no installed script is executed.
"""
import csv
import fnmatch
import shutil

import pytest

from tests.test_sas94_shell_files import CATALOG, parse, values
from tests.test_sas94_component_classifier import components, entry, one, run


@pytest.mark.parametrize('engine', ['mawk', 'gawk', 'busybox'])
@pytest.mark.parametrize('mode,text,key', [
    ('httpd', 'Listen 8443\nProxyPass /SASStudio https://app.example:8543/SASStudio\n', 'sas.configuration'),
    ('postgresql', "port = 9432\nshared_buffers = '512MB'\n", 'sas.configuration'),
    ('pg_hba', 'hostssl analytics sasuser 192.0.2.0/24 scram-sha-256\n', 'security.authentication'),
    ('pg_ident', 'sasmap os_account database_account\n', 'security.authentication'),
    ('limits', '@sasusers soft nofile 65536\n', 'system.resource_limits'),
    ('nsswitch', 'passwd: files sss\nhosts: files dns [NOTFOUND=return]\n', 'security.authentication'),
])
def test_new_configuration_modes_are_portable_and_keep_source_coordinates(engine, mode, text, key):
    if not shutil.which(engine):
        pytest.skip('Optional development AWK implementation unavailable: ' + engine)
    command = [engine, 'awk'] if engine == 'busybox' else [engine, '--posix'] if engine == 'gawk' else [engine]
    rows, _ = parse(text, mode, executable=command)
    assert values(rows, key)
    assert rows[-1]['value']['status'] == 'completed'
    assert all(row['source']['sha256'] == 'a' * 64 for row in rows)


def test_postgresql_settings_includes_and_secrets_are_scoped_and_not_effective_state():
    text = """listen_addresses = 'localhost,192.0.2.3'
port = 9432
shared_buffers = '512MB'
work_mem = 64MB
data_directory = '/srv/data with spaces'
ssl = on
ssl_cert_file = '/srv/certificates/server.crt'
ssl_key_file = '/secret/key-that-must-not-be-exported.key'
primary_conninfo = 'user=replicator password=ALLINONE_REPLICATION_SECRET'
archive_command = 'touch MUST_NOT_EXECUTE_ALLINONE'
include_if_exists = 'custom.conf'
"""
    rows, output = parse(text, 'postgresql')
    configured = {row['key']: row for row in values(rows, 'sas.configuration')}
    assert configured['shared_buffers']['value'] == '512MB'
    assert configured['data_directory']['value'] == '/srv/data with spaces'
    assert configured['include_if_exists']['value'] == 'custom.conf'
    assert all(not row['effective_state_verified'] for row in configured.values())
    assert rows[-1]['value']['status'] == 'partial'  # Include was not followed.
    assert all(secret not in output for secret in ('ALLINONE_REPLICATION_SECRET', 'MUST_NOT_EXECUTE_ALLINONE', 'key-that-must-not-be-exported'))
    ordinary, _ = parse('shared_buffers = 512MB\nlisten_addresses = localhost\n', 'cfg')
    assert not values(ordinary, 'sas.configuration'), 'PG-only names must not widen the generic allowlist'


@pytest.mark.parametrize('invalid', [
    'port = 99999\n', "shared_buffers = '$(fetch-password)'\n",
    "data_directory = '/safe'garbage\n", "data_directory = '/unfinished\n",
    "max_connections = not-a-number\n",
])
def test_postgresql_malformed_or_dynamic_values_remain_partial(invalid):
    rows, output = parse(invalid, 'postgresql')
    assert not values(rows, 'sas.configuration')
    assert rows[-1]['value']['status'] == 'partial'
    assert 'fetch-password' not in output


def test_hba_keeps_policy_order_quotes_netmask_and_omits_all_auth_options():
    rows, output = parse('''# configured policy, not an access test
local "all" "application user" peer
hostssl analytics +sasusers 192.0.2.0/24 scram-sha-256
host all all 192.0.2.0 255.255.255.0 ldap ldapbindpasswd=ALLINONE_LDAP_BIND_SECRET ldapserver=directory.example
host all @account-list 2001:db8::/64 cert
include_if_exists more-rules.conf
''', 'pg_hba')
    configured = values(rows, 'security.authentication')
    assert configured[0]['database'] == 'all' and configured[0]['database_quoted']
    assert configured[0]['user'] == 'application user' and configured[0]['address'] is None
    assert configured[1]['address'] == '192.0.2.0/24' and configured[1]['auth_method'] == 'scram-sha-256'
    assert configured[2]['netmask'] == '255.255.255.0' and configured[2]['options_omitted']
    assert not configured[2]['effective_access_verified']
    assert configured[3]['address'] == '2001:db8::/64'
    assert configured[4]['reference'] == 'more-rules.conf' and not configured[4]['reference_resolved']
    assert [r['source']['line'] for r in rows if r['key'] == 'security.authentication'] == [2, 3, 4, 5, 6]
    assert rows[-1]['value']['status'] == 'partial'
    assert 'ALLINONE_LDAP_BIND_SECRET' not in output and 'directory.example' not in output


def test_hba_unknown_methods_and_ident_regex_are_not_interpreted():
    rows, output = parse('host db user 192.0.2.1 unknown_method HIDDEN_OPTION\n', 'pg_hba')
    assert not values(rows, 'security.authentication') and rows[-1]['value']['status'] == 'partial'
    assert 'HIDDEN_OPTION' not in output
    rows, _ = parse('sasmap "OS User" "Database User"\nregexmap /^(.+)@EXAMPLE$/ username\n', 'pg_ident')
    assert values(rows, 'security.authentication') == [{'format': 'pg_ident', 'map': 'sasmap', 'system_user': 'OS User', 'database_user': 'Database User', 'effective_access_verified': False}]
    assert rows[-1]['value']['status'] == 'partial'


def test_apache_fragments_keep_endpoints_without_credentials_queries_or_executable_logs(tmp_path, monkeypatch):
    links = tmp_path / 'endpoint-links'
    certs = tmp_path / 'public-references'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(links))
    monkeypatch.setenv('S94_CERT_REFERENCES', str(certs))
    rows, output = parse('''Listen [::]:8443
ServerName web.example:8443
ProxyPass /SASStudio https://app.example:8543/SASStudio
ProxyPassReverse /SASStudio https://app.example:8543/SASStudio
BalancerMember ajp://app.example:8009 route=private_route password=ALLINONE_PROXY_OPTION_SECRET
ProxyPass /unsafe https://user:ALLINONE_PROXY_SECRET@app.example/path
ProxyPass /query https://app.example/path?token=ALLINONE_QUERY_SECRET
ProxyPass /exclude !
ErrorLog "|touch MUST_NOT_EXECUTE_ALLINONE"
IncludeOptional conf/sas/*.txt
SSLProxyMachineCertificateFile /secret/private-bundle.pem
SSLCertificateFile /srv/certificates/public.crt
''', 'httpd', source='/fixture/Web/WebServer/conf/sas/ProxyPass_example.txt')
    configured = values(rows, 'sas.configuration')
    assert any(r['key'] == 'ProxyPass' and r['value'] == '/SASStudio https://app.example:8543/SASStudio' for r in configured)
    assert any(r['key'] == 'BalancerMember' and r['trailing_fields_omitted'] for r in configured)
    assert any(r['value'] == '/exclude !' for r in configured)
    assert all(r['scope'] == 'literal_directive_not_effective_configuration' for r in configured)
    combined = output + links.read_text() + certs.read_text()
    assert all(value not in combined for value in ('ALLINONE_PROXY_OPTION_SECRET', 'ALLINONE_PROXY_SECRET', 'ALLINONE_QUERY_SECRET', 'MUST_NOT_EXECUTE_ALLINONE', 'private_route', 'private-bundle'))
    assert certs.read_text().splitlines() == ['/srv/certificates/public.crt']
    assert 'configured_httpd' in links.read_text() and ';line=3' in links.read_text()
    assert rows[-1]['value']['status'] == 'partial'


def test_pam_includes_and_system_limits_are_declarations_not_resolved_or_live():
    rows, text = parse('auth include system-auth\naccount substack password-auth\nsession required pam_limits.so secret=HIDDEN_PAM_ARGUMENT\n', 'pam')
    policy = values(rows, 'security.authentication')
    assert policy[0]['include_reference'] == 'system-auth' and not policy[0]['reference_resolved']
    assert policy[1]['include_reference'] == 'password-auth'
    assert policy[2]['module'] == 'pam_limits.so' and not policy[2]['arguments_exported']
    assert 'HIDDEN_PAM_ARGUMENT' not in text
    rows, _ = parse('@sasusers soft nofile 65536\nsas hard memlock unlimited\n* soft stack $(command)\n', 'limits')
    limits = values(rows, 'system.resource_limits')
    assert len(limits) == 2 and all(not row['effective_limit_verified'] for row in limits)
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('directive', [
    'ProxyPass / http://app.example/path#fragment',
    'BalancerMember http://app.example/path#fragment',
])
def test_apache_fragment_is_not_truncated_into_a_different_endpoint(tmp_path, monkeypatch, directive):
    links = tmp_path / 'endpoint-links'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(links))
    rows, output = parse('# leading comments are ignored\n' + directive + '\n', 'httpd')
    assert not values(rows, 'sas.configuration')
    assert not links.exists()
    assert 'http://app.example/path' not in output
    assert rows[-1]['value']['status'] == 'partial'


def test_sasauth_and_geode_selected_properties_are_scoped_by_actual_basename():
    rows, text = parse('methods=pam\npamService=sasauth\npassword=HIDDEN_AUTH_SECRET\n', 'cfg', source='/fixture/SASFoundation/9.4/utilities/bin/sasauth.conf')
    assert {v['key'] for v in values(rows, 'sas.configuration')} == {'methods', 'pamService'}
    assert 'HIDDEN_AUTH_SECRET' not in text
    rows, _ = parse('methods=pam\npamService=sasauth\n', 'cfg', source='/fixture/unrelated.conf')
    assert not values(rows, 'sas.configuration')
    rows, text = parse('locators=cache.example[10334]\nmcast-port=0\nsecurity-password=HIDDEN_CACHE_SECRET\n', 'properties', source='/fixture/Web/geode/config/gemfire.properties')
    assert {'key': 'locators', 'value': 'cache.example[10334]'} in values(rows, 'sas.configuration')
    assert 'HIDDEN_CACHE_SECRET' not in text


def test_catalog_routes_observed_allinone_names_without_a_client_specific_path():
    records = list(csv.DictReader(CATALOG.open(), delimiter='\t'))
    selected = {
        'Applications/SASVisualAnalytics/VisualAnalyticsAdministrator/AutoLoad.cfg': 'cfg',
        'SASApp/appserver_autoexec_usermods.sas': 'sas',
        'Utilities/plan.2026-10-19-03.23.xml': 'xml',
        'Utilities/metadata.connection.properties': 'properties',
        'Web/WebServer/conf/sas/ProxyPass_example.txt': 'httpd',
        'Web/WebAppServer/custom-instance/conf/Catalina/localhost/SASLogon.xml': 'xml',
        'Web/geode/config/cache.xml': 'xml',
        'Web/activemq/conf/activemq.xml': 'xml',
        'WebInfrastructurePlatformDataServer/data/postgresql.usermods.conf': 'postgresql',
        'WebInfrastructurePlatformDataServer/data/pg_hba.conf': 'pg_hba',
        'WebInfrastructurePlatformDataServer/data/pg_ident.conf': 'pg_ident',
        'SASMeta/MetadataServer/Backups/MetadataServerBackupConfiguration.xml': 'xml',
        'SASMeta/MetadataServer/LBConfigNoCluster.xml': 'xml',
        'DeploymentTesterServer/Config/DefaultServices.xml': 'xml',
        'AppData/DeploymentMetadata/component/component_SoftwareComponent.xml': 'xml',
        'AppData/SASContentServer/Repository/repository.xml': 'xml',
        'AppData/SASContentServer/Repository/workspaces/default/workspace.xml': 'xml',
    }
    for path, mode in selected.items():
        hits = [r for r in records if r['root'] == 'config' and fnmatch.fnmatchcase(path, r['pattern'])]
        assert any(r['mode'] == mode for r in hits), (path, mode)
    assert not any(r['root'] == 'config' and fnmatch.fnmatchcase('Web/activemq/conf/credentials-enc.properties', r['pattern'])
                   for r in records), 'Credential stores are outside report scope'
    assert '/app/sas' not in CATALOG.read_text() and 'bic/' not in CATALOG.read_text()


def test_namespaced_middleware_xml_remains_explicitly_unsupported():
    for source, xml in [
        ('/fixture/Web/activemq/conf/activemq.xml', '<beans xmlns="http://www.springframework.org/schema/beans"><broker brokerName="example"/></beans>'),
        ('/fixture/Web/geode/config/cache.xml', '<cache xmlns="http://geode.apache.org/schema/cache"><cache-server port="40404"/></cache>'),
    ]:
        rows, text = parse(xml, 'xml', source=source)
        assert len(rows) == 1 and rows[-1]['value']['status'] == 'not_available'
        assert '40404' not in text


def test_external_context_arbitrary_filename_retains_paths_but_no_resource_credentials_or_endpoints(tmp_path, monkeypatch):
    path = '/srv/sas/custom-web/instance-blue/conf/Catalina/localhost/SASLogon.xml'
    plan = {row[0]: row for row in run([entry('/srv/sas/custom-web/instance-blue/bin/catalina.sh'), entry(path)], 'plan')}
    assert plan[path][1] == 'xml' and plan[path][5] == 'web_app_server'
    assert run([entry('/srv/sas/unrelated/conf/Catalina/localhost/SASLogon.xml')], 'plan')[0][1] == 'xml'
    links = tmp_path / 'endpoint-links'
    monkeypatch.setenv('S94_COMPONENT_OBSERVATIONS', str(links))
    rows, output = parse('''<Context path="/SASLogon" docBase="${catalina.base}/sas_webapps/sas.svcs.logon.war">
 <Resource name="jdbc/service" url="jdbc:postgresql://db.example/app" username="service" password="CONTEXT_RESOURCE_SECRET"/>
 <Valve className="example.Valve" password="CONTEXT_VALVE_SECRET"/>
</Context>''', 'xml', source=path)
    assert values(rows, 'sas.configuration') == [
        {'key': 'web.context.path', 'value': '/SASLogon', 'reference_resolved': False},
        {'key': 'web.context.docBase', 'value': '${catalina.base}/sas_webapps/sas.svcs.logon.war', 'reference_resolved': False},
    ]
    assert all(row['source']['line'] == 1 for row in rows if row['key'] == 'sas.configuration')
    assert rows[-1]['value']['status'] == 'completed'
    assert not links.exists()
    assert not any(marker in output for marker in ('CONTEXT_RESOURCE_SECRET', 'CONTEXT_VALVE_SECRET', 'db.example', 'jdbc:'))


def lifecycle_entry(path, lifecycle, **kwargs):
    return entry(path, **kwargs) + '\t' + lifecycle


@pytest.mark.parametrize('lifecycle', ['reference', 'historical_candidate', 'payload'])
def test_lifecycle_exclusions_cannot_become_configured_compute(lifecycle):
    root = '/srv/sas/SASStudioBasic/3.83/template_win/workspaceserver'
    rows = [lifecycle_entry(root, lifecycle, kind='directory'),
            lifecycle_entry(root + '/WorkspaceServer.sh', lifecycle),
            lifecycle_entry(root + '/sasv9.cfg', lifecycle, parser='cfg', rule='context_cfg'),
            f'outcome\t{root}/WorkspaceServer.sh\tcompleted\tinventory_only',
            f'outcome\t{root}/sasv9.cfg\tcompleted\tinventory_only']
    plans = run(rows, mode='plan')
    assert all(len(row) == 7 and row[1] == 'inventory' and row[2] == 'lifecycle_' + lifecycle for row in plans)
    found = components(run(rows))
    assert found and not any(c['type'] in {'workspace_server', 'application_context'} for c in found)
    assert all(c['collection_status'] == 'partial' for c in found)
    assert all(f['lifecycle'] == lifecycle and f['status'] == 'partial' for c in found for f in c['files'])


def test_overlapping_runtime_scan_cannot_promote_reference_entry_and_deferred_dirs_are_partial():
    path = '/srv/sas/templates/WorkspaceServer/sasv9.cfg'
    for rows in ([lifecycle_entry(path, 'reference', parser='cfg'), entry(path, parser='cfg')],
                 [entry(path, parser='cfg'), lifecycle_entry(path, 'reference', parser='cfg')]):
        assert run(rows, 'plan')[0][1:3] == ['inventory', 'lifecycle_reference']
        assert not any(c['type'] == 'workspace_server' for c in components(run(rows)))
    rows = [entry('/srv/sas/frontend/conf/server.xml'), entry('/srv/sas/frontend/bin/catalina.sh'),
            lifecycle_entry('/srv/sas/frontend/sas_webapps/app.war/resources', 'payload', kind='directory', status='partial'),
            'outcome\t/srv/sas/frontend/conf/server.xml\tcompleted\tparsed',
            'outcome\t/srv/sas/frontend/bin/catalina.sh\tcompleted\tinventory_only']
    assert one(run(rows), 'web_app_server')['collection_status'] == 'partial'


def test_additional_component_markers_are_recognized_without_fixed_tier_paths():
    rows = [entry('/srv/sas/custom-schedule/SchedulingServer.sh'),
            entry('/srv/sas/custom-test/DeploymentTesterServer.sh'),
            entry('/srv/sas/custom-search/IRStudio.sh'), entry('/srv/sas/custom-remote/RemoteServices.sh'),
            entry('/srv/sas/custom-data/webinfdsvrc.sh'), entry('/srv/sas/context/BatchServer/sasbatch.sh'),
            entry('/srv/sas/VisualAnalyticsAdministrator', kind='directory'),
            entry('/srv/sas/middleware/activemq', kind='directory'), entry('/srv/sas/middleware/geode', kind='directory')]
    found = components(run(rows))
    assert {'scheduling_server', 'deployment_tester', 'information_retrieval_studio', 'remote_services', 'web_database', 'batch_server', 'vaar', 'jms_broker', 'cache_locator'} <= {r['type'] for r in found}
    assert one(run(rows), 'vaar')['identification_status'] == 'candidate'
    assert one(run(rows), 'jms_broker')['identification_status'] == 'candidate'
    assert one(run(rows), 'batch_server')['identification_status'] == 'identified'


def test_unknown_lifecycle_value_fails_closed_instead_of_extraction():
    rows = run([lifecycle_entry('/srv/sas/metadata/omaconfig.xml', 'unsafe-unknown', parser='xml')])
    assert not components(rows)
    assert rows[-1]['value']['invalid_records'] == 1


def test_generic_additional_root_cannot_enable_reading_broker_credential_stores():
    paths = ['/srv/sas/Web/activemq/conf/credentials.properties',
             '/srv/sas/Web/activemq/conf/credentials-enc.properties',
             '/srv/sas/Web/activemq/conf/users.properties',
             '/srv/sas/Web/activemq/conf/groups.properties',
             '/srv/sas/Web/Applications/service/gfsecurity.properties',
             '/srv/sas/Web/WebAppServer/instance/conf/tomcat-users.xml',
             '/srv/sas/SASMeta/MetadataServer/metaparms.sas']
    rows = [entry(path, root_kind='additional', parser='properties', rule='additional_properties') for path in paths]
    assert all(row[1] == 'inventory' for row in run(rows, 'plan'))
    wrapper = entry('/srv/sas/Web/RemoteServices/wrapper.conf', root_kind='additional', parser='properties', rule='additional_properties')
    assert run([wrapper], 'plan')[0][1] == 'java_wrapper'


def test_unparsed_configuration_keeps_identified_component_partial_without_reading_sensitive_files():
    root = '/srv/sas/search'
    rows = [entry(root + '/IRStudio.sh'), entry(root + '/work/information-retrieval-studio.conf'),
            entry(root + '/work/wrapper.conf'),
            f'outcome\t{root}/IRStudio.sh\tcompleted\tinventory_only',
            f'outcome\t{root}/work/information-retrieval-studio.conf\tpartial\tparser_reports_incomplete_or_unavailable_fields',
            f'outcome\t{root}/work/wrapper.conf\tcompleted\tinventory_only']
    plan = {row[0]: row for row in run(rows, 'plan')}
    assert plan[root + '/work/information-retrieval-studio.conf'][1:3] == ['cfg', 'discovery_basename_cfg']
    assert plan[root + '/work/wrapper.conf'][1] == 'java_wrapper'
    assert plan[root + '/work/wrapper.conf'][2] != 'unparsed_configuration'
    found = one(run(rows), 'information_retrieval_studio')
    assert found['identification_status'] == 'identified' and found['collection_status'] == 'partial'
    assert any(f['status'] == 'partial' and f['reason']=='parser_reports_incomplete_or_unavailable_fields' for f in found['files'])

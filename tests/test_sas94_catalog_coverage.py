"""Collector coverage tests using synthetic files, never a customer SAS runtime."""
import csv
import hashlib
import json
from pathlib import Path
import tarfile

from tests.test_sas94_component_classifier import entry, run as classify
from tests.test_sas94_shell_entry import package, run, tools_path


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'collectors/sas94/file_catalog.tsv'


def put(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def test_known_environment_and_installation_files_keep_parsers_in_custom_locations():
    names = ['sasenv', 'sasenv_local', 'sasenv_local.sh', 'setenv.sh', 'level_env.sh',
             'level_env_usermods.sh', 'MetadataServer_usermods.sh', 'WorkspaceServer_usermods.sh',
             'PooledWorkspaceServer_usermods.sh', 'StoredProcessServer_usermods.sh',
             'BatchServer_usermods.sh', 'ObjectSpawner_usermods.sh', 'GridServer_usermods.sh',
             'sasbatch_usermods.sh', 'WorkspaceServer.sh', 'sas.servers',
             'install.properties', 'sasv9_local.cfg', 'wrapper.conf']
    rows = [entry('/srv/sas/Custom Red/' + name) for name in names]
    rows += [entry('/srv/sas/Custom Red/run-client-script.sh'),
             entry('/srv/sas/Custom Red/passwords.properties', parser='inventory')]
    plan = {row[0].rsplit('/', 1)[-1]: row[1] for row in classify(rows, 'plan')}
    for name in names:
        expected = {'install.properties': 'properties', 'sasv9_local.cfg': 'cfg', 'wrapper.conf': 'java_wrapper', 'sas.servers': 'startup'}.get(name, 'shell_env')
        assert plan[name] == expected
    assert plan['run-client-script.sh'] == plan['passwords.properties'] == 'inventory'


def test_generic_launcher_rule_cannot_hide_recognized_environment_override():
    rows = [entry('/srv/sas/Custom Blue/bin/setenv.sh', parser='inventory', rule='web_app_start'),
            entry('/srv/sas/Custom Blue/WorkspaceServer_usermods.sh', parser='inventory', rule='workspace_start'),
            entry('/srv/sas/Custom Blue/WorkspaceServer.sh', parser='inventory', rule='workspace_start')]
    plan = {row[0].rsplit('/', 1)[-1]: row[1] for row in classify(rows, 'plan')}
    assert plan['setenv.sh'] == plan['WorkspaceServer_usermods.sh'] == 'shell_env'
    assert plan['WorkspaceServer.sh'] == 'shell_env'


def test_named_files_are_read_and_extract_technical_content_without_running_scripts(tmp_path):
    home, config = tmp_path / 'SAS installation', tmp_path / 'Lev Custom'
    marker = tmp_path / 'must-not-be-created'
    sources = {}
    sources['registry'] = put(home, 'deploymntreg/registry.xml',
        '<Registry><Key name="Machine"><Key name="COMMON">'
        '<Value name="sashome" data="/fixture/recorded-sas-home"/>'
        '</Key></Key></Registry>\n')
    sources['install'] = put(home, 'InstallMisc/install.properties',
        'SAS_HOME=/fixture/recorded-sas-home\nCONFIGURATION_DIRECTORY=/fixture/recorded-config\n'
        'CONFIGURATION_LEVEL=Lev2\nmetadata.host.name=meta.fixture.invalid\n'
        'password=PRIVATE_INSTALL_FIXTURE_61\nopaque=PRIVATE_UNKNOWN_FIXTURE_61\n')
    sources['env'] = put(home, 'SASFoundation/9.4/bin/sasenv_local',
        'export SASROOT="/fixture/foundation"\nLD_LIBRARY_PATH=/fixture/lib\n'
        'PRIVATE_VALUE=PRIVATE_ENV_FIXTURE_61\ntouch "{}"\n'.format(marker))
    sources['jvm'] = put(config, 'Web/WebAppServer/Blue/bin/setenv.sh',
        'JAVA_HOME=/fixture/java\nJAVA_OPTS="-Xms1024m -Xmx2048m"\n'
        'DB_PASSWORD=PRIVATE_JVM_FIXTURE_61\n')
    sources['cfg'] = put(home, 'SASFoundation/9.4/sasv9.cfg', '-MEMSIZE 4G\n')
    sources['local'] = put(home, 'SASFoundation/9.4/sasv9_local.cfg', '-SORTSIZE 2G\n')
    sources['usermods'] = put(config, 'Finance/WorkspaceServer/WorkspaceServer_usermods.sh',
        'SAS_WORK=/fixture/work\n')
    sources['control'] = put(config, 'sas.servers',
        'LEVELDIR=/fixture/level-config\n# Synthetic control source: never execute.\ntouch "{}"\n'.format(marker))
    sources['wrapper'] = put(config, 'Web/Custom Wrapper/wrapper.conf',
        'wrapper.java.command=/fixture/java/bin/java\nwrapper.java.maxmemory=2048\n'
        'wrapper.java.additional.1=-Xmx2g\nwrapper.java.additional.2=-Ddb.password=PRIVATE_WRAPPER_FIXTURE_61\n')
    original_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources.values()}
    tools = tools_path(tmp_path, optional=('sha256sum',))
    result, output = run(tmp_path, '--offline', '--roles', 'metadata', '--sas-home', home,
                         '--config-root', config, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(output)
    assert archives and not marker.exists()
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    raw_facts = records(directory / 'collection/sas_configuration/facts.jsonl')
    raw_facts += records(directory / 'collection/services/facts.jsonl')
    index = (directory / 'reports/collected-files.txt').read_text()
    with tarfile.open(archives[0]) as archive:
        archive_members = set(archive.getnames())
    for path in sources.values():
        row = inventory[str(path)]
        assert row['sha256'] == original_hashes[str(path)] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert row['reason'] not in {'metadata_only_not_read_or_executed', 'no_supported_parser_for_component_configuration'}
        facts = [fact for fact in raw_facts if fact.get('source', {}).get('file') == str(path)]
        assert any(fact['key'] not in {'collection.file_parse', 'sas.configuration.unresolved'} for fact in facts), (path, facts)
        content = row['collected_content']
        assert content['format'] == 'sanitized_projection' and content['original_copy'] is False
        assert row['content_status'] == 'sanitized_fields'
        projected = directory / content['path']
        assert projected.is_file() and directory.name + '/' + content['path'] in archive_members
        assert str(path) in index and content['path'] in index
        rows = records(projected)
        assert any(fact['key'] not in {'collection.file_parse', 'sas.configuration.unresolved'} for fact in rows)
        assert all(fact['source']['file'] == str(path) and fact['source']['sha256'] == original_hashes[str(path)]
                   for fact in rows)
        assert projected.read_bytes() != path.read_bytes()
    assert inventory[str(sources['install'])]['status'] == 'partial'
    evidence = json.dumps(bundle)
    for value in ['/fixture/foundation', '/fixture/java', '/fixture/work', '/fixture/recorded-config']:
        assert value in evidence
    assert 'PRIVATE_' not in evidence + result.stdout + result.stderr
    for path in directory.rglob('*'):
        if path.is_file():
            assert 'PRIVATE_' not in path.read_text()


def test_catalog_modes_protect_credentials_payloads_and_arbitrary_control_programs():
    rows = {r['id']: r for r in csv.DictReader(CATALOG.open(), delimiter='\t')}
    for rule in ['level_env', 'web_jvm', 'foundation_start', 'metadata_start_usermods',
                 'sas_grid_usermods', 'workspace_environment_usermods',
                 'workspace_start', 'pooled_start', 'stored_start', 'batch_start',
                 'web_app_start', 'httpd_start', 'batch_sasbatch_start']:
        assert rows[rule]['mode'] == 'shell_env'
    assert rows['level_servers']['mode'] == 'startup'
    for rule in ['metadata_start', 'spawner_start', 'service_deployment_agent', 'scheduling_start', 'remote_services_start', 'web_database_start']:
        assert rows[rule]['mode'] == 'service_control'
    for rule in ['config_private_key', 'config_keystore', 'config_stash', 'metadata_repositories',
                 'metadata_rposmgr', 'metadata_admin_users', 'metadata_trusted_users',
                 'activemq_credentials', 'activemq_users', 'activemq_groups',
                 'foundation_auth_executable']:
        assert rule not in rows, 'Credential and dependency payloads are outside report scope'
    assert rows['foundation_sas']['mode'] == 'inventory'
    assert rows['home_nested_install_properties']['mode'] == 'properties'
    assert rows['web_wrapper_config']['mode'] == 'java_wrapper'

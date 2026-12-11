"""Report source selection against the actual portable shell collector."""
import csv
import hashlib
import json

from tests.test_sas94_discovery import components, write
from tests.test_sas94_shell_entry import ROOT, assert_log_metadata_only, run, tools_path


def collected_paths(output):
    directory = next(p for p in output.iterdir() if p.is_dir() and p.name.startswith('sas94-'))
    rows = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    return directory, {row['path']: row for row in rows}


def test_dependency_files_do_not_spend_report_budget_or_hide_configuration_in_lib(tmp_path):
    config = tmp_path / 'configuration'
    instance = 'Web/WebAppServer/CustomerPortal'
    for number in range(400):
        write(config, instance + '/lib/dependency-%04d.jar' % number, 'not report evidence')
    server = write(config, instance + '/conf/server.xml', '<Server><Connector port="8543"/></Server>\n')
    logging = write(config, instance + '/lib/logconfig-site.xml',
                    '<configuration><appender name="File"><param name="File" value="/sas/logs/site.log"/></appender></configuration>\n')
    cfg = write(config, 'Finance/WorkspaceServer/sasv9_usermods.cfg', '-MEMSIZE 6G\n')
    result, output = run(tmp_path, '--offline', '--config-root', config,
                         '--max-files', '32', '--scan-seconds', '20')
    assert result.returncode == 0, result.stderr
    directory, paths = collected_paths(output)
    for path in (server, logging, cfg):
        assert str(path) in paths
        assert paths[str(path)]['status'] == 'completed'
    assert not any(path.endswith('.jar') for path in paths)
    events = (directory / 'validation/events.jsonl').read_text()
    assert 'entry_limit' not in events
    assert {'web_app_server', 'workspace_server'} <= {row['value']['type'] for row in components(directory)}


def test_only_report_configuration_and_application_boundary_are_retained(tmp_path):
    config = tmp_path / 'configuration'
    keep = [
        write(config, 'sas.servers', './SASMeta/MetadataServer/MetadataServer.sh "$1"\n'),
        write(config, 'SASMeta/MetadataServer/omaconfig.xml', '<OMA PORT="8561"/>\n'),
        write(config, 'SASMeta/MetadataServer/logconfig.xml', '<configuration/>\n'),
        write(config, 'Web/WebAppServer/Portal/bin/setenv.sh', 'JVM_OPTS="-Xmx4096m"\n'),
        write(config, 'Web/WebAppServer/Portal/sas_webapps/customer.war', 'archive boundary only'),
        write(config, 'UnmappedEngine/settings.conf', 'SITE_CUSTOM_SETTING=review_needed\n'),
    ]
    log_inventory = [
        write(config, 'SASMeta/MetadataServer/Logs/service.log', 'ERROR: OPERATIONAL_CONTENT_MUST_NOT_READ\n'),
        write(config, 'Web/WebAppServer/Portal/logs/catalina.out', 'ERROR: OPERATIONAL_CONTENT_MUST_NOT_READ\n'),
        write(config, 'Web/WebServer/logs/access_log', 'OPERATIONAL_CONTENT_MUST_NOT_READ\n'),
    ]
    excluded = [
        write(config, 'Web/WebAppServer/Portal/lib/jackson-core.jar', 'library'),
        write(config, 'Web/WebServer/site.crt', 'certificate'),
        write(config, 'Web/activemq/conf/credentials.properties', 'password=PRIVATE_MUST_NOT_READ\n'),
        write(config, 'Web/activemq/conf/users.properties', 'user=PRIVATE_MUST_NOT_READ\n'),
    ]
    tools = tools_path(tmp_path, optional=('sha256sum',))
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (*keep, *excluded, *log_inventory)}
    result, output = run(tmp_path, '--offline', '--roles', '1,2,3', '--config-root', config,
                         '--logs', config / 'SASMeta/MetadataServer/Logs', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, paths = collected_paths(output)
    assert set(map(str, keep)) <= paths.keys()
    assert not set(map(str, excluded)) & paths.keys()
    for path in log_inventory:
        assert_log_metadata_only(paths[str(path)], path.stat().st_size)
    for path in keep:
        if path.suffix != '.war':
            assert paths[str(path)]['sha256'] == hashes[str(path)]
    exported = '\n'.join(p.read_text() for p in directory.rglob('*') if p.is_file())
    assert 'OPERATIONAL_CONTENT_MUST_NOT_READ' not in exported
    assert 'PRIVATE_MUST_NOT_READ' not in exported
    assert {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (*keep, *excluded, *log_inventory)} == hashes


def test_installed_sid_responsefile_registry_and_sas_auth_configuration_are_selected(tmp_path):
    home = tmp_path / 'SASHome'
    executable = write(home, 'SASFoundation/9.4/sas', '#!/bin/sh\nexit 0\n')
    executable.chmod(0o700)
    sources = {
        write(home, 'licenses/SAS94_fixture.txt', 'PROC SETINIT RELEASE=\'9.4\';\nSITEINFO NAME=\'Fixture\' SITE=12345678;\n'): 'home_sid',
        write(home, 'InstallMisc/InstallLogs/DeploymentRegistry.txt',
              'SAS Installed Software And Components\nProduct: BASE\nVersion: 9.4\nDisplay Name: Base SAS\n'): 'registry_install_logs_text',
        write(home, 'InstallMisc/response/SDW_Install.responsefile', 'SAS_HOME=/fixture/SASHome\n'): 'home_responsefile',
        write(home, 'SASFoundation/9.4/utilities/bin/sasauth.conf', 'methods=pam\n'): 'foundation_sasauth',
    }
    library = write(home, 'SASFoundation/9.4/utilities/authpam.so', 'library')
    result, output = run(tmp_path, '--offline', '--sas-home', home)
    assert result.returncode == 0, result.stderr
    _, paths = collected_paths(output)
    for path, rule in sources.items():
        assert paths[str(path)]['rule'] == rule
        assert paths[str(path)]['status'] == 'completed'
    assert str(library) not in paths
    with (ROOT / 'collectors/sas94/file_catalog.tsv').open() as stream:
        rules = list(csv.DictReader(stream, delimiter='\t'))
    assert not {rule['mode'] for rule in rules} & {'log', 'certificate'}

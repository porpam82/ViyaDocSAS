"""Literal inventory evidence: host separation and no invented log filenames."""
from app.platforms.sas94.evidence import _blank_bundle, _Output, _finish, consolidate
from app.platforms.sas94.log_locations import LogData, parse_log_path_inventory
from app.platforms.sas94.report import Resolver
from tests.test_sas94_key_configuration import sample


def inventory(text, host='node-a'):
    bundle = _blank_bundle('Example', 'TEST')
    source = {'id': 'inventory-' + host, 'path': '/evidence/' + host + '.txt',
              'relative_path': host + '.txt', 'source_group': host, 'sha256': 'a' * 64,
              'parser': 'log_path_inventory', 'status': 'parsed'}
    bundle['sources'].append(source)
    parse_log_path_inventory(text.encode(), _Output(bundle, source, host))
    _finish(bundle)
    return bundle


def model(text, host='node-a'):
    bundle = consolidate([sample(kind='web_server'), inventory(text, host)])
    return LogData(Resolver(bundle, {}))


def test_exact_local_directory_fills_missing_apache_location():
    m = model('/custom/node-a/Metadata/logs\n')
    row, = [r for r in m.rows('node-a') if r['product'] == 'SAS Web Server Configuration']
    assert row['path']['value'] == '/custom/node-a/Metadata/logs'
    assert not row['path']['highlight'] and not row['path']['existence_verified']
    assert row['path']['sources'][0]['line'] == 1
    assert not any(name in row['path']['value'] for name in ['access_log', 'error_log'])


def test_remote_or_similarly_named_directories_do_not_fill_local_location():
    for m in [model('/custom/node-a/Metadata/logs\n', 'node-b'),
              model('/custom/node-a/MetadataOther/logs\n')]:
        assert not any(r['path'].get('value') for r in m.rows('node-a')
                       if r['product'] == 'SAS Web Server Configuration')


def test_inventory_deduplicates_wars_keeps_custom_instances_and_source_lines():
    b = inventory('/site/Web/WebAppServer/Payments/sas_webapps/custom.war/WEB-INF/web.xml\n'
                  '/site/Web/WebAppServer/Payments/sas_webapps/custom.war/META-INF/context.xml\n'
                  '/site/Web/WebAppServer/SASServer14_2/sas_webapps/another.war\n')
    rows = b['inventories']['web_application_inventory']
    assert [(r['instance'], r['application']) for r in rows] == [
        ('Payments', 'custom.war'), ('SASServer14_2', 'another.war')]
    assert [r['source']['line'] for r in rows] == [1, 3]
    assert all(not r['running_verified'] for r in rows)


def test_unresolved_traversal_and_git_paths_are_not_log_evidence():
    b = inventory('/site/../logs\n/site/$LEVEL/logs\n/site/.git/logs\n')
    assert not b['inventories'].get('configuration_file_references')

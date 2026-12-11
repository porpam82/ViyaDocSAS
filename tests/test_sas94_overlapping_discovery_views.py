"""Share filesystem work, preserving every independently eligible catalog view."""
import json

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run


@pytest.mark.parametrize('reverse', [False, True])
def test_nested_views_keep_union_and_specific_parser_rule_in_both_orders(tmp_path, reverse):
    outer = tmp_path / 'Custom Level'
    nested = outer / 'Web/WebServer/conf'
    httpd = put(nested, 'httpd.conf', 'Listen 8443\n')
    properties = put(nested, 'service.properties', 'hostname=custom.fixture.invalid\n')
    response = put(outer, 'SDW_ConfigFinal.response', 'CONFIGURATION_LEVEL=Lev9\n')
    roots = [outer, nested]
    if reverse: roots.reverse()
    args = ['--offline', '--config-root', outer]
    for path in roots: args += ['--additional', path]
    result, output = run(tmp_path, *args)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {r['path']: r for r in records(directory / 'evidence/files.jsonl')}
    assert {str(httpd), str(properties), str(response)} <= inventory.keys()
    assert inventory[str(httpd)]['rule'] == 'additional_conf'
    assert inventory[str(properties)]['rule'] == 'additional_properties'
    assert inventory[str(response)]['rule'] == 'config_responses'
    portable = [f for path in directory.glob('collection/*/*.jsonl') for f in records(path)]
    parsed = {f['source']['file']: f['value']['mode'] for f in portable
              if f.get('key') == 'collection.file_parse' and 'file' in f.get('source', {})}
    assert parsed[str(httpd)] == 'httpd'
    assert parsed[str(properties)] == 'properties'
    assert parsed[str(response)] == 'response'
    assert any(f['key'] == 'sas.configuration' and f['source'].get('file') == str(httpd)
               and f['value'].get('key') == 'Listen' and f['value'].get('value') == '8443'
               for f in portable)
    events = records(directory / 'validation/events.jsonl')
    assert any(e['detail'].startswith('overlapping_directory_enumerations_reused=') and
               int(e['detail'].split('=')[1]) > 0 for e in events)


def test_additional_view_of_sas_home_preserves_custom_xml_not_in_home_catalog(tmp_path):
    home = tmp_path / 'SAS Home'
    custom = put(home, 'CustomConnector/runtime.xml', '<Server><Service><Connector port="8543"/></Service></Server>\n')
    registry = put(home, 'deploymntreg/registry.xml', '<Registry/>\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--additional', home)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {r['path']: r for r in records(directory / 'evidence/files.jsonl')}
    assert str(custom) in inventory and str(registry) in inventory
    portable = [f for path in directory.glob('collection/*/*.jsonl') for f in records(path)]
    assert any(f.get('source', {}).get('file') == str(custom) and f.get('key') == 'collection.file_parse'
               and f['value']['mode'] == 'xml' for f in portable)


def test_completed_deeper_root_covers_ancestor_depth_boundary_explicitly(tmp_path):
    outer = tmp_path / 'level'
    nested = outer / 'A/B/C'
    target = put(nested, 'sasv9.cfg', '-MEMSIZE 5G\n')
    result, output = run(tmp_path, '--offline', '--config-root', outer,
                         '--additional', nested, '--max-depth', '2')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    inventory = {r['path']: r for r in records(directory / 'evidence/files.jsonl')}
    assert inventory[str(target)]['status'] == 'completed'
    events = records(directory / 'validation/events.jsonl')
    assert any(e.get('source') == str(nested) and e.get('detail') == 'depth_boundary_covered_by_completed_directory_scan'
               and e['status'] == 'completed' for e in events)
    assert not any(e.get('source') == str(nested) and e.get('detail') == 'depth_limit' for e in events)


def test_generic_additional_conf_keeps_recognized_postgresql_syntax_and_sources(tmp_path):
    config = tmp_path / 'Custom Level'
    db = config / 'Custom Data Service/data'
    postgresql = put(db, 'postgresql.conf', "port=9432\nshared_buffers='512MB'\n")
    hba = put(db, 'pg_hba.conf', 'host all all 192.0.2.0/24 scram-sha-256\n')
    put(db, 'pg_ident.conf', 'sasmap osuser dbuser\n')
    result, output = run(tmp_path, '--offline', '--config-root', config, '--additional', db)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    inventory = {r['path']: r for r in records(directory / 'evidence/files.jsonl')}
    assert inventory[str(postgresql)]['rule'] == 'additional_conf'
    portable = [f for path in directory.glob('collection/*/*.jsonl') for f in records(path)]
    assert any(f['key'] == 'sas.configuration' and f['source'].get('file') == str(postgresql)
               and f['value'].get('key') == 'shared_buffers' and f['value'].get('value') == '512MB'
               for f in portable)
    assert any(f['key'] == 'security.authentication' and f['source'].get('file') == str(hba)
               and f['value'].get('auth_method') == 'scram-sha-256' for f in portable)

"""Synthetic section 4.1.6 contract: values are destinations, not diagnostics."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import _adapt_collection, consolidate
from app.platforms.sas94.log_locations import LogData, render, report_location
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_key_configuration import sample


ROOT = '/srv/analytics/Lev7/Finance/WorkspaceServer'
HOST = 'node-a'


def fact(key, value, path, *, host=HOST):
    return {'key': key, 'value': value, 'host': host, 'status': 'confirmed',
            'evidence_class': 'file_configuration',
            'source': {'file': path, 'sha256': 'c' * 64, 'line': 3}}


def destination(value, path=None, appender='File', property='FileNamePattern'):
    return fact('sas.log_locations', {'path': value, 'property': property,
                'appender': appender, 'record_type': 'configured_file'}, path or ROOT + '/logconfig.xml')


def setting(key, value, path=None, host=HOST):
    return fact('sas.configuration', {'key': key, 'value': value}, path or ROOT + '/sasv9.cfg', host=host)


def model(facts, *, kind='workspace_server', root=ROOT, contexts=True):
    def component(kind, root):
        marker = root + '/sasv9.cfg'
        item = fact('sas.components', {'type': kind, 'locality': 'local',
            'identification_status': 'identified', 'paths': {'root': root},
            'files': [{'path': marker, 'kind': 'file', 'lifecycle': 'runtime', 'sha256': 'c' * 64}]}, marker)
        item['evidence_class'] = 'component_discovery'
        return item
    components = [component(kind, root)]
    if contexts:
        components.append(component('application_context', ROOT.rsplit('/', 1)[0]))
    imported = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example',
        'environment': 'TEST', 'hostname': HOST, 'collection_id': 'synthetic-log-contract',
        'facts': [*components, *facts]}, {'path': 'synthetic.json', 'sha256': 'd' * 64})
    return LogData(Resolver(consolidate([sample(all_in_one=False), imported]), {}))


@pytest.mark.parametrize('value', [
    '/site/logs', '/site/logs/server.log',
    '/site/logs/Scheduling_#Y.#m.#d_#H.#M.#s_#v_node.log',
    '/site/logs/arm_%S{username}_%d{yyyy-MM-dd_HH.mm.ss}_%S{hostname}_%S{pid}.log',
    '/site/logs/server_${HOSTNAME}.log',
])
def test_absolute_locations_and_dynamic_filename_patterns(value):
    assert report_location(value)
    rows = model([destination(value)]).report_rows(HOST)
    assert [row['path']['value'] for row in rows] == [value]
    assert not rows[0]['path']['highlight']


@pytest.mark.parametrize('value', [
    'server_%d.log', '../logs/server.log', '${LOG_DIR}/server.log',
    '/site/${LOG_DIR}/server.log', '/site/%S{username}/server.log',
    '@config.lev.appservercontext.dir@/WorkspaceServer/PerfLogs/session.log',
    'ARM instrumentation — configured appender ARM; runtime not verified',
    '/site/logs (observed files only; active logging not verified)',
    '/site/config/logconfig.xml', '/site/config/logconfig.trace.xml',
    '/site/config/log4j.xml', '/site/logs; configuration: /site/config.xml',
])
def test_negative_location_column_values_are_rejected(value):
    assert not report_location(value)


def test_omitted_values_remain_in_structured_diagnostics():
    m = model([destination('filename_%d.log')])
    included, omitted = m.report_projection(HOST)
    assert included == []
    original = next(row for row in omitted if row['row']['path'].get('value') == 'filename_%d.log')
    assert original['reason'] == 'unresolved_directory_or_invalid_location'
    assert original['row']['evidence'] and original['answer_key']
    assert m.mapping()['hosts'][0]['omitted_rows'] == omitted


def test_same_component_explicit_variable_resolves_and_retains_source():
    m = model([destination('${LOGROOT}/session_%d.log'), setting('LOGROOT', '/site/logs')])
    row, = m.report_rows(HOST)
    assert row['path']['value'] == '/site/logs/session_%d.log'
    assert len(row['path']['sources']) == 2
    assert row['path']['original_record']['value'] == '${LOGROOT}/session_%d.log'
    assert not row['path']['highlight']


def test_identified_application_context_resolves_without_default_context_name():
    value = '@config.lev.appservercontext.dir@/WorkspaceServer/PerfLogs/arm_%S{pid}.log'
    row, = model([destination(value)]).report_rows(HOST)
    assert row['path']['value'] == ROOT + '/PerfLogs/arm_%S{pid}.log'
    assert any(source['path'] == ROOT.rsplit('/', 1)[0] + '/sasv9.cfg' for source in row['path']['sources'])


def test_workspace_template_is_not_bound_to_scheduling_or_other_context():
    root = '/srv/analytics/Lev7/SchedulingServer'
    value = '@config.lev.appservercontext.dir@/WorkspaceServer/PerfLogs/arm_%S{pid}.log'
    m = model([destination(value, root + '/logconfig.apm.xml')],
              kind='scheduling_server', root=root)
    assert not m.report_rows(HOST)
    omitted = m.report_projection(HOST)[1]
    assert any(row['reason'] == 'unselected_logging_configuration' for row in omitted)
    assert m.records[0]['path'] == value


@pytest.mark.parametrize('extra', [
    [setting('LOGROOT', '/wrong/logs', host='node-b')],
    [setting('LOGROOT', '/wrong/logs', path='/other/WorkspaceServer/sasv9.cfg')],
    [setting('LOGROOT', '/first/logs'), setting('LOGROOT', '/second/logs')],
])
def test_foreign_or_conflicting_variables_never_fill_the_directory(extra):
    assert not model([destination('${LOGROOT}/session.log'), *extra]).report_rows(HOST)


def test_relative_postgresql_filename_uses_its_explicit_absolute_log_directory():
    root = '/srv/analytics/data'
    m = model([setting('log_filename', 'postgresql-%Y-%m-%d.log', root + '/postgresql.conf'),
               setting('log_directory', '/site/postgres/logs', root + '/postgresql.conf')],
              kind='postgresql_data_server', root=root, contexts=False)
    values = {row['path']['value'] for row in m.report_rows(HOST)}
    assert '/site/postgres/logs/postgresql-%Y-%m-%d.log' in values
    assert '/site/postgres/logs' not in values


def test_relative_path_has_no_source_directory_fallback():
    m = model([destination('Logs/session.log')])
    assert not m.report_rows(HOST)


def test_alternative_logging_file_requires_explicit_selection():
    m = model([destination('/site/default.log'),
               destination('/site/trace.log', ROOT + '/logconfig.trace.xml')])
    assert [row['path']['value'] for row in m.report_rows(HOST)] == ['/site/default.log']
    selected = model([destination('/site/default.log'),
        destination('/site/trace.log', ROOT + '/logconfig.trace.xml'),
        setting('logconfigloc', ROOT + '/logconfig.trace.xml')])
    row, = selected.report_rows(HOST)
    assert row['path']['value'] == '/site/trace.log'
    assert row['path']['active_logging_verified'] is False


@pytest.mark.parametrize('selections', [
    ['${UNRESOLVED}/logconfig.xml'],
    [ROOT + '/logconfig.xml', ROOT + '/logconfig.trace.xml'],
    [ROOT + '/logconfig.xml', '${UNRESOLVED}/logconfig.xml'],
])
def test_unresolved_or_conflicting_selection_cannot_fall_back_to_default(selections):
    m = model([destination('/site/default.log'),
               *[setting('logconfigloc', value) for value in selections]])
    assert not m.report_rows(HOST)


def test_multiple_appenders_deduplicate_destination_and_preserve_evidence():
    m = model([destination('/site/logs/session.log', appender='First'),
               destination('/site/logs/session.log', appender='Second')])
    row, = m.report_rows(HOST)
    assert row['path']['value'] == '/site/logs/session.log'
    assert len(row['evidence']) == 2
    assert {e['appender'] for e in row['evidence']} == {'First', 'Second'}


def test_non_file_routes_stay_internal_and_real_docx_contains_clean_values(tmp_path):
    path = ROOT + '/logconfig.xml'
    nonfile = fact('sas.logging.appenders', {'record_type': 'non_file_appender',
        'appender': 'ARM', 'class': 'ARMAppender', 'destination_kind': 'arm',
        'parameters': {'AppName': 'WorkspaceServer'}, 'reference_count': 1}, path)
    reference = fact('sas.logging.references', {'record_type': 'appender_reference',
        'owner_type': 'logger', 'owner': 'Perf', 'target_appender': 'ARM'}, path)
    m = model([destination('/site/logs/session_%d.log'), nonfile, reference,
               destination('unresolved.log', appender='Relative')])
    before = deepcopy(m.r.bundle)
    assert any(row.get('non_file_destination') for row in m.rows(HOST))
    nodes, _, projected = render(m, HOST)
    assert len(projected) == 1
    assert 'configured appender' not in text_of(nodes[-1])
    assert m.r.bundle == before
    output = tmp_path / 'clean.docx'
    generate_report(m.r.bundle, output)
    with ZipFile(output) as package:
        assert package.testzip() is None
        document = etree.fromstring(package.read('word/document.xml'))
    tables = [table for table in document.findall('.//w:tbl', NS)
              if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)]
              == ['SAS Product', 'Log File Location']]
    assert len(tables) == 1
    data = [[text_of(cell) for cell in row.findall('w:tc', NS)] for row in tables[0].findall('w:tr', NS)[1:]]
    assert data == [['SAS Workspace Server', '/site/logs/session_%d.log']]
    assert not tables[0].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)


def test_log_projection_groups_instances_and_preserves_a_separate_console_log():
    from app.platforms.sas94.log_locations import WEB_APPLICATION_LOG_PROPERTY
    from tests.test_sas94_observed_log_directories import inventory
    data = model([destination(ROOT+'/Logs/server_%d.log'), inventory(ROOT+'/Logs/server_console.log')])
    paths = {r['path']['value'] for r in data.report_rows(HOST)}
    assert ROOT+'/Logs/server_console.log' in paths
    assert ROOT+'/Logs' not in paths
    def app(product, instance, prop):
        path = '/opt/Web/Logs/'+instance
        owner = '/opt/Web/WebAppServer/'+instance
        return {'product':product, 'component_id':owner, 'instance':instance,
                'property':prop, 'path':{'value':path, 'status':'confirmed'},
                'evidence':[{'source':{'path':owner+'/setenv.sh'}, 'status':'confirmed'}]}
    prop = 'war_inventory_application_directory'
    rows = [app('Z','SASServer2_1',prop),app('A','SASServer11_1',prop),
            app('B','SASServer2_1',prop),app('unknown.war','SASServer2_1',prop),
            app('SAS Web Application Server','SASServer2_1',WEB_APPLICATION_LOG_PROPERTY)]
    result, omitted = data.report_projection(HOST,rows=rows)
    assert [r['product'] for r in result] == ['B','Z','A']
    assert {r['reason'] for r in omitted} == {'unmapped_deployment_artifact','shared_directory_covered_by_applications'}


def test_web_server_error_log_renders_parent_without_stale_filename():
    root = '/srv/analytics/Lev7/Web/WebServer'
    filename = root + '/logs/ftp_error.log'
    data = model([destination(filename, root + '/conf/httpd.conf', property='ErrorLog')],
                 kind='web_server', root=root, contexts=False)
    nodes, _, rows = render(data, HOST)
    row, = [r for r in rows if r['path'].get('configured_file') == filename]
    path = row['path']
    assert path['value'] == root + '/logs'
    table = nodes[-1]
    cell, = [r.findall('w:tc', NS)[1] for r in table.findall('w:tr', NS)[1:]
             if text_of(r.find('w:tc', NS)) == row['product']]
    assert text_of(cell) == root + '/logs'
    assert path['display_value'] == path['value']
    assert any(s['sha256'] == 'c' * 64 for s in path['sources'])


def test_historical_logging_configuration_cannot_establish_a_destination():
    data = model([destination('/out/current.log'),
                  destination('/out/expired.log',ROOT+'/archive/logconfig.xml')])
    assert [r['path']['value'] for r in data.report_rows(HOST)] == ['/out/current.log']

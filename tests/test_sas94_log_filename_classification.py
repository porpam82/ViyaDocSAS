"""Filename discovery must not turn log utility source files into destinations."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_log_destination_contract import destination, model, setting
from tests.test_sas94_observed_log_directories import inventory
from tests.test_sas94_discovery import write
from tests.test_sas94_shell_entry import package, run


ROOT = '/srv/analytics/Lev7/Applications/ResearchStudio'
PRODUCT = 'SAS Information Retrieval Studio for SAS'


def studio_model(facts):
    return model(facts, kind='information_retrieval_studio', root=ROOT, contexts=False)


@pytest.mark.parametrize('filename', ['replay_instruction_log.py', 'rotate_log.sh',
                                     'application.log.properties', 'helper.out.py'])
def test_legacy_filename_heuristic_is_retained_as_evidence_but_omitted_from_report(filename):
    data = studio_model([inventory(ROOT + '/bin/' + filename),
                         setting('txainfretsrv.log.dir', ROOT + '/logs', ROOT + '/configuration.properties')])
    rows, omitted = data.report_projection('node-a')
    assert [row['path']['value'] for row in rows] == [ROOT + '/logs']
    excluded = next(row for row in omitted if row['row']['path']['value'] == ROOT + '/bin')
    assert excluded['reason'] == 'ambiguous_inventory_filename'
    assert excluded['row']['inventory_members'][0]['path']['value'] == ROOT + '/bin/' + filename


def test_ambiguous_member_cannot_taint_a_directory_established_by_actual_log_names():
    data = studio_model([inventory(ROOT + '/bin/replay_instruction_log.py'),
                         inventory(ROOT + '/bin/console.out')])
    rows, omitted = data.report_projection('node-a')
    assert not rows
    assert any(item['reason'] == 'executable_directory_with_only_filename_inventory' for item in omitted)


@pytest.mark.parametrize('filename', ['console.out', 'server.log', 'request_log',
                                     'server.log.2.gz', 'request_log.2026-12-11'])
def test_genuine_log_inventory_in_executable_directory_is_preserved(filename):
    rows, omitted = studio_model([inventory(ROOT + '/bin/' + filename)]).report_projection('node-a')
    assert not rows
    assert any(item['row']['path']['value'] == ROOT + '/bin' for item in omitted)


def test_explicit_logging_destination_is_not_rejected_by_filename_heuristic():
    path = ROOT + '/bin/replay_instruction_log.py'
    row, = studio_model([destination(path, ROOT + '/logconfig.xml')]).report_rows('node-a')
    assert row['path']['value'] == path


def test_actual_generated_docx_contains_only_evidenced_studio_destinations(tmp_path):
    data = studio_model([inventory(ROOT + '/bin/replay_instruction_log.py'),
                         setting('txainfretsrv.log.dir', ROOT + '/logs', ROOT + '/configuration.properties')])
    document = tmp_path / 'log-destinations.docx'
    generate_report(data.r.bundle, document)
    with ZipFile(document) as archive:
        tree = etree.fromstring(archive.read('word/document.xml'))
    table = next(table for table in tree.findall('.//w:tbl', NS)
                 if [text_of(cell) for cell in table.find('w:tr', NS).findall('w:tc', NS)]
                 == ['SAS Product', 'Log File Location'])
    rows = [row.findall('w:tc', NS) for row in table.findall('w:tr', NS)[1:]]
    studio = [cells for cells in rows if text_of(cells[0]) == PRODUCT]
    assert [text_of(cells[1]) for cells in studio] == [ROOT + '/logs']
    assert not studio[0][1].findall('.//w:highlight', NS)


def test_collector_keeps_rotated_log_inventory_and_does_not_collect_log_utilities(tmp_path):
    config = tmp_path / 'config/Lev8'
    component = 'Applications/SASInformationRetrievalStudioforSAS'
    source = write(config, component + '/bin/replay_instruction_log.py', 'UNREAD_UTILITY_SOURCE_SENTINEL\n')
    names = ['server.log', 'console.out', 'request_log', 'server.log.2.gz', 'request_log.2026-12-11']
    for name in names:
        write(config, component + '/logs/' + name, 'UNREAD_OPERATIONAL_LOG_SENTINEL\n')
    result, output = run(tmp_path, '--config-root', config, '--skip-sas', '--offline')
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    locations = {fact['value'] for fact in bundle['facts'] if fact['key'] == 'sas.log_locations'
                 and isinstance(fact['value'], str)}
    assert str(source) not in locations
    assert {str(config / component / 'logs' / name) for name in names} <= locations
    for path in directory.rglob('*'):
        if path.is_file():
            assert b'UNREAD_OPERATIONAL_LOG_SENTINEL' not in path.read_bytes()
            assert b'UNREAD_UTILITY_SOURCE_SENTINEL' not in path.read_bytes()

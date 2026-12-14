"""Customer-facing service fields are independent of parser coverage gaps."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_startup_declarations import MAIN, RAW, DISPATCH, WEB, WHEN, model


def actions(values, *, purpose='declared_argument_case_labels', digest='b' * 64, host='node-a', line=3):
    return {'key': 'sas.service.actions', 'value': {'actions': values, 'scope': purpose},
            'host': host, 'status': 'confirmed', 'evidence_class': 'literal_source_not_executed',
            'source': {'file': WEB, 'sha256': digest, 'collected_utc': WHEN, 'line': line}}


def service_model(*facts):
    return model({MAIN: RAW + DISPATCH}, extra_facts=facts)


def service_row(data):
    return next(row for row in data.services('node-a') if row['script']['value'] == WEB)


def test_unrelated_source_flow_does_not_taint_verified_service_fields():
    row = service_row(service_model())
    assert row['type'].get('display_value', row['type']['value']) == 'SAS Web Server Configuration'
    for key in ('type', 'script', 'operands'):
        assert row[key]['status'] == 'confirmed'
        assert not row[key].get('highlight')
    assert row['script']['declared_conditions']
    assert row['script']['membership_established'] is True
    assert row['run_as']['value'] is None and row['depends_on']['value'] is None


def test_documented_public_operands_exclude_internal_dispatch_and_keep_custom_actions():
    data = service_model(
        actions(['start', 'stop', 'status', 'start2_tag', 'remotestart', 'rotate_logs']),
        actions(['start', 'stop', 'status', 'rotate_logs'], purpose='documented_public_usage', line=20))
    row = service_row(data)
    assert row['operands']['value'] == 'start, stop, status, rotate_logs'
    assert not row['operands'].get('highlight')
    assert row['operands']['mapping_basis'] == 'documented_public_usage'
    assert 'start2_tag' in row['operands']['declared_dispatch_actions']


def test_legacy_dispatch_without_usage_retains_only_known_management_actions():
    row = service_row(service_model(actions(['start', 'stop', 'status', 'start2_tag', 'unknown_helper'])))
    assert row['operands']['value'] == 'start, stop, status'
    assert row['operands']['complete'] is False
    assert 'unknown_helper' in row['operands']['declared_dispatch_actions']


@pytest.mark.parametrize('change', ['other_hash', 'other_host', 'conflicting_usage'])
def test_unsupported_usage_cannot_publish_custom_actions(change):
    usage = actions(['start', 'custom_action'], purpose='documented_public_usage')
    extra = []
    if change == 'other_hash': usage['source']['sha256'] = 'f' * 64
    elif change == 'other_host': usage['host'] = 'node-b'
    else: extra = [actions(['start', 'different_action'], purpose='documented_public_usage', line=30)]
    row = service_row(service_model(actions(['start', 'custom_action']), usage, *extra))
    assert row['operands']['value'] == 'start'


def test_absent_conditional_service_is_not_added_and_inventory_is_unchanged():
    data = model(files={})
    before = deepcopy(data.r.bundle)
    assert not any(row['script']['value'] for row in data.services('node-a'))
    assert data.r.bundle == before


def test_account_declaration_is_preserved_without_inventing_effective_identity():
    account = {'key': 'sas.service.account',
               'value': {'name': 'configured-user', 'variable': 'SERVERUSER',
                         'effective_child_identity_verified': False},
               'host': 'node-a', 'status': 'confirmed', 'evidence_class': 'literal_source_not_executed',
               'source': {'file': WEB, 'sha256': 'b' * 64, 'collected_utc': WHEN, 'line': 7}}
    row = service_row(service_model(account))
    assert row['run_as']['value'] == 'configured-user (script SERVERUSER)'
    assert row['run_as']['runtime_tested'] is False
    assert row['run_as']['configuration_declarations'][0]['value']['name'] == 'configured-user'
    assert row['depends_on']['value'] is None
    for change in ('host', 'sha256'):
        unrelated = deepcopy(account)
        if change == 'host': unrelated['host'] = 'node-b'
        else: unrelated['source']['sha256'] = 'f' * 64
        assert not service_row(service_model(unrelated))['run_as'].get('configuration_declarations')


def test_documented_delegated_usage_is_supported_without_invented_case_branches():
    row = service_row(service_model(actions(['start', 'stop', 'rotate_logs'], purpose='documented_public_usage')))
    assert row['operands']['value'] == 'start, stop, rotate_logs'
    assert row['operands']['declared_dispatch_actions'] == []


def test_single_unconfirmed_account_highlights_only_that_word_field(tmp_path):
    from tests.test_sas94_service_details import manual
    data = service_model(
        actions(['start', 'stop', 'status']),
        manual('report.run_as_from_installer', 'yes'),
        {'key': 'sas.installer_account', 'value': 'proposed-user', 'host': 'node-a',
         'status': 'confirmed', 'evidence_class': 'installation_registry',
         'source': {'file': '/synthetic/registry.xml', 'line': 7}})
    output = tmp_path / 'one-pending-service-field.docx'
    generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    row = next(r for r in document.findall('.//w:tr', NS)
               if [text_of(c).strip() for c in r.findall('w:tc', NS)][1:2] == [WEB])
    cells = row.findall('w:tc', NS)
    assert [bool(c.findall('.//w:highlight', NS)) for c in cells] == [False, False, False, True, False]
    assert text_of(cells[3]).strip() == 'proposed-user'


def test_actual_service_table_has_clean_text_and_field_level_highlighting(tmp_path):
    data = service_model(actions(['start', 'stop', 'status', 'start2_tag']))
    output = tmp_path / 'services.docx'
    generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    table = next(t for t in document.findall('.//w:tbl', NS)
                 if [text_of(c).strip() for c in t.findall('w:tr', NS)[0].findall('w:tc', NS)]
                 == ['Service Type', 'Script Location', 'Operands', 'Run As', 'Depends On'])
    row = next(r for r in table.findall('w:tr', NS)[1:] if WEB in text_of(r))
    cells = row.findall('w:tc', NS)
    assert [text_of(c).strip() for c in cells] == [
        'SAS Web Server', WEB, 'start, stop, status', '', '']
    for cell in cells[:3]:
        assert not cell.findall('.//w:highlight', NS)
    assert not any(term in text_of(table) for term in
                   ('flow unresolved', 'External:', 'level_env.sh', 'start2_tag', 'sas.servers:'))
    _, mapping = render('services', data, 'node-a')
    assert tuple(mapping['layout']['column_percentages'].values()) == (21, 32, 15, 11, 21)

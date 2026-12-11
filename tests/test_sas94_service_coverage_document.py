"""An incomplete service inventory must remain visible in the delivered DOCX."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_service_quality import service_model, actions, WEB
from tests.test_sas94_document_validation import mutate, rejected, validate, remove_highlight


NOTICE = 'Service inventory completeness requires confirmation.'


def service_table(root):
    return next(table for table in root.findall('.//w:tbl', NS)
                if text_of(table.find('w:tr/w:tc', NS)) == 'Service Type')


def test_partial_service_list_has_a_notice_instead_of_an_empty_row():
    nodes, mapping = render('services', service_model(), 'node-a')
    table = next(node for node in nodes if node.tag.endswith('tbl'))
    rows = table.findall('w:tr', NS)[1:]
    assert len(rows) == 1
    assert WEB in text_of(rows[0])
    assert text_of(nodes[-2]) == NOTICE
    assert nodes[-2].findall('.//w:highlight[@w:val="yellow"]', NS)
    assert mapping['inventory_coverage']['coverage_status'] == 'partial'
    assert len(mapping['cells']) == 5
    assert mapping['omitted_empty_rows'] == 1


def test_no_services_has_a_header_and_visible_notice_without_empty_data_rows():
    data = service_model()
    data.services = lambda host: []
    nodes, mapping = render('services', data, 'node-a')
    table = next(node for node in nodes if node.tag.endswith('tbl'))
    assert len(table.findall('w:tr', NS)) == 1
    assert text_of(nodes[-2]) == NOTICE
    assert mapping['inventory_coverage']['coverage_status'] == 'partial'


def test_complete_membership_does_not_gain_a_warning_for_missing_individual_fields():
    data = service_model()
    row = next(row for row in data.services('node-a') if row['script']['value'] == WEB)
    data.issues.clear()
    data.services = lambda host: [row]
    nodes, mapping = render('services', data, 'node-a')
    assert not text_of(nodes[-2])
    assert not nodes[-2].findall('.//w:highlight', NS)
    assert mapping['inventory_coverage']['coverage_status'] == 'recorded'
    table = next(node for node in nodes if node.tag.endswith('tbl'))
    cells = table.findall('w:tr', NS)[1].findall('w:tc', NS)
    assert [text_of(cell) for cell in cells[3:]] == ['', '']


def test_legacy_manual_answer_on_coverage_placeholder_is_preserved():
    data = service_model()
    rows = data.services('node-a')
    index = next(index for index, row in enumerate(rows) if not any(cell['value'] for cell in row.values()))
    data.r.manual['servers[node-a].services.item.service_type@row:' + str(index)] = 'Customer Service'
    nodes, mapping = render('services', data, 'node-a')
    assert any(cell['value'] == 'Customer Service' for cell in mapping['cells'])
    assert text_of(nodes[-2]) == NOTICE


def empty_manual_service_answers(data):
    from app.platforms.sas94.web_editing import row_schema
    schema=row_schema(data.r.bundle,'services','node-a')
    return {column['field']+'@row:manual-'+'b'*32:
            {'value':'','note':'Row created for completion'} for column in schema['columns']}


def test_explicit_empty_manual_service_row_remains_visible_and_editable():
    from app.platform_service import field_groups
    data=service_model()
    answers=empty_manual_service_answers(data)
    data.r.manual.update(answers)
    nodes,mapping=render('services',data,'node-a')
    table=next(node for node in nodes if node.tag.endswith('tbl'))
    rows=table.findall('w:tr',NS)[1:]
    assert len(rows)==2 and WEB in text_of(rows[0])
    cells=rows[1].findall('w:tc',NS)
    assert [text_of(cell) for cell in cells]==['To be confirmed','','','','']
    assert [bool(cell.findall('.//w:highlight',NS)) for cell in cells]==[True,False,False,False,False]
    manual=[record for record in mapping['cells'] if record.get('manual_row_id')]
    assert len(manual)==5 and {record['answer_key'] for record in manual}==set(answers)
    assert all(record['status']=='not_found' and record['value'] is None for record in manual)
    groups,records,_=field_groups({'platform':'sas94','answers':answers,
        'extracted':{**data.r.bundle,'_web_coverage':{'fields':manual}}})
    assert set(answers)<=set(records)
    descriptors={item['field']['key']:item['field'] for items in groups.values() for item in items}
    assert all(descriptors[key]['readonly'] is False for key in answers)
    assert text_of(nodes[-2])==NOTICE


def test_actual_docx_preserves_pending_manual_service_and_later_completion(tmp_path):
    data=service_model(actions(['start','stop','status']))
    bundle_before=deepcopy(data.r.bundle)
    answers=empty_manual_service_answers(data)
    pending=tmp_path/'pending-service.docx'
    rendered=generate_report(data.r.bundle,pending,manual_answers=answers)
    audit=validate(pending,rendered)
    assert audit['download_allowed'] and audit['publication_status']=='valid_draft'
    with ZipFile(pending) as archive:
        root=etree.fromstring(archive.read('word/document.xml'))
    rows=service_table(root).findall('w:tr',NS)[1:]
    assert len(rows)==2 and all(text_of(row).strip() for row in rows)
    cells=rows[-1].findall('w:tc',NS)
    assert [text_of(cell) for cell in cells]==['To be confirmed','','','','']
    assert [bool(cell.findall('.//w:highlight',NS)) for cell in cells]==[True,False,False,False,False]
    manual=[record for record in rendered['coverage']['fields'] if record.get('manual_row_id')]
    assert len(manual)==5 and {record['answer_key'] for record in manual}==set(answers)
    for key in answers:
        if '.service_type@row:' in key:answers[key]['value']='Operator documented service'
        if '.script_location@row:' in key:answers[key]['value']='/synthetic/service/control.sh'
    completed=tmp_path/'completed-service.docx'
    completed_rendered=generate_report(data.r.bundle,completed,manual_answers=answers)
    assert validate(completed,completed_rendered)['download_allowed']
    with ZipFile(completed) as archive:
        root=etree.fromstring(archive.read('word/document.xml'))
    cells=service_table(root).findall('w:tr',NS)[-1].findall('w:tc',NS)
    assert [text_of(cell) for cell in cells]==[
        'Operator documented service','/synthetic/service/control.sh','','','']
    assert not any(cell.findall('.//w:highlight',NS) for cell in cells)
    assert data.r.bundle==bundle_before


@pytest.fixture(scope='module')
def delivered(tmp_path_factory):
    path = tmp_path_factory.mktemp('service-coverage') / 'report.docx'
    data = service_model(actions(['start', 'stop', 'status']))
    rendered = generate_report(data.r.bundle, path)
    return path, rendered


def test_actual_docx_is_a_valid_explicit_draft_with_clean_service_cells(delivered):
    path, rendered = delivered
    audit = validate(path, rendered)
    assert audit['download_allowed'] and audit['publication_status'] == 'valid_draft'
    with ZipFile(path) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    table = service_table(root)
    assert text_of(table.getprevious()) == NOTICE
    assert all(text_of(row).strip() for row in table.findall('w:tr', NS)[1:])
    row = next(row for row in table.findall('w:tr', NS)[1:] if WEB in text_of(row))
    assert not row.findall('.//w:highlight', NS)
    assert 'SERVICE_INVENTORY_COVERAGE_UNVERIFIED' in {item['code'] for item in audit['findings']}


@pytest.mark.parametrize('change,code', [
    ('blank_row', 'EMPTY_SERVICE_ROW'),
    ('remove_notice', 'SERVICE_COVERAGE_NOTICE_MISMATCH'),
    ('remove_highlight', 'EVIDENCE_HIGHLIGHT_MISMATCH'),
    ('move_notice', 'SERVICE_COVERAGE_NOTICE_MISMATCH'),
])
def test_publication_gate_rejects_hidden_or_displaced_service_gap(delivered, tmp_path, change, code):
    path, rendered = delivered
    def alter(root, _parts):
        table = service_table(root)
        paragraph = table.getprevious()
        if change == 'blank_row':
            row = deepcopy(table.findall('w:tr', NS)[1])
            for node in row.findall('.//w:t', NS):
                node.text = ''
            table.append(row)
        elif change == 'remove_highlight':
            remove_highlight(paragraph)
        else:
            if change == 'move_notice':
                table.getparent().append(deepcopy(paragraph))
            for node in paragraph.findall('.//w:t', NS):
                node.text = ''
    rejected(mutate(tmp_path, path, alter), rendered, code)


def test_missing_coverage_mapping_cannot_silently_certify_a_partial_list(delivered):
    path, rendered = delivered
    changed = deepcopy(rendered)
    changed['coverage']['fields'] = [field for field in changed['coverage']['fields']
        if field.get('normalized_field') != 'servers[].services.inventory_coverage']
    rejected(path, changed, 'SERVICE_COVERAGE_PROVENANCE_MISSING')


@pytest.mark.parametrize('change',['wrong_host','missing_host','field','source_field'])
def test_coverage_evidence_must_belong_to_the_host_in_the_actual_service_heading(delivered,change):
    path,rendered=delivered
    changed=deepcopy(rendered)
    record=next(field for field in changed['coverage']['fields']
                if field.get('normalized_field')=='servers[].services.inventory_coverage')
    if change=='missing_host':
        record.pop('host')
    elif change=='wrong_host':
        record['host']='different-node'
    else:
        record[change]='servers[different-node].services.inventory_coverage'
    rejected(path,changed,'SERVICE_COVERAGE_HOST_MISMATCH')


def test_computed_coverage_remains_evidence_without_an_ineffective_edit_prompt(delivered):
    from app.platform_service import fields_and_records
    from app.platforms.sas94.cli import _unresolved_fields
    _, rendered = delivered
    coverage=rendered['coverage']
    assessment=next(row for row in coverage['fields']
                    if row.get('normalized_field')=='servers[].services.inventory_coverage')
    assert assessment['editable'] is False
    assert assessment['review_prompt'] is False
    extracted={**service_model().r.bundle,'_web_coverage':coverage}
    fields,records=fields_and_records({'platform':'sas94','extracted':extracted,'answers':{}})
    assert assessment['field'] not in records
    assert assessment not in _unresolved_fields(coverage)
    # Unknown fields on actual service rows retain their normal review interface.
    assert any('services.item.run_as' in key for key in records)

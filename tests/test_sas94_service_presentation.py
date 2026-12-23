"""Service-specific names and row pagination preserve evidence and edit keys."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.integrity import validate_docx_integrity
from app.documents.text_ranges import text_of
from app.platforms.sas94.product_names import canonical_name, normalize_service_record
from app.platforms.sas94.remaining_sections import render, service_pagination
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_service_coverage_document import service_table
from tests.test_sas94_service_quality import service_model, WEB


@pytest.mark.parametrize('original,expected', [
    ('SAS Web Server Configuration','SAS Web Server'),
    ('SAS Environment Manager Configuration','SAS Environment Manager Server'),
    ('SAS Environment Manager Agent Configuration','SAS Environment Manager Agent'),
])
def test_service_names_preserve_product_inventory_and_field_evidence(original,expected):
    record={'value':original,'status':'confirmed','sources':[{'path':'/synthetic/control.sh'}],
            'highlight':False,'answer_key':'existing-identity'}
    before=deepcopy(record)
    result=normalize_service_record(record)
    assert result['display_value']==expected and result['value']==original
    assert record==before and canonical_name(original)==original
    for key in ('sources','status','highlight','answer_key'):
        assert result[key]==record[key]
    assert result['naming_audit'][0]['rule']=='service_context_exact_alias'


def test_unknown_and_explicit_custom_service_names_remain_literal():
    for record in ({'value':'Custom HTTP Service'},
                   {'value':'SAS Web Server Configuration','display_value':'Customer Gateway'}):
        assert normalize_service_record(record)==record


def test_service_name_projection_preserves_existing_manual_answer_key():
    data=service_model()
    _,mapping=render('services',data,'node-a')
    field=next(item for item in mapping['cells'] if item['field'].endswith('.service_type'))
    assert field['value']=='SAS Web Server Configuration'
    assert field['display_value']=='SAS Web Server'
    data.r.manual[field['answer_key']]='Custom Gateway'
    nodes,updated=render('services',data,'node-a')
    assert any(item['answer_key']==field['answer_key'] and item['value']=='Custom Gateway'
               for item in updated['cells'])
    assert 'Custom Gateway' in ''.join(text_of(node) for node in nodes)


@pytest.mark.parametrize('captured,expected', [
    ('SAS Web Application Server: SASServer11_1', 'SAS Web Application Server SASServer11'),
    ('SAS Web Application Server: SASServer2_1', 'SAS Web Application Server SASServer2'),
    ('SAS Web Application Server: SASServer12_2', 'SAS Web Application Server SASServer12_2'),
])
def test_web_application_server_instance_names_use_report_form(captured, expected):
    data = service_model()
    source = next(row for row in data.services('node-a') if row['script']['value'] == WEB)
    source['type']['value'] = captured
    data.services = lambda host: [deepcopy(source)]
    _, mapping = render('services', data, 'node-a')
    field = next(item for item in mapping['cells'] if item['field'].endswith('.service_type'))
    assert field['value'] == captured
    assert field['display_value'] == expected


@pytest.mark.parametrize('count',[0,1,100])
def test_all_service_rows_keep_geometry_and_ordered_pagination_properties(count):
    data=service_model()
    source=next(row for row in data.services('node-a') if row['script']['value']==WEB)
    data.services=lambda host:[deepcopy(source) for _ in range(count)]
    nodes,mapping=render('services',data,'node-a')
    table=next(node for node in nodes if node.tag.endswith('tbl'))
    rows=table.findall('w:tr',NS)
    assert len(rows)==count+1 and mapping['layout']['repeat_header']
    assert all(row.find('w:trPr/w:cantSplit',NS) is not None for row in rows)
    assert rows[0].find('w:trPr/w:tblHeader',NS) is not None
    assert not table.findall('w:tr/w:trPr/w:cantSplit[@w:val]',NS)
    assert not table.findall('w:tr/w:trPr/w:tblHeader[@w:val]',NS)
    assert not any(row.find('w:trPr/w:tblHeader',NS) is not None for row in rows[1:])
    before=etree.tostring(table)
    service_pagination(table)
    assert etree.tostring(table)==before
    assert len(table.findall('w:tblGrid/w:gridCol',NS))==5


def test_untouched_generated_docx_has_service_name_and_pagination(tmp_path):
    output=tmp_path/'service-presentation.docx'
    generate_report(service_model().r.bundle,output)
    validate_docx_integrity(output)
    with ZipFile(output) as package:
        root=etree.fromstring(package.read('word/document.xml'))
    table=service_table(root)
    row=next(row for row in table.findall('w:tr',NS) if WEB in text_of(row))
    assert text_of(row.find('w:tc',NS))=='SAS Web Server'
    assert row.find('w:trPr/w:cantSplit',NS) is not None
    assert table.find('w:tr/w:trPr/w:tblHeader',NS) is not None
    assert not row.find('w:tc',NS).findall('.//w:highlight',NS)


def test_publication_gate_rejects_configuration_component_as_service_name(tmp_path):
    from app.documents.text_ranges import replace_range
    from tests.test_sas94_document_validation import mutate, validate
    output=tmp_path/'canonical-service.docx'
    rendered=generate_report(service_model().r.bundle,output)
    assert validate(output,rendered)['download_allowed']
    def alter(root,_parts):
        row=next(row for row in service_table(root).findall('w:tr',NS) if WEB in text_of(row))
        cell=row.find('w:tc',NS)
        replace_range(cell,0,len(text_of(cell)),'SAS Web Server Configuration')
    bad=mutate(tmp_path,output,alter,name='regressed-name.docx')
    audit=validate(bad,rendered,raise_on_error=False)
    assert not audit['download_allowed']
    assert 'PRODUCT_NAME_NOT_CANONICAL' in {item['code'] for item in audit['findings']}


@pytest.mark.parametrize('mutation',['disabled_flag','header_on_data','row_height','foreign_table'])
def test_format_audit_admits_only_service_row_pagination(mutation):
    from app.platforms.sas94.report import _format_audit
    data=service_model()
    nodes,_=render('services',data,'node-a')
    original=next(node for node in nodes if node.tag.endswith('tbl'))
    before=deepcopy(original)
    for props in before.findall('w:tr/w:trPr',NS):
        for child in list(props):
            if etree.QName(child).localname in {'cantSplit','tblHeader'}:
                props.remove(child)
    assert _format_audit([before],[original])['status']=='passed'
    changed=deepcopy(original)
    row=changed.findall('w:tr',NS)[1]
    props=row.find('w:trPr',NS)
    if mutation=='disabled_flag':props.find('w:cantSplit',NS).set('{'+NS['w']+'}val','0')
    elif mutation=='header_on_data':etree.SubElement(props,'{'+NS['w']+'}tblHeader')
    elif mutation=='row_height':etree.SubElement(props,'{'+NS['w']+'}trHeight').set('{'+NS['w']+'}val','9999')
    else:
        from app.documents.text_ranges import replace_range
        for table in (before,changed):
            cell=table.find('w:tr/w:tc',NS)
            replace_range(cell,0,len(text_of(cell)),'Foreign Header')
    with pytest.raises(ValueError,match='formatting differs'):
        _format_audit([before],[changed])

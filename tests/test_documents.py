from app.platforms.viya4.product_table import template_tables
from io import BytesIO
from zipfile import ZipFile

import pytest
from lxml import etree
from openpyxl import load_workbook

from app.platforms.viya4.collector import extract
from app.config import TEMPLATE_PATH
from app.platforms.viya4.report import generate, NS, text_of
from app.platforms.viya4.questionnaire import export_workbook, import_workbook


def test_docx_keeps_layout_parts_and_replaces_examples(package,tmp_path):
    data=extract(package())
    output=tmp_path/'report.docx'
    assert generate(data,{'customer.name':{'value':'Example Customer'}},output)>0
    with ZipFile(TEMPLATE_PATH) as original, ZipFile(output) as generated:
        for path in original.namelist():
            if path.startswith(('word/header','word/footer','word/media/')):
                assert generated.read(path)==original.read(path)
        root=etree.fromstring(generated.read('word/document.xml'))
        before=etree.fromstring(original.read('word/document.xml'))
        assert len(root.findall('.//w:sectPr',NS))==len(before.findall('.//w:sectPr',NS))
        assert len(root.findall('.//w:txbxContent',NS))==len(before.findall('.//w:txbxContent',NS))
        tables=template_tables(root)
        assert len(tables)==15
        assert 'viya-test' in text_of(tables[6])
        assert 'LDAPS' not in text_of(tables[7])
        assert etree.tostring(tables[9]) == etree.tostring(template_tables(before)[9])
        assert etree.tostring(tables[10]) == etree.tostring(template_tables(before)[10])
        cases=tables[5]
        assert 'No support cases were reported.' not in text_of(cases)
        assert not cases.findall('.//w:highlight',NS)
        text=text_of(root)
        assert 'November 7, 2025' not in text
        assert '[CUSTOMER' not in text
        assert '[LIST OF PRODUCTS' in text
        assert 'TEST-SECRET-MATERIAL' not in text
        assert 'Example Customer' in text
        assert root.findall('.//w:highlight[@w:val="yellow"]',NS)


def test_optional_deployment_fills_existing_section(package,tmp_path):
    data=extract(package())
    first=tmp_path/'first.docx'
    second=tmp_path/'second.docx'
    count=generate(data,{},first)
    count2=generate(data,{},second,version=2,deployment_report='Deployment verification supplied by technician.')
    assert count2==count  # Text alone does not satisfy the required HTML artifact.
    with ZipFile(second) as z:
        text=text_of(etree.fromstring(z.read('word/document.xml')))
        assert '[DEPLOYMENT REPORT NOT PROVIDED]' not in text
        assert 'Deployment verification supplied by technician.' in text


def test_changed_template_structure_is_not_silently_corrupted(package,tmp_path,monkeypatch):
    from app.platforms.viya4 import report
    changed=tmp_path/'changed.docx'
    with ZipFile(TEMPLATE_PATH) as source,ZipFile(changed,'w') as target:
        for name in source.namelist():
            data=source.read(name)
            if name=='word/document.xml':
                root=etree.fromstring(data)
                body=root.find('w:body',NS)
                body.insert(30,etree.Element('{'+NS['w']+'}p'))
                data=etree.tostring(root)
            target.writestr(name,data)
    monkeypatch.setattr(report,'TEMPLATE_PATH',changed)
    with pytest.raises(ValueError,match='modelo Word mudou'):
        generate(extract(package()),{},tmp_path/'result.docx')


def test_workbook_round_trip_uses_human_columns_and_preserves_text(questionnaire):
    answers={'customer.name':{'value':'=SUM(1,2)','note':'Literal name'},
             'engagement.sas_personnel':{'value':'Ana | Consultant\nJoão | Architect'},
             'engagement.support_cases':{'value':'2026-06-23 | CS123 | Example | Open'}}
    raw=questionnaire(answers)
    result=import_workbook(raw)
    assert result['customer.name']['value']=='=SUM(1,2)'
    assert result['engagement.sas_personnel']['value']=='Ana | Consultant\nJoão | Architect'
    assert result['engagement.support_cases']['value']=='2026-06-23 | CS123 | Example | Open'
    wb=load_workbook(BytesIO(raw))
    assert wb['Installation']['B2'].data_type=='s'
    assert [c.value for c in wb['Personnel'][1]]==['Name','Entity (Customer or SAS)','Role']


def test_workbook_rejects_formulas_but_accepts_an_empty_template():
    assert all(not record['value'] for record in import_workbook(export_workbook()).values())
    wb=load_workbook(BytesIO(export_workbook()))
    wb['Installation']['B2']='=HYPERLINK("https://example.test")'
    buf=BytesIO();wb.save(buf)
    with pytest.raises(ValueError,match='fórmulas'):
        import_workbook(buf.getvalue())

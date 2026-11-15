from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.viya4.collector import extract
from app.platforms.viya4.product_table import CAPTION, product_rows
from app.provenance import SOURCE, TECHNICIAN
from app.platforms.viya4.report import NS, W, generate, text_of
from app.platforms.viya4.validation import validate_report


@pytest.mark.parametrize('value,expected', [
    ('BASE Base SAS (PRODNUM000)\nSTAT SAS/STAT (PRODNUM001)',
     [['Product Code', 'Product Name', 'Product Number'], ['BASE', 'Base SAS', 'PRODNUM000'], ['STAT', 'SAS/STAT', 'PRODNUM001']]),
    ('SAS Studio\nSAS Visual Analytics', [['Product Name'], ['SAS Studio'], ['SAS Visual Analytics']]),
    ('BASE Base SAS (PRODNUM000)\nCustom product',
     [['Product Code', 'Product Name', 'Product Number'], ['BASE', 'Base SAS', 'PRODNUM000'], ['', 'Custom product', '']]),
])
def test_only_product_list_is_a_new_table(package, tmp_path, value, expected):
    data = extract(package())
    data['facts']['software.products'] = {'value': value, 'source': 'synthetic-licence', 'status': 'observed'}
    path = tmp_path / 'products.docx'
    generate(data, {'engagement.issues_encountered': 'First issue\nSecond issue'}, path)
    with ZipFile(path) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    tables = root.findall('w:body/w:tbl', NS)
    assert len(tables) == 16
    table = next(t for t in tables if t.find(f'w:tblPr/w:tblCaption[@w:val="{CAPTION}"]', NS) is not None)
    assert [[text_of(c) for c in r.findall(W+'tc')] for r in table.findall(W+'tr')] == expected
    assert table.getprevious() is not None
    assert text_of(table.getprevious()) == 'LIST OF PRODUCTS INCLUDED IN THE SAS SOFTWARE ORDER'
    # Other multiline fields still use the original paragraph layout.
    assert any(text_of(p) == 'First issueSecond issue' for p in root.findall('w:body/w:p', NS))
    for row in table.findall(W+'tr')[1:]:
        assert not row.findall('.//w:highlight', NS)
    assert all(e['origin'] == SOURCE for e in data['content_provenance']['entries'] if e['reference'] == 'synthetic-licence')
    assert any(e['origin'] == TECHNICIAN and 'First issue' in e['text'] for e in data['content_provenance']['entries'])


def test_missing_product_information_does_not_create_an_empty_table(package, tmp_path):
    data = extract(package())
    data['facts'].pop('software.products', None)
    path = tmp_path / 'missing.docx'
    generate(data, {}, path)
    with ZipFile(path) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    assert len(root.findall('w:body/w:tbl', NS)) == 15
    assert '[LIST OF PRODUCTS INCLUDED IN THE SAS SOFTWARE ORDER]' in text_of(root)


def test_product_validation_rejects_lost_rows(package, tmp_path):
    data = extract(package())
    data['facts']['software.products'] = {'value': 'BASE Base SAS (PRODNUM000)', 'source': 'licence', 'status': 'observed'}
    path = tmp_path / 'report.docx'
    generate(data, {}, path)
    with ZipFile(path) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    root = etree.fromstring(parts['word/document.xml'])
    table = root.find(f'.//w:tblPr/w:tblCaption[@w:val="{CAPTION}"]/..', NS).getparent()
    table.remove(table.findall(W+'tr')[-1])
    parts['word/document.xml'] = etree.tostring(root)
    broken = tmp_path / 'broken.docx'
    with ZipFile(broken, 'w') as z:
        for name, value in parts.items():
            z.writestr(name, value)
    with pytest.raises(AssertionError, match='product content'):
        validate_report(broken, data)

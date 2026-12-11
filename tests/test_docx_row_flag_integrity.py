"""CT_OnOffOnly row flags reproduce the Microsoft SDK lexical regression."""
from copy import deepcopy

from lxml import etree
import pytest

from app.documents.integrity import W, DocxIntegrityError, validate_docx_integrity, write_docx
from tests.test_docx_integrity_gate import package


def row_package(flag,value):
    parts=package()
    root=etree.fromstring(parts['word/document.xml'])
    body=root.find(W+'body')
    table=etree.Element(W+'tbl');body.insert(0,table)
    row=etree.SubElement(table,W+'tr')
    props=etree.SubElement(row,W+'trPr')
    node=etree.SubElement(props,W+flag)
    if value is not None:node.set(W+'val',value)
    etree.SubElement(etree.SubElement(row,W+'tc'),W+'p')
    parts['word/document.xml']=etree.tostring(root)
    return parts


@pytest.mark.parametrize('flag',['cantSplit','tblHeader'])
@pytest.mark.parametrize('value',['1','0','true','false','yes','invalid'])
def test_invalid_row_flag_enum_blocks_publication_without_repair(tmp_path,flag,value):
    parts=row_package(flag,value)
    before=deepcopy(parts)
    result=validate_docx_integrity(parts,raise_on_error=False)
    assert result['findings']==[{'code':'DOCX_ROW_FLAG_VALUE_INVALID','part':'word/document.xml',
                                'element':flag,'attribute':'val'}]
    output=tmp_path/'invalid.docx'
    with pytest.raises(DocxIntegrityError,match='ROW_FLAG_VALUE_INVALID'):
        write_docx(parts,output)
    assert parts==before and not output.exists()
    assert not list(tmp_path.glob('*.pending'))


@pytest.mark.parametrize('flag',['cantSplit','tblHeader'])
@pytest.mark.parametrize('value',[None,'on','off'])
def test_schema_valid_row_flag_forms_are_preserved(tmp_path,flag,value):
    parts=row_package(flag,value)
    output=tmp_path/'valid.docx'
    write_docx(parts,output)
    assert validate_docx_integrity(output)['passed']
    from zipfile import ZipFile
    with ZipFile(output) as archive:
        assert archive.read('word/document.xml')==parts['word/document.xml']


@pytest.mark.parametrize('detailed',[True,False])
def test_populated_viya_catalogue_keeps_all_products_and_valid_row_flags(package,tmp_path,detailed):
    from zipfile import ZipFile
    from app.platforms.viya4.collector import extract
    from app.platforms.viya4.report import generate
    from app.platforms.viya4.product_table import is_product_table, product_rows
    from app.documents.text_ranges import text_of
    labels=[f'CODE{index} Synthetic Product {index} (PRODNUM{index:03d})' if detailed
            else f'Synthetic product {index}' for index in range(250)]
    labels.append('Unicode — '+('long product description '*45))
    data=extract(package())
    data['facts']['software.products']={'value':'\n'.join(labels),'source':'synthetic-licence','status':'observed'}
    output=tmp_path/'viya-complete-catalogue.docx'
    generate(data,{},output)
    assert validate_docx_integrity(output)['passed']
    with ZipFile(output) as archive:
        root=etree.fromstring(archive.read('word/document.xml'))
    table=next(table for table in root.iter(W+'tbl') if is_product_table(table))
    assert [etree.QName(node).localname for node in table.find(W+'tblPr/'+W+'tblBorders')]==[
        'top','left','bottom','right','insideH','insideV']
    assert [etree.QName(node).localname for node in table.find(W+'tblPr/'+W+'tblCellMar')]==[
        'top','left','bottom','right']
    rows=table.findall(W+'tr')
    headers,values=product_rows('\n'.join(labels))
    assert [[text_of(cell) for cell in row.findall(W+'tc')] for row in rows]==[headers,*values]
    assert rows[0].find(W+'trPr/'+W+'tblHeader').get(W+'val')=='on'
    assert all(row.find(W+'trPr/'+W+'tblHeader').get(W+'val')=='off' for row in rows[1:])
    assert rows[-1].find(W+'trPr/'+W+'cantSplit').get(W+'val')=='off'

"""Known table border/margin particles follow the Microsoft SDK schema order."""
from copy import deepcopy

from lxml import etree
import pytest

from app.documents.integrity import W, DocxIntegrityError, validate_docx_integrity, write_docx
from tests.test_docx_integrity_gate import package


def table_package(property,children):
    parts=package()
    root=etree.fromstring(parts['word/document.xml'])
    table=etree.Element(W+'tbl');root.find(W+'body').insert(0,table)
    props=etree.SubElement(etree.SubElement(table,W+'tblPr'),W+property)
    for name in children:
        tag=name if name.startswith('{') else W+name
        attributes={W+'val':'single'} if property=='tblBorders' else {W+'w':'80',W+'type':'dxa'}
        etree.SubElement(props,tag,attributes)
    grid=etree.SubElement(table,W+'tblGrid');etree.SubElement(grid,W+'gridCol',{W+'w':'2000'})
    etree.SubElement(etree.SubElement(etree.SubElement(table,W+'tr'),W+'tc'),W+'p')
    parts['word/document.xml']=etree.tostring(root)
    return parts


@pytest.mark.parametrize('property',['tblBorders','tblCellMar'])
@pytest.mark.parametrize('children',[
    ['top','bottom','left','right'],['top','top'],['end','right'],['start','left'],
])
def test_invalid_border_or_margin_order_blocks_untouched_publication(tmp_path,property,children):
    parts=table_package(property,children)
    original=deepcopy(parts)
    result=validate_docx_integrity(parts,raise_on_error=False)
    assert result['findings']==[{'code':'DOCX_TABLE_PROPERTY_ORDER_INVALID',
                                'part':'word/document.xml','element':property}]
    output=tmp_path/'invalid.docx'
    with pytest.raises(DocxIntegrityError,match='TABLE_PROPERTY_ORDER_INVALID'):
        write_docx(parts,output)
    assert not output.exists() and parts==original


@pytest.mark.parametrize('property',['tblBorders','tblCellMar'])
@pytest.mark.parametrize('children',[
    ['top','left','bottom','right'],['top','left','start','bottom','right','end'],
    ['top','{urn:synthetic-extension}right','left','bottom'],[],
])
def test_valid_known_order_and_extension_namespace_do_not_false_positive(property,children):
    assert validate_docx_integrity(table_package(property,children))['passed']


def test_inside_borders_follow_outer_sides():
    assert validate_docx_integrity(table_package('tblBorders',
        ['top','left','start','bottom','right','end','insideH','insideV']))['passed']
    with pytest.raises(DocxIntegrityError,match='TABLE_PROPERTY_ORDER_INVALID'):
        validate_docx_integrity(table_package('tblBorders',['insideV','insideH']))

"""Repair regression tests: native fields and technical values remain intact."""
from collections import Counter
from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.word_review import (W,NS,canonical_properties,structural_repair,
    apply_authorized_values,inspect_fields,review_styles,format_toc)


def xml(body):
    return etree.fromstring(f'<w:document xmlns:w="{NS["w"]}"><w:body>{body}</w:body></w:document>')


def test_schema_property_order_preserves_values_and_yellow():
    root=xml('<w:p><w:r><w:rPr><w:sz w:val="18"/><w:lang w:val="en-GB"/>'
        '<w:color w:val="000000"/><w:highlight w:val="yellow"/></w:rPr>'
        '<w:t>To be confirmed</w:t></w:r></w:p>')
    assert canonical_properties(root)==1
    p=root.find('.//w:rPr',NS)
    assert [etree.QName(n).localname for n in p]==['color','sz','highlight','lang']
    assert text_of(root)=='To be confirmed'
    assert canonical_properties(root)==0


def test_bookmark_repair_does_not_pair_unrelated_orphan_ids():
    root=xml('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
        '<w:bookmarkStart w:id="98" w:name="DBSECTION_9"/><w:r><w:t>Support</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Existing text</w:t></w:r></w:p><w:bookmarkEnd w:id="135"/><w:sectPr/>')
    settings=etree.fromstring(f'<w:settings xmlns:w="{NS["w"]}"><w:compat/><w:updateFields w:val="true"/></w:settings>')
    before=text_of(root);fixes=structural_repair(root,settings)
    assert len(fixes)==3 and text_of(root)==before
    assert root.find('.//w:bookmarkEnd',NS).get(W+'id')=='98'
    assert [etree.QName(n).localname for n in settings]==['updateFields','compat']
    assert settings.find(W+'updateFields').get(W+'val')=='false'
    assert len(root.findall('.//w:bookmarkStart',NS))==len(root.findall('.//w:bookmarkEnd',NS))


def test_unknown_bookmark_never_gets_a_guessed_destination():
    root=xml('<w:p><w:bookmarkStart w:id="1" w:name="Other"/></w:p><w:sectPr/>')
    with pytest.raises(ValueError,match='non-section'):
        structural_repair(root,etree.Element(W+'settings'))


def cell(text,highlight=False):
    rp='<w:rPr><w:highlight w:val="yellow"/></w:rPr>' if highlight else ''
    return '<w:tc><w:p><w:r>'+rp+'<w:t>'+text+'</w:t></w:r></w:p></w:tc>'


def table(rows):
    return '<w:tbl>'+''.join('<w:tr>'+''.join(cell(t) for t in row)+'</w:tr>' for row in rows)+'</w:tbl>'


def lasr_root(other='node.example'):
    return xml(table([['Configuration Item','Implemented Configuration'],
        ['Host name of SAS LASR monitor','To be confirmed'],['Host name of SAS LASR root node','node.example']])+
        table([['SASLIBRARY','SAS Engine','Location/Connection'],
               ['Analytics','SASIOLA',f'Host: {other}Port: 10012']]))


def test_lasr_reuse_is_explicit_and_requires_matching_library_connections():
    root=lasr_root()
    assert apply_authorized_values(root)==[]
    assert 'To be confirmed' in text_of(root)
    changes=apply_authorized_values(root,reuse_lasr_host=True)
    assert changes[0]['after']=='node.example' and not changes[0]['monitor_url_or_runtime_verified']
    assert 'To be confirmed' not in text_of(root)
    with pytest.raises(ValueError,match='Conflicting'):
        apply_authorized_values(lasr_root('different.example'),reuse_lasr_host=True)


def test_library_review_retains_relative_values_and_unresolved_other_cells():
    root=xml('<w:tbl><w:tr>'+cell('SASLIBRARY')+cell('SAS Engine')+cell('Location/Connection')+'</w:tr>'+
        '<w:tr>'+cell('Data library')+cell('BASE')+cell('Data',True)+'</w:tr>'+
        '<w:tr>'+cell('Unknown library')+cell('BASE')+cell('To be confirmed',True)+'</w:tr></w:tbl>')
    before=text_of(root);changes=apply_authorized_values(root,library_review=True)
    assert text_of(root)==before and len(root.findall('.//w:highlight',NS))==1
    assert changes[0]['absolute_base_resolved'] is False


def test_cover_version_uses_existing_history_with_whitespace():
    root=xml('<w:p><w:r><w:t>Version: v1.04</w:t></w:r></w:p>'+table([
        ['Version','Date ','Reviewed By'],['1.00','November 2026','Example Author']]))
    changes=apply_authorized_values(root)
    assert changes[0]['after']=='1.00'
    assert text_of(root.find('.//w:p',NS))=='Version: v1.00'


def test_field_audit_distinguishes_public_links_from_external_content():
    root=xml('<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
    parts={'word/document.xml':etree.tostring(root),'word/_rels/document.xml.rels':
        b'<Relationships><Relationship Id="rId1" Type="office/hyperlink" TargetMode="External" Target="https://support.sas.com"/></Relationships>'}
    result=inspect_fields(parts)
    assert not result['errors'] and result['fields'][0]['instruction']=='PAGE'
    assert result['external_relationships'][0]['type']=='hyperlink'
    root.find('.//w:fldChar[@w:fldCharType="end"]',NS).getparent().getparent().remove(root.find('.//w:fldChar[@w:fldCharType="end"]',NS).getparent())
    assert inspect_fields({'word/document.xml':etree.tostring(root)})['errors']


def test_review_restores_template_heading_and_toc_typography():
    s=etree.fromstring(f'<w:styles xmlns:w="{NS["w"]}">'+''.join(
        f'<w:style w:styleId="{name}"/>' for name in ['TOC1','TOC2','TOC3','TOC4','BodyText'])+'</w:styles>')
    review_styles(s)
    assert s.find('w:style[@w:styleId="Heading1"]/w:rPr/w:sz',NS).get(W+'val')=='40'
    assert s.find('w:style[@w:styleId="Heading2"]/w:rPr/w:sz',NS).get(W+'val')=='32'
    assert s.find('w:style[@w:styleId="TOC1"]/w:rPr/w:sz',NS).get(W+'val')=='32'
    assert s.find('w:style[@w:styleId="TOC2"]/w:pPr/w:keepNext',NS) is None
    assert s.find('w:style[@w:styleId="TOC1"]/w:pPr/w:tabs/w:tab[@w:val="right"]',NS).get(W+'pos')=='8270'


def test_toc_closing_field_does_not_require_an_extra_empty_page():
    root=xml('<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> TOC \\h </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:hyperlink w:anchor="section">'
        '<w:r><w:t>Title</w:t></w:r><w:r><w:tab/></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText> PAGEREF section \\h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:hyperlink></w:p>'
        '<w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
    format_toc(root)
    audit=inspect_fields({'word/document.xml':etree.tostring(root)})
    assert not audit['errors']
    assert Counter(f['instruction'].split()[0] for f in audit['fields'])=={'PAGEREF':1,'TOC':1}
    assert not root.findall('w:body/w:p',NS)[1].findall('.//w:fldChar',NS)

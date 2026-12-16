"""Repair regression tests: native fields and technical values remain intact."""
from collections import Counter
from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.word_review import (W,NS,canonical_properties,structural_repair,
    apply_authorized_values,inspect_fields,review_styles,format_toc,format_body,compact_architecture_panels)


def xml(body):
    return etree.fromstring(f'<w:document xmlns:w="{NS["w"]}"><w:body>{body}</w:body></w:document>')


def test_body_review_preserves_controlled_cover_geometry_and_table_repairs():
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    from zipfile import ZipFile
    with ZipFile(DEFAULT_TEMPLATE) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    nodes = list(root.find('w:body', NS))
    end = next(i for i, node in enumerate(nodes) if node.tag == W + 'tbl')
    cover = [etree.tostring(node) for node in nodes[:end]]
    text = text_of(root)
    counts = format_body(root)
    assert [etree.tostring(node) for node in nodes[:end]] == cover
    assert text_of(root) == text
    assert counts['repeating_table_headers'] > 0
    assert counts['empty_paragraph_spacing'] > 0
    assert not counts.get('cover_spacers')


@pytest.mark.parametrize('height,section_count,interrupted,removed',[
    (3000,1,False,1),(6500,1,False,0),(3000,2,False,0),(3000,1,True,0)])
def test_generated_architecture_panels_share_page_only_when_whole_group_fits(height,section_count,interrupted,removed):
    root=xml('')
    body=root.find('w:body',NS)
    extents=[]
    for number in (1,2):
        p=etree.SubElement(body,W+'p')
        pp=etree.SubElement(p,W+'pPr')
        etree.SubElement(pp,W+'spacing',{W+'before':'120',W+'after':'120',W+'line':'240',W+'lineRule':'auto'})
        if number==2:etree.SubElement(etree.SubElement(p,W+'r'),W+'br',{W+'type':'page'})
        drawing=etree.SubElement(etree.SubElement(p,W+'r'),W+'drawing')
        panel=etree.SubElement(drawing,'{'+NS['wp']+'}inline')
        extent=etree.SubElement(panel,'{'+NS['wp']+'}extent',cx=str(8000*635),cy=str(height*635))
        extents.append(dict(extent.attrib))
        etree.SubElement(panel,'{'+NS['wp']+'}docPr',name=f'SAS94 Architecture panel {number}')
        if number==1 and interrupted:etree.SubElement(body,W+'p')
    for _ in range(section_count):
        section=etree.SubElement(body,W+'sectPr')
        etree.SubElement(section,W+'pgSz',{W+'w':'12240',W+'h':'15840'})
        etree.SubElement(section,W+'pgMar',{W+'top':'1440',W+'bottom':'1440',W+'left':'1440',W+'right':'1440'})
    assert compact_architecture_panels(root)==removed
    assert len(root.findall('.//w:br[@w:type="page"]',NS))==1-removed
    assert [dict(node.attrib) for node in root.findall('.//wp:extent',NS)]==extents


@pytest.mark.parametrize('defect',[
    'nested_table','captioned_last','extra_anchor','trailing_break','large_effect',
    'exact_line','multiple_line','multiple_columns','negative_spacing','inherited_style'])
def test_changed_architecture_structure_keeps_every_page_boundary(defect):
    root=xml('');body=root.find('w:body',NS);panels=[]
    for number in (1,2,3):
        p=etree.SubElement(body,W+'p');panels.append(p)
        pp=etree.SubElement(p,W+'pPr')
        etree.SubElement(pp,W+'spacing',{W+'before':'120',W+'after':'120',W+'line':'240',W+'lineRule':'auto'})
        if number>1:etree.SubElement(etree.SubElement(p,W+'r'),W+'br',{W+'type':'page'})
        drawing=etree.SubElement(etree.SubElement(p,W+'r'),W+'drawing')
        panel=etree.SubElement(drawing,'{'+NS['wp']+'}inline')
        etree.SubElement(panel,'{'+NS['wp']+'}extent',cx=str(8000*635),cy=str(2000*635))
        etree.SubElement(panel,'{'+NS['wp']+'}effectExtent',l='0',t='0',r='0',b='0')
        etree.SubElement(panel,'{'+NS['wp']+'}docPr',name=f'SAS94 Architecture panel {number}')
    section=etree.SubElement(body,W+'sectPr')
    etree.SubElement(section,W+'pgSz',{W+'w':'12240',W+'h':'15840'})
    etree.SubElement(section,W+'pgMar',{W+'top':'1440',W+'bottom':'1440',W+'left':'1440',W+'right':'1440'})
    if defect=='nested_table':
        body.remove(panels[0]);table=etree.Element(W+'tbl');body.insert(0,table)
        etree.SubElement(etree.SubElement(table,W+'tr'),W+'tc').append(panels[0])
    elif defect=='captioned_last':
        etree.SubElement(etree.SubElement(panels[-1],W+'r'),W+'t').text='Caption'
        panels[-1].find('.//wp:extent',NS).set('cy',str(13000*635))
    elif defect=='extra_anchor':
        drawing=etree.SubElement(etree.SubElement(panels[0],W+'r'),W+'drawing')
        etree.SubElement(drawing,'{'+NS['wp']+'}anchor')
    elif defect=='trailing_break':
        etree.SubElement(etree.SubElement(panels[-1],W+'r'),W+'br',{W+'type':'page'})
    elif defect=='large_effect':panels[0].find('.//wp:effectExtent',NS).set('b',str(13000*635))
    elif defect=='exact_line':panels[0].find('w:pPr/w:spacing',NS).set(W+'lineRule','exact')
    elif defect=='multiple_line':panels[0].find('w:pPr/w:spacing',NS).set(W+'line','2400')
    elif defect=='multiple_columns':etree.SubElement(section,W+'cols',{W+'num':'2'})
    elif defect=='negative_spacing':panels[0].find('w:pPr/w:spacing',NS).set(W+'before','-4000')
    elif defect=='inherited_style':etree.SubElement(panels[0].find('w:pPr',NS),W+'pStyle',{W+'val':'Unknown'})
    before=etree.tostring(root)
    assert compact_architecture_panels(root)==0
    assert etree.tostring(root)==before


def test_review_preserves_legacy_creation_instant_and_writes_utc_seconds(tmp_path):
    from zipfile import ZipFile
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.word_review import review
    from tests.test_sas94_report_component_scope import bundle
    original, legacy, result = [tmp_path / name for name in ('original.docx', 'legacy.docx', 'review.docx')]
    generate_report(bundle(), original)
    created = '{http://purl.org/dc/terms/}created'
    with ZipFile(original) as src, ZipFile(legacy, 'x') as out:
        for name in src.namelist():
            data = src.read(name)
            if name == 'docProps/core.xml':
                core = etree.fromstring(data)
                core.find(created).text = '2024-01-01T00:01:02.345678+01:00'
                data = etree.tostring(core)
            out.writestr(name, data)
    review(legacy, result)
    with ZipFile(result) as archive:
        core = etree.fromstring(archive.read('docProps/core.xml'))
    assert core.findtext(created) == '2023-12-31T23:01:02Z'
    modified = core.findtext('{http://purl.org/dc/terms/}modified')
    assert len(modified) == 20 and modified.endswith('Z')


def test_complete_review_does_not_reintroduce_hidden_creator_metadata(tmp_path):
    from zipfile import ZipFile
    from app.documents.confidentiality import validate_docx_confidentiality
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.word_review import review
    from tests.test_sas94_report_component_scope import bundle
    source=tmp_path/'source.docx';output=tmp_path/'reviewed.docx'
    generate_report(bundle(),source,manual_answers={'document.author':'Synthetic Reviewer'})
    assert validate_docx_confidentiality(source)['passed']
    result=review(source,output)
    assert validate_docx_confidentiality(output)['passed']
    with ZipFile(output) as archive:
        core=etree.fromstring(archive.read('docProps/core.xml'))
        assert not core.xpath('string(*[local-name()="creator"])')
        assert 'Synthetic Reviewer' in text_of(etree.fromstring(archive.read('word/document.xml')))
    assert result['technical_text_preserved_except_declared_changes']


@pytest.mark.parametrize('unsafe_part',['creator','comments'])
def test_review_refuses_unprojected_metadata_before_writing_output(tmp_path,unsafe_part):
    import hashlib
    from zipfile import ZipFile
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.word_review import review
    from tests.test_sas94_report_component_scope import bundle
    clean=tmp_path/'clean.docx';source=tmp_path/'unprojected.docx';output=tmp_path/'refused.docx'
    generate_report(bundle(),clean)
    with ZipFile(clean) as archive:parts={name:archive.read(name) for name in archive.namelist()}
    if unsafe_part=='creator':
        core=etree.fromstring(parts['docProps/core.xml'])
        core.xpath('*[local-name()="creator"]')[0].text='Synthetic hidden author'
        parts['docProps/core.xml']=etree.tostring(core)
    else:
        parts['word/comments.xml']=b'<comments>synthetic unprojected review content</comments>'
    with ZipFile(source,'x') as archive:
        for name,data in parts.items():archive.writestr(name,data)
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    with pytest.raises(ValueError,match='confidentiality policy'):review(source,output)
    assert not output.exists() and hashlib.sha256(source.read_bytes()).hexdigest()==before


@pytest.mark.parametrize('kind',['archive_comment','member_comment','member_extra','duplicate'])
def test_review_and_validator_reject_unprojected_zip_envelope(tmp_path,kind):
    import hashlib
    import warnings
    from zipfile import ZipFile, ZipInfo
    from app.documents.confidentiality import validate_docx_confidentiality
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.word_review import review
    from tests.test_sas94_report_component_scope import bundle
    clean=tmp_path/'clean.docx';source=tmp_path/'opaque-envelope.docx';output=tmp_path/'refused.docx'
    generate_report(bundle(),clean)
    with ZipFile(clean) as archive:parts={name:archive.read(name) for name in archive.namelist()}
    marker=b'SYNTHETIC-PRIVATE-METADATA'
    with ZipFile(source,'x') as archive:
        for name,data in parts.items():
            info=ZipInfo(name)
            if name=='docProps/core.xml':
                if kind=='member_comment':info.comment=marker
                elif kind=='member_extra':info.extra=b'\xfe\xca'+len(marker).to_bytes(2,'little')+marker
            archive.writestr(info,data)
        if kind=='archive_comment':archive.comment=marker
        elif kind=='duplicate':
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',UserWarning)
                archive.writestr('docProps/core.xml',parts['docProps/core.xml'])
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    with pytest.raises(ValueError,match='ZIP metadata|Duplicate document'):validate_docx_confidentiality(source)
    with pytest.raises(ValueError,match='ZIP metadata|Duplicate document'):review(source,output)
    assert not output.exists() and hashlib.sha256(source.read_bytes()).hexdigest()==before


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


def test_review_rejects_timestamp_corruption_during_final_zip_write(tmp_path, monkeypatch):
    from zipfile import ZipFile
    from app.documents.integrity import DocxIntegrityError
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.word_review import review
    from tests.test_sas94_report_component_scope import bundle
    source, target = tmp_path / 'original.docx', tmp_path / 'reviewed.docx'
    generate_report(bundle(), source)
    original = source.read_bytes()
    write = ZipFile.writestr

    def corrupt(archive, name, data, *args, **kwargs):
        if name == 'docProps/core.xml':
            root = etree.fromstring(data)
            root.find('{http://purl.org/dc/terms/}modified').text = '2030-01-02T03:04:05.123Z'
            data = etree.tostring(root)
        return write(archive, name, data, *args, **kwargs)

    monkeypatch.setattr(ZipFile, 'writestr', corrupt)
    with pytest.raises(DocxIntegrityError, match='DOCX_CORE_TIMESTAMP_INVALID'):
        review(source, target)
    assert source.read_bytes() == original and not target.exists()

"""TOC caches preserve reviewed chapter XML and use measured, source-bound pages."""
import hashlib
from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.sas94.toc import NS, W, revise_toc
from tests.test_docx_integrity_gate import package as minimal_package


def fixture(tmp_path, anchor='current'):
    source = tmp_path/'base.docx'
    xml = f'''<w:document xmlns:w="{NS['w']}"><w:body>
      <w:p><w:pPr><w:pStyle w:val="TOC2"/></w:pPr><w:hyperlink w:anchor="{anchor}">
        <w:r><w:t>Obsolete heading: </w:t></w:r>
        <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>Por confirmar</w:t></w:r>
        <w:r><w:tab/></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r>
        <w:r><w:instrText> PAGEREF {anchor} \\h </w:instrText></w:r>
        <w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>?</w:t></w:r>
        <w:r><w:fldChar w:fldCharType="end"/></w:r>
      </w:hyperlink></w:p>
      <w:p><w:bookmarkStart w:name="current" w:id="1"/><w:r><w:t>Single Machine Deployment (host-a)</w:t></w:r><w:bookmarkEnd w:id="1"/></w:p>
      <w:tbl><w:tr><w:tc><w:p><w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>November 2026</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
      <w:sectPr/></w:body></w:document>'''
    # A targeted Word revision now validates the complete OPC package. Keep the
    # same TOC/document case in a valid synthetic envelope with valid styles XML.
    parts = minimal_package()
    parts['word/document.xml'] = xml.encode()
    parts['word/styles.xml'] = f'<w:styles xmlns:w="{NS["w"]}"/>'.encode()
    with ZipFile(source, 'x') as z:
        for name, content in parts.items():
            z.writestr(name, content)
    return source


def measure(source):
    return dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        source_unchanged=True, status='passed', pages=45, bookmark_pages={'current': 11})


def test_labels_update_without_touching_reviewed_tables_tabs_or_fields(tmp_path):
    source = fixture(tmp_path); out = tmp_path/'labels.docx'
    result = revise_toc(source, out)
    assert result['entries'][0]['label'] == 'Single Machine Deployment (host-a)'
    with ZipFile(source) as a, ZipFile(out) as b:
        assert a.read('word/styles.xml') == b.read('word/styles.xml')
        root = etree.fromstring(b.read('word/document.xml'))
        assert len(root.findall('.//w:highlight', NS)) == 1  # User's table highlight.
        assert root.find('.//w:tab', NS) is not None
        assert len(root.findall('.//w:fldChar', NS)) == 3
        assert 'Por confirmar' not in ''.join(root.itertext())
    with pytest.raises(FileExistsError): revise_toc(source, out)


def test_page_caches_need_new_measurement_after_label_changes(tmp_path):
    source = fixture(tmp_path)
    with pytest.raises(ValueError, match='Refresh labels'):
        revise_toc(source, tmp_path/'bad.docx', measure(source))
    assert not (tmp_path/'bad.docx').exists()
    labels = tmp_path/'labels.docx'; revise_toc(source, labels)
    result = revise_toc(labels, tmp_path/'pages.docx', measure(labels))
    assert result['pagination'][0]['page'] == 11
    assert result['validation']['non_toc_xml_unchanged']
    with ZipFile(tmp_path/'pages.docx') as z:
        root = etree.fromstring(z.read('word/document.xml'))
        assert root.find('.//w:instrText', NS).text == ' PAGEREF current \\h '
        assert root.findall('.//w:hyperlink//w:t', NS)[-1].text == '11'


@pytest.mark.parametrize('failure', ['wrong_hash', 'unreadable', 'missing_page', 'bad_page'])
def test_unverified_pagination_is_rejected(tmp_path, failure):
    labels = tmp_path/'labels.docx'; revise_toc(fixture(tmp_path), labels)
    pages = measure(labels)
    if failure == 'wrong_hash': pages['source_sha256'] = '0'*64
    if failure == 'unreadable': pages['source_unchanged'] = False
    if failure == 'missing_page': pages['bookmark_pages'] = {}
    if failure == 'bad_page': pages['bookmark_pages']['current'] = 46
    with pytest.raises(ValueError): revise_toc(labels, tmp_path/'bad.docx', pages)
    assert not (tmp_path/'bad.docx').exists()


def test_missing_heading_never_invents_an_association(tmp_path):
    with pytest.raises(ValueError, match='unresolved headings'):
        revise_toc(fixture(tmp_path, 'other'), tmp_path/'bad.docx')


def test_lost_bookmark_requires_a_unique_exact_heading_match(tmp_path):
    source = fixture(tmp_path)
    with ZipFile(source) as z:
        content = z.read('word/document.xml').decode()
        parts = {name: z.read(name) for name in z.namelist()}
    content = content.replace('Obsolete heading: ', 'Single Machine Deployment (host-a)')
    content = content.replace('Por confirmar', '')
    content = content.replace('<w:bookmarkStart w:name="current" w:id="1"/>', '<w:pPr><w:pStyle w:val="Heading2"/></w:pPr>')
    content = content.replace('<w:bookmarkEnd w:id="1"/>', '')
    lost = tmp_path/'lost.docx'
    parts['word/document.xml'] = content.encode()
    with ZipFile(lost, 'x') as z:
        for name, data in parts.items():
            z.writestr(name, data)
    result = revise_toc(lost, tmp_path/'fixed.docx')
    assert result['bookmark_repairs'][0]['method'] == 'unique_exact_heading_text'
    assert result['validation']['non_toc_content_and_formatting_unchanged']
    assert not result['validation']['non_toc_xml_unchanged']


def test_report_generation_has_english_missing_fields_and_synced_labels(tmp_path):
    from app.platforms.sas94.report import generate_report, MISSING
    from tests.test_sas94_key_configuration import sample
    assert MISSING == 'To be confirmed'
    result = generate_report(sample(all_in_one=False), tmp_path/'generated.docx')
    assert result['toc_mapping']['entries'] and not result['toc_mapping']['issues']
    with ZipFile(tmp_path/'generated.docx') as z:
        root = etree.fromstring(z.read('word/document.xml'))
        assert 'Por confirmar' not in ''.join(root.xpath('.//w:t/text()', namespaces=NS))


@pytest.mark.parametrize('number,tabbed', [('4.1.1', True), ('3.2.1 ', False)])
def test_word_numbered_toc_keeps_number_tabs_fields_and_formatting(tmp_path, number, tabbed):
    from app.platforms.sas94.toc import refresh_labels
    from app.platforms.sas94.word_review import format_toc
    from app.documents.text_ranges import text_of
    with ZipFile(fixture(tmp_path)) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    link = root.find('.//w:hyperlink', NS)
    run = etree.Element(W+'r')
    properties = etree.SubElement(run, W+'rPr')
    etree.SubElement(properties, W+'b')
    etree.SubElement(run, W+'t').text = number
    if tabbed:
        etree.SubElement(run, W+'tab')
    link.insert(0, run)
    instructions = [n.text for n in root.findall('.//w:instrText', NS)]
    original_tabs = len(link.findall('.//w:tab', NS))
    result = refresh_labels(root)
    assert result['entries'][0]['number_prefix'] == number
    assert text_of(link) == number+'Single Machine Deployment (host-a)?'
    format_toc(root)
    assert text_of(link) == number+'Single Machine Deployment (host-a)?'
    assert len(link.findall('.//w:tab', NS)) == original_tabs
    assert link[0].find('w:rPr/w:b', NS) is not None
    assert [n.text for n in root.findall('.//w:instrText', NS)] == instructions


def test_spaced_manual_page_break_before_automatic_chapter_break():
    from app.platforms.sas94.toc import trim_chapter_spacing
    body = etree.fromstring(f'''<w:body xmlns:w="{NS['w']}">
      <w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>SAS Visual Analytics</w:t></w:r></w:p>
      <w:tbl/><w:bookmarkEnd w:id="87"/>
      <w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr></w:p>
      <w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr></w:p>
      <w:p><w:pPr><w:spacing w:before="0" w:line="240" w:lineRule="auto"/></w:pPr><w:r><w:br w:type="page"/></w:r></w:p>
      <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Load Balancing</w:t></w:r></w:p>
    </w:body>''')
    retained = [body[i] for i in (0, 1, 2, 6)]
    trim_chapter_spacing(body)
    assert list(body) == retained

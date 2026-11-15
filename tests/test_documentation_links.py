import copy
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.viya4.collector import extract
from app.platforms.viya4.documentation_links import (DOC_URL, PORTAL, R, W, PROVENANCE,
                                      documentation_context, rewrite_document_urls)
from app.platforms.viya4.report import generate, text_of, collect_provenance
from app.platforms.viya4.validation import validate_report


@pytest.mark.parametrize('version,expected', [
    ('Long-Term Support 2026.03 RELEASE 20260915.1789465952004', 'v_074'),
    ('Long-Term Support 2025.09 RELEASE example', 'v_068'),
    ('stable 2026.04 20260416.example', 'v_075'),
    ('LTS 2026.04', None),  # Stable month is not an LTS release.
    ('LTS 2029.03', None),  # Never infer a catalogue ID for a future release.
    ('Unknown', None),
])
def test_note_and_all_documentation_links_follow_installed_release(package, tmp_path, version, expected):
    data = extract(package())
    data['facts']['software.version']['value'] = version
    output = tmp_path/'report.docx'
    generate(data, {}, output)
    audit = data['documentation_links']
    assert audit['status'] == ('matched' if expected else 'unresolved')
    with ZipFile(output) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
        rels = etree.fromstring(archive.read('word/_rels/document.xml.rels'))
    heading = next(p for p in root.find(W+'body') if text_of(p) == 'License Renewal')
    note = heading.getnext()
    assert text_of(note).startswith('For more information and detailed instructions, consult the ')
    assert not note.findall('.//'+W+'highlight')
    assert note.find(W+'hyperlink').get(R+'id') == audit['note_relationship_id']
    assert note.find(W+'pPr').find(W+'spacing').get(W+'after') == '0'
    urls = [m.group() for m in DOC_URL.finditer(text_of(root))]
    urls += [r.get('Target') for r in rels if DOC_URL.fullmatch(r.get('Target', ''))]
    if expected:
        assert len(urls) == 5
        assert all('/'+expected+'/' in url and '/doc/en/' in url for url in urls)
        assert text_of(note.getnext()) == 'Update Using the sas-orchestration Command'
    else:
        assert not urls
        assert audit['note_url'] == PORTAL
        assert 'documentation release could not be confirmed' in text_of(note.getnext())
    assert validate_report(output, data)['passed']


def test_conflicting_or_inferred_versions_never_select_a_release():
    for extra in [{'alternatives': [{'value': 'LTS 2025.09'}]}, {'content_origin': 'ai_created'}]:
        context = documentation_context({'value': 'LTS 2026.03', **extra})
        assert context['status'] == 'unresolved' and not context['collections']


def test_split_url_replacement_preserves_runs_surrounding_text_and_provenance():
    root = etree.Element(W+'document', nsmap={'w': W[1:-1]})
    paragraph = etree.SubElement(etree.SubElement(root, W+'body'), W+'p')
    for text in ['Before https://go.documentation.sas.com/doc/sv/sasadmincdc/v_',
                 '068/calbr/titlepage.htm after']:
        run = etree.SubElement(paragraph, W+'r')
        etree.SubElement(etree.SubElement(run, W+'rPr'), W+'b')
        node = etree.SubElement(run, W+'t'); node.text = text
        node.set(PROVENANCE, json.dumps({'origin': 'technician_provided', 'reference': 'Supplied text'}))
    context = documentation_context({'value': 'LTS 2026.03'})
    rewrite_document_urls(root, context, provenance=True)
    assert text_of(paragraph) == 'Before https://go.documentation.sas.com/doc/en/sasadmincdc/v_074/calbr/titlepage.htm after'
    assert len(paragraph.findall(W+'r')) == 2
    assert len(paragraph.findall('.//'+W+'b')) == 2
    entries = collect_provenance(root)['entries']
    assert entries[0]['text'] == 'Before ' and entries[-1]['text'] == ' after'
    assert entries[0]['origin'] == entries[-1]['origin'] == 'technician_provided'
    assert entries[1]['origin'] == 'source_supported'


def test_hidden_hyperlink_target_cannot_drift_from_the_displayed_release(package, tmp_path):
    data = extract(package());data['facts']['software.version']['value'] = 'LTS 2026.03'
    output = tmp_path/'report.docx';generate(data, {}, output)
    with ZipFile(output) as archive:parts = {n: archive.read(n) for n in archive.namelist()}
    rels = etree.fromstring(parts['word/_rels/document.xml.rels'])
    target = next(r for r in rels if r.get('Id') == data['documentation_links']['note_relationship_id'])
    target.set('Target', target.get('Target').replace('/v_074/', '/v_068/'))
    parts['word/_rels/document.xml.rels'] = etree.tostring(rels)
    broken = tmp_path/'broken.docx'
    with ZipFile(broken, 'w') as archive:
        for name, value in parts.items():archive.writestr(name, value)
    with pytest.raises(AssertionError, match='different SAS release'):
        validate_report(broken, data)

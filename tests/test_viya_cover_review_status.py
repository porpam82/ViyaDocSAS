"""New Viya reports require review; generating one is not approval."""
from copy import deepcopy
import hashlib
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.config import TEMPLATE_PATH
from app.documents.word import W, PROVENANCE_ATTR, text_of
from app.platforms.viya4.collector import extract
from app.platforms.viya4.report import _cover_review_status, generate


@pytest.mark.parametrize('segments', [
    ['Status: ', 'Final'],
    ['Status: Fi', 'nal'],
    ['Sta', 'tus: ', 'Fi', 'nal'],
])
def test_review_label_preserves_split_runs_formatting_and_complete_provenance(segments):
    paragraph = etree.Element(W+'p')
    properties = etree.SubElement(paragraph, W+'pPr')
    etree.SubElement(properties, W+'spacing').set(W+'after', '80')
    for segment in segments:
        run = etree.SubElement(paragraph, W+'r')
        props = etree.SubElement(run, W+'rPr')
        etree.SubElement(props, W+'b')
        etree.SubElement(run, W+'t').text = segment
    before = deepcopy(paragraph)
    _cover_review_status(paragraph)
    assert text_of(paragraph) == 'Status: For review'
    # No drawing, paragraph, run or formatting structure is replaced.
    assert [node.tag for node in paragraph.iter()] == [node.tag for node in before.iter()]
    assert etree.tostring(paragraph.find(W+'pPr')) == etree.tostring(before.find(W+'pPr'))
    assert [etree.tostring(run.find(W+'rPr')) for run in paragraph.findall(W+'r')] == [
        etree.tostring(run.find(W+'rPr')) for run in before.findall(W+'r')]
    changed = [node for node, old in zip(paragraph.iter(W+'t'), before.iter(W+'t'))
               if node.text and node.text != old.text]
    assert changed
    assert all('generation is not approval' in json.loads(node.get(PROVENANCE_ATTR))['reference']
               for node in changed)


def test_actual_new_word_has_review_status_in_both_cover_representations(package, tmp_path):
    template_bytes = TEMPLATE_PATH.read_bytes()
    historical = tmp_path/'historical.docx'
    historical.write_bytes(template_bytes)
    data = extract(package())  # Deliberately incomplete evidence must not imply approval.
    generated = tmp_path/'new-review.docx'
    unresolved = generate(data, {}, generated, version=2,
                          history=[{'number': 1, 'created_at': '2026-12-01T00:00:00Z',
                                    'filename': str(historical)}])
    assert unresolved > 0
    with ZipFile(TEMPLATE_PATH) as source, ZipFile(generated) as result:
        original = etree.fromstring(source.read('word/document.xml'))
        output = etree.fromstring(result.read('word/document.xml'))
        before = original.find(W+'body')[0].findall('.//'+W+'txbxContent')
        after = output.find(W+'body')[0].findall('.//'+W+'txbxContent')
        assert len(before) == len(after) == 2  # DrawingML choice and VML fallback.
        for old, new in zip(before, after):
            old_p, new_p = old.findall(W+'p')[18], new.findall(W+'p')[18]
            assert text_of(old_p) == 'Status: Final'
            assert text_of(new_p) == 'Status: For review'
            assert [node.tag for node in old_p.iter()] == [node.tag for node in new_p.iter()]
            assert [etree.tostring(p) for p in old_p.iter(W+'rPr')] == [
                etree.tostring(p) for p in new_p.iter(W+'rPr')]
        assert 'Status: Final' not in text_of(output)
        for name in source.namelist():
            if name.startswith(('word/media/', 'word/header', 'word/footer')):
                assert source.read(name) == result.read(name)
    assert TEMPLATE_PATH.read_bytes() == template_bytes
    assert historical.read_bytes() == template_bytes
    assert data['template']['sha256'] == hashlib.sha256(template_bytes).hexdigest()
    assert data['report_validation']['passed']

from copy import deepcopy
import pytest
from lxml import etree
from app.platforms.sas94.word_integrity import repair_paragraph_ids, paragraph_id_issues, PARA_ID, W


def document(ids):
    root = etree.Element(W + 'document', nsmap={'w': W[1:-1], 'w14': PARA_ID.split('}')[0][1:]})
    body = etree.SubElement(root, W + 'body')
    for ident in ids:
        p = etree.SubElement(body, W + 'p', {PARA_ID: ident})
        etree.SubElement(etree.SubElement(p, W + 'r'), W + 't').text = 'Keep the approved value'
    return etree.tostring(root)


def test_cloned_paragraph_ids_are_reassigned_without_changing_content():
    parts = {'word/document.xml': document(['00000001', '1234ABCD', '1234ABCD', '00000001']),
             'word/styles.xml': b'<styles/>'}
    before = deepcopy(parts)
    result = repair_paragraph_ids(parts)
    assert result['reassigned_count'] == 2 and not paragraph_id_issues(parts)
    root = etree.fromstring(parts['word/document.xml'])
    assert [p.get(PARA_ID) for p in root.iter(W + 'p')] == ['00000001', '1234ABCD', '00000002', '00000003']
    original = etree.fromstring(before['word/document.xml'])
    for tree in [root, original]:
        for p in tree.iter(W + 'p'):
            p.attrib.pop(PARA_ID)
    assert etree.tostring(root) == etree.tostring(original)
    assert parts['word/styles.xml'] == before['word/styles.xml']
    unchanged = deepcopy(parts)
    assert repair_paragraph_ids(parts)['reassigned_count'] == 0 and parts == unchanged


@pytest.mark.parametrize('invalid', ['00000000', '80000000', '123', 'not-a-hex'])
def test_invalid_paragraph_ids_are_replaced(invalid):
    parts = {'word/document.xml': document([invalid])}
    assert paragraph_id_issues(parts)
    assert repair_paragraph_ids(parts)['reassigned_count'] == 1
    assert not paragraph_id_issues(parts)


def test_comment_anchor_ambiguity_is_not_silently_retargeted():
    parts = {'word/document.xml': document(['1234ABCD', '1234ABCD']), 'word/commentsExtended.xml': b'<comments/>'}
    original = deepcopy(parts)
    with pytest.raises(ValueError, match='comment anchors'):
        repair_paragraph_ids(parts)
    assert parts == original


def test_paragraph_id_hex_case_does_not_create_distinct_identities():
    parts = {'word/document.xml': document(['1234abcd', '1234ABCD'])}
    assert repair_paragraph_ids(parts)['reassigned_count'] == 1
    assert not paragraph_id_issues(parts)


def test_cloned_table_row_marks_share_the_paragraph_id_namespace():
    root = etree.fromstring(document(['1234ABCD']))
    body = root.find(W + 'body')
    table = etree.SubElement(body, W + 'tbl')
    for _ in range(2):
        etree.SubElement(table, W + 'tr', {PARA_ID: '1234ABCD'})
    parts = {'word/document.xml': etree.tostring(root)}
    assert repair_paragraph_ids(parts)['reassigned_count'] == 2
    assert not paragraph_id_issues(parts)

from copy import deepcopy
import pytest
from lxml import etree
from app.platforms.sas94.word_integrity import repair_paragraph_ids, paragraph_id_issues, PARA_ID, W


@pytest.mark.parametrize('stamp,expected', [
    ('2030-01-01T04:05:06.987654+05:30', '2029-12-31T22:35:06Z'),
    ('2028-02-29T22:00:00.123456-03:00', '2028-03-01T01:00:00Z'),
    ('2028-02-29T12:15:01Z', '2028-02-29T12:15:01Z'),
])
def test_core_timestamp_preserves_utc_second(stamp, expected):
    from app.platforms.sas94.word_integrity import core_timestamp
    assert core_timestamp(stamp) == expected


def test_core_timestamp_requires_explicit_zone():
    from app.platforms.sas94.word_integrity import core_timestamp
    with pytest.raises(ValueError):
        core_timestamp('2030-01-01T04:05:06')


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


def test_order_description_clone_preserves_properties_without_orphan_text_ids():
    from zipfile import ZipFile
    from app.documents.text_ranges import text_of
    from app.platforms.sas94.software_order import _order_table, prepare_order_table
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    from app.platforms.sas94.word_integrity import TEXT_ID

    with ZipFile(DEFAULT_TEMPLATE) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    table = _order_table(root)
    date_row, = [r for r in table.findall(W+'tr') if text_of(r).startswith('Order Date:')]
    original = etree.tostring(date_row)
    assert all(n.get(TEXT_ID) and n.get(PARA_ID) for n in date_row.iter(W+'tr', W+'p'))
    prepare_order_table(table)
    prepare_order_table(table)
    description, = [r for r in table.findall(W+'tr') if text_of(r).startswith('Order Description:')]
    assert date_row.getnext() is description and etree.tostring(date_row) == original
    assert text_of(description) == 'Order Description:{{software_order.order_description}}'
    for tag in ('trPr', 'tcPr', 'pPr', 'rPr'):
        assert [etree.tostring(n) for n in date_row.iter(W+tag)] == [
            etree.tostring(n) for n in description.iter(W+tag)]
    assert not paragraph_id_issues({'word/document.xml': etree.tostring(root)})
    assert all(TEXT_ID not in n.attrib and PARA_ID not in n.attrib for n in description.iter())


@pytest.mark.parametrize('kind,part', [('p', 'word/document.xml'), ('tr', 'word/header1.xml')])
def test_word_gate_blocks_unpaired_text_id_without_repair(kind, part):
    from app.platforms.sas94.word_integrity import TEXT_ID
    root = etree.fromstring(document(['00000001', '00000002']))
    first, second = root.iter(W+'p')
    first.tag = W+kind
    first.set(TEXT_ID, '77777777')
    second.set(TEXT_ID, '77777777')
    assert not paragraph_id_issues({part: etree.tostring(root)})
    del first.attrib[PARA_ID]
    parts = {part: etree.tostring(root)}
    issue, = paragraph_id_issues(parts)
    assert issue['part'] == part and issue['invalid_text_id_locations'] == [root.getroottree().getpath(first)]
    assert not issue['duplicate_ids'] and not issue['invalid_ids']
    with pytest.raises(ValueError, match='textId'):
        repair_paragraph_ids(parts)
    assert parts[part] == etree.tostring(root)

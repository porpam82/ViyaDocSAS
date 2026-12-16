"""Independent cover amendment checks use synthetic licence files only.

The licence inventory is the oracle. A matching renderer/mapping subset must not
pass, and occurrences later in the licence chapter do not satisfy the cover.
"""
from copy import deepcopy
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import replace_paragraph, text_of
from app.platforms.sas94.cover import CoverData, revise_cover
from app.platforms.sas94.document_validation import (
    DocumentValidationError, validate_cover_products, validate_document,
)
from app.platforms.sas94.evidence import add_manual_answers
from app.platforms.sas94.report import generate_report
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from app.platforms.sas94.word_integrity import paragraph_id_issues
from tests.test_sas94_cover import model

NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
W = '{' + NS['w'] + '}'


def cover_nodes(root):
    nodes = list(root.find('w:body', NS))
    boundary = next(i for i, node in enumerate(nodes) if node.tag == W + 'tbl')
    return nodes[13:26 + boundary - 46]


def read_document(path):
    with ZipFile(path) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    return etree.fromstring(parts['word/document.xml']), parts


def write_mutation(path, root, parts):
    changed = dict(parts)
    changed['word/document.xml'] = etree.tostring(root, xml_declaration=True,
        encoding='UTF-8', standalone=True)
    with ZipFile(path, 'x', ZIP_DEFLATED) as archive:
        for name, raw in changed.items():
            archive.writestr(name, raw)
    return path


@pytest.fixture(scope='module')
def expanded(tmp_path_factory):
    directory = tmp_path_factory.mktemp('independent-cover')
    # Cross the former 13 slots and logical origins 28, 44 and 45. The long
    # accented name must wrap in Word without being shortened in its XML.
    names = [f'SAS Synthetic Licensed Product {i:03}' for i in range(69)]
    names[38] = 'SAS Synthetic Gestão and Analytics Solution with a deliberately long full licence name'
    bundle, _ = model(directory / 'inputs', names)
    path = directory / 'expanded.docx'
    rendered = generate_report(bundle, path)
    return path, rendered, bundle, names


@pytest.mark.parametrize('override', ['explicit_catalogue', 'manual_answer'])
def test_supplied_licence_names_cannot_be_replaced_by_manual_or_catalogue_summary(tmp_path, override):
    names = [f'SAS Licensed Name {i:02}' for i in range(33)]
    bundle, _ = model(tmp_path / 'inputs', names)
    manual = None
    if override == 'explicit_catalogue':
        bundle = add_manual_answers(bundle, {'cover.products[].name': 'SAS 9.4'})
    else:
        manual = {'cover.products[].name': {'value': 'SAS 9.4', 'provided_by': 'synthetic reviewer'}}
    path = tmp_path / 'report.docx'
    result = generate_report(bundle, path, manual_answers=manual)
    root, _ = read_document(path)
    assert [text_of(node) for node in cover_nodes(root)] == names
    mapped = [field for field in result['coverage']['fields']
              if field['field'] == 'cover.products[].name']
    assert [field['value'] for field in mapped] == names
    assert all(field['evidence_classes'] == ['supplied_license'] for field in mapped)
    assert all(field.get('editable') is False for field in mapped)
    assert result['validation']['document_validation']['checks']['cover_licence_products'] == len(names)


def test_expansion_preserves_all_names_typography_and_unique_word_identifiers(expanded):
    path, rendered, bundle, names = expanded
    root, parts = read_document(path)
    original, template_parts = read_document(DEFAULT_TEMPLATE)
    products = cover_nodes(root)
    assert [text_of(node) for node in products] == names
    prototypes = cover_nodes(original)
    for index, paragraph in enumerate(products):
        prototype = deepcopy(prototypes[index] if index < len(prototypes) else prototypes[0])
        for size in prototype.xpath('.//w:sz | .//w:szCs', namespaces=NS):
            size.set(W + 'val', '18')
        assert set(paragraph.xpath('.//w:sz/@w:val', namespaces=NS)) == {'18'}
        assert etree.tostring(paragraph.find('w:pPr', NS), method='c14n', exclusive=True) == etree.tostring(prototype.find('w:pPr', NS), method='c14n', exclusive=True)
        assert not paragraph.xpath('./w:pPr/w:keepNext[not(@w:val="0" or @w:val="false")]', namespaces=NS)
        assert paragraph.xpath('.//w:rFonts/@w:ascii', namespaces=NS) == prototype.xpath('.//w:rFonts/@w:ascii', namespaces=NS)
    assert not paragraph_id_issues(parts)
    for kind in ('bookmarkStart', 'bookmarkEnd'):
        ids = root.xpath('.//w:' + kind + '/@w:id', namespaces=NS)
        assert len(ids) == len(set(ids))
    assert parts['word/styles.xml'] == template_parts['word/styles.xml']
    assert rendered['validation']['document_validation']['checks']['cover_licence_products'] == len(names)
    assert validate_cover_products(root, bundle)['status'] == 'passed'


def test_targeted_cover_can_expand_shrink_and_expand_again_without_touching_body(tmp_path, expanded):
    base, _, _, _ = expanded
    _, original_parts = read_document(base)
    original_tail = original_parts['word/document.xml'].split(b'<w:tbl>', 1)[1]
    for step, count in enumerate((141, 2, 75)):
        names = [f'SAS Revision {step} Licensed Product {i:03}' for i in range(count)]
        bundle, _ = model(tmp_path / f'inputs-{step}', names)
        result = revise_cover(bundle, base, tmp_path / f'revised-{step}.docx', version=f'2.0{step}')
        root, parts = read_document(result['document'])
        assert [text_of(node) for node in cover_nodes(root) if text_of(node)] == names
        assert parts['word/document.xml'].split(b'<w:tbl>', 1)[1] == original_tail
        for name, raw in original_parts.items():
            if name != 'word/document.xml':
                assert parts[name] == raw, name
        assert not paragraph_id_issues(parts)
        assert validate_cover_products(root, bundle)['status'] == 'passed'
        assert result['validation']['non_cover_document_xml_byte_identical']
        base = result['document']


@pytest.mark.parametrize('mutation', ['omit', 'duplicate', 'summary', 'reorder', 'wrong_class'])
def test_source_gate_rejects_actual_cover_corruption_independently_of_field_mapping(tmp_path, expanded, mutation):
    source, rendered, bundle, names = expanded
    root, parts = read_document(source)
    products = cover_nodes(root)
    if mutation == 'omit':
        replace_paragraph(products[7], '')
    elif mutation == 'duplicate':
        replace_paragraph(products[7], names[6])
    elif mutation == 'summary':
        for paragraph in products:
            replace_paragraph(paragraph, '')
        replace_paragraph(products[0], 'SAS 9.4 — products listed in licence chapter')
    elif mutation == 'reorder':
        replace_paragraph(products[7], names[8])
        replace_paragraph(products[8], names[7])
    else:
        bundle = deepcopy(bundle)
        for row in bundle['inventories']['licensed_products']:
            if row['name'] == names[7]:
                row['evidence_class'] = 'sas_session'
    path = write_mutation(tmp_path / 'corrupt.docx', root, parts)
    # Simulate a renderer which also omits the affected provenance records.
    # All licence chapter rows are intact, including the deleted cover name.
    fields = [record for record in rendered['coverage']['fields']
              if record['field'] != 'cover.products[].name']
    with pytest.raises(DocumentValidationError) as failure:
        validate_document(path, fields=fields, source_bundle=bundle,
            expected_hosts=rendered['validation']['server_instances'],
            architecture_mapping=rendered['architecture_mapping'])
    assert 'COVER_LICENCE_PRODUCTS_MISMATCH' in failure.value.codes
    if mutation == 'duplicate':
        assert 'COVER_PRODUCT_DUPLICATE' in failure.value.codes
    assert all(set(row) <= {'code', 'severity', 'count', 'chapter', 'family', 'table', 'row', 'column'}
               for row in failure.value.findings)
    assert not any(name in str(failure.value.report) for name in names)


def test_normal_generation_blocks_self_consistent_renderer_and_mapping_subset(tmp_path, monkeypatch):
    names = [f'SAS Source Product {i:02}' for i in range(27)]
    bundle, _ = model(tmp_path / 'inputs', names)
    original = CoverData._products

    def defective_subset(self):
        products, basis = original(self)
        return products[:2], basis

    monkeypatch.setattr(CoverData, '_products', defective_subset)
    with pytest.raises(DocumentValidationError) as failure:
        generate_report(bundle, tmp_path / 'defective.docx')
    assert 'COVER_LICENCE_PRODUCTS_MISMATCH' in failure.value.codes


def test_source_gate_accepts_legacy_licence_rows_but_never_promotes_explicit_other_classes(expanded):
    path, _, bundle, names = expanded
    root, _ = read_document(path)
    legacy = deepcopy(bundle)
    for row in legacy['inventories']['licensed_products']:
        row.pop('evidence_class', None)
    legacy['inventories']['licensed_products'].append({
        'name': 'Session-visible component only', 'status': 'confirmed', 'evidence_class': 'sas_session'})
    audit = validate_cover_products(root, legacy)
    assert audit['status'] == 'passed' and audit['expected_products'] == len(names)
    assert audit['checked']


@pytest.mark.parametrize('unresolved', ['conflict', 'blank_name', 'nonstring_name'])
def test_unresolved_supplied_licence_keeps_explicit_draft_marker_instead_of_manual_fallback(tmp_path, unresolved):
    bundle, _ = model(tmp_path / 'inputs', ['SAS Known Licensed Product', 'SAS Unverified Product'])
    bundle = add_manual_answers(bundle, {'cover.products[].name': 'SAS 9.4'})
    row = bundle['inventories']['licensed_products'][1]
    if unresolved == 'conflict':
        row['status'] = 'conflict'
    else:
        row['name'] = ' \t ' if unresolved == 'blank_name' else 42
    path = tmp_path / 'draft.docx'
    result = generate_report(bundle, path)
    root, _ = read_document(path)
    assert [text_of(node) for node in cover_nodes(root) if text_of(node)] == [
        'SAS Known Licensed Product', 'To be confirmed']
    audit = validate_cover_products(root, bundle)
    assert audit['checked'] and audit['unresolved_product_names']
    assert audit['expected_products'] == audit['actual_products'] == 1
    assert result['validation']['document_validation']['publication_status'] == 'valid_draft'


def test_cover_gate_detects_unjustified_yellow_even_without_emitted_field_records(expanded):
    path, _, bundle, _ = expanded
    root, _ = read_document(path)
    paragraph = cover_nodes(root)[19]
    for run in paragraph.findall('w:r', NS):
        properties = run.find('w:rPr', NS)
        if properties is None:
            properties = etree.Element(W + 'rPr')
            run.insert(0, properties)
        etree.SubElement(properties, W + 'highlight').set(W + 'val', 'yellow')
    with pytest.raises(DocumentValidationError) as failure:
        validate_cover_products(root, bundle)
    assert failure.value.codes == ('COVER_PRODUCT_HIGHLIGHT_MISMATCH',)

"""Complete supplied-licence cover catalogues with adaptive one-page presentation."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.cover import CoverData, NS, PRODUCT_START, PRODUCT_END, COVER_END, revise_cover
from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.licensing import licensing_bounds
from app.platforms.sas94.report import Resolver, generate_report
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from app.platforms.sas94.word_integrity import paragraph_id_issues
from tests.test_sas94_cover import model, licence


def cover_contents(path):
    with ZipFile(path) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    tree = etree.fromstring(parts['word/document.xml'])
    body = tree.find('w:body', NS)
    boundary = next(i for i, node in enumerate(body) if node.tag.endswith('}tbl'))
    products = list(body)[PRODUCT_START:PRODUCT_END + boundary - COVER_END]
    return tree, body, boundary, products, parts


@pytest.mark.parametrize('count', [1, 13, 14, 65, 1000])
def test_every_supplied_name_reaches_actual_cover_and_licence_section(tmp_path, count):
    names = [f'Synthetic Licensed Product {index:04d}' for index in range(count)]
    bundle, _ = model(tmp_path / 'inputs', names)
    output = tmp_path / 'report.docx'
    before = deepcopy(bundle)
    result = generate_report(bundle, output)
    assert bundle == before
    tree, body, boundary, products, parts = cover_contents(output)
    assert [text_of(node) for node in products if text_of(node)] == names
    assert len(products) == max(13, count)
    assert boundary == COVER_END + max(0, count - 13)
    assert 'Prepared for: Actual Project Client' == text_of(body[28 + max(0, count - 13)])
    assert text_of(body[44 + max(0, count - 13)]).startswith('Version: v')
    assert text_of(body[45 + max(0, count - 13)]).startswith('Date: ')
    lo, hi = licensing_bounds(tree)
    licence_paragraphs = [text_of(p) for node in list(body)[lo:hi] for p in node.iter('{'+NS['w']+'}p')]
    assert [value for value in licence_paragraphs if value in set(names)] == names
    with ZipFile(DEFAULT_TEMPLATE) as template:
        original = etree.fromstring(template.read('word/document.xml')).find('w:body', NS)
        for index, paragraph in enumerate(products):
            prototype = original[PRODUCT_START + index if index < 13 else PRODUCT_START]
            if index >= count:
                assert paragraph.find('w:pPr/w:spacing',NS).get('{'+NS['w']+'}line') == '1'
                continue
            prototype = deepcopy(prototype)
            if count > 33:
                for size in prototype.xpath('.//w:sz | .//w:szCs', namespaces=NS):
                    size.set('{'+NS['w']+'}val', '18')
            for property_name in ('pPr', 'r/rPr'):
                assert etree.tostring(paragraph.find('w:' + property_name.replace('/', '/w:'), NS), method='c14n', exclusive=True) == \
                       etree.tostring(prototype.find('w:' + property_name.replace('/', '/w:'), NS), method='c14n', exclusive=True)
            assert paragraph.find('w:pPr/w:keepNext', NS) is None
    assert paragraph_id_issues(parts) == []
    records = [r for r in result['coverage']['fields'] if r['normalized_field'] == 'cover.products[].name']
    assert [row['value'] for row in records] == names
    assert all(row['sources'] and row['editable'] is False for row in records)
    for row in records:
        found = tree.xpath(row['paragraph_xpath'], namespaces=NS)
        assert len(found) == 1 and text_of(found[0]) == row['value']
    assert result['validation']['bookmarks_balanced']
    assert not result['validation']['page_fields']['automatic_update_on_open']
    assert result['validation']['document_validation']['status'] == 'passed'


def test_supplied_catalogue_overrides_legacy_explicit_and_manual_subsets(tmp_path):
    names = [f'Synthetic Entitlement {index}' for index in range(20)]
    bundle, _ = model(tmp_path / 'inputs', names)
    source = bundle['facts'][0]['source']
    bundle['facts'].append({'id': 'legacy-cover-subset', 'key': 'cover.products[].name',
        'value': 'SAS 9.4', 'status': 'provided', 'evidence_class': 'operator_assertion', 'source': source})
    manual = {'cover.products[].name': {'value': 'Manually reduced catalogue', 'provided_by': 'Synthetic reviewer'}}
    output = tmp_path / 'full.docx'
    result = generate_report(bundle, output, manual_answers=manual)
    assert [text_of(p) for p in cover_contents(output)[3]] == names
    assert all(row['editable'] is False for row in result['coverage']['fields'] if row['field'] == 'cover.products[].name')
    assert 'takes precedence' in '\n'.join(result['cover_diagnostics']['notes'])


def test_cover_deduplicates_spelling_variants_but_retains_every_licence_source(tmp_path):
    bundle, _ = model(tmp_path / 'inputs', ['First Product', 'Second Product'])
    licence(tmp_path / 'inputs' / 'second-license.txt', ['first   product', 'Third Product'])
    second = tmp_path / 'inputs' / 'second-license.txt'
    second.write_text(second.read_text().replace('12345678', '87654321'))
    bundle = analyze_sources(tmp_path / 'inputs', client='Synthetic customer', environment='TEST',
                             source_bindings={'licence.txt':'example-host', 'second-license.txt':'example-host'})
    output = tmp_path / 'deduplicated.docx'
    result = generate_report(bundle, output)
    records = next(field['records'] for field in result['page_mapping']['fields'] if field['field'] == 'cover.products[].name')
    expected = ['First Product', 'Second Product', 'Third Product']
    assert [text_of(p) for p in cover_contents(output)[3] if text_of(p)] == expected
    assert [row['value'] for row in records] == expected
    assert len(records[0]['sources']) == 2
    assert len({source['source_id'] for source in records[0]['sources']}) == 2
    assert all(source['sha256'] and source['line'] for row in records for source in row['sources'])


def test_runtime_setinit_and_registry_components_do_not_extend_supplied_cover(tmp_path):
    names = ['Supplied Product A', 'Supplied Product B']
    bundle, _ = model(tmp_path / 'inputs', names)
    row = deepcopy(bundle['inventories']['licensed_products'][0])
    row.update(name='Session-only Product', evidence_class='sas_session')
    bundle['inventories']['licensed_products'].append(row)
    registry = deepcopy(row)
    registry.update(name='Installed technical component', evidence_class='installed_registry')
    bundle['inventories'].setdefault('products', []).append(registry)
    output = tmp_path / 'separate.docx'
    generate_report(bundle, output)
    assert [text_of(p) for p in cover_contents(output)[3] if text_of(p)] == names


def test_targeted_cover_can_grow_shrink_and_grow_without_changing_body_tail(tmp_path):
    first, _ = model(tmp_path / 'first', ['Initial Product'])
    original = tmp_path / 'original.docx'
    generate_report(first, original)
    original_parts = cover_contents(original)[4]
    expected_tail = original_parts['word/document.xml'].split(b'<w:tbl>', 1)[1]
    previous = original
    for count in (65, 2, 1000):
        names = [f'Updated Licensed Product {index:04d}' for index in range(count)]
        bundle, _ = model(tmp_path / str(count), names)
        output = tmp_path / f'revision-{count}.docx'
        result = revise_cover(bundle, previous, output)
        tree, body, boundary, products, parts = cover_contents(output)
        assert [text_of(p) for p in products if text_of(p)] == names
        assert parts['word/document.xml'].split(b'<w:tbl>', 1)[1] == expected_tail
        assert paragraph_id_issues(parts) == []
        assert result['validation']['non_cover_document_xml_byte_identical']
        assert result['validation']['static_cover_elements_unchanged']
        assert result['validation']['cover_products']['status'] == 'passed'
        assert not result['validation']['page_fields']['automatic_update_on_open']
        assert result['validation']['page_fields']['page_fields_marked_dirty'] == 0
        previous = output


def test_mapping_fact_host_lookup_is_one_pass_for_large_catalogues(tmp_path):
    bundle, _ = model(tmp_path / 'inputs', [f'Product {i}' for i in range(1000)])
    resolver = Resolver(bundle, {})
    cover = CoverData(resolver)
    class Once(list):
        iterations = 0
        def __iter__(self):
            self.iterations += 1
            return super().__iter__()
    resolver.facts = facts = Once(resolver.facts)
    mapping = cover.page_mapping()
    assert len(next(row['records'] for row in mapping['fields'] if row['field'] == 'cover.products[].name')) == 1000
    # Other cover fields/deployment still query evidence a bounded number of
    # times. A scan once per product would exceed this bound by two orders.
    assert facts.iterations < 30


def test_legacy_targeted_settings_change_is_explicit_and_body_fields_unchanged(tmp_path):
    from zipfile import ZIP_DEFLATED
    bundle, _ = model(tmp_path / 'initial', ['Original Product'])
    original = tmp_path / 'original.docx'
    generate_report(bundle, original)
    parts = cover_contents(original)[4]
    settings = etree.fromstring(parts['word/settings.xml'])
    settings.find('w:updateFields', NS).set('{'+NS['w']+'}val', 'true')
    parts['word/settings.xml'] = etree.tostring(settings, encoding='UTF-8', xml_declaration=True, standalone=True)
    legacy = tmp_path / 'legacy.docx'
    with ZipFile(legacy, 'x', ZIP_DEFLATED) as archive:
        for name, raw in parts.items():
            archive.writestr(name, raw)
    expanded, _ = model(tmp_path / 'expanded', [f'New Product {i}' for i in range(65)])
    output = tmp_path / 'updated.docx'
    result = revise_cover(expanded, legacy, output)
    after = cover_contents(output)[4]
    assert after['word/document.xml'].split(b'<w:tbl>', 1)[1] == parts['word/document.xml'].split(b'<w:tbl>', 1)[1]
    assert etree.fromstring(after['word/settings.xml']).find('w:updateFields', NS).get('{'+NS['w']+'}val') == 'false'
    assert result['validation']['page_update_parts'] == ['word/settings.xml']
    assert result['validation']['non_cover_zip_members_byte_identical'] is False
    assert result['validation']['page_fields']['page_fields_marked_dirty'] == 0
    assert all(after[name] == raw for name, raw in parts.items() if name not in {'word/document.xml', 'word/settings.xml'})


def test_no_licence_session_fallback_is_not_mislabelled_as_registry_or_entitlement(tmp_path):
    bundle, _ = model(tmp_path / 'inputs', ['Supplied Product'])
    bundle['inventories']['licensed_products'] = []
    row = deepcopy(bundle['inventories']['licenses'][0])
    row.update(name='Observed Session Product', evidence_class='sas_session')
    bundle['inventories']['products'] = [row]
    cover = CoverData(Resolver(bundle, {}))
    assert [record['value'] for record in cover.products] == ['Observed Session Product']
    assert cover.products[0]['evidence_classes'] == ['sas_session']
    assert cover.product_basis == 'products/components named in supplied technical inventories'
    assert any('not supplied licence entitlements' in note for note in cover.notes)


def test_targeted_static_check_still_rejects_unrelated_prose_changes(tmp_path, monkeypatch):
    import app.platforms.sas94.cover as cover_module
    bundle, _ = model(tmp_path / 'inputs', ['Synthetic Product'])
    original = tmp_path / 'original.docx'
    generate_report(bundle, original)
    real_translation = cover_module.translate_missing_logo
    def unauthorized_change(parts, tree, logo):
        result = real_translation(parts, tree, logo)
        from app.documents.text_ranges import replace_paragraph
        replace_paragraph(tree.find('w:body', NS)[0], 'Unexpected static prose')
        return result
    monkeypatch.setattr(cover_module, 'translate_missing_logo', unauthorized_change)
    output = tmp_path / 'blocked.docx'
    with pytest.raises(ValueError, match='static cover element'):
        revise_cover(bundle, original, output)
    assert not output.exists()

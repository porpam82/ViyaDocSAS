"""Validate the controlled template contract and delivered artifact references."""
import re
from collections import defaultdict
from zipfile import ZipFile

from lxml import etree

from ...config import TEMPLATE_PATH
from ...documents.word import NS, W, STYLES, text_of
from ...documents.word import validate_content_provenance as _validate_content_provenance
from .template import COVER_FIELDS, EMPTY_INCIDENT_TEXT, template_tail_start
from ...provenance import AI, TEMPLATE, GENERATED, ORIGINS
from .product_table import template_tables, is_product_table, product_rows
from ...documents.confidentiality import validate_docx_confidentiality, evidence_record

# Direct body indexes of the latest (281-element) supplied v2 template. Keep this classification
# alongside its anchor checks; a changed template must be remapped explicitly.
SECTION_CLASSES = {
    'static': [(3, 4), (28, 31), (78, 85), (267, 280)],
    'installation_specific': [(42, 42), (68, 68), (72, 72), (76, 76), (88, 88), (92, 151)],
    'questionnaire': [(34, 34), (46, 46), (49, 49), (54, 63), (154, 154)],
    'mixed': [(0, 0), (38, 38), (45, 45), (51, 53), (155, 260), (262, 264)],
    'ai_generated': 'Only generated or inferred content and validation notes; source-supported values and provenance remain unhighlighted.',
}


def validate_report(path, extracted):
    from ...documents.integrity import validate_docx_integrity
    integrity = validate_docx_integrity(path)
    confidentiality = validate_docx_confidentiality(path)
    with ZipFile(TEMPLATE_PATH) as source, ZipFile(path) as result:
        before = etree.fromstring(source.read('word/document.xml'))
        after = etree.fromstring(result.read('word/document.xml'))
        from .documentation_links import validate_documentation_links
        expected_static = validate_documentation_links(result, before, after, extracted['documentation_links'])
        for name in source.namelist():
            if name.startswith(('word/header', 'word/footer', 'word/media/')):
                assert source.read(name) == result.read(name), f'Changed static package part: {name}'
        a, b = template_tables(before), template_tables(after)
        assert len(a) == len(b) == 15, 'Changed table structure.'
        products = next(item for item in extracted['report_trace'] if item['key'] == 'software.products')
        product_tables = [table for table in after.findall('w:body/w:tbl', NS) if is_product_table(table)]
        assert len(product_tables) == int(bool(products['value'])), 'Missing or duplicate product table.'
        if product_tables:
            table = product_tables[0]
            headers, rows = product_rows(products['value'])
            actual = [[text_of(cell) for cell in row.findall(W+'tc')] for row in table.findall(W+'tr')]
            if products['content_origin'] in GENERATED:
                rows = [[AI + value if value else '' for value in row] for row in rows]
            assert actual == [headers, *rows], 'Changed product content.'
            assert table.find('w:tblPr/w:tblW', NS).get(W+'w') == '5000', 'Changed product table width.'
            assert table.find('w:tr/w:trPr/w:tblHeader', NS).get(W+'val') in {None,'on'}, 'Missing repeated product header.'
        for index in [0, 9, 10, 12, 13, 14]:
            assert etree.tostring(template_tables(expected_static)[index]) == etree.tostring(b[index]), f'Changed static table: {index}'
        original_body = list(before.find(W+'body'))
        generated_body = list(after.find(W+'body'))
        tail = template_tail_start(original_body)
        mutable = {0, 34, 38, 42, 46, 49, 63, 68, 72, 76, 88} | set(range(92, 152)) | set(range(155, tail))
        embedded = extracted.get('embedded_attachments', [])
        evidence = extracted.get('report_evidence', [])
        assert not embedded, 'Raw original attachments are forbidden in new reports.'
        attachment_placeholder = text_of(original_body[tail + 3])
        if evidence:
            mutable.add(tail + 3)
        for index, key in ((57, 'engagement.issues_encountered'),
                           (59, 'engagement.resolved_issues'),
                           (61, 'engagement.outstanding_issues')):
            rec = next(item for item in extracted['report_trace'] if item['key'] == key)
            if rec['value'] or rec.get('alternatives') or any(p['origin'] not in GENERATED for p in rec.get('note_parts', [])):
                continue
            heading_xml = etree.tostring(original_body[index - 1])
            heading = next(e for e in generated_body if etree.tostring(e) == heading_xml)
            content = heading.getnext()
            if text_of(content) == EMPTY_INCIDENT_TEXT:
                # The requested no-incident sentence replaces only the empty
                # template paragraph; the heading and its formatting stay exact.
                assert content.tag == W+'p' and content.attrib == original_body[index].attrib, 'Changed incident paragraph layout.'
                assert content.find(W+'pPr') is None and not content.findall('.//'+W+'br'), 'Changed incident paragraph spacing.'
                mutable.add(index)
            else:
                raise AssertionError('Blank line before incident sentence or missing default sentence.')
        substitutions = extracted.get('customer_substitutions', [])
        assert {s['index'] for s in substitutions} <= {7, 45, 51, 53}, 'Unexpected customer substitution target.'
        field_substitutions = extracted.get('field_substitutions', [])
        assert {(s['index'], s['key']) for s in field_substitutions} <= {
            (53, 'customer.name'), (53, 'software.order_number'), (53, 'software.version'), (54, 'software.products')}, 'Unexpected field substitution target.'
        substitutions = [*substitutions, *field_substitutions]
        mutable.update(item['index'] for item in substitutions)
        generated_xml = {etree.tostring(e) for e in generated_body}
        for index, element in enumerate(expected_static.find(W+'body')):
            if index not in mutable:
                assert etree.tostring(element) in generated_xml, f'Changed static body element: {index}'
        for index in range(78, 86):
            assert etree.tostring(original_body[index]) in [etree.tostring(e) for e in generated_body], 'Changed read-only account section.'
        for index in [1, 2, 5, 6, 7, 8, 11]:
            assert len(b[index].findall(W+'tr')) >= len(a[index].findall(W+'tr')), f'Removed original rows: {index}'
        for index, key in [(3, 'engagement.customer_personnel'), (4, 'engagement.sas_personnel')]:
            assert text_of(a[index].find(W+'tr')) == text_of(b[index].find(W+'tr')), 'Changed personnel headers.'
            rows = [[text_of(c) for c in row.findall(W+'tc')] for row in b[index].findall(W+'tr')[1:]]
            assert rows == (extracted['personnel_rows'][key] or [['', '']]), 'Personnel rows differ from questionnaire.'
        for index in [6, 7, 8]:
            original_labels = [text_of(r.find(W+'tc')) for r in a[index].findall(W+'tr')]
            generated_labels = [text_of(r.find(W+'tc')) for r in b[index].findall(W+'tr')]
            assert original_labels == generated_labels[:len(original_labels)], 'Changed requested table labels.'
        for index, columns in ((6, (1,)), (7, (1,)), (8, (1,)), (11, (0, 1))):
            for row in b[index].findall(W+'tr')[1:]:
                for column in columns:
                    cell = row.findall(W+'tc')[column]
                    paragraphs = cell.findall(W+'p')
                    assert paragraphs and cell[-1].tag == W+'p', 'Invalid populated table cell.'
                    if text_of(cell).strip():
                        assert text_of(paragraphs[0]).strip(), f'Blank line before table {index} column {column} content.'
        groups = extracted.get('report_url_groups', [])
        extra_rows = b[8].findall(W+'tr')[len(a[8].findall(W+'tr')):]
        assert len(extra_rows) == len(groups), 'Duplicate or missing application rows.'
        assert len({g['name'] for g in groups}) == len(groups), 'Repeated application name.'
        for row, group in zip(extra_rows, groups):
            assert text_of(row.find(W+'tc')) == group['name'], 'Unreadable application label.'
            from .url_presentation import url_exclusion_reason
            endpoints = {a['url'] for a in group['candidates'] if not url_exclusion_reason(a)}
            assert endpoints == {a['url'] for a in group['urls']}, 'An eligible URL was discarded.'
            displayed = [text_of(p) for p in row.findall('w:tc', NS)[1].findall('w:p', NS)]
            for endpoint in endpoints:
                # Inferred values carry a separate label in the same paragraph.
                assert sum(p == endpoint or p.endswith(endpoint) for p in displayed) == 1, 'Duplicate or missing endpoint.'
        text, original_text = text_of(after), text_of(before)
        placeholders = set(re.findall(r'\[[^\[\]]+\]', original_text))
        replaced_cover_placeholders = set()
        before_boxes = original_body[0].findall('.//'+W+'txbxContent')
        after_boxes = generated_body[0].findall('.//'+W+'txbxContent')
        assert len(before_boxes) == len(after_boxes), 'Changed cover text boxes.'
        for field_index, answer_index, key, placeholder in COVER_FIELDS:
            selected = extracted.get('cover_fields', {}).get(key)
            if not selected:
                continue
            assert selected['value'] and selected['content_origin'] not in GENERATED, 'Unverified cover substitution.'
            for box in after_boxes:
                paras = box.findall(W+'p')
                assert text_of(paras[field_index]) == selected['value'], 'Cover value did not replace its placeholder.'
                assert not text_of(paras[answer_index]), 'Redundant cover value/validation notice.'
            replaced_cover_placeholders.add(placeholder)
        for placeholder in placeholders:
            replaced = len(before_boxes) if placeholder in replaced_cover_placeholders else 0
            replaced += sum(s['placeholder'] == placeholder for s in substitutions)
            replaced += int(bool(evidence) and placeholder == attachment_placeholder)
            assert text.count(placeholder) >= original_text.count(placeholder) - replaced, f'Removed requested placeholder: {placeholder}'
        for index in {s['index'] for s in substitutions}:
            expected = text_of(original_body[index])
            for item in (s for s in substitutions if s['index'] == index):
                expected = expected.replace(item['placeholder'], item['value'], 1)
            assert any(text_of(e) == expected for e in generated_body), 'Customer placeholder mapping failed.'
        origin_audit = validate_content_provenance(before, after, extracted.get('content_provenance', {}))
        assert len(before.findall('.//'+W+'sectPr')) == len(after.findall('.//'+W+'sectPr')), 'Changed sections.'
        assert len(before.findall('.//'+W+'txbxContent')) == len(after.findall('.//'+W+'txbxContent')), 'Lost text boxes.'
        assert 'Demonstration report' not in text, 'Unrequested demonstration narrative.'
        artifacts = []
        sources = extracted.get('deployment', {}).get('artifacts', [])
        assert evidence == [evidence_record(item, i) for i, item in enumerate(sources)], 'Changed evidence identity.'
        for item, reference in zip(sources, evidence):
            assert reference['source_id'] in text and (reference['sha256'] or 'not available') in text, 'Missing evidence reference.'
            assert not item.get('embedded') and not item.get('included'), 'Original incorrectly marked as included.'
            artifacts.append({**reference, 'embedded': False, 'summary_verified': True})
        assert extracted.get('collection_evidence', []) == [evidence_record(item, i) for i, item in enumerate(extracted.get('source_records', []))], 'Changed collection source identity.'
        for reference in extracted.get('collection_evidence', []):
            assert reference['source_id'] in text and (reference['sha256'] or 'not available') in text, 'Missing collection source reference.'
        if not artifacts:
            assert 'HTML Deployment Report was not provided' in text, 'Missing HTML action.'
    return {'passed': True, 'static_tables_preserved': [0, 9, 10, 12, 13],
            'documentation_release_links_checked': True,
            'additional_resources_table_preserved_except_documentation_links': True,
            'static_body_elements_preserved': True,
            'original_placeholders_preserved': sorted(placeholders - replaced_cover_placeholders - {s['placeholder'] for s in substitutions} - ({attachment_placeholder} if evidence else set())),
            'customer_placeholders_replaced': sorted({s['placeholder'] for s in substitutions if s['placeholder'] in {'[CUSTOMER]', '[CUSTOMER NAME]'}}),
            'service_summary_placeholders_replaced': sorted({s['placeholder'] for s in field_substitutions}),
            'cover_placeholders_replaced': sorted(replaced_cover_placeholders), 'artifacts': artifacts,
            'confidentiality': confidentiality, 'document_integrity': integrity,
            **origin_audit,
            'layout_validation': 'OOXML structure only; pagination not rendered by Microsoft Word.'}


def validate_content_provenance(before, after, provenance):
    """Check shared text coverage against the selected Viya template."""
    return _validate_content_provenance(before, after, provenance, template_name=TEMPLATE_PATH.name)

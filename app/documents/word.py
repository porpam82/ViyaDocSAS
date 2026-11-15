"""Word primitives and content provenance independent of an installation platform.

Legacy Viya style and metadata identifiers are stable serialized report IDs.
They deliberately retain their spelling when used by the shared machinery.
"""
import copy
import json
import re
from collections import defaultdict

from lxml import etree

from ..provenance import (AI, SOURCE, TEMPLATE, TECHNICIAN, CREATED, VALIDATION,
                          GENERATED, ORIGINS, Content, origin)

NS = {'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

W = '{' + NS['w'] + '}'

PARSER = etree.XMLParser(resolve_entities=False, no_network=True)

SOURCE_STYLE = 'ViyaSourceSupported'

GENERATED_STYLE = 'ViyaAIGenerated'

STYLES = {SOURCE: SOURCE_STYLE, TECHNICIAN: 'ViyaTechnicianProvided',
          CREATED: GENERATED_STYLE, VALIDATION: 'ViyaValidationNote'}

PROVENANCE_ATTR = '_viya_provenance'


def table_span(xml, table_index):
    """Byte bounds of a w:tbl outside other tables, including nested cells."""
    depth, count, start = 0, -1, None
    for token in re.finditer(rb'<(/?)w:tbl(?=[\s>])[^>]*>', xml):
        if not token[1]:
            if depth == 0:
                count += 1
                start = token.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and count == table_index:
                return start, token.end()
    raise ValueError('Unsupported Word table serialization; no changes made.')


def body_child_spans(xml):
    """Exact byte bounds of direct Word body children, without reserializing XML."""
    from xml.parsers import expat
    parser = expat.ParserCreate(namespace_separator=' ')
    stack, spans = [], []
    body = NS['w'] + ' body'
    start = opening_end = None

    def begin(name, attrs):
        nonlocal start, opening_end
        if stack and stack[-1] == body:
            start = parser.CurrentByteIndex
            opening_end = xml.index(b'>', start) + 1
        stack.append(name)

    def end(name):
        if len(stack) > 1 and stack[-2] == body:
            stop = opening_end if xml[opening_end-2:opening_end] == b'/>' else xml.index(b'>', parser.CurrentByteIndex) + 1
            spans.append((start, stop))
        stack.pop()

    parser.StartElementHandler, parser.EndElementHandler = begin, end
    parser.Parse(xml, True)
    return spans


def text_of(element):
    return ''.join(element.xpath('.//w:t/text()', namespaces=NS))


def set_p(p, value, category=SOURCE, reference='Report generation metadata (version, history and UTC clock)'):
    set_p_parts(p, [Content(str(value), category, reference)])


def set_p_parts(p, parts):
    """Write separately classified runs; never shade a whole cell or paragraph."""
    props = p.find('.//'+W+'rPr')
    props = copy.deepcopy(props) if props is not None else etree.Element(W+'rPr')
    for child in list(props):
        if child.tag in {W+'highlight', W+'shd', W+'rStyle'}:
            props.remove(child)
    for child in list(p):
        if child.tag not in {W+'pPr',W+'bookmarkStart',W+'bookmarkEnd'}:
            p.remove(child)
    for part in parts:
        generated = part.origin in GENERATED
        value = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', part.rendered)
        run = etree.SubElement(p, W+'r')
        run_props = copy.deepcopy(props)
        if part.origin in STYLES:
            style = etree.Element(W+'rStyle')
            style.set(W+'val', STYLES[part.origin])
            run_props.insert(0, style)
        if generated:
            for child in list(run_props):
                if child.tag == W+'color':
                    run_props.remove(child)
            etree.SubElement(run_props, W+'color').set(W+'val', '000000')
            etree.SubElement(run_props, W+'highlight').set(W+'val', 'yellow')
            shading = etree.SubElement(run_props, W+'shd')
            shading.set(W+'fill', 'FFFF00')
            shading.set(W+'val', 'clear')
        run.append(run_props)
        for i, line in enumerate(value.split('\n')):
            if i:
                etree.SubElement(run, W+'br')
            text = etree.SubElement(run, W+'t')
            text.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
            text.text = line
            text.set(PROVENANCE_ATTR, json.dumps({'origin': part.origin, 'reference': part.reference}))


def set_cell(cell, value, category=SOURCE, reference='Report generation metadata (version, history and UTC clock)'):
    paras = cell.findall(W+'p')
    para = paras[0] if paras else etree.SubElement(cell,W+'p')
    set_p(para,value,category,reference)
    for other in paras[1:]:
        cell.remove(other)


def set_rows(table, rows):
    originals = table.findall(W+'tr')
    prototype = copy.deepcopy(originals[1])
    for row in originals[1:]:
        table.remove(row)
    for values, yellow in rows:
        row = copy.deepcopy(prototype)
        for cell,value in zip(row.findall(W+'tc'),values):
            set_cell(cell,value,CREATED if yellow else SOURCE)
        table.append(row)


def lines(value, width):
    return [[*parts, *(['']*(width-len(parts)))][:width] for line in value.splitlines() if line.strip() for parts in [[p.strip() for p in line.split('|', width-1)]]]


def replace_text(p, old, new, content_parts):
    """Replace a literal across split Word runs, preserving formatting and containers."""
    nodes = p.findall('.//'+W+'t')
    combined = ''.join(t.text or '' for t in nodes)
    start = combined.find(old)
    if start < 0:
        return
    stop, offset, inserted = start + len(old), 0, False
    for node in nodes:
        text = node.text or ''
        end = offset + len(text)
        if end > start and offset < stop:
            node.text = text[:max(0, start-offset)] + (new if not inserted else '') + text[max(0, stop-offset):]
            if not inserted:
                node.set(PROVENANCE_ATTR, json.dumps({'parts': [
                    {'text': part.text, 'origin': part.origin, 'reference': part.reference} for part in content_parts]}))
            inserted = True
        offset = end


def collect_provenance(root):
    """Record every text fragment and remove temporary bookkeeping from OOXML."""
    entries = []
    tree = root.getroottree()
    for node in root.iter(W+'t'):
        raw = node.attrib.pop(PROVENANCE_ATTR, None)
        if not node.text:
            continue
        if raw is None:
            raise ValueError('Populated text has no content provenance.')
        metadata = json.loads(raw)
        parts = metadata.get('parts', [{'text': node.text, **metadata}])
        if ''.join(part['text'] for part in parts) != node.text:
            raise ValueError('Content provenance does not match populated text.')
        start = 0
        for part in parts:
            Content(part['text'], part['origin'], part['reference'])
            end = start + len(part['text'])
            entries.append({'part': 'word/document.xml', 'location': tree.getpath(node),
                            'start': start, 'end': end, **part})
            start = end
    return {'categories': ORIGINS, 'entries': entries}


def validate_content_provenance(before, after, provenance, *, template_name):
    """Match every final text range to an explicit origin; no unclassified fallback."""
    groups = defaultdict(list)
    for entry in provenance.get('entries', []):
        assert entry['part'] == 'word/document.xml', 'Unknown provenance document part.'
        assert entry['origin'] in ORIGINS and entry['reference'], 'Missing content origin/reference.'
        groups[entry['location']].append(entry)
    tree = after.getroottree()
    original_tree = before.getroottree()
    original_text = {original_tree.getpath(node): (node.text if node.tag == W+'t' else text_of(node))
                     for node in before.iter() if node.tag in {W+'t', W+'p'}}
    nodes = {tree.getpath(node): node for node in after.iter(W+'t') if node.text}
    assert set(groups) == set(nodes), 'Unclassified or obsolete populated text.'
    runs = {category: set() for category in ORIGINS}
    counts = dict.fromkeys(ORIGINS, 0)
    for location, node in nodes.items():
        offset = 0
        run = node.getparent()
        for entry in groups[location]:
            assert entry['start'] == offset and entry['end'] > offset, 'Overlapping/incomplete provenance ranges.'
            assert node.text[entry['start']:entry['end']] == entry['text'], 'Populated content differs from its provenance.'
            offset = entry['end']
            category = entry['origin']
            counts[category] += 1
            runs[category].add(run)
            if category == TEMPLATE:
                assert not any(run.find('w:rPr/w:rStyle[@w:val="' + STYLES[k] + '"]', NS) is not None for k in GENERATED), 'Template content labelled as generated.'
                reference = entry['reference'].split('!word/document.xml#', 1)
                assert len(reference) == 2 and reference[0] == template_name, 'Missing original template reference.'
                assert reference[1] in original_text, 'Original template reference was not found.'
                template_text = original_text[reference[1]]
                assert entry['text'] in (template_text or ''), 'Text falsely classified as template content.'
            elif category in GENERATED:
                assert AI in text_of(run), 'Unlabelled generated content.'
                assert run.find('w:rPr/w:rStyle[@w:val="' + STYLES[category] + '"]', NS) is not None, 'Incorrect generated content category.'
                assert run.find('w:rPr/w:highlight[@w:val="yellow"]', NS) is not None, 'Unmarked generated content.'
                color = run.find('w:rPr/w:color', NS)
                assert color is not None and color.get(W+'val') == '000000', 'Unreadable generated content.'
            else:
                assert run.find('w:rPr/w:highlight[@w:val="yellow"]', NS) is None, 'Source/technician content highlighted as generated.'
                assert run.find('w:rPr/w:shd[@w:fill="FFFF00"]', NS) is None, 'Source/technician content shaded as generated.'
                assert not any(run.find('w:rPr/w:rStyle[@w:val="' + STYLES[k] + '"]', NS) is not None for k in GENERATED), 'Source/technician content labelled as generated.'
            if category != TEMPLATE:
                for ancestor in run.iterancestors():
                    if ancestor.tag in {W+'p', W+'tc', W+'tr'}:
                        props = {W+'p': 'pPr', W+'tc': 'tcPr', W+'tr': 'trPr'}[ancestor.tag]
                        assert ancestor.find('w:' + props + '/w:shd[@w:fill="FFFF00"]', NS) is None, 'Whole paragraph/cell/row highlighted.'
        assert offset == len(node.text), 'Partially unclassified text.'
    return {'content_origin_runs': {category: len(items) for category, items in runs.items()},
            'content_origin_fragments': counts, 'content_provenance_checked': True,
            'unclassified_text_fragments': 0}

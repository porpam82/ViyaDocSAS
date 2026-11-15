"""Bind Viya documentation links to an evidenced release using SAS's catalogue.

Generation is offline. Never calculate v_NNN from a date or use 'latest' as a
substitute for an unknown release. Catalogue updates are explicit and reviewable.
"""
import copy
import hashlib
import json
import re
from pathlib import Path

from lxml import etree

from ...provenance import Content, SOURCE, TECHNICIAN, GENERATED

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
PROVENANCE = '_viya_provenance'
CATALOG_PATH = Path(__file__).parent/'assets/sas-documentation-catalog.json'
PORTAL = 'https://documentation.sas.com/'
LICENSE_TOPIC = 'callicense/n14rkqa3cycmd0n1ub50k47x7lbb.htm'
USER_REFERENCE = 'User request: documentation note immediately below section 4.3, for the installed release'
DOC_URL = re.compile(r'https://(?:go\.)?documentation\.sas\.com/doc/[^/\s]+/'
                     r'(?P<collection>sasadmincdc|itopscdc)/[^/\s]+/'
                     r'(?P<topic>[^\s<>"\]]+?\.htm(?:#[A-Za-z0-9_-]+)?)')


def documentation_context(record):
    raw = CATALOG_PATH.read_bytes()
    catalog = json.loads(raw)
    value = record.get('value', '')
    versions = set(re.findall(r'\b20\d{2}\.\d{1,2}(?:\.\d+)?\b', value))
    cadence = 'lts' if re.search(r'\b(?:long[ -]term\s+support|lts)\b', value, re.I) else 'stable' if re.search(r'\bstable\b', value, re.I) else ''
    release = next(iter(versions)) if len(versions) == 1 else ''
    trustworthy = (record.get('content_origin', SOURCE) not in GENERATED
                   and not record.get('alternatives') and record.get('status') not in {'missing', 'unknown'})
    mappings = {}
    if release and trustworthy:
        for collection, source in catalog['collections'].items():
            matches = [entry for entry in source['versions'] if entry['softwareVersion'] == release
                       and (cadence != 'lts' or entry['lts'])]
            if len(matches) == 1:
                mappings[collection] = {**matches[0], 'source': source['source']}
    label = (('LTS ' if cadence == 'lts' else 'Stable ' if cadence == 'stable' else '') + release)
    return {'input': copy.deepcopy(record), 'software_version': release, 'cadence': cadence,
            'label': label, 'collections': mappings, 'status': 'matched' if len(mappings) == 2 else 'unresolved',
            'catalog_sha256': hashlib.sha256(raw).hexdigest(), 'catalog_retrieved_at': catalog['retrieved_at']}


def bind_url(url, context):
    match = DOC_URL.fullmatch(url)
    if not match:
        return url
    mapping = context['collections'].get(match['collection'])
    if not mapping:
        return PORTAL
    return f"https://go.documentation.sas.com/doc/en/{match['collection']}/{mapping['version']}/{match['topic']}"


def _parts(node):
    metadata = json.loads(node.get(PROVENANCE))
    return metadata.get('parts', [{'text': node.text or '', **metadata}])


def _slice(parts, start, stop):
    result, offset = [], 0
    for part in parts:
        end = offset + len(part['text'])
        text = part['text'][max(0, start-offset):max(0, min(stop, end)-offset)] if end > start and offset < stop else ''
        if text:
            result.append({**part, 'text': text})
        offset = end
    return result


def rewrite_document_urls(root, context, provenance=False):
    """Preserve run/container formatting, including URLs split across Word runs."""
    changes = []
    for paragraph in root.iter(W+'p'):
        if paragraph.find('.//'+W+'p') is not None:
            continue
        nodes = list(paragraph.iter(W+'t'))
        combined = ''.join(n.text or '' for n in nodes)
        for match in reversed(list(DOC_URL.finditer(combined))):
            old = match.group(); new = bind_url(old, context)
            if old == new:
                continue
            offset, inserted = 0, False
            reference = context['collections'].get(match['collection'], {}).get('source', USER_REFERENCE)
            for node in nodes:
                text = node.text or ''; end = offset + len(text)
                if end > match.start() and offset < match.end():
                    start, stop = max(0, match.start()-offset), min(len(text), match.end()-offset)
                    replacement = new if not inserted else ''
                    if provenance:
                        parts = _parts(node)
                        mapped = _slice(parts, 0, start)
                        if replacement:
                            mapped.append({'text': replacement, 'origin': SOURCE, 'reference': reference})
                        mapped.extend(_slice(parts, stop, len(text)))
                        node.set(PROVENANCE, json.dumps({'parts': mapped}))
                    node.text = text[:start] + replacement + text[stop:]
                    inserted = True
                offset = end
            changes.append({'kind': 'visible_url', 'original': old, 'target': new})
    return changes


def apply_documentation_links(contents, root, version_record):
    from ...documents.word import set_p_parts, text_of
    context = documentation_context(version_record)
    changes = rewrite_document_urls(root, context, provenance=True)
    relationships = etree.fromstring(contents['word/_rels/document.xml.rels'])
    for relation in relationships:
        old = relation.get('Target', '')
        if DOC_URL.fullmatch(old):
            new = bind_url(old, context)
            relation.set('Target', new)
            changes.append({'kind': 'hyperlink', 'id': relation.get('Id'), 'original': old, 'target': new})
    mapping = context['collections'].get('sasadmincdc')
    url = (f"https://go.documentation.sas.com/doc/en/sasadmincdc/{mapping['version']}/{LICENSE_TOPIC}"
           if mapping else PORTAL)
    label = 'SAS documentation for ' + context['label'] if mapping else 'SAS Help Center'
    paragraph = etree.Element(W+'p')
    props = etree.SubElement(paragraph, W+'pPr')
    etree.SubElement(props, W+'keepNext')
    etree.SubElement(props, W+'spacing', {W+'before': '0', W+'after': '0', W+'line': '240', W+'lineRule': 'auto'})
    etree.SubElement(props, W+'jc', {W+'val': 'left'})
    set_p_parts(paragraph, [Content('For more information and detailed instructions, consult the ', TECHNICIAN, USER_REFERENCE),
                            Content(label, SOURCE, mapping['source'] if mapping else USER_REFERENCE),
                            Content('.', TECHNICIAN, USER_REFERENCE)])
    ids = {r.get('Id') for r in relationships}
    index = 1
    while f'rIdReleaseDocumentation{index}' in ids:
        index += 1
    ident = f'rIdReleaseDocumentation{index}'
    etree.SubElement(relationships, REL+'Relationship', Id=ident,
                     Type=R[1:-1]+'/hyperlink', Target=url, TargetMode='External')
    run = paragraph.findall(W+'r')[1]
    properties = run.find(W+'rPr')
    etree.SubElement(properties, W+'color', {W+'val': '0563C1'})
    etree.SubElement(properties, W+'u', {W+'val': 'single'})
    paragraph.remove(run)
    hyperlink = etree.Element(W+'hyperlink', {R+'id': ident}); hyperlink.append(run)
    paragraph.insert(2, hyperlink)
    headings = [p for p in root.find(W+'body') if text_of(p).strip() == 'License Renewal']
    assert len(headings) == 1, 'Missing/ambiguous License Renewal heading.'
    headings[0].addnext(paragraph)
    contents['word/_rels/document.xml.rels'] = etree.tostring(relationships, xml_declaration=True, encoding='UTF-8', standalone=True)
    return {**context, 'replacements': changes, 'note_url': url, 'note_label': label,
            'note_relationship_id': ident}, paragraph


def validate_documentation_links(archive, before, after, audit):
    from ...documents.word import text_of
    expected = documentation_context(audit['input'])
    assert all(audit[key] == value for key, value in expected.items()), 'Documentation release mapping changed.'
    relations = etree.fromstring(archive.read('word/_rels/document.xml.rels'))
    relationships = {r.get('Id'): r for r in relations}
    for relation in relations:
        url = relation.get('Target', '')
        if DOC_URL.fullmatch(url):
            assert url == bind_url(url, expected), 'Hyperlink points to a different SAS release.'
    for paragraph in after.iter(W+'p'):
        if paragraph.find('.//'+W+'p') is None:
            for match in DOC_URL.finditer(text_of(paragraph)):
                assert match.group() == bind_url(match.group(), expected), 'Visible URL points to a different SAS release.'
    heading = next(p for p in after.find(W+'body') if text_of(p).strip() == 'License Renewal')
    note = heading.getnext()
    assert text_of(note) == 'For more information and detailed instructions, consult the ' + audit['note_label'] + '.'
    hyperlink = note.find(W+'hyperlink')
    assert hyperlink is not None and hyperlink.get(R+'id') == audit['note_relationship_id']
    assert relationships[audit['note_relationship_id']].get('Target') == audit['note_url']
    assert audit['note_url'] == bind_url('https://go.documentation.sas.com/doc/en/sasadmincdc/v_068/'+LICENSE_TOPIC, expected)
    for item in audit['replacements']:
        assert item['target'] == bind_url(item['original'], expected)
        if item['kind'] == 'hyperlink':
            assert relationships[item['id']].get('Target') == item['target']
    # Expected static XML changes only the literal documentation URLs. Keep the
    # original template tree untouched for provenance/placeholder validation.
    transformed = copy.deepcopy(before)
    rewrite_document_urls(transformed, expected)
    return transformed

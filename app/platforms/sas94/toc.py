"""Refresh existing SAS94 TOC caches without rebuilding the Word layout.

Labels come from the report's own bookmarked headings, never installation data.
Page caches require a source-bound, read-only pagination measurement. The client
collector has no dependency on this workstation-only document utility.
"""
from copy import deepcopy
import hashlib
import re
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
from app.documents.text_ranges import text_of, replace_range

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
NS = {'w': W[1:-1]}


def entries(root):
    for paragraph in root.findall('.//w:p', NS):
        style = paragraph.find('w:pPr/w:pStyle', NS)
        if style is None or not re.fullmatch(r'TOC\d+', style.get(W+'val', '')):
            continue
        for link in paragraph.findall('w:hyperlink', NS):
            anchor = link.get(W+'anchor')
            if anchor:
                yield paragraph, link, anchor


def label_nodes(link):
    nodes = []
    for node in link.iter():
        if node.tag in {W+'fldChar', W+'fldSimple'}:
            break
        if node.tag == W+'t':
            nodes.append(node)
    return nodes


def label_cache(link, heading=None):
    """Separate Word's list-number prefix from the cached heading text.

    Word uses either a number followed by a tab or an inline number and space.
    Tabs are not text nodes, so keep their positions while replacing the title.
    """
    nodes = label_nodes(link)
    raw = ''.join(n.text or '' for n in nodes)
    if raw == heading:
        return '', raw
    before_tab = []
    tabs = 0
    for node in link.iter():
        if node.tag in {W+'fldChar', W+'fldSimple'}:
            break
        if node.tag == W+'tab':
            tabs += 1
        elif node.tag == W+'t' and tabs == 0:
            before_tab.append(node.text or '')
    number = ''.join(before_tab)
    if tabs >= 2 and re.fullmatch(r'\d+(?:\.\d+)*[.)]?', number):
        return number, raw[len(number):]
    match = re.match(r'^(\d+(?:\.\d+)*[.)]?\s+)', raw)
    if match:
        return match[0], raw[len(match[0]):]
    return '', raw


def refresh_labels(root):
    repairs = []
    names = {m.get(W+'name') for m in root.findall('.//w:bookmarkStart', NS)}
    next_id = max((int(m.get(W+'id')) for m in root.findall('.//w:bookmarkStart', NS)
                   if m.get(W+'id', '').isdigit()), default=0)+1
    # Some historical section replacements lost heading bookmarks. Restore only
    # a unique, exact heading-text match. Never guess a section from its position.
    for _, link, anchor in entries(root):
        if anchor in names:
            continue
        label = label_cache(link)[1].strip()
        candidates = []
        for paragraph in root.findall('.//w:body/w:p', NS):
            style = paragraph.find('w:pPr/w:pStyle', NS)
            if (style is not None and re.fullmatch(r'(?:Heading|DocBHead)\d+', style.get(W+'val', ''))
                    and label and text_of(paragraph).strip() == label):
                candidates.append(paragraph)
        if len(candidates) == 1:
            heading = candidates[0]
            start = etree.Element(W+'bookmarkStart', {W+'name': anchor, W+'id': str(next_id)})
            end = etree.Element(W+'bookmarkEnd', {W+'id': str(next_id)})
            heading.insert(1 if heading.find('w:pPr', NS) is not None else 0, start)
            heading.append(end)
            repairs.append({'anchor': anchor, 'bookmark_id': str(next_id), 'label': label,
                'method': 'unique_exact_heading_text', 'heading_xpath': root.getroottree().getpath(heading)})
            names.add(anchor)
            next_id += 1
    bookmarks = {}
    for mark in root.findall('.//w:bookmarkStart', NS):
        heading = next((p for p in mark.iterancestors() if p.tag == W+'p'), None)
        if heading is not None:
            bookmarks.setdefault(mark.get(W+'name'), []).append(heading)
    result = {'entries': [], 'issues': [], 'bookmark_repairs': repairs}
    for paragraph, link, anchor in entries(root):
        headings = bookmarks.get(anchor, [])
        nodes = label_nodes(link)
        if len(headings) != 1 or not nodes or not text_of(headings[0]).strip():
            result['issues'].append({'anchor': anchor, 'reason': 'Missing or ambiguous bookmarked heading or label cache.'})
            continue
        label = text_of(headings[0]).strip()
        prefix, before = label_cache(link, label)
        if before != label:
            replace_range(link, len(prefix), len(prefix)+len(before), label)
        # A resolved heading must not inherit a stale missing-data marker from
        # the old TOC. Do not change text colour, style, tabs or field structure.
        if not headings[0].findall('.//w:highlight', NS):
            for node in nodes:
                for highlight in node.getparent().findall('w:rPr/w:highlight', NS):
                    highlight.getparent().remove(highlight)
        result['entries'].append({'anchor': anchor, 'previous_label': before,
            'label': label, 'number_prefix': prefix, 'heading_xpath': root.getroottree().getpath(headings[0]),
            'toc_xpath': root.getroottree().getpath(paragraph),
            'method': 'bookmarked_report_heading'})
    return result


def refresh_pages(root, pagination):
    pages = pagination['bookmark_pages']
    result = []
    for _, link, anchor in entries(root):
        stack, fields = [], []
        for node in link.iter():
            if node.tag == W+'fldChar':
                kind = node.get(W+'fldCharType')
                if kind == 'begin':
                    stack.append({'instruction': '', 'nodes': [], 'result': False})
                elif kind == 'separate' and stack:
                    stack[-1]['result'] = True
                elif kind == 'end' and stack:
                    fields.append(stack.pop())
            elif node.tag == W+'instrText' and stack:
                stack[-1]['instruction'] += node.text or ''
            elif node.tag == W+'t' and stack and stack[-1]['result']:
                stack[-1]['nodes'].append(node)
        if stack:
            raise ValueError('Unbalanced TOC page field: '+anchor)
        matches = []
        for field in fields:
            match = re.match(r'\s*PAGEREF\s+(?:"([^"]+)"|(\S+))', field['instruction'], re.I)
            if match:
                matches.append((match.group(1) or match.group(2), field))
        if len(matches) != 1 or matches[0][0] != anchor:
            raise ValueError('TOC hyperlink and PAGEREF disagree: '+anchor)
        page = pages.get(anchor)
        if type(page) is not int or not 1 <= page <= pagination['pages']:
            raise ValueError('No valid measured page for '+anchor)
        nodes = matches[0][1]['nodes']
        if not nodes:
            raise ValueError('Missing TOC page cache: '+anchor)
        previous = ''.join(n.text or '' for n in nodes)
        nodes[0].text = str(page)
        for node in nodes[1:]:
            node.text = ''
        result.append({'anchor': anchor, 'page': page, 'previous_page': previous,
                       'method': 'read_only_writer_bookmark_pagination'})
    return result


def revise_toc(source, output, pagination=None):
    source, output = Path(source), Path(output)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if pagination is not None:
        if (pagination.get('source_sha256') != digest or
                pagination.get('status') != 'passed' or not pagination.get('source_unchanged')):
            raise ValueError('Pagination is not bound to this unchanged source document.')
    with ZipFile(source) as archive:
        parts = [(info, archive.read(info.filename)) for info in archive.infolist()]
    root = etree.fromstring(dict((i.filename, d) for i, d in parts)['word/document.xml'])
    original = deepcopy(root)
    mapping = refresh_labels(root)
    if mapping['issues'] or not mapping['entries']:
        raise ValueError('TOC has unresolved headings: '+str(mapping['issues']))
    if pagination is not None and any(e['previous_label'] != e['label'] for e in mapping['entries']):
        raise ValueError('Refresh labels and measure pagination before updating page caches.')
    mapping['pagination'] = refresh_pages(root, pagination) if pagination is not None else []
    # Only TOC caches and restored invisible heading bookmarks may change.
    # All reviewed text, highlighting, geometry and table contents are protected.
    for tree in (original, root):
        masked = deepcopy(tree)
        for paragraph in dict.fromkeys(p for p, _, _ in entries(masked)):
            paragraph.getparent().remove(paragraph)
        if tree is root:
            ids = {r['bookmark_id'] for r in mapping['bookmark_repairs']}
            for mark in list(masked.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS)):
                if mark.get(W+'id') in ids:
                    mark.getparent().remove(mark)
        if tree is original:
            protected = etree.tostring(masked, method='c14n')
        else:
            assert etree.tostring(masked, method='c14n') == protected
    data = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    from ...documents.integrity import write_docx
    write_docx({info.filename: data if info.filename == 'word/document.xml' else content
                for info, content in parts}, output)
    mapping.update(source_sha256=digest, document_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        validation={'non_toc_xml_unchanged': not mapping['bookmark_repairs'],
                    'non_toc_content_and_formatting_unchanged': True, 'other_zip_members_unchanged': True,
                    'pagination_measured': pagination is not None, 'master_saved_by_office': False})
    return mapping


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--pagination', type=Path)
    parser.add_argument('--mapping', required=True, type=Path)
    args = parser.parse_args()
    if args.mapping.exists():
        parser.error('Mapping output already exists.')
    pagination = json.loads(args.pagination.read_text()) if args.pagination else None
    result = revise_toc(args.source, args.output, pagination)
    args.mapping.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print('TOC entries:', len(result['entries']), '; page caches:', len(result['pagination']))


if __name__ == '__main__':
    main()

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
    from .word_integrity import write_docx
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


def _heading_level(paragraph):
    style = paragraph.find('w:pPr/w:pStyle', NS)
    match = re.fullmatch(r'(?:Heading|DocBHead)([1-4])', style.get(W+'val', '') if style is not None else '')
    if match:
        return int(match.group(1))
    outline = paragraph.find('w:pPr/w:outlineLvl', NS)
    if outline is not None and outline.get(W+'val') in {'0', '1', '2', '3'}:
        return 1 + int(outline.get(W+'val'))
    return None


def trim_chapter_spacing(body):
    """Preserve chapter page breaks and remove preceding empty layout paragraphs."""
    formatting = {W+n for n in ('p', 'pPr', 'pStyle', 'r', 'rPr', 't', 'br', 'lastRenderedPageBreak')}
    for paragraph in list(body.findall(W+'p')):
        level = _heading_level(paragraph)
        if level and not text_of(paragraph).strip() and all(child.tag == W+'pPr' for child in paragraph):
            body.remove(paragraph)
        elif level == 1:
            # The controlled Heading1 style already starts a new page. A spacer
            # carrying direct line spacing can also contain a manual page break.
            allowed = formatting
            style = paragraph.find('w:pPr/w:pStyle', NS)
            page_break = paragraph.find('w:pPr/w:pageBreakBefore', NS)
            if (style is not None and style.get(W+'val') == 'Heading1'
                    and (page_break is None or page_break.get(W+'val', '1') in {'1', 'true', 'on'})):
                allowed = formatting | {W+'spacing'}
            node = paragraph.getprevious()
            while node is not None:
                previous = node.getprevious()
                if node.tag in {W+'bookmarkStart', W+'bookmarkEnd'}:
                    node = previous
                    continue
                if (node.tag != W+'p' or text_of(node).strip()
                        or any(e.tag not in allowed for e in node.iter())
                        or any(e.get(W+'type') != 'page' for e in node.iter(W+'br'))):
                    break
                body.remove(node)
                node = previous


def rebuild_generated_index(body, clones):
    """Build the cached Word index from every surviving outline heading, in order."""
    rows = list(entries(body))
    if not rows:
        raise ValueError('The controlled Word template has no TOC entry prototypes.')
    position = body.index(rows[0][0])
    by_anchor = {anchor: p for p, _, anchor in rows}
    by_level = {int(p.find('w:pPr/w:pStyle', NS).get(W+'val')[3:]): p for p, _, _ in rows}
    intro = [deepcopy(r) for r in rows[0][0].findall(W+'r')]
    # The template closes the outer field in a separate paragraph. Move its
    # closing run into the last entry so an invisible extra line cannot overflow.
    closing = rows[-1][0].getnext()
    if closing is None or closing.find('w:r/w:fldChar[@w:fldCharType="end"]', NS) is None:
        raise ValueError('The controlled Word template lacks its TOC end marker.')
    end_run = deepcopy(closing.find('w:r/w:fldChar[@w:fldCharType="end"]', NS).getparent())
    body.remove(closing)
    for paragraph, _, _ in rows:
        body.remove(paragraph)
    cache = []
    numbering = [0] * 4
    names = {m.get(W+'name') for m in body.iter(W+'bookmarkStart')}
    next_id = max(int(m.get(W+'id')) for m in body.iter(W+'bookmarkStart')) + 1
    for heading in body.findall(W+'p'):
        level = _heading_level(heading)
        title = text_of(heading).strip()
        if not level or not title:
            continue
        target = next((mark.get(W+'name') for mark in heading.iter(W+'bookmarkStart')
                       if clones.get(mark.get(W+'name'), mark.get(W+'name')) in by_anchor), None)
        if target is None:
            target = f'_TocViyaDoc{next_id}'
            while target in names:
                next_id += 1
                target = f'_TocViyaDoc{next_id}'
            bookmark = etree.Element(W+'bookmarkStart', {W+'name': target, W+'id': str(next_id)})
            heading.insert(1 if heading.find(W+'pPr') is not None else 0, bookmark)
            heading.append(etree.Element(W+'bookmarkEnd', {W+'id': str(next_id)}))
            names.add(target)
            next_id += 1
        prototype = by_anchor.get(clones.get(target, target), by_level[level])
        row = deepcopy(prototype)
        for element in list(row):
            if element.tag not in {W+'hyperlink', W+'pPr'}:
                row.remove(element)
        link = row.find(W+'hyperlink')
        link.set(W+'anchor', target)
        nodes = label_nodes(link)
        numbering[level - 1] += 1
        numbering[level:] = [0] * (4 - level)
        nodes[-1].text = ".".join(str(n) for n in numbering[:level]) + " " + title
        for node in nodes[:-1]:
            node.getparent().remove(node)
        # Keep the right-aligned page tab only. The original number-to-label
        # separator belongs to the old cached list number.
        tabs = list(link.iter(W+'tab'))
        for tab in tabs[:-1]:
            tab.getparent().remove(tab)
        for instruction in link.iter(W+'instrText'):
            instruction.text = ' PAGEREF ' + target + r' \h '
        # No measured page numbers exist in a template. A clickable heading
        # cache is useful on its own when a layout engine is unavailable.
        for value in list(link.iter(W+'t'))[1:]:
            value.text = ''
        cache.append(row)
    if not cache:
        raise ValueError('The generated report contains no outline headings.')
    for run in intro:
        for instruction in run.iter(W+'instrText'):
            instruction.text = r' TOC \o "1-4" \h \z \u '
        cache[0].insert(cache[0].index(cache[0].find(W+'hyperlink')), run)
    cache[-1].append(end_run)
    for offset, row in enumerate(cache):
        body.insert(position + offset, row)


def measure_generated_pages(parts, *, required=False, private=False):
    """Use the existing optional UNO measurement tool before atomic publication."""
    import json
    import os
    import subprocess
    from tempfile import TemporaryDirectory
    from .word_integrity import write_docx

    python = os.environ.get('VIYADOCSAS_PAGINATION_PYTHON')
    if not python:
        if not required:
            return {}
        python = '/usr/bin/python3'
    tool = Path(__file__).resolve().parents[3] / 'scripts/render_sas94_pagination.py'
    with TemporaryDirectory(prefix='sas94-pagination-') as directory:
        stage = Path(directory)
        def measure(name):
            source = stage / (name + '.docx')
            mapping = stage / (name + '.json')
            write_docx(parts, source)
            subprocess.run([python, str(tool), str(source), str(stage / (name + '.pdf')), str(mapping),
                            *(['--measure-only'] if private else [])],
                           check=True, timeout=180, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL if private else None)
            measurement = json.loads(mapping.read_text())
            if (measurement.get('source_sha256') != hashlib.sha256(source.read_bytes()).hexdigest()
                    or measurement.get('status') != 'passed' or not measurement.get('source_unchanged')):
                raise ValueError('Pagination does not describe this generated source.')
            if measurement.get('first_table_page') != 2:
                raise ValueError('The complete cover must fit on one readable page. Layout review required.')
            return measurement

        measurement = measure('source')
        root = etree.fromstring(parts['word/document.xml'])
        changes = refresh_pages(root, measurement)
        if not changes:
            raise ValueError('Measured document contains no clickable TOC entries.')
        parts['word/document.xml'] = etree.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
        from .word_review import refresh_page_totals
        refresh_page_totals(parts, measurement['pages'])
        final = measure('final')
        if (measurement['pages'] != final['pages']
                or any(final['bookmark_pages'].get(row['anchor']) != row['page'] for row in changes)):
            raise ValueError('Final Writer layout differs from the generated TOC page caches.')
        return {'cached_page_numbers_verified': True, 'measured_toc_entries': len(changes),
                'pages': measurement['pages'], 'scope': 'Read-only Writer bookmark pagination.'}


if __name__ == '__main__':
    main()

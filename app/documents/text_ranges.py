"""OOXML text substitutions that retain the surrounding Word formatting.

These mechanics are shared; field interpretation belongs to the report profile.
"""
from copy import deepcopy
from bisect import bisect_right
import re

from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'w': W}
SPACE = '{http://www.w3.org/XML/1998/namespace}space'


def text_of(node):
    return ''.join(node.xpath('.//w:t/text()', namespaces=NS))


def replace_range(paragraph, start, end, value):
    """Replace a character range, including ranges spanning multiple runs."""
    positions, position = [], 0
    for node in paragraph.findall('.//w:t', NS):
        length = len(node.text or '')
        positions.append((node, position, position + length))
        position += length
    if not 0 <= start <= end <= position:
        raise ValueError('Text range lies outside its paragraph.')
    selected = [(n, a, b) for n, a, b in positions if b > start and a < end]
    if not selected:
        node = next((n for n, _, _ in positions if n.getparent().tag == f'{{{W}}}r'), None)
        if node is None:
            run = paragraph.find('w:r', NS)
            if run is None:
                run = etree.SubElement(paragraph, f'{{{W}}}r')
            node = etree.SubElement(run, f'{{{W}}}t')
        selected = [(node, 0, 0)]
        start = end = 0
    first, a, _ = selected[0]
    last, last_a, _ = selected[-1]
    prefix = (first.text or '')[:max(0, start - a)]
    suffix = (last.text or '')[max(0, end - last_a):]
    for node, _, _ in selected:
        node.text = ''
        node.set(SPACE, 'preserve')
    lines = str(value).split('\n')
    first.text = prefix + lines[0]
    parent, tail = first.getparent(), first
    index = parent.index(first)
    for line in lines[1:]:
        index += 1
        parent.insert(index, etree.Element(f'{{{W}}}br'))
        index += 1
        tail = etree.Element(f'{{{W}}}t')
        tail.set(SPACE, 'preserve')
        tail.text = line
        parent.insert(index, tail)
    if last is first:
        tail.text = (tail.text or '') + suffix
    else:
        last.text = suffix


def replace_paragraph(paragraph, value):
    for element in list(paragraph.xpath('.//w:r/w:br | .//w:r/w:tab', namespaces=NS)):
        if element.tag == f'{{{W}}}br' and element.get(f'{{{W}}}type') in {'page', 'column'}:
            continue
        element.getparent().remove(element)
    replace_range(paragraph, 0, len(text_of(paragraph)), value)


def shift_bound_ranges(records, start, end, value):
    """Move previously bound fields when an earlier text replacement resizes."""
    delta = len(value.replace('\n', '')) - (end - start)
    for record in records:
        for span in record['rendered_character_ranges']:
            if span[0] >= end:
                span[0] += delta
                span[1] += delta
            elif span[1] > start:
                raise ValueError('Overlapping source-bound template replacements.')


def _highlight_segments(run, segments, *, preserve_existing):
    parent, index, properties = run.getparent(), run.getparent().index(run), run.find('w:rPr', NS)
    replacements, boundaries, total = [], [], 0
    for offset, (value, marked) in enumerate(segments):
        new = etree.Element(f'{{{W}}}r', attrib=dict(run.attrib))
        props = deepcopy(properties) if properties is not None else etree.Element(f'{{{W}}}rPr')
        for item in list(props):
            shading = item.tag == f'{{{W}}}shd' and item.get(f'{{{W}}}fill', '').upper() in {'FFFF00', 'YELLOW'}
            if ((marked or not preserve_existing) and (item.tag == f'{{{W}}}highlight' or shading)
                    or marked and item.tag == f'{{{W}}}color'):
                props.remove(item)
        if marked:
            etree.SubElement(props, f'{{{W}}}color').set(f'{{{W}}}val', '000000')
            etree.SubElement(props, f'{{{W}}}highlight').set(f'{{{W}}}val', 'yellow')
        if len(props):
            new.append(props)
        replacements.append(new)
        total += len(value)
        boundaries.append(total)
    # Split text nodes, not a flattened reconstruction of Word controls.
    # Preserve tabs, typed/clear breaks and zero-width pagination cache markers.
    cursor = 0
    for child in run:
        if child.tag == f'{{{W}}}rPr':
            continue
        owner = min(bisect_right(boundaries, cursor), len(replacements)-1)
        if child.tag == f'{{{W}}}t':
            text = child.text or ''
            start = 0
            while start < len(text):
                owner = min(bisect_right(boundaries, cursor), len(replacements)-1)
                size = min(len(text)-start, boundaries[owner]-cursor)
                if size <= 0:
                    raise ValueError('Highlight segments do not match the original Word text.')
                node = deepcopy(child)
                node.set(SPACE, 'preserve')
                node.text = text[start:start+size]
                replacements[owner].append(node)
                start += size
                cursor += size
        else:
            replacements[owner].append(deepcopy(child))
            if child.tag == f'{{{W}}}br':
                cursor += 1
    if cursor != total:
        raise ValueError('Highlight segments do not match the original Word text.')
    for offset, new in enumerate(replacements):
        parent.insert(index + offset, new)
    parent.remove(run)


def highlight_range(paragraph, start, end):
    """Mark one source-bound text occurrence, retaining other deliberate marks.

    Coordinates use text_of/replace_range semantics: line breaks do not consume
    character positions. A value repeated elsewhere is a different occurrence.
    """
    if not 0 <= start <= end <= len(text_of(paragraph)):
        raise ValueError('Highlight range lies outside its paragraph.')
    position = 0
    for run in list(paragraph.findall('.//w:r', NS)):
        length = len(text_of(run))
        left, right = max(start, position), min(end, position + length)
        if left < right:
            if any(c.tag not in {f'{{{W}}}rPr', f'{{{W}}}t', f'{{{W}}}br', f'{{{W}}}tab',
                                f'{{{W}}}lastRenderedPageBreak'} for c in run):
                raise ValueError('The bound highlight range contains unsupported Word controls.')
            segments = []
            cursor = position
            for child in run:
                if child.tag == f'{{{W}}}br':
                    if segments:
                        segments[-1] = (segments[-1][0] + '\n', segments[-1][1])
                    else:
                        segments.append(('\n', False))
                elif child.tag == f'{{{W}}}t':
                    for character in child.text or '':
                        marked = start <= cursor < end
                        if segments and segments[-1][1] == marked:
                            segments[-1] = (segments[-1][0] + character, marked)
                        else:
                            segments.append((character, marked))
                        cursor += 1
            _highlight_segments(run, segments, preserve_existing=True)
        position += length


def highlight_phrases(root, phrase='Por confirmar', *, preserve_existing=False):
    """Highlight only matching text, splitting mixed known/unknown runs."""
    count = 0
    pattern = re.compile(re.escape(phrase), re.IGNORECASE)
    for run in list(root.findall('.//w:r', NS)):
        if any(c.tag not in {f'{{{W}}}rPr', f'{{{W}}}t', f'{{{W}}}br', f'{{{W}}}tab',
                             f'{{{W}}}lastRenderedPageBreak'} for c in run):
            continue
        text = ''.join((c.text or '') if c.tag == f'{{{W}}}t' else '\n'
                       for c in run if c.tag in {f'{{{W}}}t', f'{{{W}}}br'})
        matches = list(pattern.finditer(text))
        if not matches:
            continue
        count += len(matches)
        segments, cursor = [], 0
        for match in matches:
            if match.start() > cursor:
                segments.append((text[cursor:match.start()], False))
            segments.append((match.group(), True))
            cursor = match.end()
        if cursor < len(text):
            segments.append((text[cursor:], False))
        _highlight_segments(run, segments, preserve_existing=preserve_existing)
    return count

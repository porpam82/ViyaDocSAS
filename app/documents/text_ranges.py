"""OOXML text substitutions that retain the surrounding Word formatting.

These mechanics are shared; field interpretation belongs to the report profile.
"""
from copy import deepcopy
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


def highlight_phrases(root, phrase='Por confirmar'):
    """Highlight only matching text, splitting mixed known/unknown runs."""
    count = 0
    pattern = re.compile(re.escape(phrase), re.IGNORECASE)
    for run in list(root.findall('.//w:r', NS)):
        if any(c.tag not in {f'{{{W}}}rPr', f'{{{W}}}t', f'{{{W}}}br',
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
        parent, index, properties = run.getparent(), run.getparent().index(run), run.find('w:rPr', NS)
        for offset, (value, marked) in enumerate(segments):
            new = etree.Element(f'{{{W}}}r')
            props = deepcopy(properties) if properties is not None else etree.Element(f'{{{W}}}rPr')
            for item in list(props):
                if item.tag == f'{{{W}}}highlight' or (item.tag == f'{{{W}}}shd' and item.get(f'{{{W}}}fill', '').upper() in {'FFFF00', 'YELLOW'}) or (marked and item.tag == f'{{{W}}}color'):
                    props.remove(item)
            if marked:
                etree.SubElement(props, f'{{{W}}}color').set(f'{{{W}}}val', '000000')
                etree.SubElement(props, f'{{{W}}}highlight').set(f'{{{W}}}val', 'yellow')
            if len(props):
                new.append(props)
            for i, line in enumerate(value.split('\n')):
                if i:
                    etree.SubElement(new, f'{{{W}}}br')
                node = etree.SubElement(new, f'{{{W}}}t')
                node.set(SPACE, 'preserve')
                node.text = line
            parent.insert(index + offset, new)
        parent.remove(run)
    return count

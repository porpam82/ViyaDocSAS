"""The approved product table; no formatting changes outside this table."""
import re

from lxml import etree

from ...provenance import Content, SOURCE

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
NS = {'w': W[1:-1]}
CAPTION = 'ViyaFormatting:software.products'
HEADER_REFERENCE = 'app/product_table.py: deterministic product column labels'


def node(parent, name, **attrs):
    return etree.SubElement(parent, W + name, {W + key: str(value) for key, value in attrs.items()})


def product_rows(value):
    lines = [line for line in value.splitlines() if line.strip()]
    matches = [re.fullmatch(r'([A-Z][A-Z0-9_]*)\s+(.+?)\s+\((PRODNUM\d+)\)', line) for line in lines]
    detailed = any(matches)
    headers = ['Product Code', 'Product Name', 'Product Number'] if detailed else ['Product Name']
    rows = [list(match.groups()) if match else (['', line, ''] if detailed else [line])
            for line, match in zip(lines, matches)]
    return headers, rows


def product_table(value, category, reference, width):
    from ...documents.word import set_p_parts
    headers, rows = product_rows(value)
    proportions = [25, 55, 20] if len(headers) == 3 else [100]
    widths = [round(width * part / 100) for part in proportions]
    widths[-1] += width - sum(widths)
    table = etree.Element(W + 'tbl')
    props = node(table, 'tblPr')
    node(props, 'tblW', w=5000, type='pct')
    node(props, 'jc', val='left')
    node(props, 'tblInd', w=0, type='dxa')
    borders = node(props, 'tblBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        node(borders, side, val='single', sz=4, color='B8C6D1')
    node(props, 'tblLayout', type='autofit')
    margins = node(props, 'tblCellMar')
    for side in ('top', 'left', 'bottom', 'right'):
        node(margins, side, w=40 if side in {'top', 'bottom'} else 80, type='dxa')
    node(props, 'tblCaption', val=CAPTION)
    grid = node(table, 'tblGrid')
    for width in widths:
        node(grid, 'gridCol', w=width)
    for index, values in enumerate([headers, *rows]):
        row = node(table, 'tr')
        row_props = node(row, 'trPr')
        node(row_props, 'cantSplit', val='on' if sum(map(len, values)) < 900 else 'off')
        node(row_props, 'tblHeader', val='on' if index == 0 else 'off')
        for width, text in zip(widths, values):
            cell = node(row, 'tc')
            cp = node(cell, 'tcPr')
            node(cp, 'tcW', w=width, type='dxa')
            if index == 0:
                node(cp, 'shd', fill='E8EFF5', val='clear')
            node(cp, 'vAlign', val='top')
            p = node(cell, 'p')
            pp = node(p, 'pPr')
            node(pp, 'keepNext', val=0)
            node(pp, 'keepLines', val=0)
            node(pp, 'snapToGrid', val=0)
            node(pp, 'spacing', before=0, after=0, line=240, lineRule='auto', beforeAutospacing=0, afterAutospacing=0)
            node(pp, 'contextualSpacing', val=0)
            node(pp, 'jc', val='left')
            parts = [Content(text, SOURCE if index == 0 else category, HEADER_REFERENCE if index == 0 else reference)] if text else []
            set_p_parts(p, parts)
            if index == 0:
                for rp in p.findall('w:r/w:rPr', NS):
                    node(rp, 'b', val=1)
                    node(rp, 'color', val='17365D')
    return table


def is_product_table(table):
    caption = table.find('w:tblPr/w:tblCaption', NS)
    return caption is not None and caption.get(W + 'val') == CAPTION


def template_tables(root):
    return [table for table in root.findall('w:body/w:tbl', NS) if not is_product_table(table)]

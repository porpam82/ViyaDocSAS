"""Explicit technical-site fields only. Never project order components as bundles."""
import re
from pathlib import PurePosixPath

from lxml import etree

from .parsers import safe_value, xml_tree, _sas_date


def site_fields(order, site, pairs):
    """One bounded site block, with per-field coordinates and shared qualifiers."""
    from .order_email import _date
    if not re.fullmatch(r'[A-Za-z0-9_-]{3,64}', order or '') or not re.fullmatch(r'\d{3,20}', site or ''):
        return
    names = {'technical support site number': 'site_number', 'site name': 'site_name', 'operating system': 'platform', 'platform': 'platform',
             'license family': 'family', 'license product': 'family',
             'expiration date': 'expiry_date', 'license expiration date': 'expiry_date',
             'licensed product': 'product', 'internal reference': 'internal_reference', 'release reference': 'internal_reference'}
    rows = []
    files = set()
    for label, value, line in pairs:
        label = label.strip().rstrip(':').casefold().replace('licence ', 'license ')
        if label in {'license file', 'license files'}:
            files.update(name.strip() for name in value.split(',')
                         if re.fullmatch(r'[\w.-]+\.txt', name.strip(), re.I))
            continue
        field = names.get(label)
        if not field or not value or not safe_value(value):
            continue
        if field == 'expiry_date':
            value = _date(value) or _date(_sas_date(value))
            if not value:
                continue
        elif field == 'internal_reference':
            if not re.fullmatch(r'SAS 9\.4 (?:\d{2}-bits? )?TS1M\d+, Rev\. 940_\d{2}w(?:0[1-9]|[1-4]\d|5[0-3])', value):
                continue
        elif field == 'family':
            value = value.upper()
            if value not in {'LSF', 'SAS'}:
                return
        elif not re.fullmatch(r"[\w][\w .,'&()/+*®:-]{0,191}", value) or re.search(
                r'(?i)https?://|\b(?:key|activation|password|token|secret)\b', value):
            continue
        rows.append((field, value, line))
    context = dict(order_number=order, site_number=site)
    if files:
        context['license_files'] = sorted(files)
    for field in ('family', 'platform'):
        qualifiers = {v for k, v, _ in rows if k == field}
        if len(qualifiers) > 1:
            return
        if qualifiers:
            context[field] = qualifiers.pop()
    for field, value, line in rows:
        if field != 'family':
            yield dict(context, field=field, value=value), line


def media_fields(path, content):
    """Limit HTML to labelled two-cell tables and XML to explicit SID attributes."""
    file = PurePosixPath(path)
    order = file.parent.name
    if file.name in {'order.xml', 'order_ext.xml'}:
        root = xml_tree(content)
        if root.tag not in {'order', 'order_ext'} or root.get('number') != order:
            return
        for sid in root.iterfind('sids/sid'):
            pairs = [(label, sid.get(attr), sid.sourceline) for attr, label in (
                ('fmtype', 'license family'), ('osname', 'platform'), ('site_name', 'site name'),
                ('expiration_date', 'expiration date'))]
            for value, line in site_fields(order, sid.get('setnumid'), pairs):
                yield 'inventory.order_site_field', value, line
        return
    if file.name not in {'soi.html', 'ordersummary.html'}:
        return
    root = etree.HTML(content, parser=etree.HTMLParser(no_network=True))
    if root is None or not re.fullmatch(r'[A-Za-z0-9_-]{3,64}', order):
        return
    numbers, tables = [], {}
    for heading in root.iter('h1'):
        match = re.fullmatch(r'SAS Software Summary for Order\s+([\w-]+)', ''.join(heading.itertext()).strip(), re.I)
        if match:
            numbers.append((match[1], heading.sourceline))
    for tr in root.iter('tr'):
        cells = tr.xpath('./td|./th')
        if len(cells) not in (1, 2) or tr.find('.//table') is not None:
            continue
        table = next(tr.iterancestors('table'), None)
        texts = [' '.join(''.join(cell.itertext()).split()) for cell in cells]
        label = texts[0].rstrip(':').casefold()
        if len(texts) == 2 and label in {'order number', 'software order number', 'sas software order number'}:
            numbers.append((texts[1], cells[1].sourceline))
        tables.setdefault(table, []).append((texts, cells[-1].sourceline))
    if {n for n, _ in numbers} != {order}:
        return
    yield 'order.number', order, numbers[0][1]
    from .order_email import _date
    for rows in tables.values():
        blocks = []
        site, pairs, products, summary = None, [], False, False
        for cells, line in rows:
            text = cells[0].rstrip(':')
            label = text.casefold()
            header = re.fullmatch(r'Information for Tech(?:nical)? Support Site\s+(\d+)', text, re.I)
            if header or label == 'order summary':
                if site:
                    blocks.append((site, pairs))
                site, pairs, products, summary = header[1] if header else None, [], False, not header
                if header:
                    pairs.append(('technical support site number', site, line))
            elif len(cells) == 2:
                products = False
                if label in {'tech support site number', 'technical support site number'}:
                    if site and site != cells[1]:
                        blocks.append((site, pairs))
                        pairs = []
                    site = cells[1]
                elif not site and (label == 'order date' or summary and label in {
                        'date', 'license expiration date', 'licence expiration date'}):
                    value = _date(cells[1])
                    if value:
                        yield 'order.expiration_date' if 'expiration' in label else 'order.date', value, line
                else:
                    pairs.append((text, cells[1], line))
            elif site and label == 'product(s) ordered':
                products = True
            elif products and text:
                # A repeated included product is one named entitlement.
                product = re.sub(r', including the products$', '', text.lstrip('• '), flags=re.I)
                pairs.append(('licensed product', product, line))
            else:
                products = False
        if site:
            blocks.append((site, pairs))
        for site, pairs in blocks:
            for value, line in site_fields(order, site, pairs):
                yield 'inventory.order_site_field', value, line


def media_sites(path, content):
    for key, value, line in media_fields(path, content):
        if key == 'inventory.order_site_field':
            yield value, line

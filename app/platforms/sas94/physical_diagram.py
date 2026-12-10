"""Physical host cards: one boundary per observed host, no inferred network.

The canvas grows with the inventory; a standalone figure never drops hosts or
shrinks their text. Word layouts may place individual cards on successive pages.
Logical groups are labels within a host, never extra server boundaries.
"""
from io import BytesIO
import hashlib
from lxml import etree
from ...redaction import redact
from PIL import Image, ImageDraw, ImageFont


def layout(mapping):
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    font = ImageFont.load_default(size=28)

    def wrap(value, width=730):
        lines, current = [], ''
        for word in str(value).split():
            candidate = (current + ' ' + word).strip()
            if current and probe.textlength(candidate, font=font) > width:
                lines.append(current)
                current = ''
            # Preserve long identifiers in full, wrapping instead of clipping.
            for char in word:
                if probe.textlength(current + char, font=font) > width:
                    lines.append(current)
                    current = ''
                current += char
            current += ' '
        if current.strip():
            lines.append(current.strip())
        return lines

    cards, y = [], 92
    for host in mapping['hosts']:
        name = host['hostname'].get('value') or 'Host identity not supplied'
        groups = host.get('diagram_groups') or [
            {'title': 'Installed components', 'column': 0,
             'items': [r['value'] for r in host.get('installed_components', [])]},
            {'title': 'Configured web instances', 'column': 1,
             'items': [r['value'].rsplit('/', 1)[-1] for r in host.get('web_instances', [])]},
        ]
        labels = []
        def add(x, offset, value, heading=False, width=730):
            for line in wrap(value, width):
                labels.append({'x': x, 'y': y + offset, 'text': line,
                               'heading': heading})
                offset += 32
            return offset
        offset = add(40, 14, name, True, 1490)
        offset = add(40, offset + 3, host['operating_system'].get('value') or 'Operating system not supplied', width=1490)
        roots = '; '.join(r['value'] for r in host.get('configuration_roots', []))
        offset = add(40, offset, 'SASHome: ' + (host['sas_home'].get('value') or 'Not supplied') +
                     ('   |   Configuration: ' + roots if roots else ''), width=1490)
        positions = [offset + 16, offset + 16]
        for group in groups:
            column = group.get('column', 0)
            x = 40 + column * 790
            positions[column] = add(x, positions[column], group['title'], True)
            for item in group['items']:
                positions[column] = add(x, positions[column], item)
            positions[column] += 16
        bottom = max(positions) + 5
        if len(mapping['hosts']) == 1 and mapping.get('deployment', {}).get('value') == 'Single Machine Deployment':
            bottom = add(40, bottom, 'Single-machine scope declared; running services and communication are not independently verified.', width=1490)
        height = max(548, bottom + 18)
        cards.append({'host': name, 'rect': (18, y, 1580, y + height), 'labels': labels})
        y += height + 24
    if not cards:
        y = 620
    return {'size': (1600, max(716, y + 48)), 'cards': cards,
            'edges': [], 'physical_host_count': len(cards)}


def render(mapping):
    plan = layout(mapping)
    scale = 2
    canvas = Image.new('RGB', tuple(v * scale for v in plan['size']), 'white')
    draw = ImageDraw.Draw(canvas)
    blue, ink = '#277e91', '#26343a'
    def text(x, y, value, heading=False):
        draw.text((x * scale, y * scale), value,
                  font=ImageFont.load_default(size=28 * scale), fill=blue if heading else ink)
    text(18, 10, mapping['deployment'].get('value') or 'Deployment topology not supplied', True)
    text(18, 47, mapping['environment'].get('value') or 'Environment not supplied')
    for card in plan['cards']:
        draw.rectangle(tuple(v * scale for v in card['rect']), fill='#f6fbfc', outline=blue, width=2 * scale)
        for label in card['labels']:
            text(label['x'], label['y'], label['text'], label['heading'])
    if not plan['cards']:
        text(40, 130, 'No observed host inventory supplied.')
    text(18, plan['size'][1] - 42, mapping.get('diagram_caption', 'Installed/configured component inventory; no live service-status claim.'))
    output = BytesIO()
    canvas.save(output, format='PNG')
    return output.getvalue()


def _wrap_line(value):
    font = ImageFont.load_default(size=32)
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    lines, current = [], ''
    for char in redact(str(value)):
        if probe.textlength(current + char, font=font) > 1500:
            lines.append(current); current = ''
        current += char
    return [*lines, current]


def _page(title, subtitle, lines, *, hosts=(), kind='host'):
    """One printable panel. Text wraps before raster/vector rendering."""
    labels = [{'x': 32, 'y': 24, 'text': redact(title), 'heading': True, 'logical': -2}]
    y = 65
    for segment in _wrap_line(subtitle):
        labels.append({'x': 32, 'y': y, 'text': segment, 'heading': False, 'logical': -1})
        y += 36
    y += 17
    for number, line in enumerate(lines):
        for segment in _wrap_line(line):
            labels.append({'x': 40, 'y': y, 'text': segment, 'heading': False, 'logical': number})
            y += 36
        y += 4
    return {'size': (1600, max(400, y + 55)), 'labels': labels, 'hosts': list(hosts), 'kind': kind}


def _render_page(plan):
    width, height = plan['size']
    canvas = Image.new('RGB', (width * 2, height * 2), 'white')
    draw = ImageDraw.Draw(canvas)
    root = etree.Element('{http://www.w3.org/2000/svg}svg', nsmap={None: 'http://www.w3.org/2000/svg'},
                         width=str(width), height=str(height), viewBox=f'0 0 {width} {height}')
    etree.SubElement(root, '{http://www.w3.org/2000/svg}rect', x='0', y='0', width=str(width), height=str(height), fill='white')
    if plan['kind'] == 'host':
        draw.rounded_rectangle((32, 204, (width - 16) * 2, (height - 20) * 2), radius=16,
                               fill='#f6fbfc', outline='#277e91', width=3)
        etree.SubElement(root, '{http://www.w3.org/2000/svg}rect', x='16', y='102', width=str(width - 32),
                         height=str(height - 122), rx='8', fill='#f6fbfc', stroke='#277e91')
    elif plan['kind'] == 'overview':
        # Separate machine boundaries in the overview; no decorative edges.
        for logical in dict.fromkeys(item['logical'] for item in plan['labels'] if item['logical'] >= 0):
            row = [item for item in plan['labels'] if item['logical'] == logical]
            if ' - ' not in row[0]['text']:
                continue
            top, bottom = row[0]['y'] - 2, row[-1]['y'] + 35
            draw.rectangle((48, top * 2, 3160, bottom * 2), fill='#f6fbfc', outline='#277e91', width=2)
            etree.SubElement(root, '{http://www.w3.org/2000/svg}rect', x='24', y=str(top), width='1556',
                             height=str(bottom - top), fill='#f6fbfc', stroke='#277e91')
    text_nodes = {}
    for item in plan['labels']:
        color = '#277e91' if item['heading'] else '#26343a'
        draw.text((item['x'] * 2, item['y'] * 2), item['text'], font=ImageFont.load_default(size=64), fill=color)
        if item['logical'] not in text_nodes:
            text_nodes[item['logical']] = etree.SubElement(root, '{http://www.w3.org/2000/svg}text', fill=color,
                                                attrib={'font-size': '32', 'font-family': 'sans-serif'})
        span = etree.SubElement(text_nodes[item['logical']], '{http://www.w3.org/2000/svg}tspan',
                               x=str(item['x']), y=str(item['y'] + 32))
        span.text = item['text']
    buffer = BytesIO(); canvas.save(buffer, format='PNG')
    png = buffer.getvalue()
    return {'plan': plan, 'png': png, 'svg': etree.tostring(root),
            'sha256': hashlib.sha256(png).hexdigest()}


def render_pages(mapping):
    """Overview + source-backed host panels; bounded page size, no host limit.

    Relations are textual directed links with their evidence state. This avoids
    implying network reachability or drawing a default infrastructure graph.
    """
    hosts = mapping.get('hosts', [])
    environment = mapping.get('environment', {}).get('value') or 'Environment not supplied'
    pages = []
    def append_chunks(title, lines, names=(), kind='host'):
        # Keep a wrapped hostname in one SVG text element and on one page.
        batches, current, rows = [], [], 0
        for line in lines:
            wrapped = _wrap_line(line)
            items = [line] if len(wrapped) <= 20 else wrapped
            for item in items:
                count = len(_wrap_line(item))
                if current and rows + count > 20:
                    batches.append(current); current, rows = [], 0
                current.append(item); rows += count
        if current or not batches:
            batches.append(current)
        for index, batch in enumerate(batches):
            suffix = f' - continued {index + 1}' if index else ''
            pages.append(_render_page(_page(title + suffix, environment, batch, hosts=names, kind=kind)))
    overview = [mapping.get('deployment', {}).get('value') or 'Deployment scope: to be confirmed',
                f'Observed servers: {len(hosts)}. Roles do not certify running services.']
    overview.extend(f"{host['hostname'].get('value') or 'Identity unresolved'} - " +
                    '; '.join(f"{r.get('value')} [{r.get('evidence_state', 'unverified')}]" for r in host.get('roles', []))
                    for host in hosts)
    relationships = mapping.get('relationships', [])
    overview.extend(f"{r['from']} -> {r['to']}: {r['type']} [{r['evidence_state']}]" for r in relationships)
    if not relationships:
        overview.append('Relationships: not verified; no network connections inferred.')
    append_chunks('Deployment overview', overview, kind='overview')
    for host in hosts:
        name = host['hostname'].get('value') or 'Identity unresolved'
        lines = [f'Host: {name}', f"Operating system: {host['operating_system'].get('value') or 'To be confirmed'}",
                 f"SASHome: {host['sas_home'].get('value') or 'To be confirmed'}"]
        lines.extend(f"Role: {r['value']} [{r['evidence_state']}]" for r in host.get('roles', []))
        if not host.get('roles'):
            lines.append('Roles / tiers: to be confirmed')
        lines.extend(f"Installed: {r['value']} [registry; not running-service proof]" for r in host.get('installed_components', []))
        lines.extend(f"Configured web instance: {r['value']}" for r in host.get('web_instances', []))
        for group in host.get('diagram_groups', []):
            lines.append(group['title'])
            lines.extend(group.get('items', []))
        append_chunks('Server and tier details', lines, [name])
    return pages


def combined_svg(pages):
    """Vector evidence companion uses exactly the labels used by PNG panels."""
    ns = 'http://www.w3.org/2000/svg'
    height = sum(page['plan']['size'][1] for page in pages)
    root = etree.Element('{'+ns+'}svg', nsmap={None: ns}, width='1600', height=str(height), viewBox=f'0 0 1600 {height}')
    offset = 0
    for page in pages:
        group = etree.SubElement(root, '{'+ns+'}g', transform=f'translate(0,{offset})')
        for child in etree.fromstring(page['svg']):
            group.append(child)
        offset += page['plan']['size'][1]
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8')

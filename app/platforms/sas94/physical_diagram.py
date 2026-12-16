"""Physical host cards: one boundary per observed host, no inferred network.

The canvas grows with the inventory; a standalone figure never drops hosts or
shrinks their text. Word uses one bounded, aspect-preserving image.
Logical groups are labels within a host, never extra server boundaries.
"""
from io import BytesIO
import hashlib
import re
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


def _wrap_line(value, width):
    font = ImageFont.load_default(size=64)
    current = ''
    for word in redact(str(value)).split(' '):
        if current and font.getlength(current + word) > 2 * width:
            yield current
            current = ''
        for char in word + ' ':
            if font.getlength(current + char) > 2 * width:
                yield current
                current = ''
            current += char
    if current.strip():
        yield current.rstrip()


def _render_page(plan):
    width, height = plan['size']
    canvas = Image.new('RGB', (width * 2, height * 2), 'white')
    draw = ImageDraw.Draw(canvas)
    root = etree.Element('{http://www.w3.org/2000/svg}svg', nsmap={None: 'http://www.w3.org/2000/svg'},
                         width=str(width), height=str(height), viewBox=f'0 0 {width} {height}')
    etree.SubElement(root, '{http://www.w3.org/2000/svg}rect', x='0', y='0', width=str(width), height=str(height), fill='white')
    for (left, top, right, bottom), fill, stroke, radius in plan['shapes']:
        draw.rounded_rectangle((left*2, top*2, right*2, bottom*2), radius=radius*2,
                               fill=fill, outline=stroke, width=3)
        etree.SubElement(root, '{http://www.w3.org/2000/svg}rect', x=str(left), y=str(top),
                         width=str(right-left), height=str(bottom-top), rx=str(radius),
                         fill=fill, stroke=stroke or 'none', attrib={'stroke-width':'1.5'})
    text_nodes = {}
    for item in plan['labels']:
        color = '#115769' if item['heading'] else '#153951'
        draw.text((item['x'] * 2, item['y'] * 2), item['text'], font=ImageFont.load_default(size=64), fill=color, stroke_width=int(item['heading']))
        if item['logical'] not in text_nodes:
            text_nodes[item['logical']] = etree.SubElement(root, '{http://www.w3.org/2000/svg}text', fill=color,
                                                attrib={'font-size': '32', 'font-family': 'sans-serif', 'font-weight': 'bold' if item['heading'] else 'normal'})
        span = etree.SubElement(text_nodes[item['logical']], '{http://www.w3.org/2000/svg}tspan',
                               x=str(item['x']), y=str(item['y'] + 32))
        span.text = item['text']
    buffer = BytesIO(); canvas.save(buffer, format='PNG')
    png = buffer.getvalue()
    return {'plan': plan, 'png': png, 'svg': etree.tostring(root),
            'sha256': hashlib.sha256(png).hexdigest()}


def _without_version(label):
    return re.sub(r'\s+(?:(?:release|version|server version)\s+)?v?\d+(?:[._-]\d+)*'
                  r'(?:[a-z]\d*)?(?:\s+(?:\([^)]*\)|[A-Za-z]+ Edition|R\d+|Standard|Datacenter|LTS|SP\d+))*$', '', label, flags=re.I)


def _functional_blocks(host, roles):
    """Keep local PostgreSQL services in inventory, show the application tier here."""
    components = host.get('component_placement_evidence', [])
    applications = [row['paths'] for row in components
                    if row.get('type') in {'workspace_server', 'pooled_workspace_server',
                                           'stored_process_server', 'batch_server'}
                    and (row.get('paths') or {}).get('context')]
    levels = {p['level'] for p in applications if p.get('level')}
    databases = [row.get('paths') or {} for row in components
                 if row.get('type') in {'postgresql_data_server', 'web_database'}]
    auxiliary = databases and all(p.get('level') in levels for p in databases)
    blocks = []
    if 'Metadata' in roles:
        blocks.append('SAS Metadata Server')
    if 'Compute' in roles and applications:
        blocks.append('SAS Application Server')
    for role in roles[1:]:
        if role == 'Metadata' or role == 'Compute' and applications:
            continue
        if role == 'Database' and 'Compute' in roles and auxiliary and any(
                r['value'] == role and not r.get('corroborated_declaration') and r.get('evidence_state') in {'observed', 'configured'}
                for r in host['roles']):
            continue
        blocks.append(role)
    for item in host.get('installed_components', []):
        name = _without_version(item.get('diagram_name') or item.get('value') or '')
        if name == 'Base SAS' and 'Metadata' in roles and 'Compute' not in roles:
            continue
        if name:
            blocks.append(name)
    return list(dict.fromkeys(blocks))


def _installation_plan(mapping, columns):
    labels, cards, shapes = [], [], []
    font = ImageFont.load_default(size=64)

    def center(lines, x, y, heading=False):
        logical = len(labels)
        for text in lines:
            left = round(x - font.getlength(text.rstrip()) / 4)
            labels.append(dict(text=text, x=left, y=y, heading=heading, logical=logical))
            y += 38
        return y

    def shape(bounds, fill, stroke=None, radius=0):
        shapes.append((bounds, fill, stroke, radius))

    title = '  |  '.join(mapping.get(key, {}).get('value') or 'To be confirmed'
                         for key in ('environment', 'deployment'))
    top = center(_wrap_line(title, 1540), 800, 8, True) + 18
    hosts = mapping.get('hosts', [])
    width = 1584 // columns
    for start in range(0, len(hosts), columns):
        row = hosts[start:start + columns]
        content = []
        for host in row:
            roles = list(dict.fromkeys(r['value'] for r in host.get('roles', []) if r.get('value')))
            components = _functional_blocks(host, roles)
            heading = roles[0] if roles else 'To be confirmed'
            blocks = [list(_wrap_line(value, width - 104))
                      for value in components if value != heading]
            name = host['hostname'].get('value') or 'To be confirmed'
            identity = 'Host: ' + name
            if font.getlength(identity) > (width - 56)*2 and '.' in name:
                first, rest = identity.split('.', 1)
                lines = [*_wrap_line(first+'.', width-56), *_wrap_line(rest, width-56)]
            else:
                lines = list(_wrap_line(identity, width-56))
            system = list(_wrap_line(_without_version(host['operating_system'].get('value') or 'To be confirmed'), width-112))
            content.append((list(_wrap_line(heading, width-64)), lines, blocks, system))

        header = max(len(h)+len(n) for h,n,_,_ in content) * 38 + 38
        tier = max(148, max(sum(len(lines)*38+30 for lines in blocks)+24 for _,_,blocks,_ in content))
        footer = max(2, max(len(os) for *_,os in content))*38 + 32
        bottom = top + header + tier + footer
        for i, (heading, identity, blocks, system) in enumerate(content):
            x = 800 + width * (2*i+1-len(content))//2
            left, right = x-width//2+10, x+width//2-10
            cards.append((left, top, right, bottom))
            shape(cards[-1], '#ffffff', '#9eb6bd', 5)
            y = center(heading, x, top+12, True)
            center(identity, x, y+6)
            y = top + header
            if blocks:
                shape((left+16,y,right-16,y+tier), '#e6f3f6', radius=5)
                extra = (tier-24-sum(len(lines)*38+30 for lines in blocks)) // len(blocks)
                y += 18
                for lines in blocks:
                    height = len(lines)*38+18+extra
                    shape((left+31,y,right-31,y+height), '#c1e6f3', '#4398b4', 12)
                    center(lines, x, y+(height-len(lines)*38)//2)
                    y += height+12
            # Server glyph and operating system stay inside the same boundary.
            y = bottom-footer//2
            shape((left+20,y-29,left+60,y+29), '#ffffff', '#557780', 3)
            for offset in (-19, -8):
                shape((left+27,y+offset,left+53,y+offset+3), '#557780')
            shape((left+27,y+13,left+34,y+20), '#148299', radius=3)
            center(system, x+27, y-len(system)*19)
        top = bottom+18
    return dict(size=(1600, top), labels=labels, cards=cards, shapes=shapes, kind='installation',
                hosts=[host['hostname'].get('value') or 'To be confirmed' for host in hosts])


def render_pages(mapping):
    """Reflow whole machines at a fixed, readable font size."""
    count = len(mapping.get('hosts', []))
    columns = max(1, min(3, count))
    plan = _installation_plan(mapping, columns)
    if count > 3:
        for cols in (4, 2):
            alternative = _installation_plan(mapping, cols)
            if alternative['size'][1] < plan['size'][1]:
                plan = alternative
    # 518 pt template width, 720 pt usable height, including heading and spacing.
    if plan['size'][1] > 1900:
        raise ValueError('Physical architecture exceeds one readable template page. Layout review required.')
    return [_render_page(plan)]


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

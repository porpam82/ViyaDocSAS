"""Physical host cards: one boundary per observed host, no inferred network.

The canvas grows with the inventory; a standalone figure never drops hosts or
shrinks their text. Word layouts may place individual cards on successive pages.
Logical groups are labels within a host, never extra server boundaries.
"""
from io import BytesIO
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
        if len(mapping['hosts']) == 1:
            bottom = add(40, bottom, 'All tiers share this host; communication is internal (localhost / inter-process).', width=1490)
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

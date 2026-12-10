"""Inventory is host-scoped and every host remains legible, including ten hosts."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import pytest
from app.platforms.sas94.physical_diagram import layout, render
from app.platforms.sas94.architecture import ArchitectureData
from app.platforms.sas94.evidence import consolidate
from app.platforms.sas94.report import Resolver
from tests.test_sas94_architecture import example


@pytest.mark.parametrize('count', [1, 2, 4, 10])
def test_every_evidenced_host_has_exactly_one_exclusive_card(count):
    bundle = consolidate([example(f'node-{i}', root=f'/config/node-{i}/Lev1') for i in range(count)])
    mapping = ArchitectureData(Resolver(bundle, {})).mapping()
    for index, host in enumerate(mapping['hosts']):
        host['diagram_groups'] = [{'title': 'Configured services', 'column': 0,
                                  'items': [f'Exclusive service on node-{index}']}]
    plan = layout(mapping)
    assert len(plan['cards']) == count
    assert len({card['host'] for card in plan['cards']}) == count
    assert not plan['edges']
    for index, card in enumerate(plan['cards']):
        labels = [label['text'] for label in card['labels']]
        assert f'Exclusive service on node-{index}' in labels
        assert not any(f'Exclusive service on node-{j}' in labels for j in range(count) if j != index)
        if index:
            assert card['rect'][1] > plan['cards'][index-1]['rect'][3]
    canvas = Image.open(BytesIO(render(mapping)))
    assert canvas.size == tuple(value * 2 for value in plan['size'])
    assert canvas.width == 3200  # More hosts grow the canvas; never shrink the font.


def test_large_inventory_and_long_identifier_are_retained_inside_host():
    mapping = ArchitectureData(Resolver(example(), {})).mapping()
    identifier = 'a' * 280
    mapping['hosts'][0]['diagram_groups'] = [
        {'title': 'Configured services', 'column': 1,
         'items': [identifier] + [f'Service {i}' for i in range(40)]}]
    plan = layout(mapping)
    card, = plan['cards']
    assert plan['size'][1] > 716
    assert identifier in ''.join(label['text'] for label in card['labels'])
    assert all(label['y'] + 30 < card['rect'][3] for label in card['labels'])
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    font = ImageFont.load_default(size=28)
    assert all(label['x'] + probe.textlength(label['text'], font=font) <= 1580
               for label in card['labels'])


def test_paginated_vector_retains_a_wrapped_fqdn_as_one_identity():
    from lxml import etree
    from app.platforms.sas94.physical_diagram import render_pages, combined_svg
    mapping = ArchitectureData(Resolver(example(), {})).mapping()
    name = '.'.join(['long-' + 'a' * 55] * 3 + ['example', 'test'])
    mapping['hosts'][0]['hostname']['value'] = name
    pages = render_pages(mapping)
    root = etree.fromstring(combined_svg(pages))
    texts = [''.join(node.itertext()) for node in root.iter() if etree.QName(node).localname == 'text']
    assert 'Host: ' + name in texts
    assert all(page['plan']['size'][1] <= 1050 for page in pages)
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    font = ImageFont.load_default(size=32)
    assert all(item['x'] + probe.textlength(item['text'], font=font) <= 1580
               for page in pages for item in page['plan']['labels'])

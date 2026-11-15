"""Personnel scaffolding read directly from the controlled Word template."""
from zipfile import ZipFile

from lxml import etree

from ...config import TEMPLATE_PATH

NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}


def personnel_template():
    with ZipFile(TEMPLATE_PATH) as z:
        root = etree.fromstring(z.read('word/document.xml'), etree.XMLParser(resolve_entities=False, no_network=True))
    tree = root.getroottree()
    tables = root.findall('w:body/w:tbl', NS)
    result = {}
    for entity, index in [('Customer', 3), ('SAS', 4)]:
        result[entity] = []
        for row in tables[index].findall('w:tr', NS)[1:]:
            cells = row.findall('w:tc', NS)
            values = [''.join(c.xpath('.//w:t/text()', namespaces=NS)) for c in cells]
            role_node = cells[1].find('.//w:p', NS)
            result[entity].append({'name': values[0], 'role': values[1],
                                   'role_reference': TEMPLATE_PATH.name + '!word/document.xml#' + tree.getpath(role_node)})
    return result

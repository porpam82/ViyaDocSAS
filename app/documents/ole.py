"""Embed an exact HTML file as a Word OLE Package, with a visible attachment icon.

The small flat CFB writer implements MS-CFB v3 (including MiniFAT and DIFAT).
olefile independently reads the result during every report validation. The HTML
is stored as file data; it is never parsed, executed, or fetched by this module.
"""
import hashlib
import io
import re
import struct
import unicodedata
import uuid
from pathlib import Path

from lxml import etree
import olefile

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
V = '{urn:schemas-microsoft-com:vml}'
O = '{urn:schemas-microsoft-com:office:office}'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
CT = '{http://schemas.openxmlformats.org/package/2006/content-types}'
REL_BASE = R[1:-1] + '/'
OLE_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.oleObject'
FREE, END, FAT, DIFAT = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0xFFFFFFFC
PACKAGE_CLSID = uuid.UUID('0003000c-0000-0000-c000-000000000046').bytes_le
MAX_HTML_BYTES = 25 * 1024 * 1024


def _u32(value):
    return struct.pack('<I', value)


def _directory(name, kind, start=END, size=0, child=FREE, left=FREE, right=FREE, color=1):
    encoded = (name + '\0').encode('utf-16le')
    assert len(encoded) <= 64
    return (encoded.ljust(64, b'\0') + struct.pack('<HBBIII', len(encoded), kind, color, left, right, child)
            + (PACKAGE_CLSID if kind == 5 else b'\0' * 16) + b'\0' * 20 + struct.pack('<IQ', start, size))


def _compound_file(streams):
    """Write the three Package streams; stream IDs form a valid red-black tree."""
    assert [name for name, _ in streams] == ['\1CompObj', '\1Ole', '\1Ole10Native']
    sectors, chains, mini_fat, mini_data, entries = [], [], [], bytearray(), []

    def allocate(data):
        if not data:
            return END
        first = len(sectors)
        for offset in range(0, len(data), 512):
            sectors.append(data[offset:offset + 512].ljust(512, b'\0'))
        chains.append(list(range(first, len(sectors))))
        return first

    for name, data in streams:
        if len(data) < 4096:
            start = len(mini_fat)
            count = (len(data) + 63) // 64
            mini_data.extend(data.ljust(count * 64, b'\0'))
            mini_fat.extend([*range(start + 1, start + count), END])
        else:
            start = allocate(data)
        entries.append((name, start, len(data)))
    root_start = allocate(bytes(mini_data))
    mini_start = allocate(b''.join(_u32(n) for n in mini_fat).ljust(((len(mini_fat) + 127) // 128) * 512, b'\xff'))
    directory = _directory('Root Entry', 5, root_start, len(mini_data), child=1)
    for index, (name, start, size) in enumerate(entries, 1):
        directory += _directory(name, 2, start, size,
                                left=2 if index == 1 else FREE, right=3 if index == 1 else FREE,
                                color=1 if index == 1 else 0)
    directory_start = allocate(directory)
    data_count = len(sectors)
    fat_count, difat_count = 0, 0
    while True:
        required = (data_count + fat_count + difat_count + 127) // 128
        extra = max(0, (required - 109 + 126) // 127)
        if (required, extra) == (fat_count, difat_count):
            break
        fat_count, difat_count = required, extra
    fat_ids = list(range(data_count, data_count + fat_count))
    difat_ids = list(range(data_count + fat_count, data_count + fat_count + difat_count))
    fat = [FREE] * (fat_count * 128)
    for chain in chains:
        for current, following in zip(chain, [*chain[1:], END]):
            fat[current] = following
    for index in fat_ids:
        fat[index] = FAT
    for index in difat_ids:
        fat[index] = DIFAT
    for offset in range(0, len(fat), 128):
        sectors.append(b''.join(_u32(n) for n in fat[offset:offset + 128]))
    remaining = fat_ids[109:]
    for index, _ in enumerate(difat_ids):
        ids = remaining[index * 127:(index + 1) * 127]
        sectors.append(b''.join(_u32(n) for n in [*ids, *([FREE] * (127 - len(ids))),
                                                  difat_ids[index + 1] if index + 1 < difat_count else END]))
    header = (bytes.fromhex('d0cf11e0a1b11ae1') + b'\0' * 16
              + struct.pack('<HHHHH', 0x003E, 3, 0xFFFE, 9, 6) + b'\0' * 6
              + struct.pack('<IIIIIIIII', 0, fat_count, directory_start, 0, 4096,
                            mini_start, (len(mini_fat) + 127) // 128,
                            difat_ids[0] if difat_ids else END, difat_count)
              + b''.join(_u32(n) for n in [*fat_ids[:109], *([FREE] * max(0, 109 - len(fat_ids)))]))
    assert len(header) == 512
    return header + b''.join(sectors)


def native_filename(name):
    name = Path(name.replace('\\', '/')).name
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    name = re.sub(r'[^A-Za-z0-9._ -]', '_', name).strip(' .')
    if not name.lower().endswith(('.html', '.htm')):
        name = 'deployment-report.html'
    return name


def ole_package(data, filename):
    if len(data) > MAX_HTML_BYTES:
        raise ValueError('O anexo HTML excede o limite de 25 MB.')
    encoded = native_filename(filename).encode('ascii') + b'\0'
    # Package's launch filename is length-prefixed, including the terminating
    # NUL. v19 incorrectly wrote zero for this DWORD: permissive extractors
    # still found the bytes, but Windows Package read an empty filename.
    # Match the parsed Ole10Native layout used by Apache POI and Windows:
    # flags, two ASCIIZ names, two flag WORDs, counted launch filename, payload,
    # and a zero WORD indicating there is no Unicode-name extension.
    native = (struct.pack('<H', 2) + encoded + encoded
              + struct.pack('<HHI', 0, 3, len(encoded)) + encoded
              + _u32(len(data)) + data + b'\0\0')
    comp_obj = (bytes.fromhex('0100feff030a0000ffffffff') + PACKAGE_CLSID
                + _u32(8) + b'Package\0' + _u32(0) + _u32(8) + b'Package\0'
                + _u32(0x71B239F4) + b'\0' * 12)
    return _compound_file([('\1CompObj', comp_obj), ('\1Ole', bytes.fromhex('010000020000000000000000000000000000000000')),
                           ('\1Ole10Native', _u32(len(native)) + native)])


def read_package(data):
    """Read through an independent CFB parser and check the native stream bounds."""
    with olefile.OleFileIO(io.BytesIO(data), raise_defects=olefile.DEFECT_INCORRECT) as container:
        assert container.root.clsid.upper() == str(uuid.UUID(bytes_le=PACKAGE_CLSID)).upper(), 'Unexpected OLE class.'
        stream = container.openstream('\1Ole10Native').read()
    size, kind = struct.unpack_from('<IH', stream)
    assert size == len(stream) - 4 and kind == 2, 'Invalid native package header.'
    offset = 6

    def string():
        nonlocal offset
        end = stream.index(b'\0', offset)
        value = stream[offset:end].decode('ascii')
        offset = end + 1
        return value

    filename, source_name = string(), string()
    flags, reserved, name_size = struct.unpack_from('<HHI', stream, offset)
    assert (flags, reserved) == (0, 3), 'Invalid native package flags.'
    offset += 8
    assert 1 < name_size <= len(stream) - offset - 6, 'Invalid native filename length.'
    encoded_name = stream[offset:offset + name_size]
    assert encoded_name[-1:] == b'\0' and b'\0' not in encoded_name[:-1], 'Invalid native filename length.'
    temp_name = encoded_name[:-1].decode('ascii')
    offset += name_size
    payload_size, = struct.unpack_from('<I', stream, offset)
    offset += 4
    assert payload_size == len(stream) - offset - 2, 'Truncated native file.'
    assert stream[-2:] == b'\0\0', 'Invalid native package trailer.'
    assert filename == source_name == temp_name == native_filename(filename), 'Invalid native filename.'
    return filename, stream[offset:offset + payload_size]


def add_html_object(contents, root, paragraph, artifact):
    """Insert an OLE icon at the supplied paragraph and add only internal parts."""
    file = Path(artifact['location'])
    if file.stat().st_size > MAX_HTML_BYTES:
        raise ValueError('O anexo HTML excede o limite de 25 MB.')
    data = file.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != artifact.get('sha256'):
        raise ValueError('O ficheiro HTML mudou após a leitura; volte a gerar o relatório.')
    rels = etree.fromstring(contents['word/_rels/document.xml.rels'])
    types = etree.fromstring(contents['[Content_Types].xml'])
    ids = {r.get('Id') for r in rels}
    index = 1
    while f'rIdHtmlObject{index}' in ids or f'word/embeddings/viyaHtml{index}.bin' in contents:
        index += 1
    object_id, image_id = f'rIdHtmlObject{index}', f'rIdHtmlIcon{index}'
    assert image_id not in ids
    package_path, icon_path = f'word/embeddings/viyaHtml{index}.bin', f'word/media/viyaHtmlIcon{index}.png'
    assert icon_path not in contents
    contents[package_path] = ole_package(data, artifact['name'])
    contents[icon_path] = (Path(__file__).parent/'assets/html-attachment.png').read_bytes()
    for ident, kind, part in ((object_id, 'oleObject', package_path), (image_id, 'image', icon_path)):
        etree.SubElement(rels, REL+'Relationship', Id=ident, Type=REL_BASE+kind, Target=part.removeprefix('word/'))
    etree.SubElement(types, CT+'Override', PartName='/'+package_path, ContentType=OLE_CONTENT_TYPE)
    if not any(t.get('Extension') == 'png' for t in types):
        etree.SubElement(types, CT+'Default', Extension='png', ContentType='image/png')
    shape_number = 3000 + index
    while root.xpath('//*[@id=$ident]', ident=f'_x0000_i{shape_number}'):
        shape_number += 1
    shape_id = f'_x0000_i{shape_number}'
    # A forced line break in the template's justified paragraph would stretch
    # the filename label; align this attachment paragraph locally to the left.
    props = paragraph.find(W+'pPr')
    if props is None:
        props = etree.Element(W+'pPr')
        paragraph.insert(0, props)
    alignment = props.find(W+'jc')
    if alignment is None:
        alignment = etree.SubElement(props, W+'jc')
    alignment.set(W+'val', 'left')
    run = etree.SubElement(paragraph, W+'r')
    etree.SubElement(run, W+'br')
    obj = etree.SubElement(run, W+'object', {W+'dxaOrig': '960', W+'dyaOrig': '960'})
    # Use Word's standard picture shapetype, so desktop viewers actually render
    # the icon as well as retaining the embedded Package object.
    if not root.xpath('//*[local-name()="shapetype"][@id="_x0000_t75"]'):
        picture = etree.SubElement(obj, V+'shapetype', id='_x0000_t75', coordsize='21600,21600',
                                   path='m@4@5l@4@11@9@11@9@5xe', filled='f', stroked='f',
                                   **{O+'spt': '75', O+'preferrelative': 't'})
        etree.SubElement(picture, V+'stroke', joinstyle='miter')
        formulas = etree.SubElement(picture, V+'formulas')
        for equation in ('if lineDrawn pixelLineWidth 0', 'sum @0 1 0', 'sum 0 0 @1',
                         'prod @2 1 2', 'prod @3 21600 pixelWidth', 'prod @3 21600 pixelHeight',
                         'sum @0 0 1', 'prod @6 1 2', 'prod @7 21600 pixelWidth',
                         'sum @8 21600 0', 'prod @7 21600 pixelHeight', 'sum @10 21600 0'):
            etree.SubElement(formulas, V+'f', eqn=equation)
        etree.SubElement(picture, V+'path', {O+'extrusionok': 'f', 'gradientshapeok': 't', O+'connecttype': 'rect'})
        etree.SubElement(picture, O+'lock', {V+'ext': 'edit', 'aspectratio': 't'})
    shape = etree.SubElement(obj, V+'shape', id=shape_id, type='#_x0000_t75',
                             style='width:48pt;height:48pt', **{O+'ole': ''})
    etree.SubElement(shape, V+'imagedata', {R+'id': image_id, O+'title': 'HTML attachment'})
    etree.SubElement(obj, O+'OLEObject', {R+'id': object_id, 'Type': 'Embed', 'ProgID': 'Package',
                                       'ShapeID': shape_id, 'DrawAspect': 'Icon', 'ObjectID': f'_17000000{index}'})
    contents['word/_rels/document.xml.rels'] = etree.tostring(rels, xml_declaration=True, encoding='UTF-8', standalone=True)
    contents['[Content_Types].xml'] = etree.tostring(types, xml_declaration=True, encoding='UTF-8', standalone=True)
    return {'name': artifact['name'], 'sha256': digest, 'size': len(data), 'part': package_path,
            'relationship_id': object_id, 'icon_part': icon_path, 'icon_relationship_id': image_id,
            'native_filename': native_filename(artifact['name']), 'shape_id': shape_id,
            'included': True, 'embedded': True, 'method': 'OLE Package attachment'}


def validate_html_object(archive, root, item):
    rels = etree.fromstring(archive.read('word/_rels/document.xml.rels'))
    relationships = {r.get('Id'): r for r in rels}
    relation = relationships[item['relationship_id']]
    assert relation.get('Type') == REL_BASE+'oleObject' and relation.get('TargetMode') is None
    assert 'word/'+relation.get('Target') == item['part'], 'Attachment relationship mismatch.'
    objects = root.findall('.//'+O+'OLEObject')
    obj = next(o for o in objects if o.get(R+'id') == item['relationship_id'])
    assert obj.get('Type') == 'Embed' and obj.get('ProgID') == 'Package' and obj.get('DrawAspect') == 'Icon'
    assert obj.get('ShapeID') == item['shape_id']
    shape = obj.getparent().find(V+'shape')
    assert shape.get('id') == item['shape_id']
    assert shape.get('type') == '#_x0000_t75'
    assert any(s.get('id') == '_x0000_t75' and s.get(O+'spt') == '75' for s in root.iter(V+'shapetype'))
    assert shape.find(V+'imagedata').get(R+'id') == item['icon_relationship_id']
    icon = relationships[item['icon_relationship_id']]
    assert icon.get('TargetMode') is None and 'word/'+icon.get('Target') == item['icon_part']
    assert archive.read(item['icon_part']).startswith(b'\x89PNG\r\n\x1a\n')
    types = etree.fromstring(archive.read('[Content_Types].xml'))
    assert any(t.get('PartName') == '/'+item['part'] and t.get('ContentType') == OLE_CONTENT_TYPE for t in types)
    filename, payload = read_package(archive.read(item['part']))
    assert filename == item['native_filename'] and len(payload) == item['size']
    assert hashlib.sha256(payload).hexdigest() == item['sha256'], 'Embedded HTML hash mismatch.'
    return payload

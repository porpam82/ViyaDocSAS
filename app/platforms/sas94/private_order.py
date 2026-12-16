"""Private generation only. Never accept source paths from a bundle or answers."""
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

from lxml import etree

from ...documents.text_ranges import text_of
from .evidence import MAX_FILE_BYTES, _check_local_path
from .software_order import SoftwareOrderData, _order_table, missing
from .template import PROJECT_ROOT

FIELD = 'software_order.installation_key'
ERROR = 'Private Software Order source or document scope could not be verified.'


@dataclass(frozen=True)
class PrivateSOI:
    """Trusted case-local binding to an original and its imported derivative."""
    path: Path
    client: str
    environment: str
    source_id: str
    original_sha256: str


def _screen(raw):
    # Reproduce the Collector derivative without writing a second source or
    # forwarding parser output to the console, even when screening fails.
    root = PROJECT_ROOT / 'collectors' / 'sas94'
    try:
        result = subprocess.run(['awk', '-v', 'kind=order_summary',
            '-f', str(root / 'sas94_json.awk'), '-f', str(root / 'protect_sas94_source.awk')],
            input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15,
            env={'PATH': os.defpath, 'LC_ALL': 'C', 'S94_CHANGED': os.devnull})
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError(ERROR) from None
    if result.returncode or not result.stdout:
        raise ValueError(ERROR)
    return result.stdout


def resolve_private_soi(resolver, binding):
    """Return a transient value separately from the safe mapping."""
    model = SoftwareOrderData(resolver)
    bundle = resolver.bundle
    for field in ('client', 'environment'):
        expected = getattr(binding, field)
        if (not expected or expected.strip().casefold() in {'', 'unknown', 'unidentified'}
                or bundle.get(field) != expected or resolver.pick('identity.' + field).get('value') != expected):
            raise ValueError(ERROR)
    order = model.resolve('software_order.order_number').get('value')
    if (not order or not model.installed or model.orders != {order}
            or not re.fullmatch(r'[A-Za-z0-9_-]{3,64}', order)):
        raise ValueError(ERROR)
    source = model.sources.get(binding.source_id)
    if (not binding.source_id or not source
            or not source['path'].endswith('/install_doc/' + order + '/soi.html')
            or sum(s['id'] == binding.source_id for s in bundle['sources']) != 1):
        raise ValueError(ERROR)
    path = _check_local_path(binding.path)
    if path.name != 'soi.html' or not path.is_file():
        raise ValueError(ERROR)
    with path.open('rb') as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES or sha256(raw).hexdigest() != binding.original_sha256:
        raise ValueError(ERROR)
    screened = _screen(raw)
    digest = sha256(screened).hexdigest()
    facts = [f for f in resolver.facts_by_key({'order.number'})
             if f.get('source', {}).get('source_id') == binding.source_id]
    if (not facts or source['sha256'] != digest or any(
            f.get('value') != order or f['status'] != 'confirmed' or f['evidence_class'] != 'software_order'
            or f['source'].get('sha256') != digest or f['source'].get('path') != source['path']
            or not f['source'].get('line') for f in facts)):
        raise ValueError(ERROR)
    root = etree.HTML(raw, parser=etree.HTMLParser(no_network=True))
    if root is None:
        raise ValueError(ERROR)
    keys, orders = [], []
    for row in root.iter('tr'):
        cells = row.xpath('./td|./th')
        if not cells or row.find('.//table') is not None:
            continue
        label = ' '.join(''.join(cells[0].itertext()).split()).rstrip(':').casefold()
        if label not in {'sas installation key', 'installation key',
                         'order number', 'software order number', 'sas software order number'}:
            continue
        if len(cells) != 2 or cells[1].xpath('.//script|.//style|.//a|.//input'):
            raise ValueError(ERROR)
        table = next(row.iterancestors('table'), None)
        value = ''.join(cells[1].itertext()).strip()
        if table is None:
            raise ValueError(ERROR)
        if label.endswith('key'):
            keys.append((table, value, cells[1].sourceline))
        else:
            orders.append((table, value))
    if not keys:
        return None, missing('No explicitly labelled key in the verified private order source.')
    if len(keys) != 1 or orders != [(keys[0][0], order)]:
        raise ValueError(ERROR)
    _, value, line = keys[0]
    if not value:
        return None, missing('The verified private key row is empty.')
    if (not re.fullmatch(r'[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*', value)
            or len(value) > 512 or value.casefold() in {'redacted', 'withheld', 'unknown', 'none'}
            or value.encode() in screened or raw.count(value.encode()) != 1):
        raise ValueError(ERROR)
    return value, dict(value='Included in document', status='confirmed', method='automatic',
        value_storage='document_only', sources=[facts[0]['source']], fact_ids=[f['id'] for f in facts],
        original_sha256=binding.original_sha256, original_line=line, order_number=order,
        reason='Verified private SOI row bound to the installed order and imported derivative.')


def validate_key_scope(parts, value):
    """Check the exact value cell and reject repeats, including split XML runs."""
    from .report import NS
    root = etree.fromstring(parts['word/document.xml'])
    rows = [r.findall('w:tc', NS) for r in _order_table(root).findall('w:tr', NS)]
    cells = [r[1] for r in rows if len(r) == 2 and text_of(r[0]).strip() == 'SAS Installation Key:']
    if len(cells) != 1 or text_of(cells[0]) != value:
        raise ValueError(ERROR)
    for name, data in parts.items():
        expected = int(name == 'word/document.xml')
        if value in name or data.count(value.encode()) > expected:
            raise ValueError(ERROR)
        if name.endswith(('.xml', '.rels', '.svg')):
            xml = root if expected else etree.fromstring(data)
            if (''.join(xml.itertext()).count(value) != expected
                    or any(value in attr for element in xml.iter() for attr in element.attrib.values())):
                raise ValueError(ERROR)


def populate_private_field(parts, fields, value):
    """Populate only after ordinary projection. Return ephemeral validation fields."""
    from .report import NS, _xml
    from ...documents.text_ranges import replace_range
    entry, = [f for f in fields if f['field'] == FIELD]
    root = etree.fromstring(parts['word/document.xml'])
    paragraph, = root.xpath(entry['paragraph_xpath'], namespaces=NS)
    if entry.get('value_storage') != 'document_only' or text_of(paragraph) != 'Included in document':
        raise ValueError(ERROR)
    replace_range(paragraph, 0, len(text_of(paragraph)), value)
    parts['word/document.xml'] = _xml(root)
    validate_key_scope(parts, value)
    return [dict(f, rendered=value, rendered_character_ranges=[[0, len(value)]],
                 matching_character_offsets=[0], whole_cell=True) if f is entry else f for f in fields]

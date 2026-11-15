"""Check report identity text against explicitly classified original evidence.

This is a delivery gate, not a DNS resolver or an image/OCR validator. Evidence
roles are reviewed in the case manifest; property names alone do not prove them.
"""
import argparse
from collections import Counter
import hashlib
import ipaddress
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from lxml import etree

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
DNS = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', re.I)
SERVER_LABEL = re.compile(
    r'(?:Single Machine Deployment|General Summary|SAS Product Bundle installation folders|'
    r'SAS Product Hot Fixes installed|Key Configuration Files|SAS Product Repositories|'
    r'Location of SAS log files|SAS Product port assignments|'
    r'SAS Applications by Web Application Server|Custom Configuration|Service Created)'
    r'\s*\(([^()]*)\)', re.I)


def canonical(value):
    return value.strip().rstrip('.').casefold()


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dns_name(value, fqdn=False):
    value = canonical(value)
    try:
        ipaddress.ip_address(value)
    except ValueError:
        pass
    else:
        raise ValueError('An IP address is not a machine hostname.')
    if len(value) > 253 or not all(DNS.fullmatch(label) for label in value.split('.')):
        raise ValueError('Invalid DNS hostname in identity evidence.')
    if fqdn and '.' not in value:
        raise ValueError('A fully qualified machine name is required for delivery.')
    return value


def evidence_value(record, base):
    value = record['value']
    source = record['source']
    path = (base / source['path']).resolve()
    if fingerprint(path) != source['sha256']:
        raise ValueError('Identity source changed: ' + source['path'])
    lines = path.read_text(encoding='utf-8-sig').splitlines()
    number = source['line']
    if not isinstance(number, int) or number < 1 or number > len(lines):
        raise ValueError('Invalid identity source line: ' + source['path'])
    line = lines[number - 1].strip()
    key = source.get('property')
    if key:
        match = re.fullmatch(re.escape(key) + r'\s*=\s*(.*?)\s*', line)
        if not match:
            raise ValueError('Identity property absent at recorded line: ' + source['path'])
        observed = match[1]
        values = [m[1] for raw in lines
                  if (m := re.fullmatch(re.escape(key) + r'\s*=\s*(.*?)\s*', raw.strip()))
                  and not m[1].startswith('<')]
        if any(canonical(item) != canonical(value) for item in values):
            raise ValueError('Conflicting identity property values: ' + source['path'])
    else:
        observed = line
    if canonical(observed) != canonical(value):
        raise ValueError('Identity differs from original source: ' + source['path'])
    return dns_name(value)


def load_identities(manifest):
    manifest = Path(manifest)
    data = json.loads(manifest.read_text())
    if data.get('schema') != 'sas94-host-identity-v1' or not data.get('environments'):
        raise ValueError('A reviewed host identity manifest is required.')
    identities = {}
    for item in data['environments']:
        name = item['environment']
        if name in identities or not item.get('classification_reason'):
            raise ValueError('Duplicate environment or missing identity classification reason.')
        short = evidence_value(item['machine_short_name'], manifest.parent)
        fqdn = evidence_value(item['machine_fqdn'], manifest.parent)
        dns_name(fqdn, fqdn=True)
        if '.' in short or fqdn.split('.', 1)[0] != short:
            raise ValueError('Machine FQDN does not match its evidenced short hostname.')
        aliases = [evidence_value(alias, manifest.parent) for alias in item['sas_aliases']]
        if set(aliases) & {short, fqdn}:
            raise ValueError('Machine and service alias identities must be distinguished.')
        identities[name] = {'short_name': short, 'fqdn': fqdn, 'sas_aliases': aliases}
    return identities


def xml_text(node):
    return ''.join(node.itertext()) if not node.tag.startswith(W) else ''.join(node.itertext(W + 't'))


def review(manifest, environment, document, diagram):
    manifest, document, diagram = map(Path, (manifest, document, diagram))
    identities = load_identities(manifest)
    if environment not in identities:
        raise ValueError('Environment absent from identity manifest.')
    identity = identities[environment]
    expected = identity['fqdn']
    stems = {name.split('.', 1)[0] for item in identities.values()
             for name in [item['short_name'], *item['sas_aliases']]}
    pattern = re.compile(r'(?<![\w.-])(?:' + '|'.join(re.escape(s) for s in sorted(stems))
                         + r')(?:\.[a-z0-9-]+)*(?![\w.-])', re.I)
    errors, checked = [], Counter()

    def check(text, kind, locator, exact=False):
        names = pattern.findall(text)
        if exact:
            names = [text.strip()]
        for name in names:
            checked[kind] += 1
            if canonical(name) != expected:
                errors.append({'location': locator, 'kind': kind, 'actual': name,
                               'expected': expected})

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with ZipFile(document) as archive:
        if archive.testzip() is not None:
            raise ValueError('Damaged Word package.')
        root = etree.fromstring(archive.read('word/document.xml'), parser)
    for index, paragraph in enumerate(root.iter(W + 'p')):
        # Technical table cells retain literal configuration values. The
        # Machine Name row is checked separately below.
        if any(parent.tag == W + 'tbl' for parent in paragraph.iterancestors()):
            continue
        text = xml_text(paragraph)
        style = paragraph.find(W + 'pPr/' + W + 'pStyle')
        style = style.get(W + 'val', '') if style is not None else ''
        kind = 'toc' if style.upper().startswith('TOC') else 'heading' if style.startswith('Heading') else None
        if kind:
            label = SERVER_LABEL.search(text)
            check(label[1] if label else text, kind, f'paragraph:{index}', exact=label is not None)
        elif re.match(r'^\s*Name\s*:', text, re.I):
            check(text.split(':', 1)[1], 'name', f'paragraph:{index}', exact=True)
        elif re.search(r'installation occurred on', text, re.I):
            label = re.search(r'installation occurred on\s+the\s+(.+?)\s+server\b', text, re.I)
            check(label[1] if label else text, 'narrative', f'paragraph:{index}', exact=label is not None)
    for index, row in enumerate(root.iter(W + 'tr')):
        cells = row.findall(W + 'tc')
        if len(cells) >= 2 and xml_text(cells[0]).strip().casefold() == 'machine name':
            check(xml_text(cells[1]), 'machine_name', f'table-row:{index}', exact=True)
    svg = etree.fromstring(diagram.read_bytes(), parser)
    if etree.QName(svg).localname != 'svg':
        raise ValueError('An SVG diagram source is required.')
    for index, node in enumerate(svg.iter()):
        if isinstance(node.tag, str) and etree.QName(node).localname == 'text':
            check(xml_text(node), 'diagram', f'svg-text:{index}')
    for required in ['heading', 'toc', 'name', 'machine_name', 'narrative', 'diagram']:
        if not checked[required]:
            errors.append({'kind': required, 'reason': 'No machine identity was checked; review the document structure.'})
    return {'status': 'failed' if errors else 'passed', 'environment': environment,
            'identity': identity, 'checked': dict(checked), 'errors': errors,
            'manifest_sha256': fingerprint(manifest), 'docx_sha256': fingerprint(document),
            'diagram_svg_sha256': fingerprint(diagram),
            'scope': 'Original source values and Word/SVG identity text; embedded bitmap and PDF require visual review.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('environment')
    parser.add_argument('document', type=Path)
    parser.add_argument('--diagram-svg', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        result = review(args.manifest, args.environment, args.document, args.diagram_svg)
    except (ValueError, KeyError, TypeError, OSError, BadZipFile, etree.XMLSyntaxError) as error:
        result = {'status': 'failed', 'errors': [{'reason': str(error)}]}
    # Never replace an earlier audit or one of the input files.
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(f"Identity review: {result['status']}; audit: {args.output}")
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())

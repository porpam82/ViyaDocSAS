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
    if not path.is_relative_to(base.resolve()) or Path(source['path']).is_absolute():
        raise ValueError('Identity evidence must remain within the manifest directory.')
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
    schema = data.get('schema')
    if schema not in {'sas94-host-identity-v1', 'sas94-host-identity-v2'} or not data.get('environments'):
        raise ValueError('A reviewed host identity manifest is required.')
    identities = {}
    for item in data['environments']:
        name = item['environment']
        if name in identities:
            raise ValueError('Duplicate environment or missing identity classification reason.')
        records = [item] if schema.endswith('-v1') else item.get('hosts', [])
        if not records:
            raise ValueError('An environment requires at least one evidenced machine.')
        hosts = []
        for record in records:
            if not record.get('classification_reason'):
                raise ValueError('Duplicate environment or missing identity classification reason.')
            short = evidence_value(record['machine_short_name'], manifest.parent)
            fqdn = evidence_value(record['machine_fqdn'], manifest.parent)
            dns_name(fqdn, fqdn=True)
            if '.' in short or fqdn.split('.', 1)[0] != short:
                raise ValueError('Machine FQDN does not match its evidenced short hostname.')
            aliases = [evidence_value(alias, manifest.parent) for alias in record['sas_aliases']]
            if set(aliases) & {short, fqdn}:
                raise ValueError('Machine and service alias identities must be distinguished.')
            if any(host['fqdn'] == fqdn for host in hosts):
                raise ValueError('Duplicate machine identity in environment.')
            hosts.append({'short_name': short, 'fqdn': fqdn, 'sas_aliases': aliases})
        if any(alias == other['fqdn'] for host in hosts for alias in host['sas_aliases'] for other in hosts):
            raise ValueError('Service alias collides with a physical machine identity.')
        identities[name] = hosts[0] if schema.endswith('-v1') else {'hosts': hosts}
    return identities


def build_identity_manifest(bundle, evidence_files, destination):
    """Build v2 only from verified original captures supplied by the caller.

    ``evidence_files`` maps original SHA-256 or source ID to a safely extracted
    file. Never open the server-side path stored in an untrusted collection.
    Missing originals/lines/conflicts return gaps, not invented evidence.
    """
    from .report import Resolver, ACCEPTED
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']:
        raise ValueError('Invalid evidence bundle for machine identity.')
    resolver = Resolver(bundle, {})
    identities, sources, gaps = [], {}, []

    def original_record(fact):
        source = fact.get('source', {})
        if source.get('sanitized_from'):
            return None
        digest = source.get('sha256')
        path = evidence_files.get(source.get('source_id')) or evidence_files.get(digest)
        if not path or not digest:
            return None
        path = Path(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
            return None
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            return None
        try:
            lines = raw.decode('utf-8-sig').splitlines()
        except UnicodeDecodeError:
            return None
        value = str(fact['value'])
        matches = []
        for number, line in enumerate(lines, 1):
            line = line.strip()
            if canonical(line) == canonical(value):
                matches.append((number, None))
            else:
                match = re.fullmatch(r'([A-Za-z0-9_.-]+)\s*=\s*(.*?)\s*', line)
                if match and canonical(match[2]) == canonical(value):
                    matches.append((number, match[1]))
        if source.get('line'):
            matches = [item for item in matches if item[0] == source['line']]
        if len(matches) != 1:
            return None
        number, prop = matches[0]
        record = {'value': value, 'source': {'path': 'sources/' + digest + '.txt', 'sha256': digest, 'line': number}}
        if prop:
            # A selected line must not hide conflicting repeats of a property.
            values = [match[1] for line in lines if (match := re.fullmatch(re.escape(prop) + r'\s*=\s*(.*?)\s*', line.strip()))]
            if any(canonical(candidate) != canonical(value) for candidate in values):
                return None
            record['source']['property'] = prop
        sources[digest] = raw
        return record

    for host in bundle.get('hosts', []):
        name = host.get('hostname') or host.get('fqdn')
        selected = {}
        short_key = ('system.short_hostname' if any(
            fact.get('key') == 'system.short_hostname'
            and resolver.same_host(fact.get('scope', {}).get('host'), name)
            and fact.get('evidence_class') in {'live_system', 'supplied_linux_capture'}
            for fact in bundle.get('facts', [])) else 'system.hostname')
        for key, target in [(short_key, 'machine_short_name'), ('system.fqdn', 'machine_fqdn')]:
            candidates = [f for f in bundle.get('facts', []) if f.get('key') == key
                          and resolver.same_host(f.get('scope', {}).get('host'), name)
                          and f.get('evidence_class') in {'live_system', 'supplied_linux_capture'}]
            valid = [f for f in candidates if f.get('status') in ACCEPTED and isinstance(f.get('value'), str) and f['value']]
            if any(f.get('status') == 'conflict' for f in candidates) or len({canonical(f['value']) for f in valid}) != 1:
                gaps.append({'host': name, 'field': key, 'reason': 'Missing or conflicting original machine identity.'}); continue
            record = next((record for f in valid if (record := original_record(f))), None)
            if record is None:
                gaps.append({'host': name, 'field': key, 'reason': 'Matching original hash and exact identity line unavailable.'}); continue
            selected[target] = record
        if len(selected) == 2:
            short, fqdn = (canonical(selected[key]['value']) for key in ('machine_short_name', 'machine_fqdn'))
            from .installation_distribution import DistributionData
            media = DistributionData(resolver).recorded_media(name)
            associated = media.get('recorded_hostname')
            reason = 'Host-scoped Linux identity captures with matching original hashes and exact lines.'
            # uname -n may duplicate hostname -f. Use only a short name paired
            # by the installer resolver and verified in the original properties.
            if short_key == 'system.hostname' and short == fqdn and associated:
                paired = [f for f in bundle['facts'] if f.get('id') in media['fact_ids']
                          and f.get('key') == 'configuration.os.localhost.host.name'
                          and f.get('value') == associated and resolver.same_host(f['scope']['host'], name)]
                for fact in paired:
                    record = original_record(fact)
                    if not record or record['source'].get('property') != 'os.localhost.host.name':
                        continue
                    digest = record['source']['sha256']
                    values = [canonical(m[1]) for line in sources[digest].decode('utf-8-sig').splitlines()
                              if (m := re.fullmatch(r'os\.localhost\.fqdn\.host\.name\s*=\s*(.*?)', line.strip()))]
                    if set(values) == {fqdn}:
                        selected['machine_short_name'] = record
                        short = canonical(associated)
                        reason = 'Installer short name paired with the exact FQDN observed by uname and hostname.'
                        break
            if associated and canonical(associated) != short:
                gaps.append({'host': name, 'reason': 'An explicit owner association identifies a different physical hostname; resolve its FQDN from original evidence.'}); continue
            try:
                dns_name(short); dns_name(fqdn, fqdn=True)
                if '.' in short or fqdn.split('.', 1)[0] != short:
                    raise ValueError('Unpaired hostname/FQDN.')
            except ValueError:
                gaps.append({'host': name, 'reason': 'The original short name and FQDN do not establish one machine.'}); continue
            identities.append({**selected, 'sas_aliases': [],
                               'classification_reason': reason})
    if gaps or not identities:
        return {'status': 'incomplete', 'manifest': None, 'gaps': gaps or [{'reason': 'No original machine identity.'}]}
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    (destination / 'sources').mkdir(mode=0o700)
    for digest, raw in sources.items():
        capture = destination / 'sources' / (digest + '.txt')
        capture.write_bytes(raw); capture.chmod(0o600)
    path = destination / 'host-identity.json'
    path.write_text(json.dumps({'schema': 'sas94-host-identity-v2', 'environments': [
        {'environment': bundle.get('environment'), 'hosts': identities}]}, indent=2), encoding='utf-8')
    path.chmod(0o600)
    load_identities(path)
    return {'status': 'ready', 'manifest': str(path), 'gaps': []}


def xml_text(node):
    return ''.join(node.itertext()) if not node.tag.startswith(W) else ''.join(node.itertext(W + 't'))


def review(manifest, environment, document, diagram):
    manifest, document, diagram = map(Path, (manifest, document, diagram))
    identities = load_identities(manifest)
    if environment not in identities:
        raise ValueError('Environment absent from identity manifest.')
    identity = identities[environment]
    hosts = identity.get('hosts', [identity])
    expected = {item['fqdn'] for item in hosts}
    all_hosts = [host for item in identities.values() for host in item.get('hosts', [item])]
    stems = {name.split('.', 1)[0] for item in all_hosts for name in [item['short_name'], *item['sas_aliases']]}
    pattern = re.compile(r'(?<![\w.-])(?:' + '|'.join(re.escape(s) for s in sorted(stems)) +
                         r')(?:\.[a-z0-9-]+)*(?![\w.-])', re.I)
    errors, checked = [], Counter()
    per_host = {name: Counter() for name in expected}

    def check(text, kind, locator, exact=False, context=None):
        names = [text.strip()] if exact else pattern.findall(text)
        for name in names:
            checked[kind] += 1
            value = canonical(name)
            if value not in expected or (context and value != context):
                errors.append({'location': locator, 'kind': kind, 'actual': name,
                               'expected': context or sorted(expected)})
            else:
                per_host[value][kind] += 1
        return canonical(names[0]) if len(names) == 1 and canonical(names[0]) in expected else None

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with ZipFile(document) as archive:
        if archive.testzip() is not None:
            raise ValueError('Damaged Word package.')
        root = etree.fromstring(archive.read('word/document.xml'), parser)
    context, pending_name = None, None
    for index, node in enumerate(root.find(W + 'body')):
        if node.tag == W + 'tbl':
            for row in node.iter(W + 'tr'):
                cells = row.findall(W + 'tc')
                if len(cells) >= 2 and xml_text(cells[0]).strip().casefold() == 'machine name':
                    check(xml_text(cells[1]), 'machine_name', f'table:{index}', exact=True, context=context)
            continue
        if node.tag != W + 'p':
            continue
        text = xml_text(node)
        style = node.find(W + 'pPr/' + W + 'pStyle')
        style = style.get(W + 'val', '') if style is not None else ''
        kind = 'toc' if style.upper().startswith('TOC') else 'heading' if style.startswith('Heading') else None
        if kind:
            label = SERVER_LABEL.search(text)
            expected_context = pending_name if kind == 'heading' and text.strip().startswith('General Summary') else None
            found = check(label[1] if label else text, kind, f'paragraph:{index}', exact=label is not None, context=expected_context)
            if kind == 'heading' and label:
                context = found
                pending_name = None
            elif kind == 'heading' and text.strip().startswith('Installation and Configuration Summary'):
                context = None
        elif re.match(r'^\s*Name\s*:', text, re.I):
            context = check(text.split(':', 1)[1], 'name', f'paragraph:{index}', exact=True)
            pending_name = context
        elif re.search(r'installation occurred on', text, re.I):
            label = re.search(r'installation occurred on\s+the\s+(.+?)\s+server\b', text, re.I)
            check(label[1] if label else text, 'narrative', f'paragraph:{index}', exact=label is not None, context=context)
    svg = etree.fromstring(diagram.read_bytes(), parser)
    if etree.QName(svg).localname != 'svg':
        raise ValueError('An SVG diagram source is required.')
    for index, node in enumerate(svg.iter()):
        if isinstance(node.tag, str) and etree.QName(node).localname == 'text':
            value = xml_text(node)
            explicit = value.removeprefix('Host: ') if value.startswith('Host: ') else None
            check(explicit or value, 'diagram', f'svg-text:{index}', exact=explicit is not None)
    for host, counts in per_host.items():
        for required in ['heading', 'toc', 'name', 'machine_name', 'narrative', 'diagram']:
            if not counts[required]:
                errors.append({'kind': required, 'host': host, 'reason': 'No machine identity was checked; review the document structure.'})
    return {'status': 'failed' if errors else 'passed', 'environment': environment,
            'identity': identity, 'checked': dict(checked), 'checked_per_host': {k: dict(v) for k, v in per_host.items()},
            'errors': errors, 'manifest_sha256': fingerprint(manifest), 'docx_sha256': fingerprint(document),
            'diagram_svg_sha256': fingerprint(diagram),
            'scope': 'Original source values and final Word/SVG identity text; final embedded panel hashes are checked by architecture validation. PDF/visual review is separate.'}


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

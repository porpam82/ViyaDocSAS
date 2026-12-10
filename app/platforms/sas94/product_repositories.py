"""Section 4.1.5: recorded product repositories, never template example values."""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .key_configuration import ConfigurationData, absolute
from .template import DEFAULT_TEMPLATE, load_contract

PRODUCTS = {
    'svrbakupevm': 'SAS Deployment Backup and Recovery Tool',
    'webinfpltfm': 'SAS Web Infrastructure Platform',
    'bihpgrdc': 'SAS Visual Analytics High-Performance Configuration',
    'metadatasrv': 'SAS Metadata Server',
}
EXACT = {'svrbakupevm.shared.vault.dir': 'svrbakupevm',
         'iomsrv.httpserver.repository.dir': 'webinfpltfm',
         'iomsrv.metadatasrv.backup.dir': 'metadatasrv'}
METADATA_CLASS = '0217e202-b560-11db-ad91-001083ff6836'
MISSING = 'To be confirmed'


def owner_product(kind, identifier):
    identifier = (identifier or '').casefold()
    if kind == 'LogicalServer' and identifier == METADATA_CLASS:
        return 'metadatasrv'
    if kind == 'SoftwareComponent' and identifier in PRODUCTS and identifier != 'metadatasrv':
        return identifier
    return None


def product_for(key):
    """A property-name allowlist; directory names themselves are not fixed."""
    from .parsers import SECRET_KEY
    if SECRET_KEY.search(key):
        return None
    if key in EXACT:
        return EXACT[key]
    if re.fullmatch(r'bihpgrdc\.autoload\.(?:[a-zA-Z0-9_-]+\.)*dir', key):
        return 'bihpgrdc'
    return None


def parse_metadata_repositories(objects, out):
    """Project selected Notes properties; raw TextStore never leaves the parser."""
    from .parsers import properties, xml_ref, safe_value
    deployments = []
    for owner in objects.findall('SoftwareComponent'):
        if owner.get('ClassIdentifier') != 'levdirroot':
            continue
        for note in owner.findall('./Notes/TextStore'):
            props, _, _ = properties((note.get('StoredText') or '').encode())
            for prop in props:
                if prop['key'] == 'os.localhost.fqdn.host.name' and prop.get('value'):
                    deployments.append({'host': prop['value'], 'source': xml_ref(note, 'StoredText'),
                                        'property': prop['key'], 'property_line': prop['line']})
    for owner in objects:
        cls = owner_product(owner.tag, owner.get('ClassIdentifier'))
        if not cls:
            continue
        associated = [owner]
        unresolved_components = False
        if cls == 'metadatasrv':
            ids = {n.get('Id') for n in owner.findall('./UsingComponents/ServerComponent')}
            associated += [n for n in objects.findall('ServerComponent') if n.get('Id') in ids
                           and (n.get('ClassIdentifier') or '').casefold() == METADATA_CLASS]
            unresolved_components = bool(ids - {n.get('Id') for n in associated[1:]})
        machines = [m for node in associated for m in node.findall('./AssociatedMachine/Machine')]
        hostnames = {m.get('DNSName') or m.get('HostName') for m in machines} - {None, ''}
        for note in owner.findall('./Notes/TextStore'):
            props, warnings, _ = properties((note.get('StoredText') or '').encode())
            if warnings:
                out.event('repository_property_parse_limits', object_id=owner.get('Id'), count=len(warnings))
            for prop in props:
                if product_for(prop['key']) != cls:
                    continue
                path = safe_value(prop.get('value'))
                valid = absolute(path)
                out.record('product_repositories', {
                    'product_id': cls, 'product': PRODUCTS[cls], 'property': prop['key'],
                    'path': path if valid else None, 'component_id': owner.get('Id'),
                    'component_name': owner.get('Name'), 'textstore_id': note.get('Id'),
                    'component_type': owner.tag,
                    'directory_purpose': 'metadata_backup' if cls == 'metadatasrv' else 'product_repository',
                    'property_line': prop['line'], 'deployment_hosts': deployments,
                    'registered_host': next(iter(hostnames)) if len(hostnames) == 1 else None,
                    'ambiguous_host_association': len(hostnames) > 1,
                    'incomplete_host_association': unresolved_components or any(not (m.get('DNSName') or m.get('HostName')) for m in machines),
                    'host_association_sources': [out.reference(**xml_ref(m, 'DNSName' if m.get('DNSName') else 'HostName'))
                                                 for m in machines if m.get('DNSName') or m.get('HostName')],
                    'existence_verified': False,
                }, host=None, evidence_class='configured_metadata',
                    status='confirmed' if valid else 'not_found', **xml_ref(note, 'StoredText'))


def catalog():
    data = json.loads(Path(__file__).with_name('assets').joinpath('product-repositories-standard.json').read_text())
    if data['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Repository template identity changed.')
    return data


class RepositoryData:
    def __init__(self, resolver):
        self.r = resolver
        self.scope = ConfigurationData(resolver)
        self.records = list(resolver.inventory.get('product_repositories', []))
        # The collector exports only selected properties from local files.
        for row in resolver.inventory.get('configuration', []):
            cls = product_for(row.get('key', ''))
            if cls and row.get('status') in self.scope.accepted:
                self.records.append({**row, 'product_id': cls, 'product': PRODUCTS[cls],
                                     'property': row['key'], 'path': row.get('value'),
                                     'registered_host': row.get('scope', {}).get('host'),
                                     'existence_verified': False})
        self.records.extend(self.query_records())

    def query_records(self):
        """Join the bounded collector projection; query host is not object host."""
        sets = defaultdict(list)
        for row in self.r.inventory.get('metadata_rows', []):
            if row.get('status') == 'confirmed':
                sets[(row['scope']['source_group'], row.get('host'))].append(row)
        result = []
        for (_, query_host), rows in sets.items():
            attrs = defaultdict(list)
            for row in rows:
                if row.get('attribute') and str(row.get('return_code')) in {'0', '0.0'} and row.get('record_status') == 'ok':
                    attrs[(row.get('uri'), row['attribute'])].append(row)
            def one(uri, attribute):
                values = {r.get('value') for r in attrs[(uri, attribute)]}
                return next(iter(values)) if len(values) == 1 else None
            for row in rows:
                attr = row.get('attribute', '')
                if not attr.startswith('RepositoryPath:') or row not in attrs[(row.get('uri'), attr)]:
                    continue
                key = attr.split(':', 1)[1]; cls = product_for(key); uri = row.get('uri')
                if not cls or owner_product(row.get('query_type'), one(uri, 'ClassIdentifier')) != cls:
                    continue
                owners = {uri}
                component_ids = set()
                if cls == 'metadatasrv':
                    component_ids = {e['target_uri'] for e in rows if e.get('uri') == uri and e.get('association') == 'UsingComponents'}
                    owners.update(target for target in component_ids if (one(target, 'ClassIdentifier') or '').casefold() == METADATA_CLASS)
                machines = [e['target_uri'] for e in rows if e.get('uri') in owners and e.get('association') == 'AssociatedMachine']
                names = {one(m, 'DNSName') or one(m, 'HostName') for m in machines} - {None, ''}
                result.append({**row, 'product_id': cls, 'product': PRODUCTS[cls],
                               'property': key, 'path': row.get('value'), 'component_id': uri,
                               'component_name': one(uri, 'Name'),
                               'registered_host': next(iter(names)) if len(names) == 1 else None,
                               'ambiguous_host_association': len(names) > 1,
                               'incomplete_host_association': bool(component_ids - owners) or any(not (one(m, 'DNSName') or one(m, 'HostName')) for m in machines),
                               'host_association_sources': [e['source'] for e in rows
                                   if (e.get('uri') in owners and e.get('association') in {'UsingComponents', 'AssociatedMachine'})
                                   or (e.get('uri') in machines and e.get('attribute') in {'DNSName', 'HostName'})],
                               'directory_purpose': 'metadata_backup' if cls == 'metadatasrv' else 'product_repository',
                               'query_host': query_host, 'existence_verified': False})
        return result

    def assigned(self, row, host):
        if row.get('ambiguous_host_association'):
            return False
        if row.get('incomplete_host_association') and self.scope.topology.get('value') != 'Single Machine Deployment':
            return False
        registered = row.get('registered_host')
        if registered:
            return self.scope.belongs(registered, host)
        # An explicitly complete Single Machine deployment permits an otherwise
        # unassigned property only with matching recorded deployment/query host.
        topology = self.scope.topology
        if topology.get('value') != 'Single Machine Deployment' or len(self.r.hosts) != 1:
            return False
        names = {d['host'] for d in row.get('deployment_hosts', [])}
        if not names and row.get('query_host'):
            names = {row['query_host']}
        return len(names) == 1 and self.scope.belongs(next(iter(names)), host)

    def rows(self, host):
        from .report import _source_record
        from .engagement import missing
        groups = defaultdict(list)
        scoped = [row for row in self.records if self.assigned(row, host)]
        for row in scoped:
            component = row.get('component_id')
            if not component:
                owners = {r.get('component_id') for r in scoped
                          if r['product_id'] == row['product_id'] and r['property'] == row['property']} - {None}
                # A local property can corroborate or contradict one recorded
                # owner. Never choose among multiple configured instances.
                if len(owners) == 1:
                    component = next(iter(owners))
            groups[(row['product_id'], row['property'], component)].append(row)
        result = []
        for (cls, key, component), observations in groups.items():
            values = {r.get('path') for r in observations if absolute(r.get('path')) and r.get('status') in self.scope.accepted}
            if len(values) == 1 and all(r.get('status') in self.scope.accepted and absolute(r.get('path')) for r in observations):
                record = _source_record(next(iter(values)), observations, derivation='Explicit product repository property; no live filesystem test.')
            else:
                record = missing('Conflicting or unavailable repository property values; collect this product property on the owning host.')
                if len(values) > 1:
                    record.update(status='conflict', candidates=sorted(values))
                record['sources'] = [r['source'] for r in observations]
            result.append({'product': PRODUCTS[cls], 'product_id': cls, 'property': key,
                           'component_id': component, 'path': record, 'evidence': observations})
        # Evidence of an installed product is not evidence of a repository path.
        expected = {p.get('product_id') for p in self.r.rows('products', host)
                    if p.get('status') in self.scope.accepted and p.get('product_id') in PRODUCTS}
        for cls in sorted(expected - {r['product_id'] for r in result}):
            result.append({'product': PRODUCTS[cls], 'product_id': cls, 'property': None,
                           'path': missing('Repository properties have not been collected for this installed product.'), 'evidence': []})
        if not result:
            result = [{'product': MISSING, 'property': None, 'path': missing('No host-scoped product repository evidence is available.'), 'evidence': []}]
        # Identical paths for one product need only one table row, retaining all sources.
        unique = {}
        for row in sorted(result, key=lambda r: (r['product'].casefold(), r['path'].get('value') or '', r.get('property') or '')):
            signature = (row['product'], row['path'].get('value'), row['path']['status'])
            if signature in unique and row['path'].get('value'):
                unique[signature]['evidence'].extend(row['evidence'])
                unique[signature]['path']['sources'].extend(row['path'].get('sources', []))
            else:
                unique[signature if row['path'].get('value') else (*signature, len(unique))] = row
        rows = list(unique.values())
        from .report import scoped_answer_key
        field = 'servers[' + host + '].repositories.item.path'
        for row in rows:
            row['answer_key'] = scoped_answer_key(field, [host,row['product'],row.get('product_id'),row.get('property'),row.get('component_id')])
            row['path'] = self.r.manual_record(row['answer_key'], row['path'], field=field,
                                             aliases=(field,) if len(rows) == 1 else ())
        from .web_editing import appended_rows
        extras = appended_rows(self.r,'repositories',host)
        if extras and len(rows)==1 and rows[0]['product']==MISSING:
            rows=[]
        for added in extras:
            product,path = added['cells']['product'],added['cells']['path']
            rows.append({'product':product.get('value') or MISSING,'product_record':product,'property':None,
                         'path':path,'answer_key':path['answer_key'],'evidence':[]})
        return rows

    def mapping(self):
        hosts = []
        for h in self.r.hosts or [{'hostname': 'unidentified'}]:
            host = h.get('hostname') or h.get('fqdn'); rows = self.rows(host)
            hosts.append({'host': host, 'rows': rows, 'path_statuses': dict(Counter(r['path']['status'] for r in rows)),
                          'status': 'recorded' if all(r['path'].get('value') and not r['path'].get('highlight') for r in rows) else 'partial'})
        return {'section_id': '4.1.5 SAS Product Repositories', 'language': 'en', 'hosts': hosts,
                'source_template_sha256': catalog()['source_template_sha256'],
                'unassigned_properties': [r for r in self.records if not any(self.assigned(r, h['host']) for h in hosts)],
                'deployment': self.scope.topology,
                'limitations': ['Recorded directory properties do not prove filesystem existence, permissions, service health or exhaustive repository discovery.',
                                'A missing property is not evidence that no repositories were registered.',
                                'Raw Metadata TextStore content is not exported. Only allowlisted product repository directories are projected.',
                                'The Metadata backup directory is an owner-authorized addition to 4.1.5; it is not the active Metadata repository or the deployment shared vault.',
                                'Multi-Machine properties require an explicit owning host. The Metadata query server is not used as the object host.']}


def render(model, host):
    from .report import NS, TAG
    data = catalog()
    nodes = [etree.fromstring(data[key].encode()) for key in ['intro_xml', 'blank_xml', 'table_xml']]
    table = nodes[-1]; prototype = table.findall('w:tr', NS)[1]; table.remove(prototype)
    rows = model.rows(host)
    for row in rows:
        clone = deepcopy(prototype)
        for p in clone.findall('.//w:p', NS):
            for match in reversed(list(TAG.finditer(text_of(p)))):
                value = row['product'] if match[1] == 'product' else row['path'].get('value') or MISSING
                replace_range(p, match.start(), match.end(), str(value).replace('{{', '{ {').replace('}}', '} }'))
            highlight_phrases(p, MISSING)
        table.append(clone)
    for node in nodes:
        for mark in node.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS):
            mark.getparent().remove(mark)
    return nodes, [354, 355, 356], rows


def mapping_markdown(mapping):
    def cell(value):
        return str(value or '').replace('|', '\\|').replace('\n', '<br>')
    lines = ['# 4.1.5 SAS Product Repositories — source mapping', '',
             'Confirmed means an explicit configuration value, not a live directory check. '
             'Product labels and prose follow the original template. No example locations are used.', '']
    for h in mapping['hosts']:
        lines += ['## ' + h['host'], '', '| SAS Product | Repository Location | Property | Status | Source |', '|---|---|---|---|---|']
        for row in h['rows']:
            refs = []
            for e in row['evidence']:
                s = e['source']
                refs.append(f"{s['path']} — {s.get('locator')} — line {s.get('line')}; property {e.get('property')}; property line {e.get('property_line', 'see query source')}; SHA-256 {s.get('sha256')}")
                if e.get('record_source'):
                    refs.append(e['record_source'])
            lines.append('| ' + ' | '.join(map(cell, [row['product'], row['path'].get('value') or MISSING,
                                                    row.get('property'), row['path']['status'], '<br>'.join(refs)])) + ' |')
    lines += ['', '## Collection and validation', '',
              'Collect product configuration properties and the selected SoftwareComponent Notes properties using '
              'the portable collector. Preserve component URI, property name, TextStore URI/internal line, host, '
              'timestamp and source hash. Missing Metadata access leaves local evidence available.', '',
              *['- ' + s for s in mapping['limitations']], '',
              'Unassigned property records: ' + str(len(mapping['unassigned_properties'])), '']
    return '\n'.join(lines)


def revise_repositories(bundle, base_docx, output_docx):
    from .report import Resolver, NS, _format_audit
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']:
        raise ValueError('Invalid evidence bundle.')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    contract = load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('Controlled template changed.')
    with ZipFile(base_docx) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    for name, digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('Original formatting resource differs: ' + name)
    before = parts['word/document.xml']; body = list(etree.fromstring(before).find('w:body', NS))
    start = next(i for i, n in enumerate(body) if text_of(n).strip() == 'Configuration Details')
    positions = [i for i in range(start + 1, len(body)) if text_of(body[i]).startswith('SAS Product Repositories (')]
    model = RepositoryData(Resolver(bundle, {})); hosts = model.r.hosts or [{'hostname': 'unidentified'}]
    if len(positions) != len(hosts):
        raise ValueError('Repository sections do not match the supplied hosts.')
    patches = []; audits = []
    for i, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        if name != 'unidentified' and not any(h and '(' + h + '):' in text_of(body[i]) for h in [name, host.get('fqdn')]):
            raise ValueError('Repository heading does not identify the expected host.')
        end = next(j for j in range(i + 1, len(body)) if text_of(body[j]).startswith('Location of SAS log files ('))
        nodes, _, _ = render(model, name)
        audits.append(_format_audit([etree.fromstring(catalog()[k].encode()) for k in ['intro_xml', 'blank_xml', 'table_xml']], nodes))
        patches.append((i + 1, end, nodes))
    spans = body_child_spans(before); final = before
    for start, end, nodes in reversed(patches):
        a = spans[start][0]; b = spans[end - 1][1]
        final = final[:a] + b''.join(etree.tostring(n, encoding='UTF-8') for n in nodes) + final[b:]
    etree.fromstring(final); afterspans = body_child_spans(final)
    excluded = {i for start, end, _ in patches for i in range(start, end)}
    expected = [before[a:b] for i, (a, b) in enumerate(spans) if i not in excluded]
    newexcluded = set(); shift = 0
    for start, end, nodes in patches:
        newexcluded.update(range(start + shift, start + shift + len(nodes))); shift += len(nodes) - (end - start)
    actual = [final[a:b] for i, (a, b) in enumerate(afterspans) if i not in newexcluded]
    if expected != actual:
        raise ValueError('Content outside SAS Product Repositories changed.')
    parts['word/document.xml'] = final; output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'x', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return {'document': str(output.resolve()), 'page_mapping': model.mapping(),
            'validation': {'status': 'passed', 'replaced_body_ranges': [[a, b] for a, b, _ in patches],
                           'other_body_xml_byte_identical': True, 'other_zip_members_byte_identical': True,
                           'formatting': audits, 'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}

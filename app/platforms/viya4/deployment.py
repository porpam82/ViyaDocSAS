"""Summarise viya4-ark exports without copying resource definitions or secrets."""
import json
import hashlib
import re
from pathlib import Path

from lxml import etree

from ...redaction import redact

MAX_DATA_BYTES = 25 * 1024 * 1024


def scalar(value):
    if not isinstance(value, (str, int, float, bool)):
        return ''
    return redact(str(value).strip())[:500]


def mapping(value):
    return value if isinstance(value, dict) else {}


def ark_data(path):
    if path.stat().st_size > MAX_DATA_BYTES:
        raise ValueError('Ficheiro de dados demasiado grande.')
    data = json.loads(path.read_bytes())
    cluster = mapping(mapping(data).get('kubernetes'))
    if not cluster or not isinstance(cluster.get('namespace'), str):
        raise ValueError('Estrutura viya4-ark não reconhecida.')
    versions = mapping(cluster.get('versions'))
    nodes = mapping(cluster.get('nodes'))
    inventory = []
    for name, item in mapping(nodes.get('items')).items():
        resource = mapping(mapping(item).get('resourceDefinition'))
        metadata = mapping(resource.get('metadata'))
        labels = mapping(metadata.get('labels'))
        status = mapping(resource.get('status'))
        capacity = mapping(status.get('capacity'))
        conditions = status.get('conditions') or []
        ready = next((c.get('status') for c in conditions if isinstance(c, dict) and c.get('type') == 'Ready'), '')
        inventory.append({
            'name': scalar(name),
            'roles': ', '.join(sorted(k.split('/', 1)[1] for k in labels if k.startswith('node-role.kubernetes.io/'))),
            'cpu': scalar(capacity.get('cpu')), 'memory': scalar(capacity.get('memory')),
            'ready': scalar(ready),
        })
    return {
        'namespace': scalar(cluster.get('namespace')),
        'cadence': scalar(cluster.get('cadenceInfo')),
        'collected_at': scalar(data.get('_gathered')),
        'server': scalar(mapping(versions.get('serverVersion')).get('gitVersion')),
        'client': scalar(mapping(versions.get('clientVersion')).get('gitVersion')),
        'controller': scalar(cluster.get('ingressController')),
        'controller_version': scalar(cluster.get('ingressVersion')),
        'database': scalar(mapping(mapping(cluster.get('dbInfo')).get('postgres')).get('type')),
        'nodes': inventory, 'node_count': len(inventory),
        'nodes_available': nodes.get('available') is True,
        'sas_components': sorted(scalar(k) for k in mapping(data.get('sasComponents'))),
        'other_components': sorted(scalar(k) for k in mapping(data.get('otherComponents'))),
        'unavailable_count': len(data.get('_unavailableResources') or []),
    }


def ark_html(path):
    root = etree.HTML(path.read_bytes(), parser=etree.HTMLParser(no_network=True))
    if root is None:
        return None
    for node in root.xpath('//script|//style'):
        node.getparent().remove(node)
    title = scalar(' '.join(root.xpath('//title/text()')))
    if not title.startswith('Viya Deployment Report'):
        return None
    result = {'collected_at': title.removeprefix('Viya Deployment Report').lstrip(' -'), 'nodes': []}
    # The overview precedes resource details. Never flatten the thousands of
    # later tables (which include Secrets and arbitrary resource manifests).
    for table in root.xpath('(//table)[position() <= 4]'):
        for row in table.xpath('.//tr'):
            cells = [scalar(' '.join(c.itertext())) for c in row.xpath('./th|./td')]
            if len(cells) == 2:
                key = {'Namespace': 'namespace', 'Cadence Version': 'cadence',
                       'Controller': 'controller', 'Version': 'controller_version',
                       'Type': 'database'}.get(cells[0])
                if key:
                    result[key] = cells[1]
            elif len(cells) == 3 and cells[0] == 'Version':
                result['client'], result['server'] = cells[1:]
    result['nodes'] = [{'name': scalar(' '.join(h.itertext()))}
                       for h in root.xpath('//h3[starts-with(@id,"nodes-")]')]
    result['node_count'] = len(result['nodes'])
    result['sas_components'] = []
    section = group = ''
    for heading in root.xpath('//h2|//h3|//h4'):
        label = scalar(' '.join(heading.itertext()))
        if heading.tag == 'h2':
            section, group = label, ''
        elif heading.tag == 'h3':
            group = label
        elif section == 'Components' and group == 'SAS':
            result['sas_components'].append(label)
    return result


def version_diff(left, right):
    # HTML reports may expose only major.minor, while JSON/TGZ include patch.
    a, b = re.match(r'^v?(\d+(?:\.\d+)+)', left), re.match(r'^v?(\d+(?:\.\d+)+)', right)
    if not a or not b:
        return left.casefold() != right.casefold()
    aa, bb = a[1].split('.'), b[1].split('.')
    return aa[:min(len(aa), len(bb))] != bb[:min(len(aa), len(bb))]


def cadence_diff(left, right):
    # ARK repeats the cadence date and encloses the release in parentheses.
    compared = False
    for pattern in (r'\b\d{4}\.\d{2}\b', r'\b\d{8}\.\d+\b', r'Long-Term Support|Stable'):
        a, b = re.search(pattern, left, re.I), re.search(pattern, right, re.I)
        if a and b:
            compared = True
            if a[0].casefold() != b[0].casefold():
                return True
    return not compared and left.casefold() != right.casefold()


def compare(left, right, label):
    warnings = []
    for key, display in [('namespace', 'namespace'), ('server', 'Kubernetes'),
                         ('cadence', 'Viya'), ('controller', 'ingress controller'),
                         ('controller_version', 'ingress version')]:
        a, b = left.get(key), right.get(key)
        if not a or not b:
            continue
        differs = cadence_diff(a, b) if key == 'cadence' else version_diff(a, b) if key in {'server', 'controller_version'} else a != b
        if differs:
            warnings.append(f'{label}: {display} differs ({a} / {b}). Confirm that the files describe the same installation and collection.')
    a = {n['name'] for n in left.get('nodes', [])}
    b = {n['name'] for n in right.get('nodes', [])}
    if a and b and a != b:
        warnings.append(f'{label}: node inventories differ. Confirm the cluster and collection dates.')
    return warnings


def compile_deployment(extracted, report=None, data=None, report_name=None, data_name=None):
    """Return only safe summary/provenance. Optional attachment failures never block."""
    warnings, sources, snapshots, artifacts = [], [], [], []
    generic = ''
    for path, name, is_data in [(report, report_name, False), (data, data_name, True)]:
        if not path:
            continue
        path = Path(path)
        sources.append(scalar(name or path.name))
        artifact = {'name': sources[-1], 'location': str(path.resolve()),
                    'kind': 'json' if is_data else 'html' if path.suffix.lower() in {'.html', '.htm'} else 'other',
                    'processed': False, 'included': False, 'embedded': False}
        artifacts.append(artifact)
        try:
            artifact['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
            parsed = ark_data(path) if is_data else ark_html(path) if path.suffix.lower() in {'.html', '.htm'} else None
            if parsed is not None:
                snapshots.append(parsed)
                artifact['namespace'] = parsed.get('namespace', '')
                artifact['collected_at'] = parsed.get('collected_at', '')
            elif not is_data:
                # Arbitrary HTML/PDF/text can contain confidential material in
                # unrecognized fields. Retain the source, do not flatten it into Word.
                warnings.append('The deployment attachment has no recognized safe summary. Its original is retained separately for authorized review.')
            artifact['processed'] = parsed is not None or bool(generic)
        except Exception:
            warnings.append(f'Could not read {sources[-1]}. The original is retained; validate or replace this attachment.')
    if not snapshots:
        return {'text': generic, 'warnings': warnings, 'sources': sources, 'kind': 'generic', 'artifacts': artifacts}
    if generic:
        warnings.append('The readable attachment is not a recognised viya4-ark HTML report. The summary below uses the viya4-ark data file; validate the accompanying report separately.')
    if len(snapshots) == 2:
        warnings.extend(compare(snapshots[0], snapshots[1], 'viya4-ark HTML / data'))
        first_time, last_time = snapshots[0].get('collected_at'), snapshots[1].get('collected_at')
        if first_time and last_time and first_time != last_time:
            warnings.append('The viya4-ark HTML and data report different collection times. Confirm the file pairing.')
    snapshot = snapshots[-1]  # The structured export provides exact patch versions.
    summary = extracted.get('summary', {})
    cluster = {'namespace': summary.get('namespace'), 'server': summary.get('kubernetes'),
               'cadence': extracted.get('facts', {}).get('software.version', {}).get('value'),
               'nodes': extracted.get('nodes', [])}
    if summary.get('openshift') and snapshot.get('controller') == 'OpenShift':
        cluster['controller_version'] = summary['openshift']
    for item in snapshots:
        warnings.extend(compare(cluster, item, 'TGZ / viya4-ark'))
    # Only matching source contexts may enrich installation fields.
    if data and all(s.get('namespace') == summary.get('namespace') for s in snapshots):
        from .source_facts import resource_urls, merge_urls
        try:
            raw = json.loads(Path(data).read_bytes())
            resources = []
            def walk(value):
                if isinstance(value, dict):
                    resource = value.get('resourceDefinition')
                    if isinstance(resource, dict) and resource.get('kind') in {'Ingress', 'Route'}:
                        resources.append(resource)
                    for key, child in value.items():
                        if key not in {'secrets', 'resourceDefinition'}:
                            walk(child)
                elif isinstance(value, list):
                    for child in value:
                        walk(child)
            walk(raw.get('sasComponents', {}))
            walk(raw.get('otherComponents', {}))
            merge_urls(extracted, resource_urls(resources, str(data_name or Path(data).name)))
        except (ValueError, OSError):
            pass  # The attachment failure has already been reported above.
    for key, label in [('namespace', 'namespace'), ('server', 'Kubernetes server version'),
                       ('client', 'Kubernetes client version'), ('cadence', 'Viya cadence'),
                       ('collected_at', 'collection time'), ('database', 'PostgreSQL deployment type'),
                       ('controller', 'ingress controller'), ('controller_version', 'ingress controller version')]:
        if not snapshot.get(key):
            warnings.append(f'The viya4-ark {label} is missing and needs validation.')
    if not snapshot.get('nodes') or snapshot.get('nodes_available') is False:
        warnings.append('The viya4-ark node inventory is incomplete or unavailable.')
    if snapshot.get('unavailable_count'):
        warnings.append(f"viya4-ark could not collect {snapshot['unavailable_count']} resource types. Review the original report for coverage.")
    for node in snapshot.get('nodes', []):
        if 'ready' in node and node['ready'] != 'True':
            warnings.append(f"Node {node['name']}: Ready={node['ready'] or 'not collected'} in viya4-ark; validate its state.")
        if any(key in node and not node[key] for key in ('cpu', 'memory')):
            warnings.append(f"Node {node['name']}: capacity information is missing in viya4-ark.")
    text = ['viya4-ark deployment summary', 'Sources: ' + '; '.join(sources),
            'ARK collection time (as recorded; timezone unspecified): ' + (snapshot.get('collected_at') or '[NOT PROVIDED]'),
            'TGZ collection time: ' + (summary.get('collected_at') or '[NOT PROVIDED]')]
    for key, label in [('namespace', 'Namespace'), ('cadence', 'SAS Viya cadence'),
                       ('server', 'Kubernetes server'), ('client', 'Kubernetes client'),
                       ('controller', 'Ingress controller'), ('controller_version', 'Ingress controller version'),
                       ('database', 'PostgreSQL deployment type')]:
        text.append(f'{label}: {snapshot.get(key) or "[NOT PROVIDED]"}')
    text.extend(['', f"Nodes observed: {snapshot.get('node_count', 0)}"])
    for node in snapshot.get('nodes', []):
        details = [f"{label}: {node[key] or ('no role label' if key == 'roles' else '[NOT PROVIDED]')}" for key, label in [('roles', 'roles'), ('cpu', 'CPU capacity'), ('memory', 'memory capacity (Kubernetes units)'), ('ready', 'Ready')] if key in node]
        text.append(node['name'] + (' | ' + ' | '.join(details) if details else ''))
    components = snapshot.get('sas_components', [])
    text.extend(['', f'SAS component inventory ({len(components)}):', *components])
    if snapshot.get('other_components'):
        text.extend(['Other components:', *snapshot['other_components']])
    text.extend(['', 'This inventory describes the collected state. It does not establish licensed products, the installation date or successful functional tests.',
                 'The complete resource details remain in the accompanying original viya4-ark files. TGZ-derived report fields retain their original sources.'])
    return {'text': '\n'.join(text), 'warnings': list(dict.fromkeys(warnings)),
            'sources': sources, 'kind': 'viya4-ark', 'summary': snapshot, 'artifacts': artifacts}

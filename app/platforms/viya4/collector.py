"""Read a get-k8s-info package without extracting or executing its contents."""
import json
import hashlib
import re
import tarfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import PurePosixPath

import yaml
from cryptography import x509

from ... import config
from .fields import FIELDS
from .. import CollectionScopeError
from ...source_files import PackageError
from .archive import Archive
from ...redaction import redact
from .resolution import resolve
from ...provenance import SOURCE, TECHNICIAN, VALIDATION, GENERATED, origin


def extract(path):
    archive = Archive(path)
    try:
        result = _extract(archive)
        with open(path, 'rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        # Archive member mtimes are not proof of the collector execution date.
        result['source_records'] = [{'source_id': 'sha256:' + digest, 'sha256': digest,
                                     'collected_at': None}]
        return result
    finally:
        archive.close()


def extract_collections(paths):
    """Combine compatible cluster captures, retaining each fact's archive identity."""
    from urllib.parse import urlsplit
    from .web_sources import _merge_fact

    if len(paths) == 1:
        return extract(paths[0])
    result = {'schema_version': 1, 'facts': {}, 'warnings': [], 'source_records': [],
              'collected_licenses': [], 'nodes': [], 'service_accounts': [], 'additional_urls': [], 'url_candidates': []}
    snapshots = []
    seen = set()
    expanded = 0
    for path in paths:
        capture = extract(path)
        source = capture['source_records'][0]
        if source['sha256'] in seen:
            continue
        seen.add(source['sha256'])
        expanded += capture['summary']['expanded_bytes']
        if expanded > config.MAX_EXPANDED_BYTES:
            raise PackageError('As recolhas excedem o limite de expansão permitido.')
        snapshots.append(capture)
    if len(snapshots) == 1:
        return snapshots[0]
    summaries = [capture['summary'] for capture in snapshots]
    namespaces = {s['namespace'] for s in summaries}
    uids = {s['namespace_uid'] for s in summaries if s.get('namespace_uid')}
    common_hosts = set.intersection(*(
        {urlsplit(c['url']).hostname for c in capture['url_candidates']
         if c['status'] == 'observed' and not c.get('exclusion_reason')}
        for capture in snapshots)) - {None}
    same_uid = bool(uids) and all(s.get('namespace_uid') for s in summaries)
    if len(namespaces) != 1 or len(uids) > 1 or not (same_uid or common_hosts):
        raise CollectionScopeError('As recolhas Viya precisam de um namespace comum e de uma identidade de instalação compatível.')
    conflicts = []
    unique = defaultdict(set)
    for capture in snapshots:
        source = capture['source_records'][0]
        result['source_records'].append({**source, 'summary': capture['summary']})
        for key, record in capture['facts'].items():
            for item in record.get('alternatives') or [record]:
                candidate = {**item, 'source': source['source_id'] + ' / ' + item['source']}
                _merge_fact(result, key, candidate, conflicts, normalize=str.strip)
        for key in ('collected_licenses', 'nodes', 'service_accounts', 'additional_urls', 'url_candidates', 'warnings'):
            for item in capture[key]:
                if key == 'collected_licenses':
                    item = {**item, 'source_id': source['source_id']}
                marker = json.dumps(item, sort_keys=True)
                if marker not in unique[key]:
                    unique[key].add(marker)
                    result[key].append(item)
    summary = dict(summaries[0])
    for key in ('platform', 'kubernetes', 'openshift', 'pods', 'collected_at'):
        values = {s[key] for s in summaries if s[key] not in ('', None)}
        summary[key] = next(iter(values)) if len(values) == 1 else None
        if len(values) > 1:
            result['warnings'].append(f'As recolhas divergem em {key}: ' + ', '.join(sorted(map(str, values))))
    summary.update(nodes=len({n['name'] for n in result['nodes']}), files=sum(s['files'] for s in summaries),
                   expanded_bytes=sum(s['expanded_bytes'] for s in summaries),
                   contains_private_keys=any(s['contains_private_keys'] for s in summaries))
    result['summary'] = summary
    assets = [s['kustomization'] for s in snapshots if s['kustomization']['text']]
    if len({a['text'] for a in assets}) > 1:
        result['warnings'].append('As recolhas contêm kustomization.yaml diferentes. Reveja as fontes.')
        result['kustomization'] = {'text': '', 'status': 'review', 'context_conflict': True,
                                   'source': 'assets/kustomization.yaml', 'note': result['warnings'][-1]}
    else:
        result['kustomization'] = next((a for a in assets if a['context_conflict']),
                                       assets[0] if assets else snapshots[0]['kustomization'])
    return result


def _extract(a):
    facts, warnings = {}, []

    def fact(key, value, source, note='', status='observed'):
        if value is not None and str(value).strip():
            facts[key] = {'value': redact(value), 'source': source, 'status': status, 'note': note}

    def objects(name):
        text = a.read(name)
        if not text.strip():
            return []
        try:
            data = json.loads(text)
            items = data.get('items') if isinstance(data, dict) else None
            if not isinstance(items, list):
                warnings.append('Lista de recursos ausente ou inválida: ' + name)
                return []
            return [item for item in items if isinstance(item, dict)]
        except (ValueError, TypeError):
            warnings.append('JSON inválido ou incompleto: ' + name)
            return []

    candidates = sorted(n[len('versions/'):-len('_cadence.txt')] for n in a.members if n.startswith('versions/') and n.endswith('_cadence.txt'))
    if not candidates:
        candidates = sorted(n[len('reports/kviya-report_'):-len('.txt')] for n in a.members if n.startswith('reports/kviya-report_') and n.endswith('.txt'))
    if not candidates:
        candidates = sorted({n.split('/')[1] for n in a.members if n.startswith('kubernetes/') and n.endswith('/json/casdeployments.json') and objects(n)})
    if not candidates:
        raise PackageError('Não foi possível identificar um namespace Viya nesta recolha.')
    ns = candidates[0]
    if len(candidates) > 1:
        raise PackageError('A recolha contém várias instalações Viya. Exporte um pacote por namespace para evitar misturar instalações.')
    base = f'kubernetes/{ns}/json/'
    report_path = f'reports/kviya-report_{ns}.txt'
    from .web_sources import _merge_fact
    report_fields = {'customer': 'customer.name', 'customer name': 'customer.name',
                     'report author': 'document.author', 'document author': 'document.author',
                     'customer website': 'customer.website', 'environment': 'deployment.environment'}
    kv = {}
    for line in a.read(report_path).splitlines():
        key, sep, value = line.partition(':')
        if sep:
            kv[key.strip()] = value.strip()
            field = report_fields.get(key.strip().casefold())
            if field and value.strip():
                _merge_fact({'facts': facts}, field, {'value': redact(value.strip()),
                    'source': report_path + ' / ' + key.strip(), 'status': 'observed', 'note': ''}, [])
    namespace_uid = next((item.get('metadata', {}).get('uid') for item in
                          objects('kubernetes/clusterwide/json/namespaces.json')
                          if item.get('metadata', {}).get('name') == ns), None)
    fact('deployment.namespace', ns, f'versions/{ns}_cadence.txt')
    cadence = a.read(f'versions/{ns}_cadence.txt').strip()
    fact('software.version', re.sub(r'^VERSION\s+', '', cadence), f'versions/{ns}_cadence.txt')
    fact('software.order_number', a.read(f'versions/{ns}_order.txt').strip(), f'versions/{ns}_order.txt')
    fact('security.tls_mode', kv.get('TLS Mode'), report_path)
    if kv.get('Deployment Method'):
        fact('deployment.operator_used', kv['Deployment Method'], report_path,
             'Confirm the deployment method used for this installation.', 'review')
    versions = {}
    try:
        versions = yaml.safe_load(a.read('versions/kubernetes.txt')) or {}
        if not isinstance(versions, dict):
            versions = {}
            warnings.append('A versão Kubernetes não tem o formato esperado; requer confirmação.')
    except yaml.YAMLError:
        warnings.append('Não foi possível interpretar versions/kubernetes.txt.')
    nodes_path = 'kubernetes/clusterwide/json/nodes.json'
    nodes = objects(nodes_path)
    provider_ids = [n.get('spec', {}).get('providerID', '') for n in nodes]
    platform = 'OpenShift' if versions.get('openshiftVersion') else kv.get('Cloud Platform', '')
    if not platform:
        platform = next((label for prefix, label in [('azure://','AKS'),('gce://','GKE'),('aws://','EKS')] if any(p.startswith(prefix) for p in provider_ids)), 'Kubernetes')
    zones = set()
    nodes_summary = []
    for node in nodes:
        meta = node.get('metadata', {})
        labels = meta.get('labels', {})
        zone = labels.get('topology.kubernetes.io/zone') or labels.get('failure-domain.beta.kubernetes.io/zone')
        if zone:
            zones.add(zone)
        ready = next((c.get('status') for c in node.get('status', {}).get('conditions', []) if c.get('type') == 'Ready'), 'Unknown')
        roles = sorted(key.split('/', 1)[1] for key in labels if key.startswith('node-role.kubernetes.io/'))
        nodes_summary.append({'name': meta.get('name',''), 'ready': ready,
                              'roles': roles, 'workload_class': labels.get('workload.sas.com/class', '')})
        if ready != 'True':
            warnings.append(f"Nó {meta.get('name','')}: Ready={ready} na data da recolha.")
    if zones:
        fact('cluster.availability_zone_scope', ', '.join(sorted(zones)), nodes_path,
             'Not all collected nodes have zone labels.' if any(not (n.get('metadata',{}).get('labels',{}).get('topology.kubernetes.io/zone') or n.get('metadata',{}).get('labels',{}).get('failure-domain.beta.kubernetes.io/zone')) for n in nodes) else '',
             'review' if any(not (n.get('metadata',{}).get('labels',{}).get('topology.kubernetes.io/zone') or n.get('metadata',{}).get('labels',{}).get('failure-domain.beta.kubernetes.io/zone')) for n in nodes) else 'observed')

    routes = objects(base + 'routes.json')
    ingresses = objects(base + 'ingresses.json')
    tls_modes = {r.get('metadata',{}).get('annotations',{}).get('sas.com/tls-mode') for r in routes}
    tls_modes.discard(None)
    if len(tls_modes) == 1:
        mode = next(iter(tls_modes))
        fact('security.tls_mode', mode, base+'routes.json', 'Conflicting TLS mode in kviya report.' if kv.get('TLS Mode') and kv['TLS Mode'] != mode else '', 'review' if kv.get('TLS Mode') and kv['TLS Mode'] != mode else 'observed')
    certs = set()
    for route in routes:
        pem = route.get('spec',{}).get('tls',{}).get('certificate','')
        if not pem:
            continue
        try:
            cert = x509.load_pem_x509_certificate(pem.encode())
            summary = f'Subject: {cert.subject.rfc4514_string()}; issuer: {cert.issuer.rfc4514_string()}; valid until: {cert.not_valid_after_utc.date().isoformat()}'
            certs.add(summary)
        except ValueError:
            continue
    if certs:
        fact('security.ingress_tls_certificate', '\n'.join(sorted(certs)), base+'routes.json')
    elif kv.get('Ingress Certificate'):
        fact('security.ingress_tls_certificate', kv['Ingress Certificate'], report_path, 'Confirm certificate metadata.', 'review')

    # Allowlist only the required Consul keys. Never serialize the full export.
    ldap_keys = {'host':'identity.ldap.host','port':'identity.ldap.port','userDN':'identity.ldap.bind_user_dn'}
    collected = defaultdict(list)
    for name in sorted(a.members):
        if name.startswith(f'kubernetes/{ns}/exec/') and name.endswith('sas-bootstrap-config_kv_read.txt'):
            for line in a.read(name).splitlines():
                key, sep, value = line.partition('=')
                if not sep:
                    continue
                prefix = 'config/identities/sas.identities.providers.ldap.'
                if key.startswith(prefix):
                    suffix = key[len(prefix):]
                    field = None
                    if suffix.startswith('connection/'):
                        prop = suffix[len('connection/'):]
                        field = ldap_keys.get(prop)
                        if prop in ('url','startTLS.mode'):
                            collected['_'+prop].append((value, name))
                    elif suffix == 'user/baseDN':
                        field = 'identity.ldap.users_base_dn'
                    elif suffix == 'group/baseDN':
                        field = 'identity.ldap.groups_base_dn'
                    if field:
                        collected[field].append((value, name))
    for field, values in collected.items():
        if field.startswith('_'):
            continue
        unique = sorted({v for v,_ in values if v.strip()})
        if unique:
            fact(field, '\n'.join(unique), values[0][1], 'Consul exports disagree.' if len(unique)>1 else '', 'review' if len(unique)>1 else 'observed')
    urls = {v.split(':',1)[0].lower() for v,_ in collected.get('_url',[]) if ':' in v}
    modes = {v.lower() for v,_ in collected.get('_startTLS.mode',[])}
    if urls:
        protocol = 'LDAPS' if urls == {'ldaps'} else ('LDAP + StartTLS' if modes and modes != {'none'} else 'LDAP')
        fact('identity.ldap.protocol', protocol, collected['_url'][0][1], 'Confirm conflicting LDAP protocol settings.' if len(urls)>1 or len(modes)>1 else '', 'review' if len(urls)>1 or len(modes)>1 else 'observed')

    def describe_mount(spec, mount):
        volume = next((v for v in spec.get('volumes',[]) if v.get('name') == mount.get('name')), {})
        storage = next((k for k in ('hostPath','emptyDir','persistentVolumeClaim','ephemeral','nfs') if k in volume), 'unknown')
        details = volume.get(storage, {})
        location = details.get('path') or details.get('claimName') or ''
        return f"{mount.get('mountPath','')} → {storage}" + (f' ({location})' if location else '')
    work = set()
    for template in objects(base+'podtemplates.json'):
        spec = template.get('template',{}).get('spec',{})
        for container in spec.get('containers',[]):
            for mount in container.get('volumeMounts',[]):
                if mount.get('name','').lower() == 'saswork':
                    work.add(describe_mount(spec, mount))
    if work:
        discrepancy = 'emptyDir' in kv.get('SAS Work','') and any('hostPath' in v for v in work)
        fact('deployment.sas_work', '\n'.join(sorted(work)), base+'podtemplates.json', 'kviya reports emptyDir, but runtime pod templates configure hostPath. Confirm intended SAS Work configuration.' if discrepancy else '', 'review' if discrepancy else 'observed')
    cache = set()
    pods = objects(base+'pods.json')
    for pod in pods:
        spec = pod.get('spec',{})
        for container in spec.get('containers',[]):
            directory = next((v.get('value') for v in container.get('env',[]) if v.get('name') == 'CASENV_CAS_DISK_CACHE'), None)
            if directory:
                for mount in container.get('volumeMounts',[]):
                    if mount.get('mountPath') == directory:
                        cache.add(describe_mount(spec, mount))
    if cache:
        fact('deployment.cas_disk_cache', '\n'.join(sorted(cache)), base+'pods.json')
    from .source_facts import storage_facts, resource_urls, merge_urls
    for filename, kind in [('podtemplates.json', 'PodTemplate'), ('casdeployments.json', 'CASDeployment')]:
        resources = [{**item, 'kind': kind} for item in objects(base + filename)]
        for key, record in storage_facts(resources, base + filename).items():
            previous = facts.get(key)
            if previous and previous.get('status') == 'review':
                record['status'] = 'review'
                record['note'] = (record['note'] + ' ' + previous.get('note', '')).strip()
            facts[key] = record
    url_result = {'facts': facts}
    merge_urls(url_result, resource_urls([{**r, 'kind': 'Route'} for r in routes], base + 'routes.json'))
    merge_urls(url_result, resource_urls([{**r, 'kind': 'Ingress'} for r in ingresses], base + 'ingresses.json'))
    deployments_path = base + 'deployments.json'
    components = set()
    for deployment in objects(deployments_path):
        metadata = deployment.get('metadata', {})
        labels = metadata.get('labels', {})
        component = labels.get('sas.com/component-name') or metadata.get('annotations', {}).get('sas.com/component-name')
        if isinstance(component, str) and component.strip() and metadata.get('namespace', ns) == ns:
            components.add(component.strip())
    fact('software.deployed_components', '\n'.join(sorted(components)), deployments_path,
         'SAS components identified in collected Kubernetes Deployment resources.')
    accounts = [{'username': i.get('metadata',{}).get('name',''), 'description': 'Observed Kubernetes service account'} for i in objects(base+'serviceaccounts.json')]
    deploy_log = a.read('.get-k8s-info/get-k8s-info.log')
    match = re.search(r'^DEPLOYPATH:\s*(.+)$', deploy_log, re.M)
    if match:
        fact('deployment.directory', match.group(1).strip(), '.get-k8s-info/get-k8s-info.log / DEPLOYPATH')
    kustomization = a.read('assets/kustomization.yaml')
    asset_status, asset_note = 'missing', 'Deployment kustomization was not collected.'
    asset_ns = None
    if kustomization:
        asset_status, asset_note = 'review', 'Confirm that these collected assets match the configuration used for this installation.'
        try:
            obj = yaml.safe_load(kustomization)
            asset_ns = obj.get('namespace') if isinstance(obj,dict) else None
            if asset_ns and asset_ns != ns:
                asset_note = f'Collected assets declare namespace {asset_ns}; observed cluster namespace is {ns}. Confirm asset provenance.'
                warnings.append('O namespace dos assets de deployment difere do namespace observado no cluster.')
        except yaml.YAMLError:
            asset_note = 'The collected kustomization is invalid YAML; confirm the original deployment file.'
    error_paths = [n for n in a.members if n.endswith('kubectl_errors.log')]
    error_lines = sum(sum(bool(line.strip()) for line in a.read(n).splitlines()) for n in error_paths)
    if error_lines:
        warnings.append(f'A recolha contém {error_lines} linhas no registo de erros kubectl. A conclusão do coletor não garante cobertura completa.')
    from .source_facts import MAX_LICENSE_BYTES, license_facts
    licenses = []
    for name in sorted(a.members):
        if name.startswith('assets/') and (PurePosixPath(name).name == 'license.jwt' or name.endswith('_license.jwt')):
            try:
                license = license_facts(a.read(name, MAX_LICENSE_BYTES).encode(), name)
            except PackageError:
                raise
            except ValueError:
                warnings.append('Não foi possível validar a licença recolhida: ' + name)
                continue
            licenses.append(license)
    member_dates = [m.mtime for m in a.members.values() if m.mtime > 0]
    collected_at = datetime.fromtimestamp(max(member_dates), timezone.utc).isoformat() if member_dates else None
    sensitive = any(r.get('spec',{}).get('tls',{}).get('key') for r in routes)
    return {'schema_version': 1, 'facts': facts, 'warnings': warnings,
            'summary': {'platform': platform, 'namespace': ns, 'namespace_uid': namespace_uid, 'kubernetes': versions.get('serverVersion',{}).get('gitVersion',''),
                        'openshift': versions.get('openshiftVersion',''), 'collected_at': collected_at, 'nodes': len(nodes), 'pods': len(pods),
                        'files': len(a.members), 'expanded_bytes': a.total, 'contains_private_keys': sensitive},
            'collected_licenses': licenses, 'nodes': nodes_summary, 'service_accounts': accounts, 'additional_urls': url_result.get('additional_urls', []),
            'url_candidates': url_result.get('url_candidates', []),
            'kustomization': {'context_conflict': bool(kustomization and asset_ns and asset_ns != ns), 'text': redact(kustomization), 'source':'assets/kustomization.yaml','status':asset_status,'note':asset_note}}

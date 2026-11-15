"""Allowlisted source readers. Never execute files, decode secret resources, or infer products from pods."""
import base64
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

import yaml

from ...redaction import redact
from ...provenance import GENERATED, origin
from .url_presentation import url_exclusion_reason

APP_PATHS = {
    '/sasvisualanalytics': 'visual_analytics', '/saslanding': 'landing',
    '/sasenvironmentmanager': 'environment_manager', '/sasstudio': 'studio',
    '/sasinformationcatalog': 'information_catalog', '/sasmodelstudio': 'model_studio',
    '/sasmodelmanager': 'model_manager', '/sasthemedesigner': 'theme_designer',
    '/opensearch': 'opensearch_dashboards', '/grafana': 'grafana',
}


def resource_urls(resources, source):
    candidates = []
    for item in resources:
        spec = item.get('spec', {})
        name = item.get('metadata', {}).get('name', '')
        kind = item.get('kind')
        if kind == 'Route':
            host, path = spec.get('host'), spec.get('path', '/')
            if host:
                conditions = [c for i in item.get('status', {}).get('ingress', []) for c in i.get('conditions', [])
                              if c.get('type') == 'Admitted']
                admitted = any(c.get('status') == 'True' for c in conditions)
                rejected = any(c.get('status') == 'False' for c in conditions)
                candidates.append({'component': name, 'url': ('https' if spec.get('tls') else 'http') + '://' + host + path,
                                   'wildcard_policy': spec.get('wildcardPolicy', 'None'),
                                   'admission_status': 'admitted' if admitted else 'rejected' if rejected else 'unknown',
                                   'admission_conditions': [{k: c[k] for k in ('status', 'reason', 'message') if k in c} for c in conditions],
                                   'source': source, 'status': 'observed' if admitted else 'review',
                                   'note': '' if admitted else 'Configured route; admission or availability was not confirmed.'})
        elif kind == 'Ingress':
            tls = {h for t in spec.get('tls', []) for h in t.get('hosts', [])}
            for rule in spec.get('rules', []):
                host = rule.get('host')
                for path in rule.get('http', {}).get('paths', []):
                    if host:
                        candidates.append({'component': name, 'url': ('https' if host in tls else 'http') + '://' + host + path.get('path', '/'),
                                           'source': source, 'status': 'observed', 'note': ''})
    # Only explicit application paths enter the application table; API endpoints
    # remain in the source inventory. No path is constructed from a component name.
    return [c for c in candidates if urlsplit(c['url']).path.lower().rstrip('/') in APP_PATHS
            or urlsplit(c['url']).path.startswith('/SAS')]


def merge_urls(extracted, candidates):
    facts = extracted.setdefault('facts', {})
    additional = extracted.setdefault('additional_urls', [])
    for candidate in candidates:
        reason = url_exclusion_reason(candidate)
        audit = {**candidate, **({'exclusion_reason': reason} if reason else {})}
        if audit not in extracted.setdefault('url_candidates', []):
            extracted['url_candidates'].append(audit)
        if reason:
            continue
        path = urlsplit(candidate['url']).path.lower().rstrip('/')
        key = APP_PATHS.get(path)
        if key:
            key = 'urls.' + key
            existing = facts.get(key)
            if existing and origin(existing.get('content_origin')) in GENERATED and origin(candidate.get('content_origin')) not in GENERATED:
                existing = None
            elif existing and origin(existing.get('content_origin')) not in GENERATED and origin(candidate.get('content_origin')) in GENERATED:
                continue
            if not existing:
                facts[key] = {'value': candidate['url'], 'source': candidate['source'],
                              'status': candidate['status'], 'note': candidate['note']}
                if candidate.get('content_origin'):
                    facts[key]['content_origin'] = origin(candidate['content_origin'])
            elif candidate['url'] not in existing['value'].splitlines():
                existing['value'] += '\n' + candidate['url']
                existing['status'] = 'review'
                existing['note'] = 'Multiple URLs were found. Confirm the applicable URL; no candidate was silently discarded.'
                existing['source'] += '; ' + candidate['source']
        else:
            same_component = [c for c in additional if candidate.get('component') and c.get('component') == candidate['component']]
            if origin(candidate.get('content_origin')) in GENERATED:
                if any(origin(c.get('content_origin')) not in GENERATED for c in same_component):
                    continue
            else:
                additional[:] = [c for c in additional if c not in same_component or origin(c.get('content_origin')) not in GENERATED]
            if not any(c['url'] == candidate['url'] for c in additional):
                additional.append(candidate)


def license_facts(raw, source):
    parts = raw.decode().strip().split('.')
    if len(parts) != 3:
        raise ValueError('Expected a JWT licence.')
    payload = json.loads(base64.urlsafe_b64decode(parts[1] + '=' * (-len(parts[1]) % 4)))['license_payload']
    setinit = payload.get('setinit', '')
    holder = re.search(r"SITEINFO\s+NAME\s*=\s*'((?:[^']|'')*)'", setinit, re.I)
    products = re.findall(r'\b(PRODNUM\d+)\s*=\s*([^;]+);', setinit)
    result = {'source': source, 'order': str(payload.get('orderNumber', '')),
              'site': str(payload.get('siteNumber', '')), 'holder': holder[1].replace("''", "'") if holder else '',
              'products': [' '.join(name.strip().strip("'").split()) + ' (' + code + ')' for code, name in products]}
    result['facts'] = {}
    for key, value, detail in [('customer.name', result['holder'], 'license_payload.setinit / SITEINFO NAME'),
                                ('software.order_number', result['order'], 'license_payload.orderNumber'),
                                ('software.products', '\n'.join(result['products']), 'license_payload.setinit / PRODNUM entries')]:
        if value:
            result['facts'][key] = {'value': redact(value), 'source': source + ' / ' + detail,
                                    'status': 'observed', 'note': ''}
    return result


def mount_description(spec, mount):
    volume = next((v for v in spec.get('volumes', []) if v.get('name') == mount.get('name')), {})
    backend = next((key for key in ('emptyDir', 'hostPath', 'persistentVolumeClaim', 'ephemeral', 'nfs') if key in volume), None)
    if backend is None:
        return ''
    detail = volume[backend].get('path') or volume[backend].get('claimName') or ''
    return mount.get('mountPath', '') + ' → ' + backend + (' (' + detail + ')' if detail else '')


def storage_facts(resources, source):
    work, cache = set(), set()
    work_review = cache_review = False
    for item in resources:
        kind, name = item.get('kind'), item.get('metadata', {}).get('name', '')
        if kind == 'PodTemplate' and name in {'sas-compute-job-config', 'sas-batch-pod-template', 'sas-connect-pod-template'}:
            spec = item.get('template', {}).get('spec', {})
            for container in spec.get('containers', [])[:1]:
                mounts = container.get('volumeMounts', [])
                selected = [m for m in mounts if m.get('name') == 'saswork'] or [m for m in mounts if m.get('name') == 'viya']
                for mount in selected:
                    description = mount_description(spec, mount)
                    if description:
                        work.add(name + ': ' + description)
                        work_review |= mount.get('name') == 'viya'
        if kind == 'CASDeployment':
            spec = item.get('spec', {}).get('controllerTemplate', {}).get('spec', {})
            for container in spec.get('containers', [])[:1]:
                env = [e for e in container.get('env', []) if e.get('name') == 'CASENV_CAS_DISK_CACHE']
                directory = env[0].get('value') if env else None
                if env and not directory:
                    cache_review = True
                    continue
                for mount in container.get('volumeMounts', []):
                    if (directory and mount.get('mountPath') == directory) or (not directory and mount.get('name') == 'cas-default-cache-volume'):
                        description = mount_description(spec, mount)
                        if description:
                            cache.add(description)
                            cache_review |= not bool(directory)
    result = {}
    if work:
        result['deployment.sas_work'] = {'value': '\n'.join(sorted(work)), 'source': source, 'status': 'review' if work_review else 'observed',
            'note': 'Collected programming volume; the effective session WORK path was not measured.' if work_review else ''}
    if cache:
        result['deployment.cas_disk_cache'] = {'value': '\n'.join(sorted(cache)), 'source': source,
            'status': 'review' if cache_review else 'observed',
            'note': 'Declared CAS cache volume. The effective CAS_DISK_CACHE setting was not measured.' if cache_review else ''}
    return result


def inspect_projects(path):
    """Keep every rendered project/namespace separate; site.yaml is configuration, not execution proof."""
    loader = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)
    projects = []
    with ZipFile(path) as archive:
        names = set(archive.namelist())
        roots = sorted(n[:-len('site.yaml')] for n in names if n.endswith('/site.yaml')
                       and n[:-len('site.yaml')] + 'kustomization.yaml' in names)
        for root in roots:
            if archive.getinfo(root + 'site.yaml').file_size > 100 * 1024 * 1024:
                raise ValueError('Project manifest exceeds the read limit.')
            config = yaml.load(archive.read(root + 'kustomization.yaml'), Loader=loader)
            resources = [d for d in yaml.load_all(archive.read(root + 'site.yaml'), Loader=loader) if isinstance(d, dict)]
            source = Path(path).name + '!' + root + 'site.yaml'
            namespace = config.get('namespace', '')
            item = {'source': Path(path).name + '!' + root, 'namespace': namespace, 'facts': {},
                    'kustomization': {'text': redact(archive.read(root + 'kustomization.yaml').decode()),
                                      'source': Path(path).name + '!' + root + 'kustomization.yaml',
                                      'status': 'review', 'note': 'Rendered project configuration; deployment execution was not verified.'}}
            item['facts']['deployment.namespace'] = {'value': namespace, 'source': item['kustomization']['source'], 'status': 'observed', 'note': ''}
            item['facts'].update(storage_facts(resources, source))
            merge_urls(item, resource_urls(resources, source))
            for resource in resources:
                if resource.get('kind') != 'Secret':
                    continue
                # Decode only the installation configuration, and export only
                # the LDAP field allowlist. Never serialize passwords/secrets.
                text = resource.get('stringData', {}).get('SITEDEFAULT_CONF')
                if text is None and resource.get('data', {}).get('SITEDEFAULT_CONF'):
                    text = base64.b64decode(resource['data']['SITEDEFAULT_CONF']).decode()
                if not text:
                    continue
                settings = yaml.load(text, Loader=loader) or {}
                application = settings.get('config', {}).get('application', {})
                if not isinstance(application, dict):
                    continue
                connection = application.get('sas.identities.providers.ldap.connection', {})
                selected = {
                    'identity.ldap.host': connection.get('host'),
                    'identity.ldap.port': connection.get('port'),
                    'identity.ldap.bind_user_dn': connection.get('userDN'),
                    'identity.ldap.users_base_dn': application.get('sas.identities.providers.ldap.user', {}).get('baseDN'),
                    'identity.ldap.groups_base_dn': application.get('sas.identities.providers.ldap.group', {}).get('baseDN'),
                }
                url = connection.get('url', '')
                if url.startswith(('ldap://', 'ldaps://')):
                    selected['identity.ldap.protocol'] = 'LDAPS' if url.startswith('ldaps://') else 'LDAP'
                for key, value in selected.items():
                    if value is not None and str(value).strip():
                        item['facts'][key] = {'value': redact(str(value)),
                            'source': source + ' / ' + resource.get('metadata', {}).get('name', '') + ' / SITEDEFAULT_CONF',
                            'status': 'review', 'note': 'Deployment configuration; effective runtime setting was not verified.'}
            cadence_name = root + 'sas-bases/.orchestration/cadence.yaml'
            if cadence_name in names:
                cadence = yaml.load(archive.read(cadence_name), Loader=loader).get('spec', {})
                item['facts']['software.version'] = {'value': ' '.join(str(cadence[k]) for k in ('name', 'version', 'release') if k in cadence),
                                                     'source': Path(path).name + '!' + cadence_name, 'status': 'observed', 'note': ''}
            for name in [root + 'license.jwt', root + 'site-config/license/license.jwt'] + sorted(n for n in names if n.startswith(root) and n.endswith('_license.jwt')):
                if name in names:
                    item['license'] = license_facts(archive.read(name), Path(path).name + '!' + name)
                    item['facts'].update(item['license']['facts'])
                    break
            projects.append(item)
    return projects


def audit_url_text(text, source, context):
    """Inventory literal application-URL candidates without promoting examples to facts."""
    found = []
    for url in set(re.findall(r'https?://[^\s<>"\'\\]+', text)):
        url = url.rstrip('),;]}.')
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.username or parts.password or parts.query or parts.fragment:
            continue
        if not (parts.path.startswith('/SAS') or any(k in (parts.hostname or '').lower() for k in ('grafana', 'opensearch'))):
            continue
        found.append({'url': url, 'source': source, 'context': context,
                      'status': 'Candidate only; configuration examples and documentation require validation.'})
    return found


def audit_all_url_sources(folder, projects):
    """Read text members of every supplied archive; keep unowned candidates unverified."""
    from .archive import Archive
    extensions = {'.yaml', '.yml', '.json', '.html', '.htm', '.txt', '.md', '.conf', '.ini', '.sh', '.log'}
    candidates, scans = [], []
    def inspect(raw, name, context):
        scans.append(name)
        candidates.extend(audit_url_text(raw.decode(errors='replace'), name, context))
    for file in sorted(Path(folder).iterdir()):
        if not file.is_file():
            continue
        if file.suffix == '.zip':
            with ZipFile(file) as archive:
                for member in archive.infolist():
                    if Path(member.filename).suffix.lower() not in extensions or member.is_dir():
                        continue
                    if member.file_size > 100 * 1024 * 1024:
                        raise ValueError('URL audit member too large: ' + file.name + '!' + member.filename)
                    source = file.name + '!' + member.filename
                    owner = next((p['namespace'] for p in projects if source.startswith(p['source'])), 'Unverified source ownership')
                    inspect(archive.read(member), source, owner)
        elif file.suffix == '.tgz':
            archive = Archive(file)
            try:
                for name in archive.members:
                    if Path(name).suffix.lower() in extensions:
                        inspect(archive.read(name).encode(), file.name + '!' + name, 'Collected cluster; candidate namespace requires verification')
            finally:
                archive.close()
        elif file.suffix.lower() in extensions:
            inspect(file.read_bytes(), file.name, 'Verify against the source namespace/site')
    return {'scanned_text_members': scans, 'candidates': sorted(candidates, key=lambda c: (c['source'], c['url']))}

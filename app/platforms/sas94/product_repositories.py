"""Section 4.1.5: recorded product repositories, never template example values."""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath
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


def repository_path(value):
    """Accept a literal Linux location, never a diagnostic or an expression."""
    from .parsers import safe_value
    return (absolute(value) and value == value.strip() and safe_value(value) == value
            and not re.search(r'[\x00-\x1f\x7f`]|\$\(|\{\{|\}\}', value)
            and not re.search(r'\s[([](?:relative|absolute|runtime|unverified|configured)\b', value, re.I))


def relative_repository_path(value):
    """A literal relative path can be joined only after proving its base."""
    from .parsers import safe_value
    return (isinstance(value, str) and bool(value) and value == value.strip()
            and not value.startswith('/') and safe_value(value) == value
            and not re.search(r'[\x00-\x1f\x7f`$@{}\\]', value)
            and '..' not in PurePosixPath(value).parts)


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
                valid = repository_path(path)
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
    def __init__(self, resolver, *, required_properties=()):
        self.r = resolver
        self.scope = ConfigurationData(resolver)
        # The approved section is a location inventory. A caller implementing
        # an explicit mandatory-field contract can retain required gaps without
        # turning every installed product into a mandatory repository question.
        self.required_properties = frozenset(required_properties)
        if any(product_for(key) is None for key in self.required_properties):
            raise ValueError('Unknown mandatory repository property.')
        self.metadata_manifest_records = []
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
        self.backup_policies = self.backup_policy_records()
        self.records.extend(row for row in self.backup_policies if row.get('property') == 'BackupLocation')
        from .deployment_backup import local_vaults
        self.local_deployment_vaults = local_vaults(self)

    def backup_policy_records(self):
        """Bind current policy to an evidenced Metadata instance, not snapshots."""
        from .component_scope import identified_component, current_component_source
        from .parsers import safe_value
        components = [row for row in self.r.inventory.get('discovered_components', [])
                      if row.get('type') == 'metadata_server' and identified_component(row, self.scope.accepted)]
        records = []
        manifests = []
        source_catalog = {source['id']: source for source in self.r.bundle.get('sources', [])}
        for fact in self.r.facts:
            value = fact.get('value')
            path = fact.get('source', {}).get('path') or ''
            if (fact.get('key') != 'sas.metadata_backup' or not isinstance(value, dict)
                    or fact.get('status') not in self.scope.accepted
                    or fact.get('evidence_class') != 'file_configuration'):
                continue
            record_type = value.get('record_type')
            expected_name = ('/MetadataServerBackupManifest.xml' if record_type in
                             {'manifest_server', 'manifest_repository'} else
                             '/Backups/MetadataServerBackupConfiguration.xml')
            owners = [row for row in components
                      if self.scope.belongs(row.get('scope', {}).get('host'), fact.get('scope', {}).get('host'))
                      and current_component_source(row, path, self.scope.accepted)
                      and path == row['paths']['root'].rstrip('/') + expected_name]
            roots = {row['paths']['root'] for row in owners}
            if len(roots) != 1:
                continue
            literal = value.get('value')
            if not isinstance(literal, str) or not literal or safe_value(literal) != literal:
                continue
            record = {**fact, **value, 'product_id': 'metadatasrv',
                            'product': PRODUCTS['metadatasrv'], 'path': literal,
                            'component_id': next(iter(roots)),
                            'registered_host': fact.get('scope', {}).get('host'),
                            'directory_purpose': 'metadata_backup', 'configuration_source': 'metadata_backup_policy',
                            'component_sources': [row['source'] for row in owners],
                            'existence_verified': False, 'runtime_verified': False}
            (manifests if record_type in {'manifest_server', 'manifest_repository'} else records).append(record)
        self.metadata_manifest_records = manifests

        def source_capture(reference):
            source = source_catalog.get(reference.get('source_id')) or {}
            package = source.get('package') or {}
            if (not package.get('path') or not re.fullmatch(r'[0-9a-f]{64}', package.get('sha256') or '')
                    or not reference.get('collected_at')
                    or source.get('sha256') != reference.get('sha256')
                    or source.get('path') != reference.get('path')
                    or not re.fullmatch(r'[0-9a-f]{64}', reference.get('sha256') or '')):
                return None
            return (package['path'], package['sha256'], reference['collected_at'])

        def capture(row):
            identity = source_capture(row.get('source') or {})
            if identity is None or not any(source_capture(source) == identity
                                           for source in row.get('component_sources', [])):
                return None
            return (*identity, row.get('scope', {}).get('host'), row['component_id'])

        def one(rows, prop):
            matches = [row for row in rows if row.get('property') == prop]
            values = {row.get('path') for row in matches}
            return (next(iter(values)), matches) if len(values) == 1 else (None, matches)

        for record in records:
            if record.get('record_type') != 'policy' or record.get('property') != 'BackupLocation':
                continue
            literal = record['path']
            if not relative_repository_path(literal) or capture(record) is None:
                continue
            related = [row for row in records if row.get('record_type') == 'policy_server'
                       and capture(row) == capture(record)
                       and row.get('source', {}).get('source_id') == record.get('source', {}).get('source_id')]
            manifest = [row for row in manifests if row.get('record_type') == 'manifest_server'
                        and capture(row) == capture(record)]
            if len({row.get('source', {}).get('source_id') for row in manifest}) != 1:
                record['resolution_reason'] = 'No unique current manifest capture establishes the relative backup base.'
                continue
            policy_guid, policy_sources = one(related, 'GUID')
            manifest_guid, guid_sources = one(manifest, 'GUID')
            base, base_sources = one(manifest, 'Pathname')
            backup, backup_sources = one(manifest, 'BackupLocation')
            if (not policy_guid or policy_guid != manifest_guid or base != record['component_id']
                    or not repository_path(base) or backup != literal):
                record['resolution_reason'] = 'Current policy and manifest do not establish one matching instance, base and backup value.'
                continue
            resolved = str(PurePosixPath(base) / literal)
            if repository_path(resolved):
                record.update(path=resolved, literal_path=literal, base_directory=base,
                              resolution='current_metadata_manifest',
                              sources=[r['source'] for r in policy_sources + guid_sources + base_sources + backup_sources],
                              resolution_evidence=policy_sources + guid_sources + base_sources + backup_sources)
        return records

    def query_records(self):
        """Join the bounded collector projection; query host is not object host."""
        from .capture_scope import query_capture_scope
        sources = {source['id']: source for source in self.r.bundle.get('sources', [])}
        sets = defaultdict(list)
        for row in self.r.inventory.get('metadata_rows', []):
            if row.get('status') == 'confirmed':
                sets[query_capture_scope(row, sources)].append(row)
        result = []
        for (_, _, query_host, _), rows in sets.items():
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
            policy = all(row.get('configuration_source') == 'metadata_backup_policy' for row in observations)
            # A current MetadataServerBackupManifest records the effective
            # absolute destination.  Do not reinterpret the older relative
            # BackupLocation=Backups policy against the MetadataServer root
            # when that manifest value is present in the same captured scope.
            absolute_values = {r.get('path') for r in observations
                               if repository_path(r.get('path'))}
            if cls == 'metadatasrv' and absolute_values:
                observations = [r for r in observations
                                if not relative_repository_path(r.get('path'))]
            # Metadata backup properties commonly use the literal relative
            # directory ``Backups``.  Resolve it only against the exact
            # captured MetadataServer component root on the same host.
            if cls == 'metadatasrv' and component and absolute(component):
                relative_values = {r.get('path') for r in observations
                                   if relative_repository_path(r.get('path'))}
                if len(relative_values) == 1:
                    resolved = str(PurePosixPath(component) / next(iter(relative_values)))
                    observations = [dict(r, path=resolved, resolved_from_relative=True)
                                    for r in observations]
                    policy = False
            def valid(row):
                path = row.get('path')
                return repository_path(path) or (policy and relative_repository_path(path))
            values = {r.get('path') for r in observations if valid(r) and r.get('status') in self.scope.accepted}
            if len(values) == 1 and all(r.get('status') in self.scope.accepted and valid(r) for r in observations):
                record = _source_record(next(iter(values)), observations, derivation=
                    'Current Metadata backup policy; relative values are resolved only with a matching current manifest instance, base and backup value. No live test.'
                    if policy else 'Explicit product repository property; no live filesystem test.')
                if policy:
                    resolved = repository_path(record['value'])
                    record.update(highlight=not resolved, directory_resolved=resolved,
                                  location_scope='absolute' if resolved else 'relative_or_variable',
                                  existence_verified=False, runtime_verified=False)
                    if not resolved:
                        record['reason'] = 'Relative backup-policy value; its absolute destination has not been established.'
            else:
                record = missing('Conflicting or unavailable repository property values; collect this product property on the owning host.')
                if len(values) > 1:
                    record.update(status='conflict', candidates=sorted(values))
                record['sources'] = [r['source'] for r in observations]
            result.append({'product': PRODUCTS[cls] + (' (backup policy)' if policy else ''), 'product_id': cls, 'property': key,
                           'component_id': component, 'path': record, 'evidence': observations})
        # If an explicit absolute Metadata backup destination was collected,
        # suppress the separate relative policy row.  The relative policy is
        # not an additional repository and must not be resolved to the
        # MetadataServer configuration directory.
        metadata_absolute = (any(row.get('record_type') == 'manifest_server'
                                and row.get('property') == 'BackupLocation'
                                and repository_path(row.get('path'))
                                for row in self.metadata_manifest_records)
                           and any(row.get('product_id') == 'metadatasrv'
                                   and row.get('property') == 'iomsrv.metadatasrv.backup.dir'
                                   and repository_path(row.get('path', {}).get('value'))
                                   for row in result))
        if metadata_absolute:
            result = [row for row in result
                      if not (row.get('product_id') == 'metadatasrv'
                              and row.get('property') == 'BackupLocation')]
        confirmed_products = {row['product_id'] for row in result
                              if row['path'].get('value') and row['path'].get('status') in self.scope.accepted}
        result = [row for row in result if row['path'].get('value') or row['product_id'] not in confirmed_products]
        # Policy and selected Metadata properties are separate observations of
        # the backup destination. Contradictory absolute values stay explicit.
        backup = [row for row in result if row.get('product_id') == 'metadatasrv'
                  and row.get('property') in {'BackupLocation', 'iomsrv.metadatasrv.backup.dir'}]
        for policy_row in [row for row in backup if row.get('property') == 'BackupLocation']:
            root = policy_row.get('component_id') or ''
            related = [row for row in backup if row is policy_row or
                       (row.get('component_id') == root or all(
                           evidence.get('source', {}).get('path', '').startswith(root.rstrip('/') + '/')
                           for evidence in row['evidence']))]
            paths = {row['path'].get('value') for row in related if absolute(row['path'].get('value'))}
            if len(paths) > 1:
                for row in related:
                    row['path'].update(status='conflict', highlight=True, candidates=sorted(paths),
                                       reason='Current backup policy and Metadata properties disagree; neither value is selected as effective.')
        for vault in self.local_deployment_vaults:
            if self.scope.belongs(vault['host'],host):
                result.append({'product':'SAS Deployment Backup and Recovery Tool — Local Vault',
                    'product_id':'svrbakupevm_local','property':'backupserver.vault.dir',
                    'component_id':vault['configuration_file'],'path':dict(vault),
                    'evidence':[vault],'required':False})
        # Evidence of an installed product is not evidence of a repository path.
        expected = {p.get('product_id') for p in self.r.rows('products', host)
                    if p.get('status') in self.scope.accepted and p.get('product_id') in PRODUCTS}
        for cls in sorted(expected - {r['product_id'] for r in result}):
            result.append({'product': PRODUCTS[cls], 'product_id': cls, 'property': None,
                           'path': missing('Repository properties have not been collected for this installed product.'), 'evidence': []})
        for key in sorted(self.required_properties - {row.get('property') for row in result}):
            cls = product_for(key)
            result.append({'product': PRODUCTS[cls], 'product_id': cls, 'property': key,
                           'path': missing('The explicitly required repository property has not been established.'),
                           'evidence': []})
        if not result:
            result = [{'product': MISSING, 'property': None, 'path': missing('No host-scoped product repository evidence is available.'), 'evidence': []}]
        # Identical paths for one product need only one table row, retaining all sources.
        unique = {}
        for row in sorted(result, key=lambda r: (r['product'].casefold(), r['path'].get('value') or '', r.get('property') or '')):
            row['required'] = row.get('property') in self.required_properties
            signature = (row['product'], row['path'].get('value'), row['path']['status'])
            if signature in unique and row['path'].get('value'):
                unique[signature]['evidence'].extend(row['evidence'])
                unique[signature]['path']['sources'].extend(row['path'].get('sources', []))
                unique[signature]['required'] |= row['required']
            else:
                unique[signature if row['path'].get('value') else (*signature, len(unique))] = row
        rows = list(unique.values())
        from .report import scoped_answer_key
        field = 'servers[' + host + '].repositories.item.path'
        for row in rows:
            row['required'] = row.get('required', False) or row.get('property') in self.required_properties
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

    def report_rows(self, host):
        """Project the location inventory while retaining all findings in rows()."""
        from .product_names import normalize_product_row
        output = []
        unique = {}
        for original in self.rows(host):
            row = normalize_product_row(original)
            record = row['path']
            usable = (record.get('status') in self.scope.accepted
                      and repository_path(record.get('value')))
            if not usable:
                if not row.get('required'):
                    continue
                # Required unresolved fields use the established missing-value
                # presentation, never diagnostic prose or an unresolved path.
                record.update(value=None, highlight=True)
                output.append(row)
                continue
            if row.get('product_id') == 'metadatasrv':
                row['product'] = PRODUCTS['metadatasrv']
            normalized = str(PurePosixPath(record['value']))
            signature = (row.get('product_id') or row['product'], normalized)
            if signature in unique:
                target = unique[signature]
                target['required'] = target.get('required', False) or row.get('required', False)
                for field in ('evidence',):
                    target[field].extend(item for item in row.get(field, []) if item not in target[field])
                for audit in row.get('naming_audit', []):
                    if audit not in target.setdefault('naming_audit', []):
                        target['naming_audit'].append(audit)
                for field in ('sources', 'fact_ids'):
                    target['path'].setdefault(field, [])
                    target['path'][field].extend(item for item in record.get(field, [])
                                                 if item not in target['path'][field])
                target.setdefault('merged_answer_keys', [target.get('answer_key')]).append(row.get('answer_key'))
            else:
                record['value'] = normalized
                unique[signature] = row
                output.append(row)
        return sorted(output, key=lambda row: (row['product'].casefold(), row['path'].get('value') or ''))

    def mapping(self):
        hosts = []
        for h in self.r.hosts or [{'hostname': 'unidentified'}]:
            host = h.get('hostname') or h.get('fqdn'); rows = self.rows(host)
            displayed = self.report_rows(host)
            displayed_keys = {key for row in displayed for key in
                              [row.get('answer_key'), *row.get('merged_answer_keys', [])]}
            omitted = [{'row': row, 'reason': 'optional_unresolved_location'} for row in rows
                       if row.get('answer_key') not in displayed_keys]
            hosts.append({'host': host, 'rows': rows, 'report_rows': displayed, 'omitted_rows': omitted,
                          'path_statuses': dict(Counter(r['path']['status'] for r in rows)),
                          'status': 'recorded' if all(r['path'].get('value') and not r['path'].get('highlight') for r in rows) else 'partial'})
        return {'section_id': '4.1.5 SAS Product Repositories', 'language': 'en', 'hosts': hosts,
                'source_template_sha256': catalog()['source_template_sha256'],
                'unassigned_properties': [r for r in self.records if not any(self.assigned(r, h['host']) for h in hosts)],
                'metadata_backup_policy': self.backup_policies,
                'local_deployment_vaults': self.local_deployment_vaults,
                'metadata_manifest_records': self.metadata_manifest_records,
                'deployment': self.scope.topology,
                'limitations': ['Recorded directory properties do not prove filesystem existence, permissions, service health or exhaustive repository discovery.',
                                'A missing property is not evidence that no repositories were registered.',
                                'Raw Metadata TextStore content is not exported. Only allowlisted product repository directories are projected.',
                                'The Metadata backup directory is an owner-authorized addition to 4.1.5; it is not the active Metadata repository or the deployment shared vault.',
                                'Multi-Machine properties require an explicit owning host. The Metadata query server is not used as the object host.']}


EMPTY_REPOSITORIES = 'No confirmed repository locations for this machine.'


def render(model, host):
    from .report import NS, TAG
    data = catalog()
    nodes = [etree.fromstring(data[key].encode()) for key in ['intro_xml', 'blank_xml', 'table_xml']]
    table = nodes[-1]; prototype = table.findall('w:tr', NS)[1]; table.remove(prototype)
    rows = model.report_rows(host)
    if not rows:
        # Keep the chapter and its numbering without a header-only table.
        intro = nodes[0]
        replace_range(intro, 0, len(text_of(intro)), EMPTY_REPOSITORIES)
        return [intro], [354], []
    for row in rows:
        clone = deepcopy(prototype)
        for p in clone.findall('.//w:p', NS):
            location_cell = '{{path}}' in text_of(p)
            for match in reversed(list(TAG.finditer(text_of(p)))):
                value = row['product'] if match[1] == 'product' else row['path'].get('value') or MISSING
                replace_range(p, match.start(), match.end(), str(value).replace('{{', '{ {').replace('}}', '} }'))
            if location_cell and row['path'].get('highlight'):
                highlight_phrases(p, text_of(p))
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
                # Raw observations carry one source; normalized records such
                # as local deployment vaults retain a sources list instead.
                sources = ([e['source']] if e.get('source') else []) + list(e.get('sources') or [])
                for s in sources:
                    location = s.get('path') or s.get('source_id') or 'Source path not recorded'
                    prop = e.get('property') or row.get('property')
                    ref = (f"{location} — {s.get('locator')} — line {s.get('line')}; "
                           f"property {prop}; property line {e.get('property_line', 'see source reference')}; "
                           f"SHA-256 {s.get('sha256')}")
                    if s.get('source_id') and s.get('path'):
                        ref += '; source ID ' + str(s['source_id'])
                    if s.get('collected_at'):
                        ref += '; collected ' + str(s['collected_at'])
                    if ref not in refs:
                        refs.append(ref)
                if e.get('record_source') and e['record_source'] not in refs:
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
    hosts = model.r.chapter_hosts([text_of(body[i]) for i in positions])
    for i, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        from .installation_distribution import DistributionData
        display = DistributionData(model.r).hostname(name).get('value')
        if name != 'unidentified' and not any(h and '(' + h + '):' in text_of(body[i]) for h in [name, host.get('fqdn'), display]):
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
    from .word_integrity import write_docx
    write_docx(parts, output)
    return {'document': str(output.resolve()), 'page_mapping': model.mapping(),
            'validation': {'status': 'passed', 'replaced_body_ranges': [[a, b] for a, b, _ in patches],
                           'other_body_xml_byte_identical': True, 'other_zip_members_byte_identical': True,
                           'formatting': audits, 'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}

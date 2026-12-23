"""Original tier-specific configuration tables, selected by evidenced server scope."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .deployment import DeploymentData
from .engagement import missing
from .template import DEFAULT_TEMPLATE, load_contract

MISSING = 'To be confirmed'
POSTGRESQL_DATA_SERVER = 'postgresql_data_server'
# Declared roles establish intended scope. Conventional paths are visibly
# inferred until original-path evidence is supplied.
CORE = {'metadata': ['metadata_context'],
        'compute': ['application_context', 'sas_foundation', 'object_spawner',
                    'workspace_server', 'pooled_workspace_server', 'stored_process_server'],
        'middle-tier': ['remote_services', 'web_app_server', 'web_server', 'web_database']}


def catalog():
    value = json.loads((Path(__file__).with_name('assets') / 'key-configuration-standard.json').read_text())
    if value['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Key Configuration Files template identity changed.')
    return value


def absolute(value):
    return isinstance(value, str) and value.startswith('/') and not any(x in value for x in ('$', '@', '\n', '\r', '\x00')) and '..' not in PurePosixPath(value).parts


def postgresql_label(component):
    name = component.get('name') or (PurePosixPath(component['root']).name if component.get('root') else MISSING)
    return 'PostgreSQL Data Server: ' + name


class ConfigurationData:
    def __init__(self, resolver):
        from .report import ACCEPTED
        self.r = resolver
        self.accepted = ACCEPTED
        self.topology = DeploymentData(resolver).resolve('deployment.topology')

    def belongs(self, candidate, host):
        # Absence is not an alias. Besides preserving offline ownership, this
        # avoids scanning every fact for each unassigned component and field.
        if not candidate or not host:
            return False
        if self.r.same_host(candidate, host):
            return True
        aliases = [f for f in self.r.facts_by_key({'system.host_aliases'})
                   if f.get('evidence_class') in {'operator_assertion', 'manual_user'}
                   and f.get('status') in self.accepted and self.r.same_host(f.get('scope', {}).get('host'), host)
                   and isinstance(f.get('value'), list)]
        if any(str(candidate).casefold().rstrip('.') in {str(a).casefold().rstrip('.') for a in f['value']} for f in aliases):
            return True
        # A source bound to the local machine can record its SAS Metadata
        # hostknownby identity. Require complete Single Machine scope; a
        # virtual/cluster alias must not assign remote objects in Multi-Machine.
        # This is not a live DNS/alias test.
        if self.topology.get('value') != 'Single Machine Deployment' or len(self.r.hosts) != 1:
            return False
        return any(self.r.same_host(row.get('scope', {}).get('host'), host)
                   and row.get('status') in self.accepted
                   and str(row.get('host_known_by', '')).casefold().rstrip('.') == str(candidate).casefold().rstrip('.')
                   for row in self.r.inventory.get('local_metadata_configuration', []))

    def components(self, host):
        from .report import _source_record
        from .component_scope import identified_component, simulation_workspace_template_root, runtime_binding
        found = []
        def add(kind, root, record, name=None, selection='observed'):
            if kind == 'metadata_server':
                kind = 'metadata_context'
            if kind not in {s['kind'] for s in catalog()['specifications']} | {POSTGRESQL_DATA_SERVER}:
                return
            if any(c['kind'] == kind and c['root'] == root for c in found):
                return
            found.append({'kind': kind, 'root': root if absolute(root) else None,
                          'name': name, 'evidence': record, 'selection': selection})
        levels = {}
        def level(value, record):
            if absolute(value):
                levels.setdefault(value, []).append(record)
        for row in self.r.inventory.get('local_metadata_configuration', []):
            if row.get('status') in self.accepted and self.r.same_host(row.get('scope', {}).get('host'), host):
                level(row.get('level_root'), row)
                add('metadata_context', row.get('level_root'), row, selection='local_metadata_options')
        for row in self.r.inventory.get('discovered_components', []):
            if not self.belongs(row.get('scope', {}).get('host') or row.get('host'), host):
                continue
            if not identified_component(row, self.accepted):
                continue
            paths = row.get('paths') or {}
            level(paths.get('level'), row)
            root = paths.get('level') if row.get('type') == 'metadata_server' else paths.get('root')
            add(row.get('type'), root, row, row.get('name'))
            if (row.get('type') in {'workspace_server', 'pooled_workspace_server', 'stored_process_server', 'batch_server'}
                    and absolute(root) and paths.get('context') == str(PurePosixPath(root).parent)):
                add('application_context', paths['context'], row, selection='local_application_context')
        for row in self.r.inventory.get('metadata_configuration_components', []):
            if row.get('status') in self.accepted and self.belongs(row.get('registered_host'), host):
                add(row['kind'], None if row['kind'] == 'metadata_server' else row.get('configuration_root'), row, row.get('component_name'), 'recorded_metadata')
                root = row.get('configuration_root')
                if absolute(root) and PurePosixPath(root).name in {'WorkspaceServer','PooledWorkspaceServer','StoredProcessServer','BatchServer','ConnectServer'}:
                    add('application_context', str(PurePosixPath(root).parent), row, selection='recorded_metadata_command_parent')
        for row in self.r.rows('configuration', host):
            if row.get('key') == 'CATALINA_BASE' and row.get('status') in self.accepted and absolute(row.get('value')):
                source = row.get('source') or {}
                # A received-package fingerprint is not evidence that this
                # literal was read from its named configuration file.
                if (not re.fullmatch(r'[0-9a-f]{64}', source.get('sha256') or '')
                        or source.get('hash_basis') == 'collection_payload'):
                    continue
                boundaries = {simulation_workspace_template_root(path) for path in
                              (source.get('path') or '', row['value'])} - {None}
                if any(not any(self.belongs(c.get('scope', {}).get('host') or c.get('host'), host)
                               and identified_component(c, self.accepted)
                               and runtime_binding(c, within=boundary)
                               for c in self.r.inventory.get('discovered_components', []))
                       for boundary in boundaries):
                    continue
                add('web_app_server', row['value'], row, PurePosixPath(row['value']).name, 'literal_configuration')
                if '/Web/WebAppServer/' in row['value']:
                    level(row['value'].split('/Web/WebAppServer/')[0], row)
        for row in self.r.rows('products', host):
            if row.get('status') not in self.accepted or row.get('evidence_class') != 'installation_registry':
                continue
            if row.get('product_id') == 'base':
                add('sas_foundation', row.get('installation_path'), row, selection='installed_registry')
            if row.get('name') == 'DataFlux Data Management Server for SAS':
                add('dataflux_server', row.get('installation_path'), row, selection='installed_registry')
        # A selected tier is a collection scope. It does not prove that every
        # conventional component exists on the host. Components are added only
        # from local discovery, Metadata associations, literal configuration,
        # or installation registry evidence above.
        # A registered component without a root cannot duplicate a local instance.
        rooted = {c['kind'] for c in found if c['root']}
        found = [c for c in found if c['root'] or c['kind'] not in rooted]
        # Known topology roots permit a useful standard-path mapping, but do
        # not prove files exist. Multiple roots must not be arbitrarily merged.
        standard_roots = {'metadata_context': '', 'object_spawner': 'ObjectSpawner',
                          'web_server': 'Web/WebServer',
                          'remote_services': 'Web/Applications/RemoteServices',
                          'web_database': 'WebInfrastructurePlatformDataServer'}
        if len(levels) == 1:
            root, records = next(iter(levels.items()))
            for component in found:
                if component['root'] is None and component['kind'] in standard_roots:
                    suffix = standard_roots[component['kind']]
                    component['root'] = root.rstrip('/') + ('/' + suffix if suffix else '')
                    component['evidence'] = _source_record(component['root'], [*records, component['evidence']],
                        derivation='Observed configuration level plus standard component-relative directory; component directory existence not verified.')
                    component['selection'] = 'standard_root_from_recorded_level'
        # A configured instance replaces a generic expected slot of that kind.
        return [c for c in found if c['root'] is not None or not any(x['kind'] == c['kind'] and x['root'] is not None for x in found)]

    def source_component(self, path, host, components=None):
        """Bind a source to its closest evidenced local root, never a guessed tier."""
        if not absolute(path):
            return None
        candidates = [c for c in (self.components(host) if components is None else components)
                      if c.get('root') and path.startswith(c['root'].rstrip('/') + '/')
                      and c['selection'] != 'standard_root_from_recorded_level']
        if not candidates:
            return None
        longest = max(len(c['root']) for c in candidates)
        closest = [c for c in candidates if len(c['root']) == longest]
        return closest[0] if len(closest) == 1 else None

    def postgresql_files(self, component, host, components):
        """List parsed PostgreSQL source paths, with no conventional data/ suffix."""
        from .report import _source_record
        observations = []
        for category in ('configuration', 'authentication'):
            observations.extend(r for r in self.r.inventory.get(category, [])
                                if r.get('configuration_format', r.get('format')) in {'postgresql', 'pg_hba', 'pg_ident'})
        observations.extend(f for f in self.r.facts if f.get('key') == 'collection.file_parse'
                            and isinstance(f.get('value'), dict)
                            and f['value'].get('mode') in {'postgresql', 'pg_hba', 'pg_ident'})
        files = {}
        for row in observations:
            path = row.get('source', {}).get('path')
            if (row.get('status') in self.accepted and self.belongs(row.get('scope', {}).get('host'), host)
                    and self.source_component(path, host, components) == component):
                files.setdefault(path, []).append(row)
        rows = []
        for path, records in sorted(files.items()):
            evidence = _source_record(path, records, derivation=
                'Original PostgreSQL configuration source observed under this local instance; '
                'no standard relative filename or active database state is inferred.')
            evidence.update(path_basis='explicit_source_reference', active_configuration_verified=False)
            rows.append({'product': postgresql_label(component), 'path': evidence, 'component': component,
                         'required_file': PurePosixPath(path).name, 'origin_table': 455})
        if not rows:
            rows.append({'product': postgresql_label(component), 'path': missing(
                'No PostgreSQL configuration source has been collected for this instance; '
                'collect its actual configuration paths without assuming a data directory.'),
                'component': component, 'required_file': None, 'origin_table': 455})
        return rows

    def path(self, spec, component, host):
        from .report import _source_record
        if spec['kind'] == 'sas_foundation':
            from .general_summary import SummaryData
            record = SummaryData(self.r).resolve('sas_configuration_file', host)
            # An active server/NLS config cannot replace the Foundation file.
            root = component['root']
            if (record.get('status') in self.accepted and record.get('value')
                    and not record.get('highlight') and absolute(record['value'])
                    and (record['value'] == root.rstrip('/') + '/sasv9.cfg' if root else
                         re.search(r'/SASFoundation/[^/]+/sasv9[.]cfg$', record['value']))):
                return record
        root = component['root']
        candidate = root.rstrip('/') + '/' + spec['relative_file'] if root else None
        # A Tomcat runtime root under SASHome is not the SAS configuration
        # instance represented by this table.  Do not manufacture its
        # setenv.sh or conf entries from a generic CATALINA_BASE observation.
        # They remain reportable when an exact original-file reference is
        # collected below.
        if (candidate and component.get('kind') == 'web_app_server'
                and spec['relative_file'] in {'bin/setenv.sh', 'conf'}
                and re.search(r'/(?:SASWebApplicationServer/[^/]+/apache-tomcat-[^/]+|SASEnvironmentManager/[^/]+/hq-engine/tomcat-[^/]+)$', root)):
            candidate = None
        refs = []
        inventoried_files = []
        file_status_observations = []
        if candidate:
            # Content parsing and an inventoried file location are separate
            # claims. Empty usermods and unsupported syntax still have an
            # observed path/hash; do not demote that evidence to a guessed path.
            from .component_scope import (identified_component, metadata_snapshot_root,
                                          simulation_workspace_template_root, runtime_binding)
            for row in self.r.inventory.get('discovered_components', []):
                matching = [item for item in row.get('files', []) if item.get('path') == candidate]
                if not matching:
                    continue
                boundary = metadata_snapshot_root(candidate) or simulation_workspace_template_root(candidate)
                if (not self.belongs(row.get('scope', {}).get('host'), host)
                        or row.get('locality') != 'local'
                        or row.get('evidence_class') != 'component_discovery'
                        or (boundary and not runtime_binding(row, within=boundary))):
                    continue
                for item in matching:
                    if item.get('lifecycle') == 'runtime' and item.get('status') in {
                            'missing', 'not_found', 'inaccessible', 'failed', 'error'}:
                        file_status_observations.append({
                            'path': candidate, 'status': item['status'], 'reason': item.get('reason'),
                            'inventory_source': row['source'], 'inventory_fact_id': row.get('fact_id')})
                    if (item.get('path') != candidate or item.get('kind') != 'file'
                            or item.get('lifecycle') != 'runtime'
                            or item.get('status') in {'missing', 'not_found', 'inaccessible', 'failed', 'error'}
                            or not re.fullmatch(r'[0-9a-f]{64}', item.get('sha256') or '')):
                        continue
                    item_source = item.get('source') or {}
                    # The container's application-context identity may be a
                    # candidate while this exact file was independently read
                    # and hashed. Component identification and path existence
                    # are different claims. Accept that observation only with
                    # its literal original path, matching hash and byte count.
                    direct_observation = (
                        (item_source.get('path') or item_source.get('file')) == candidate
                        and item_source.get('sha256') == item['sha256']
                        and item_source.get('hash_basis') != 'collection_payload'
                        and isinstance(item.get('bytes'), int) and not isinstance(item.get('bytes'), bool)
                        and item['bytes'] >= 0
                        and item.get('status') not in {'missing', 'not_found', 'inaccessible', 'failed', 'error'})
                    if not identified_component(row, self.accepted) and not direct_observation:
                        continue
                    # The nested inventory observes these bytes but does not
                    # register a separately parsed source in the input manifest.
                    # Cite the attributed component fact; retain its exact file
                    # observation separately rather than manufacturing a source.
                    refs.append({'status': 'confirmed', 'evidence_class': 'filesystem_inventory',
                                 'source': row['source'], 'fact_id': row.get('fact_id')})
                    inventoried_files.append({'file': item, 'inventory_source': row['source'],
                                             'inventory_fact_id': row.get('fact_id'),
                                             'content_parse_status': item.get('status'),
                                             'component_identification_status': row.get('identification_status'),
                                             'existence_verified': True,
                                             'runtime_verified': False})
            for row in self.r.inventory.get('configuration_file_references', []):
                if row.get('status') not in self.accepted:
                    continue
                if isinstance(row.get('scope', {}), dict) and row.get('path') != candidate:
                    continue
                if self.belongs(row.get('scope', {}).get('host'), host) and row.get('path') == candidate:
                    refs.append(row)
            for fact in self.r.facts:
                source = fact.get('source', {})
                source_path = source.get('path', '') if isinstance(source, dict) else None
                # Most observations have no relation to this file. Reject
                # those paths before resolving host aliases, which can scan
                # the full fact set. Retain the old evaluation order for
                # malformed source/scope records rather than masking errors.
                if isinstance(source_path, str) and isinstance(fact.get('scope', {}), dict):
                    value = fact.get('value')
                    matches = (source_path == candidate
                               or (spec['relative_file'] == 'conf' and source_path.startswith(candidate + '/'))
                               or (isinstance(value, str) and value == candidate
                                   and str(fact.get('key', '')).startswith(('configuration.', 'sas.paths.')))
                               or (isinstance(value, dict) and value.get('path') == candidate
                                   and str(fact.get('key', '')).startswith('inventory.')))
                    if not matches:
                        continue
                if not self.belongs(fact.get('scope', {}).get('host'), host) or fact.get('status') not in self.accepted:
                    continue
                source = fact.get('source', {}); source_path = source.get('path', '')
                # Actual collected source paths and explicit configuration
                # references are evidence. Workstation staging names are not.
                value = fact.get('value')
                if source_path == candidate or (spec['relative_file'] == 'conf' and source_path.startswith(candidate + '/')):
                    refs.append(fact)
                elif (isinstance(value, str) and value == candidate
                      and str(fact.get('key', '')).startswith(('configuration.', 'sas.paths.'))):
                    refs.append(fact)
                elif isinstance(value, dict) and value.get('path') == candidate and str(fact.get('key','')).startswith('inventory.'):
                    refs.append(fact)
        if refs:
            record = _source_record(candidate, refs, derivation='Recorded source path or explicit configuration reference for this component; not an operational test.')
            record['path_basis'] = 'explicit_source_reference'
            record['existence_status'] = 'configured_location_unverified'
            if inventoried_files:
                record['file_inventory_evidence'] = inventoried_files
                record.update(path_basis='observed_file_inventory', existence_verified=True,
                              existence_status='observed_existing', content_verified=False, runtime_verified=False)
            if file_status_observations:
                record['file_status_observations'] = file_status_observations
            return record
        if candidate:
            record = _source_record(candidate, component['evidence'], derivation='Recorded component/configuration root plus the standard relative filename specified for this template field; original file existence and actual location still require inventory verification.')
            if record.get('value'):
                record.update(status='inferred', highlight=True, path_basis='standard_path_from_evidenced_root',
                              existence_verified=False, expected_file=spec['relative_file'],
                              existence_status=('missing' if any(x['status'] in {'missing', 'not_found'} for x in file_status_observations)
                                                else 'inaccessible' if any(x['status']=='inaccessible' for x in file_status_observations)
                                                else 'unverified'),
                              file_status_observations=file_status_observations,
                              candidate_path_for_collection=candidate,
                              collection_action='Verify and inventory this original file/folder on ' + host + ': ' + candidate)
                return record
        record = missing('The source installation path for this required file/folder has not been collected or confirmed.')
        record.update(expected_file=spec['relative_file'], candidate_path_for_collection=candidate,
                      collection_action='Collect the original path and file inventory for ' + spec['relative_file'] + ' on ' + host + '; retain host, path, hash and read status. A renamed offline copy alone does not establish its installed path.')
        return record

    def selected_files(self, host):
        """Supplement template slots only from current, captured original files."""
        from .custom_configuration import source_selection
        from .report import _source_record
        components = [row for row in self.r.inventory.get('discovered_components', [])
                      if self.belongs(row.get('scope',{}).get('host'),host)]
        files = {}
        for fact in self.r.facts_by_key({'inventory.collection_files'}):
            item = fact.get('value') or {}
            if (not isinstance(item,dict) or fact.get('status') not in self.accepted
                    or not self.belongs(fact.get('scope',{}).get('host'),host)
                    or item.get('content_status') not in {'original','sanitized'} or item.get('status')!='completed'
                    or not absolute(item.get('path')) or not item.get('sha256')):
                continue
            digest = (item.get('sanitized_content') or {}).get('sha256') if item['content_status']=='sanitized' else item['sha256']
            if digest:
                files[item['path'],digest] = fact
        labels = {'sasauth':'SAS Authentication (PAM)','sasauth.conf':'SAS Authentication',
                  'sasenv_local':'SAS Foundation','sasv9_local.cfg':'SAS Foundation',
                  'level_env_usermods.sh':'SAS Configuration Level'}
        for category in ('configuration_instructions','configuration','authentication_configuration',
                         'configuration_expressions','jvm_options'):
            for row in self.r.inventory.get(category,[]):
                ref=row.get('source') or {}
                path=ref.get('path')
                inventory=files.get((path,ref.get('sha256')))
                if not inventory or row.get('status') not in self.accepted or not self.belongs(row.get('scope',{}).get('host'),host):
                    continue
                name=PurePosixPath(path).name
                if name not in labels and category!='configuration_instructions' and not (
                        name=='setenv.sh' and '/Web/WebAppServer/' in path or name.endswith(('_usermods.cfg','_usermods.sas','_usermods.sh'))):
                    continue
                if not source_selection([path],components,self.accepted)['included_in_current_configuration']:
                    continue
                label=labels.get(name)
                if not label:
                    parent=PurePosixPath(path).parent
                    label = ('SAS Web Application Server '+parent.parent.name if name=='setenv.sh'
                             else 'SAS '+re.sub(r'(?<=[a-z])(?=[A-Z])',' ',parent.name))
                yield label,_source_record(path,[row,inventory],derivation='Host and digest match the captured configuration payload.')

    def groups(self, host):
        data = catalog(); groups = {}; seen = set()
        components = self.components(host)
        web_numbers = Counter()
        for component in components:
            name = component['name'] or (PurePosixPath(component['root']).name if component['root'] else '')
            match = re.fullmatch(r'SASServer(\d+)_(\d+)', name)
            if component['kind'] == 'web_app_server' and match:
                web_numbers[int(match[1])] += 1
        for component in components:
            if component['kind'] == POSTGRESQL_DATA_SERVER:
                groups.setdefault('Additional Configuration files', []).extend(
                    self.postgresql_files(component, host, components))
                continue
            for spec in data['specifications']:
                if spec['kind'] != component['kind']:
                    continue
                product = spec['product']
                if '{{instance}}' in product:
                    name = component['name'] or (PurePosixPath(component['root']).name if component['root'] else None)
                    match = re.fullmatch(r'SASServer(\d+)_(\d+)', name or '')
                    instance = match[1].zfill(2) if match else name
                    if match and (web_numbers[int(match[1])] > 1 or match[2] != '1'):
                        instance += '_' + match[2]
                    product = product.replace('{{instance}}', instance or MISSING)
                path = self.path(spec, component, host)
                if component.get('kind') == 'sas_foundation' and path.get('status') == 'inferred':
                    continue
                # Required rows with no captured original path are omitted.
                # A missing file/folder is not a component row and must not
                # appear as a yellow To be confirmed placeholder.
                if (component.get('kind') == 'web_app_server'
                        and not path.get('value')
                        and spec['relative_file'] in {'bin/setenv.sh', 'conf'}):
                    continue
                signature = (product, path.get('value') or component['root'], spec['relative_file'])
                if signature in seen:
                    continue
                seen.add(signature)
                groups.setdefault(spec['group'], []).append({'product': product, 'path': path, 'component': component,
                                                              'required_file': spec['relative_file'], 'origin_table': spec['origin_table']})
        paths={row['path'].get('value') for rows in groups.values() for row in rows}
        for product,record in self.selected_files(host):
            if record.get('value') in paths or not record.get('value'):
                continue
            paths.add(record['value'])
            groups.setdefault('Additional Configuration files',[]).append({
                'product':product,'path':record,'component':None,
                'required_file':record['value'],'origin_table':455})
        if not groups:
            groups['Additional Configuration files'] = [{'product': MISSING, 'path': missing('No local component specification can be selected from the supplied evidence.'),
                'required_file': None, 'component': None, 'origin_table': 455}]
        for rows in groups.values():
            rows.sort(key=lambda r: (r['product'].casefold(), r['path'].get('value') or r['required_file'] or ''))
        from .report import scoped_answer_key
        field = 'servers[' + host + '].configuration_files.item.path'
        for group, rows in groups.items():
            for index, row in enumerate(rows):
                component = row.get('component') or {}
                identity = [host,group,row['product'],row.get('required_file'),component.get('kind'),component.get('root'),component.get('name')]
                row['answer_key'] = scoped_answer_key(field, identity)
                old_key = field + '@row:' + hashlib.sha256((host+group+str(index)).encode()).hexdigest()[:20]
                row['path'] = self.r.manual_record(row['answer_key'], row['path'], field=field, aliases=(old_key,))
        from .web_editing import appended_rows
        extra = appended_rows(self.r,'configuration',host)
        if extra:
            group = 'Additional Configuration files'
            # An empty prototype is replaced by explicit rows, never interpreted
            # as a source-observed configuration component.
            if groups.get(group) and len(groups[group]) == 1 and groups[group][0]['product'] == MISSING:
                groups[group] = []
            for row in extra:
                product,path = row['cells']['product'],row['cells']['path']
                groups.setdefault(group,[]).append({'product':product.get('value') or MISSING,'product_record':product,
                    'path':path,'answer_key':path['answer_key'],'component':None,'required_file':None,'origin_table':455})
        from .product_names import normalize_product_row, instance_key
        return [(name, sorted([normalize_product_row(row) for row in groups[name]],
                               key=lambda item: instance_key(item['product'])))
                for name in data['group_order'] if name in groups]

    def mapping(self):
        supported = {s['kind'] for s in catalog()['specifications']} | {'metadata_server', POSTGRESQL_DATA_SERVER}
        unassigned = [row for row in self.r.inventory.get('metadata_configuration_components', [])
                      if not any(self.belongs(row.get('registered_host'), h.get('hostname') or h.get('fqdn'))
                                 for h in self.r.hosts)]
        hosts = []
        for h in self.r.hosts or [{'hostname': 'unidentified'}]:
            host = h.get('hostname') or h.get('fqdn'); groups = self.groups(host)
            counts = dict(Counter(row['path']['status'] for _, rows in groups for row in rows))
            unmapped = [row for row in self.r.inventory.get('discovered_components', [])
                        if self.belongs(row.get('scope', {}).get('host') or row.get('host'), host)
                        and row.get('locality') in {'local', None} and row.get('type') not in supported]
            hosts.append({'host': host, 'groups': [{'name': name, 'rows': rows} for name, rows in groups],
                          'components_without_original_file_specification': unmapped,
                          'path_statuses': counts, 'status': 'partial' if unassigned or unmapped or not self.topology.get('value') or any(row['path'].get('value') is None or row['path'].get('highlight') for _, rows in groups for row in rows) else 'recorded'})
        return {'section_id': '4.1.4 Key Configuration Files', 'language': 'en', 'deployment': self.topology,
                'hosts': hosts, 'source_template_sha256': catalog()['source_template_sha256'],
                'metadata_components_not_assigned_to_supplied_hosts': unassigned,
                'rule': 'Select original tier specifications per host. Consolidate applicable groups for All-in-One. Explicit paths are sourced; standard paths derived from evidenced roots are yellow and inferred. Unknown roots remain To be confirmed. Observed PostgreSQL instances add their own labels and source paths under Additional Configuration files without changing the original template catalogue, headings, prose or table formatting.',
                'limitations': ['Metadata configuration is recorded intent, not a filesystem/readability test.',
                                'PostgreSQL data server rows reuse the Additional Configuration files table with observed instance source paths; they do not add specifications to the original template catalogue.',
                                'SASHome, a configuration root or a renamed file do not prove the original location of every expected configuration file.',
                                'Declarations establish intended core tiers; optional CONNECT and DataFlux specifications require component evidence.',
                                'Unassigned Metadata objects remain in the inventory; they do not establish local installation. Components without an original file specification require review outside the Word report.']}


def render(model, host):
    from .report import NS, TAG
    data = catalog(); nodes = [etree.fromstring(data['intro_xml'].encode())]; origins = [350]; entries = []
    for group, rows in model.groups(host):
        definition = data['groups'][group]
        nodes.append(etree.fromstring(definition['heading_xml'].encode())); origins.append(definition['heading_origin'])
        table = etree.fromstring(data['table_xml'].encode()); prototype = table.findall('w:tr', NS)[1]; table.remove(prototype)
        for number, row in enumerate(rows):
            clone = deepcopy(prototype)
            for p in clone.findall('.//w:p', NS):
                for match in reversed(list(TAG.finditer(text_of(p)))):
                    value = row['product'] if match[1] == 'product' else row['path'].get('value') or MISSING
                    replace_range(p, match.start(), match.end(), str(value).replace('{{','{ {').replace('}}','} }'))
                highlight_phrases(p, MISSING)
                if row['path'].get('highlight') and row['path'].get('value'):
                    highlight_phrases(p, str(row['path']['value']))
            table.append(clone)
            entries.append({'group': group, 'row': number, **row})
        nodes.append(table); origins.append(definition['table_origin'])
    for node in nodes:
        for mark in node.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS):
            mark.getparent().remove(mark)
    return nodes, origins, entries


def mapping_markdown(mapping):
    """English, per-field audit alongside the Word, including collection actions."""
    def cell(value):
        return str(value or '').replace('|', '\\|').replace('\n', '<br>')
    lines = ['# 4.1.4 Key Configuration Files — mapping', '',
             'Confirmed means an explicit source reference, not a live filesystem test. '
             'Provided means an attributed operator answer. Inferred paths combine an evidenced root '
             'with the standard relative filename and remain yellow in Word. Unknown roots remain To be confirmed.', '',
             'Only section 4.1.4 is revised. Original prose and table design are retained; observed PostgreSQL '
             'instances use their own labels and source paths in Additional Configuration files.', '']
    for host in mapping['hosts']:
        lines += ['## ' + host['host'], '', 'Path statuses: ' + str(host['path_statuses']) + '.', '',
                  '| Group / product | Required file/folder | Mapped path | Status | Source / locator |',
                  '|---|---|---|---|---|']
        for group in host['groups']:
            for row in group['rows']:
                record = row['path']
                sources = ['{} — {}{}'.format(s.get('path', s.get('source_id', '')),
                           s.get('locator', ''), ('; line ' + str(s['line'])) if s.get('line') else '')
                           for s in record.get('sources', [])]
                # Component mappings retain more specific Metadata field coordinates.
                evidence = (row.get('component') or {}).get('evidence', {})
                for field, s in evidence.get('field_sources', {}).items():
                    sources.append('{}: {} — {}'.format(field, s.get('path', ''), s.get('locator', '')))
                lines.append('| ' + ' | '.join(map(cell, [group['name'] + ' / ' + row['product'],
                             row['required_file'], record.get('value') or MISSING, record['status'],
                             '\n'.join(sources)])) + ' |')
        lines += ['', '### Remaining collection checks', '']
        for group in host['groups']:
            for row in group['rows']:
                record = row['path']
                if record.get('collection_action'):
                    lines.append('- ' + row['product'] + ' / ' + str(row['required_file']) + ': ' + record['collection_action'])
    lines += ['', 'Run the portable collector on each actual host with the real SASHome and all configuration roots. '
              'Retain the complete package and its original-path inventory, read states and hashes. '
              'A conventional path becomes confirmed only when a matching source reference or inventory supports it. '
              'No source script is executed by this report parser.', '',
              'The JSON mapping additionally retains component evidence, transformations and unassigned/unknown components. '
              'A populated path is not a claim that the corresponding service is running.', '']
    return '\n'.join(lines)


def revise_configuration(bundle, base_docx, output_docx):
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
        parts = {n:z.read(n) for n in z.namelist()}
    for name, digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('Original formatting resource differs: ' + name)
    before = parts['word/document.xml']; body = list(etree.fromstring(before).find('w:body', NS))
    start = next(i for i,n in enumerate(body) if text_of(n).strip() == 'Configuration Details')
    positions = [i for i in range(start+1,len(body)) if text_of(body[i]).startswith('Key Configuration Files (')]
    model = ConfigurationData(Resolver(bundle, {})); hosts = model.r.hosts or [{'hostname':'unidentified'}]
    if len(positions) != len(hosts):
        raise ValueError('Configuration sections do not match the supplied hosts.')
    patches = []; audits = []
    hosts = model.r.chapter_hosts([text_of(body[i]) for i in positions])
    for i, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        if name != 'unidentified' and not any(h and '('+h+'):' in text_of(body[i]) for h in [name,host.get('fqdn')]):
            raise ValueError('Configuration heading does not identify the expected host.')
        end = next(j for j in range(i+1,len(body)) if text_of(body[j]).startswith('SAS Product Repositories ('))
        nodes, origins, _ = render(model, name)
        prototypes = [etree.fromstring(catalog()['intro_xml'].encode()), etree.fromstring(catalog()['table_xml'].encode()),
                      *[etree.fromstring(g['heading_xml'].encode()) for g in catalog()['groups'].values()]]
        audits.append(_format_audit(prototypes,nodes))
        patches.append((i+1,end,nodes))
    spans = body_child_spans(before); final = before
    for start,end,nodes in reversed(patches):
        a=spans[start][0]; b=spans[end-1][1]
        final=final[:a]+b''.join(etree.tostring(n,encoding='UTF-8') for n in nodes)+final[b:]
    etree.fromstring(final); afterspans=body_child_spans(final)
    excluded={i for start,end,_ in patches for i in range(start,end)}
    expected=[before[a:b] for i,(a,b) in enumerate(spans) if i not in excluded]
    newexcluded=set();shift=0
    for start,end,nodes in patches:
        newexcluded.update(range(start+shift,start+shift+len(nodes)));shift+=len(nodes)-(end-start)
    actual=[final[a:b] for i,(a,b) in enumerate(afterspans) if i not in newexcluded]
    if expected != actual:
        raise ValueError('Content outside Key Configuration Files changed.')
    parts['word/document.xml']=final; output.parent.mkdir(parents=True,exist_ok=True)
    from .word_integrity import write_docx
    write_docx(parts, output)
    return {'document':str(output.resolve()),'page_mapping':model.mapping(),
            'validation':{'status':'passed','replaced_body_ranges':[[a,b] for a,b,_ in patches],
                          'other_body_xml_byte_identical':True,'other_zip_members_byte_identical':True,'formatting':audits,
                          'base_document_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                          'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}}

"""4.1.6: recorded log destinations; never use template example filenames."""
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
from .key_configuration import ConfigurationData, POSTGRESQL_DATA_SERVER, postgresql_label
from .product_repositories import RepositoryData
from .template import DEFAULT_TEMPLATE, load_contract

MISSING = 'To be confirmed'
WEB_APPLICATION_LOG_PROPERTY = 'config.lev.web.appserver.logs.dir'
# Property ownership, not guessed client directories or application versions.
OWNERS = {
    'jps': ('SoftwareComponent', 'SAS Foundation Services', [
        'services.rmi.console.log.file.name', 'services.rmi.log.file.name', 'services.rmi.wrapper.log.file.name']),
    'txainfretsrv': ('SoftwareComponent', 'SAS Information Retrieval Studio for SAS', ['txainfretsrv.log.dir']),
    'webinfpltfm': ('SoftwareComponent', 'SAS Web Infrastructure Platform', [
        'webinfpltfm.jes.persistence.log.dir', 'iomsrv.httpserver.logs.dir']),
    '0217e202-b560-11db-ad91-001083ff6836': ('LogicalServer', 'SAS Metadata Server Configuration', [
        'iomsrv.metadatasrv.journal.log.file', 'iomsrv.metadatasrv.log.file.name', 'iomsrv.metadatasrv.console.log.file.name']),
    'iom spawner': ('ServerComponent', 'SAS Object Spawner', [
        'spawner.objectspawnr.log.file.name', 'spawner.objectspawnr.console.log.file.name']),
    'sasinfrastructuredata': ('ServerComponent', 'SAS Web Infrastructure Platform Data Server Configuration', [
        'iomsrv.webinfdsvrc.log.file.name', 'iomsrv.webinfdsvrc.console.log.file.name']),
    'b379c9c1-89e0-4e72-ba43-6a416899b5dd': ('LogicalServer', 'Operating System Services Scheduling Server', ['iomsrv.ossrvsched.log.file.name']),
    '620963ee-32bf-4128-bf5f-4b0df8ff90eb': ('LogicalServer', 'SAS Pooled Workspace Server', ['iomsrv.workspacpool.log.file.name']),
    '15931e31-667f-11d5-8804-00c04f35ac8c': ('LogicalServer', 'SAS Stored Process Server', ['iomsrv.storprocsrv.log.file.name']),
    '440196d4-90f0-11d0-9f41-00a024bb830c': ('LogicalServer', 'SAS Workspace Server', ['iomsrv.workspacesrv.log.file.name']),
    'e20e54b3-e5f4-47ed-b21d-03109bf9a4b8': ('ServerComponent', 'SAS DATA Step Batch Server', ['LogDir']),
}
KINDS = {'metadata_context': 'SAS Metadata Server Configuration', 'metadata_server': 'SAS Metadata Server Configuration',
         'object_spawner': 'SAS Object Spawner', 'workspace_server': 'SAS Workspace Server',
         'pooled_workspace_server': 'SAS Pooled Workspace Server', 'stored_process_server': 'SAS Stored Process Server',
         'batch_server': 'SAS DATA Step Batch Server', 'remote_services': 'SAS Foundation Services',
         'web_app_server': 'SAS Web Application Server', 'web_server': 'SAS Web Server Configuration',
         'web_database': 'SAS Web Infrastructure Platform Data Server Configuration',
         'scheduling_server': 'Operating System Services Scheduling Server',
         'information_retrieval_studio': 'SAS Information Retrieval Studio for SAS'}


def property_owner(key):
    return next((c for c, (_, _, keys) in OWNERS.items() if key in keys), None)


def valid_location(value):
    from .parsers import safe_value
    # Patterns are data, never shell expressions. Preserve SAS rotation tokens.
    return (isinstance(value, str) and bool(value) and len(value) < 4096 and safe_value(value) is not None
            and not re.search(r'[\x00-\x1f\x7f`]|\$\(', value)
            and '..' not in value.split('/'))


def absolute_location(value):
    return valid_location(value) and value.startswith('/') and not re.search(r'\$(?!\{HOSTNAME\})|@', value)


def parse_log_path_inventory(raw, out):
    """Project literal inventory paths with coordinates; never infer live state.

    The caller must bind the inventory to its actual host/environment. This
    explicitly invoked projection does not treat arbitrary text as an inventory.
    """
    from .parsers import decode_text
    from .key_configuration import absolute
    text, _ = decode_text(raw)
    seen = set()
    for line, value in enumerate(text.splitlines(), 1):
        value = value.strip().rstrip('/')
        if not absolute(value) or not valid_location(value) or '/.git/' in value or value in seen:
            continue
        if value.rsplit('/', 1)[-1] in {'Logs', 'logs'}:
            seen.add(value)
            out.record('configuration_file_references', {
                'path': value, 'directory': True, 'listed_log_directory': True,
                'existence_verified': False}, line=line, locator='Literal path inventory entry',
                evidence_class='filesystem_inventory')
        match = re.fullmatch(r'(.*/Web/WebAppServer/([^/]+)/sas_webapps/([^/]+\.war))(?:/.*)?', value)
        if match and match[1] not in seen:
            seen.add(match[1])
            out.record('web_application_inventory', {
                'application': match[3], 'instance': match[2], 'application_root': match[1],
                'listed_path': value, 'running_verified': False},
                line=line, locator='WAR path under a local Web application instance',
                evidence_class='filesystem_inventory')


def parse_metadata_logs(objects, out):
    """Keep only selected Note/Property fields and explicit ownership evidence."""
    from .parsers import properties, xml_ref
    defs = defaultdict(list)
    for n in objects.iter():
        if n.get('Id'):
            defs[(n.tag, n.get('Id'))].append(n)
    deployments = []
    for o in objects.findall('SoftwareComponent'):
        if o.get('ClassIdentifier') == 'levdirroot':
            for note in o.findall('./Notes/TextStore'):
                props, _, _ = properties((note.get('StoredText') or '').encode())
                deployments.extend({'host': p['value'], 'source': out.reference(**xml_ref(note, 'StoredText')),
                                    'property_line': p['line']} for p in props
                                   if p['key'] == 'os.localhost.fqdn.host.name' and p.get('value'))
    for o in objects:
        cls = (o.get('ClassIdentifier') or '').casefold()
        if cls not in OWNERS or OWNERS[cls][0] != o.tag:
            continue
        associated = [o]
        for ref in o.findall('./UsingComponents/ServerComponent') if o.tag == 'LogicalServer' else []:
            associated.extend(defs[('ServerComponent', ref.get('Id'))])
        machines = [m for n in associated for ref in n.findall('./AssociatedMachine/Machine')
                    for m in defs[('Machine', ref.get('Id'))]]
        endpoints = {c.get('HostName') for n in associated for ref in n.findall('./SourceConnections/TCPIPConnection')
                     for c in defs[('TCPIPConnection', ref.get('Id'))] if c.get('HostName')}
        hostrefs = [(m, a) for m in machines for a in ('DNSName', 'HostName') if m.get(a)]
        if not hostrefs:
            hostrefs = [(m, 'Name') for m in machines if m.get('Name') in endpoints]
        names = {m.get(a) for m, a in hostrefs}
        fields = []
        for note in o.findall('./Notes/TextStore'):
            props, warnings, _ = properties((note.get('StoredText') or '').encode())
            if warnings:
                out.event('log_property_parse_limits', object_id=o.get('Id'), count=len(warnings))
            fields.extend((p['key'], p['value'], note, 'StoredText', p['line']) for p in props if p['key'] in OWNERS[cls][2])
        fields.extend((p.get('PropertyName'), p.get('DefaultValue'), p, 'DefaultValue', None)
                      for p in o.findall('./Properties/Property') if p.get('PropertyName') in OWNERS[cls][2])
        for key, value, node, attr, number in fields:
            out.record('log_locations', {'product': OWNERS[cls][1], 'property': key,
                'path': value if valid_location(value) else None, 'component_id': o.get('Id'),
                'component_type': o.tag, 'component_name': o.get('Name'), 'property_line': number,
                'registered_host': next(iter(names)) if len(names) == 1 else None,
                'ambiguous_host_association': len(names) > 1, 'deployment_hosts': deployments,
                'host_association_sources': [out.reference(**xml_ref(m, a)) for m, a in hostrefs],
                'existence_verified': False}, host=None, evidence_class='configured_metadata',
                status='confirmed' if valid_location(value) else 'not_found', **xml_ref(node, attr))


def catalog():
    result = json.loads(Path(__file__).with_name('assets').joinpath('log-locations-standard.json').read_text())
    if result['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Log table template identity changed.')
    return result


class LogData:
    def __init__(self, resolver):
        self.r = resolver
        self.scope = ConfigurationData(resolver)
        self.ownership = RepositoryData(resolver)
        self.records = list(resolver.inventory.get('log_locations', []))
        for row in resolver.inventory.get('configuration', []):
            cls = property_owner(row.get('key'))
            local_key = str(row.get('key') or '').casefold() in {
                'log', 'logdir', 'errorlog', 'customlog', 'wrapper.logfile', 'log_directory', 'log_filename'}
            if (cls or local_key) and row.get('status') in self.scope.accepted:
                self.records.append({**row, 'product': OWNERS[cls][1] if cls else None, 'property': row['key'], 'path': row.get('value'),
                                     'registered_host': row.get('scope', {}).get('host')})
        # Older packages already contain log appender destinations as facts.
        for fact in resolver.facts:
            if fact.get('key') == 'sas.log_locations':
                v = fact.get('value')
                self.records.append({**fact, **(v if isinstance(v, dict) else {'path': v}),
                                     'registered_host': fact.get('scope', {}).get('host')})
        self.records.extend(self.query_records())

    def query_records(self):
        groups = defaultdict(list)
        for row in self.r.inventory.get('metadata_rows', []):
            if row.get('status') == 'confirmed':
                groups[(row['scope']['source_group'], row.get('host'))].append(row)
        records = []
        for (_, query_host), rows in groups.items():
            attrs = defaultdict(list)
            for row in rows:
                if row.get('record_status') == 'ok' and str(row.get('return_code')) in {'0','0.0'}:
                    attrs[(row.get('uri'), row.get('attribute'))].append(row)
            def one(uri, key):
                values = {r.get('value') for r in attrs[(uri, key)]}
                return next(iter(values)) if len(values) == 1 else None
            # The batch log directory is a Property, not a TextStore Note.
            projected = list(rows)
            for edge in rows:
                uri = edge.get('uri'); target = edge.get('target_uri')
                if (edge.get('association') == 'Properties' and one(target, 'PropertyName') == 'LogDir'
                        and (one(uri, 'ClassIdentifier') or '').casefold() == 'e20e54b3-e5f4-47ed-b21d-03109bf9a4b8'):
                    for value in attrs[(target, 'DefaultValue')]:
                        item = {**value, 'uri': uri, 'query_type': 'ServerComponent', 'attribute': 'LogLocation:LogDir',
                                'property_association_source': edge['source']}
                        projected.append(item)
                        attrs[(uri, 'LogLocation:LogDir')].append(item)
            for row in projected:
                attr = row.get('attribute') or ''
                if not attr.startswith('LogLocation:') or row not in attrs[(row.get('uri'), attr)]:
                    continue
                key = attr.split(':', 1)[1]; cls = property_owner(key); uri = row['uri']
                if not cls or (one(uri, 'ClassIdentifier') or '').casefold() != cls or row.get('query_type') != OWNERS[cls][0]:
                    continue
                owners = {uri}
                if row.get('query_type') == 'LogicalServer':
                    owners.update(e.get('target_uri') for e in rows if e.get('uri') == uri and e.get('association') == 'UsingComponents')
                machineids = {e.get('target_uri') for e in rows if e.get('uri') in owners and e.get('association') == 'AssociatedMachine'}
                names = {one(m, 'DNSName') or one(m, 'HostName') for m in machineids} - {None, ''}
                records.append({**row, 'path': row.get('value'), 'product': OWNERS[cls][1], 'property': key,
                    'component_id': uri, 'component_name': one(uri, 'Name'),
                    'registered_host': next(iter(names)) if len(names) == 1 else None,
                    'ambiguous_host_association': len(names) > 1, 'query_host': query_host,
                    'existence_verified': False,
                    'host_association_sources': [e['source'] for e in rows if e.get('uri') in owners | machineids
                        and (e.get('association') in {'UsingComponents','AssociatedMachine'} or e.get('attribute') in {'HostName','DNSName'})]})
        return records

    def assigned(self, row, host):
        return self.ownership.assigned(row, host)

    def label_for_source(self, row, host):
        if row.get('product') in catalog()['labels']:
            return row['product']
        path = row.get('source', {}).get('path', '')
        component = self.scope.source_component(path, host)
        if component and component['kind'] == POSTGRESQL_DATA_SERVER:
            return postgresql_label(component)
        candidates = [(c['root'], KINDS.get(c['kind'])) for c in self.scope.components(host)
                      if c.get('root') and path.startswith(c['root'].rstrip('/') + '/') and c['kind'] in KINDS
                      and c['kind'] != 'metadata_context'
                      and c['selection'] != 'standard_root_from_recorded_level']
        # ConfigurationData represents a Metadata context by the whole level.
        # That level must not assign unrelated Web/custom configurations to Metadata.
        for c in self.r.inventory.get('discovered_components', []):
            root = (c.get('paths') or {}).get('root')
            if (root and c.get('type') in KINDS and c.get('status') in self.scope.accepted
                    and c.get('locality') == 'local' and c.get('identification_status') in {'identified','confirmed'}
                    and self.scope.belongs(c.get('scope', {}).get('host') or c.get('host'), host)
                    and path.startswith(root.rstrip('/') + '/')):
                candidates.append((root, KINDS[c['type']]))
        if candidates:
            longest = max(len(root) for root, _ in candidates)
            labels = {label for root, label in candidates if len(root) == longest}
            if len(labels) == 1:
                return labels.pop()
        return None

    def rows(self, host):
        from .report import _source_record
        from .engagement import missing
        groups = defaultdict(list)
        for row in self.records:
            if self.assigned(row, host):
                product = self.label_for_source(row, host)
                if product:
                    # Different owners/properties may legitimately use different destinations.
                    key = (product, row.get('component_id') or row.get('source', {}).get('path'),
                           row.get('property') or row.get('appender') or row.get('path'))
                    groups[key].append(row)
        result = []
        for (product, component, key), records in groups.items():
            values = {r.get('path') for r in records if valid_location(r.get('path')) and r.get('status') in self.scope.accepted}
            if len(values) == 1 and all(r.get('status') in self.scope.accepted and valid_location(r.get('path')) for r in records):
                value = next(iter(values))
                record = _source_record(value, records, derivation='Exact recorded log destination or filename; no filename expansion or filesystem test.')
                resolved = absolute_location(value)
                record.update(highlight=not resolved, location_scope='absolute' if resolved else 'relative_or_variable',
                              directory_resolved=resolved, existence_verified=False)
                if not resolved:
                    record['reason'] = 'Filename/pattern is recorded, but its absolute destination is not established. Collect the owning logging configuration.'
            else:
                record = missing('Missing or conflicting log destination. Collect the owning logging configuration.')
                if len(values) > 1:
                    record.update(status='conflict', candidates=sorted(values))
                record['sources'] = [r['source'] for r in records]
            item = {'product': product, 'component_id': component, 'property': key, 'path': record, 'evidence': records}
            owner = self.scope.source_component(records[0].get('source', {}).get('path'), host)
            if owner and owner['kind'] == POSTGRESQL_DATA_SERVER:
                item.update(component_id=owner['root'], configuration_root=owner['root'],
                            component_kind=POSTGRESQL_DATA_SERVER)
                record.update(active_configuration_verified=False, effective_state_verified=False,
                              logging_enabled_verified=False, existence_verified=False)
                record['usage_limitation'] = ('Recorded PostgreSQL log setting; the collector has not verified '
                                             'that this configuration is active or that logging is enabled.')
            result.append(item)
        expected = {r['name'] for r in self.r.rows('products', host) if r.get('status') in self.scope.accepted
                    and r.get('evidence_class') == 'installation_registry' and r.get('name') in catalog()['labels']}
        expected.update(KINDS[c['kind']] for c in self.scope.components(host) if c['kind'] in KINDS)
        for component in self.scope.components(host):
            if (component['kind'] == POSTGRESQL_DATA_SERVER
                    and not any(r.get('component_kind') == POSTGRESQL_DATA_SERVER
                                and r.get('configuration_root') == component['root'] for r in result)):
                result.append({'product': postgresql_label(component), 'component_id': component['root'],
                               'configuration_root': component['root'], 'component_kind': POSTGRESQL_DATA_SERVER,
                               'path': missing('No log destination has been collected for this PostgreSQL instance; '
                                               'no logging activation or default directory is inferred.'), 'evidence': []})
        # Each web instance needs its own destination. A path listing proves only
        # the listed directory, never a server.log example or a live service.
        for c in self.scope.components(host):
            if c['kind'] != 'web_app_server' or not c['root']:
                continue
            configured, binding = self.web_application_logs(c['root'], host)
            destination = c['root'].rstrip('/') + '/logs'
            refs = [r for r in self.r.inventory.get('configuration_file_references', [])
                    if r.get('path') == destination and r.get('status') in self.scope.accepted
                    and self.scope.belongs(r.get('scope', {}).get('host'), host)]
            if configured:
                values = {r.get('value') for r in configured}
                if len(values) == 1 and all(absolute_location(v) for v in values):
                    record = _source_record(next(iter(values)), configured + binding,
                        derivation='Explicit JVM application-log directory; associated through CATALINA_BASE in the same source file. No filesystem or live service test.')
                    record.update(directory_resolved=True, location_scope='absolute', existence_verified=False,
                                  highlight=False, log_kind='web_application')
                else:
                    record = missing('Conflicting or unresolved application-log directories for this instance.')
                    record.update(status='conflict', candidates=sorted(str(v) for v in values),
                                  sources=[r['source'] for r in configured + binding])
                result.append({'product': KINDS[c['kind']], 'component_id': c['root'],
                               'property': WEB_APPLICATION_LOG_PROPERTY, 'path': record,
                               'evidence': configured + binding, 'configuration_root': c['root'],
                               'container_log_inventory': refs})
                continue
            if refs:
                record = _source_record(destination, refs, derivation='Exact listed instance log directory; contents and current access not tested.')
                record.update(directory_resolved=True, location_scope='absolute', existence_verified=False)
            elif any(r['product'] == KINDS[c['kind']] and r['path'].get('directory_resolved')
                     and str(r['path'].get('value')).startswith(c['root'] + '/') for r in result):
                continue
            else:
                record = missing('Collect logging configuration or a path inventory for this instance: ' + c['root'])
                record['sources'] = c['evidence'].get('sources') or [c['evidence'].get('source')]
            result.append({'product': KINDS[c['kind']], 'component_id': c['root'], 'property': 'instance_log_directory',
                           'path': record, 'evidence': refs, 'configuration_root': c['root']})
        result.extend(self.web_product_logs(host, result))
        result.extend(self.web_application_rows(host))
        # A listed Apache log directory is sufficient for this location table;
        # it does not establish individual filenames or active logging settings.
        for component in self.scope.components(host):
            label = KINDS.get(component['kind'])
            if (component['kind'] != 'web_server' or not component['root']
                    or any(r['product'] == label for r in result)):
                continue
            destination = component['root'].rstrip('/') + '/logs'
            refs = self.listed_log_directory(destination, host)
            if refs:
                record = _source_record(destination, refs, derivation=
                    'Exact host-bound inventory entry for the SAS Web Server log directory; '
                    'individual filenames, active configuration and live access are not verified.')
                record.update(highlight=False, directory_resolved=True, location_scope='absolute',
                              existence_verified=False, log_kind='inventoried_directory')
                result.append({'product': label, 'component_id': component['root'],
                               'property': 'listed_log_directory', 'path': record, 'evidence': refs})
        for product in sorted(expected - {r['product'] for r in result}):
            result.append({'product': product, 'path': missing('Installed/configured product identified; log destinations have not been collected.'), 'evidence': []})
        if not result:
            result = [{'product': MISSING, 'path': missing('No host-scoped log destinations are available.'), 'evidence': []}]
        unique = {}
        for r in sorted(result, key=lambda r: (r['product'].casefold(), r['path'].get('value') or '', r.get('component_id') or '')):
            signature = (r['product'], r['path'].get('value')) if r['path'].get('value') else (r['product'], r.get('component_id'))
            if r.get('component_kind') == POSTGRESQL_DATA_SERVER:
                signature += (r['component_id'], r.get('property'))
            if r.get('property') == 'war_inventory_application_directory':
                signature += (r['application'], r['component_id'])
            if signature in unique and r['path'].get('value'):
                unique[signature]['evidence'].extend(r['evidence'])
                unique[signature]['path']['sources'].extend(r['path'].get('sources', []))
            else:
                unique[signature] = r
        rows = list(unique.values())
        from .report import scoped_answer_key
        field = 'servers[' + host + '].logs.item.path'
        for row in rows:
            identity = [host,row['product'],row.get('property'),row.get('component_id'),row.get('application'),row['path'].get('value')]
            row['answer_key'] = scoped_answer_key(field, identity)
            row['path'] = self.r.manual_record(row['answer_key'], row['path'], field=field,
                                             aliases=(field,) if len(rows) == 1 else ())
        from .web_editing import appended_rows
        extras = appended_rows(self.r,'logs',host)
        if extras and len(rows)==1 and rows[0]['product']==MISSING:
            rows=[]
        for added in extras:
            product,path = added['cells']['product'],added['cells']['path']
            rows.append({'product':product.get('value') or MISSING,'product_record':product,'property':None,
                         'path':path,'answer_key':path['answer_key'],'evidence':[]})
        return rows

    def listed_log_directory(self, path, host):
        return [r for r in self.r.inventory.get('configuration_file_references', [])
                if r.get('path') == path and r.get('listed_log_directory') and r.get('directory')
                and r.get('status') in self.scope.accepted
                and self.scope.belongs(r.get('scope', {}).get('host'), host)]

    def web_application_rows(self, host):
        """List every observed WAR against its own configured log directory.

        Display logical labels, retaining the WAR and instance in provenance.
        A shared configuration directory alone cannot establish a destination.
        """
        from .report import _source_record
        from .engagement import missing
        grouped = defaultdict(list)
        for row in self.r.inventory.get('web_application_inventory', []):
            if (row.get('status') not in self.scope.accepted
                    or not self.scope.belongs(row.get('scope', {}).get('host'), host)):
                continue
            app = row.get('application_root', '')
            match = re.fullmatch(r'(.*/Web/WebAppServer/([^/]+)/sas_webapps)/([^/]+\.war)', app)
            if (not match or not absolute_location(app)
                    or row.get('application') != match[3] or row.get('instance') != match[2]):
                continue
            grouped[(match[1].rsplit('/sas_webapps', 1)[0], match[2], match[3])].append(row)
        result = []
        for (root, instance, application), evidence in sorted(grouped.items()):
            name = self.web_application_name(application, host, evidence)
            configured, binding = self.web_application_logs(root, host)
            values = {r.get('value') for r in configured}
            if len(values) == 1 and all(absolute_location(v) for v in values):
                path = _source_record(next(iter(values)), evidence + configured + binding,
                    derivation='Observed WAR boundary matched to its exact local instance; '
                    'the instance setenv configuration supplies the shared application-log directory. '
                    'Product-specific appender overrides and individual filenames remain unverified.')
                path.update(highlight=False, directory_resolved=True, location_scope='absolute',
                            existence_verified=False, log_kind='web_application_directory',
                            individual_log_file_verified=False)
            else:
                path = missing('WAR instance is inventoried; its unambiguous application-log directory is not recorded.')
                path['highlight'] = True
                path['sources'] = [r['source'] for r in evidence + configured + binding]
            result.append({'product': name['value'], 'application_name': name,
                           'application': application, 'instance': instance, 'component_id': root,
                           'property': 'war_inventory_application_directory', 'path': path,
                           'evidence': evidence + configured + binding})
        return result

    def web_application_name(self, application, host, evidence):
        """Prefer recorded legal labels, documenting the catalogue association.

        Naming inference is permitted for presentation. It never changes host,
        instance, installation or logging evidence and is not marked confirmed.
        """
        from .remaining_data import RemainingData
        if not hasattr(self, '_application_name_model'):
            asset = Path(__file__).with_name('assets') / 'web-application-names.json'
            raw = asset.read_bytes()
            self._application_name_model = RemainingData(self.r)
            self._application_name_catalogue = json.loads(raw)['applications']
            self._application_name_source = {'path': str(asset), 'sha256': hashlib.sha256(raw).hexdigest()}
        entry = self._application_name_catalogue.get(application, {})
        model = self._application_name_model
        stem = entry.get('metadata_stem')
        legal, contexts = [], []
        if stem:
            keys = {'webapp.' + stem + '.' + suffix for suffix in ('legal.name', 'contextroot')}
            owners = {oid for oid, key in model.m.properties if key in keys}
            for oid in sorted(owners & set(model.m.ids('SoftwareComponent'))):
                if not model.assigned(oid, host):
                    continue
                for suffix, target in [('legal.name', legal), ('contextroot', contexts)]:
                    record = model.m.prop(oid, 'webapp.' + stem + '.' + suffix)
                    if record.get('value') and record.get('status') in self.scope.accepted:
                        target.append(record)
        labels = {r['value'] for r in legal}
        value = next(iter(labels)) if len(labels) == 1 else entry.get('name')
        basis = ('recorded_legal_name_with_catalogue_association' if len(labels) == 1 else
                 'catalogue_label_with_recorded_context' if contexts else 'catalogue_label')
        if not value:
            words = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', application[:-4])
            tokens = re.split(r'[._\s-]+', words)
            value = ' '.join(t.upper() if t.lower() in {'sas','bi','wip','lasr','va','api','web'} else t.capitalize()
                             for t in tokens if t)
            basis = 'readable_identifier_inference'
        refs = [r['source'] for r in evidence]
        for record in legal + contexts:
            refs.extend(s for s in record.get('sources', []) if s not in refs)
        if entry:
            refs.append({**self._application_name_source,
                         'locator': 'applications[' + application + ']'})
        return {'value': value, 'status': 'inferred', 'method': 'derived', 'basis': basis,
                'sources': refs, 'recorded_legal_name': next(iter(labels)) if len(labels) == 1 else None,
                'recorded_contexts': sorted({r['value'] for r in contexts}),
                'conflicting_legal_names': sorted(labels) if len(labels) > 1 else [],
                'association_verified': False,
                'reason': 'Logical display name; source labels and the WAR-to-name presentation mapping are distinguished.'}

    def web_application_logs(self, root, host):
        """Join only host-bound settings from the same file snapshot, not names."""
        files = defaultdict(list)
        for row in self.r.inventory.get('configuration', []):
            if (row.get('key') not in {'CATALINA_BASE', WEB_APPLICATION_LOG_PROPERTY}
                    or row.get('status') not in self.scope.accepted
                    or not self.scope.belongs(row.get('scope', {}).get('host'), host)):
                continue
            source = row.get('source', {})
            files[(source.get('path'), source.get('sha256'), row.get('scope', {}).get('source_group'))].append(row)
        selected, bindings = [], []
        for rows in files.values():
            bases = [r for r in rows if r['key'] == 'CATALINA_BASE']
            if {r.get('value') for r in bases} != {root}:
                continue
            paths = [r for r in rows if r['key'] == WEB_APPLICATION_LOG_PROPERTY]
            if paths:
                selected.extend(paths)
                bindings.extend(bases)
        return selected, bindings

    def web_product_logs(self, host, existing):
        """Map installed applications to their configured instance log directory.

        This supplies a directory, never an invented per-product log filename.
        Explicit product destinations take precedence over the shared root.
        """
        from pathlib import PurePosixPath
        from .remaining_data import RemainingData, rec
        applications = RemainingData(self.r).webapps(host)
        instances = [r for r in existing if r.get('property') == WEB_APPLICATION_LOG_PROPERTY
                     and r['path'].get('status') in self.scope.accepted
                     and r['path'].get('value') and not r['path'].get('highlight')]
        products_with_locations = {r['product'] for r in existing}
        rows = []
        for app in applications:
            product = app['product'].get('value'); server = app['server'].get('value')
            if (product not in catalog()['labels'] or product in products_with_locations
                    or not server or any(r.get('status') not in self.scope.accepted
                                         or r.get('highlight') for r in app.values())):
                continue
            for instance in instances:
                name = PurePosixPath(instance['configuration_root']).name
                # SAS logical server names omit the numbered local replica.
                # Match the entire standard name or an exact custom name;
                # SASServer1 must never match SASServer12, nor a remote host.
                replica = re.fullmatch(r'(SASServer\d+)_\d+', name)
                if server != name and not (replica and server == replica[1]):
                    continue
                sources = [app['product'], app['server'], instance['path']]
                path = rec(instance['path']['value'], sources,
                    'Installed product and Metadata web-server assignment matched to a local instance; '
                    'the same host/file CATALINA_BASE and config.lev.web.appserver.logs.dir establish its application-log directory. '
                    'Individual application log files and appender overrides have not been verified.')
                path.update(directory_resolved=True, location_scope='absolute', highlight=False,
                            existence_verified=False, log_kind='web_application_directory',
                            individual_log_file_verified=False)
                rows.append({'product':product, 'component_id':instance['configuration_root'],
                             'property':'application_assignment+' + WEB_APPLICATION_LOG_PROPERTY,
                             'path':path, 'configuration_root':instance['configuration_root'],
                             'logical_web_server':server, 'application_assignment':app,
                             'evidence':instance['evidence'] + [
                                 {'source':s, 'property':'application_assignment'}
                                 for record in (app['product'], app['server'])
                                 for s in record.get('sources', [])]})
        return rows

    def mapping(self):
        hosts = []
        for h in self.r.hosts or [{'hostname': 'unidentified'}]:
            host = h.get('hostname') or h.get('fqdn'); rows = self.rows(host)
            hosts.append({'host': host, 'rows': rows, 'path_statuses': dict(Counter(r['path']['status'] for r in rows)),
                          'absolute_locations': sum(bool(r['path'].get('directory_resolved')) for r in rows),
                          'relative_locations': sum(r['path'].get('location_scope') == 'relative_or_variable' for r in rows),
                          'status': 'recorded' if all(r['path'].get('value') and not r['path'].get('highlight') for r in rows) else 'partial'})
        unassigned = [r for r in self.records if not any(self.assigned(r, h['host']) and self.label_for_source(r, h['host']) for h in hosts)]
        return {'section_id': '4.1.6 Location of SAS log files', 'language': 'en', 'hosts': hosts,
                'status': 'partial' if unassigned or any(h['status'] == 'partial' for h in hosts) else 'recorded',
                'unassigned_locations': unassigned, 'source_template_sha256': catalog()['source_template_sha256'],
                'deployment': self.scope.topology,
                'limitations': ['Yellow recorded filenames/patterns have unresolved absolute directories; yellow To be confirmed means no destination is recorded.',
                    'No template example destinations, filename versions or server instance numbers are used as evidence.',
                    'Directory listings and configuration values do not establish live service operation or log completeness.',
                    'PostgreSQL settings retain their observed instance and source; logging activation and effective runtime configuration are not verified.',
                    'Rotation tokens remain literal. Relative destinations are not joined to conventional directories.',
                    'Multi-Machine Metadata values require an explicit owning host; the query host is not object ownership.',
                    'Unassigned records remain in this mapping and are not silently attributed to a product.']}


def render(model, host):
    from .report import NS, TAG
    data = catalog()
    nodes = [etree.fromstring(data[k].encode()) for k in ('intro_xml','blank_xml','table_xml')]
    table = nodes[-1]; prototype = table.findall('w:tr', NS)[1]; table.remove(prototype)
    rows = model.rows(host)
    for row in rows:
        clone = deepcopy(prototype)
        if row.get('property') == 'war_inventory_application_directory':
            props = clone.find('w:trPr', NS)
            if props is None:
                props = etree.Element('{'+NS['w']+'}trPr'); clone.insert(0, props)
            if props.find('w:cantSplit', NS) is None:
                etree.SubElement(props, '{'+NS['w']+'}cantSplit')
        for p in clone.findall('.//w:p', NS):
            is_path = '{{path}}' in text_of(p)
            for m in reversed(list(TAG.finditer(text_of(p)))):
                value = row['product'] if m[1] == 'product' else row['path'].get('value') or MISSING
                replace_range(p, m.start(), m.end(), str(value).replace('{{','{ {').replace('}}','} }'))
            if is_path and row['path'].get('highlight'):
                highlight_phrases(p, text_of(p))
            highlight_phrases(p, MISSING)
        table.append(clone)
    for node in nodes:
        for mark in node.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS):
            mark.getparent().remove(mark)
    return nodes, [358,359,360], rows


def mapping_markdown(mapping):
    def cell(v): return str(v or '').replace('|','\\|').replace('\n','<br>')
    lines = ['# 4.1.6 Location of SAS log files — source mapping', '',
             'The original template supplies layout and labels only. Yellow denotes a missing destination or an unresolved base directory.', '']
    for h in mapping['hosts']:
        lines += ['## ' + h['host'], '', '| SAS Product | Log File Location | Location scope | Property | Source |', '|---|---|---|---|---|']
        for row in h['rows']:
            refs = [f"{e['source']['path']} — {e['source'].get('locator')} — line {e['source'].get('line')}; property line {e.get('property_line')}; SHA-256 {e['source'].get('sha256')}"
                    + ('; ' + e['record_source'] if e.get('record_source') else '') for e in row['evidence']]
            lines.append('| ' + ' | '.join(map(cell, [row['product'], row['path'].get('value') or MISSING,
                row['path'].get('location_scope') or row['path']['status'], row.get('property'), '<br>'.join(refs)])) + ' |')
    lines += ['', '## Limitations', '', *['- ' + s for s in mapping['limitations']], '',
              'Unassigned location records: ' + str(len(mapping['unassigned_locations'])), '']
    return '\n'.join(lines)


def revise_logs(bundle, base_docx, output_docx):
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
    positions = [i for i in range(start + 1, len(body)) if text_of(body[i]).startswith('Location of SAS log files (')]
    model = LogData(Resolver(bundle, {})); hosts = model.r.hosts or [{'hostname': 'unidentified'}]
    if len(positions) != len(hosts):
        raise ValueError('Log sections do not match the supplied hosts.')
    patches = []; audits = []
    for i, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        if name != 'unidentified' and not any(h and '(' + h + '):' in text_of(body[i]) for h in [name, host.get('fqdn')]):
            raise ValueError('Log heading does not identify the expected host.')
        end = next(j for j in range(i + 1, len(body)) if text_of(body[j]).startswith('SAS Product port assignments ('))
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
        raise ValueError('Content outside Location of SAS log files changed.')
    parts['word/document.xml'] = final; output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'x', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return {'document': str(output.resolve()), 'page_mapping': model.mapping(),
            'validation': {'status': 'passed', 'replaced_body_ranges': [[a, b] for a, b, _ in patches],
                           'other_body_xml_byte_identical': True, 'other_zip_members_byte_identical': True,
                           'formatting': audits, 'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}

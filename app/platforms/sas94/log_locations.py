"""4.1.6: recorded log destinations; never use template example filenames."""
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
         'connect_server': 'SAS/CONNECT Server', 'connect_spawner': 'SAS/CONNECT Spawner',
         'information_retrieval_studio': 'SAS Information Retrieval Studio for SAS'}


def log_sort_key(product, path):
    web = re.search(r'/(?:Web/Logs|Web/WebAppServer)/SASServer(\d+)_(\d+)(?:/|$)', path, re.I)
    if web:
        return (1, int(web[1]), int(web[2]), path.casefold(), product.casefold())
    return (0, product.casefold(), path)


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


def report_location(value):
    """A location-column value, not a diagnostic or unresolved directory.

    Dynamic SAS/Log4j filename tokens remain literal. A dynamic directory is
    deliberately not accepted: its owning directory has not been established.
    This checks syntax only; report projection separately checks evidence.
    """
    if not absolute_location(value) or value != value.strip():
        return False
    directory, _, filename = value.rstrip('/').rpartition('/')
    if re.search(r'[$%@#{}]', directory):
        return False
    if re.search(r'\$(?!\{HOSTNAME\})|@[A-Za-z_]|\{\{|\}\}', filename):
        return False
    if re.search(r'(?i)(?:logconfig[^/]*\.xml|log4j[^/]*\.(?:xml|properties)|sasv9[^/]*\.cfg)$', filename):
        return False
    if re.search(r'(?i)(?:;\s*(?:configuration|runtime)|\((?:observed files|relative policy)|runtime not verified|configured appender)', value):
        return False
    return bool(filename)


def ambiguous_inventory_filename(evidence):
    """Recognize the old Collector's overbroad rotated-log filename claim.

    This applies only to filename-only observations. An explicitly configured
    destination remains authoritative whatever its basename or directory.
    Unknown custom names supplied by another inventory are left unchanged.
    """
    value = evidence.get('value')
    if (evidence.get('key') != 'sas.log_locations'
            or evidence.get('evidence_class') != 'filesystem_inventory'
            or not isinstance(value, str)
            or evidence.get('source', {}).get('path') != value):
        return False
    match = re.search(r'(?:\.log|\.out|_log)\.(.+)$', PurePosixPath(value).name.casefold())
    if not match:
        return False
    return not re.fullmatch(r'(?:gz|bz2|xz|zst|z|zip|[0-9][0-9._-]*(?:\.(?:gz|bz2|xz|zst|z|zip))?)', match[1])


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
        self.non_file_records = [fact for fact in resolver.facts
                                 if fact.get('key') == 'sas.logging.appenders']
        self.non_file_references = defaultdict(list)
        for fact in resolver.facts:
            value = fact.get('value')
            if (fact.get('key') == 'sas.logging.references' and isinstance(value, dict)
                    and fact.get('status') in self.scope.accepted
                    and fact.get('evidence_class') == 'file_configuration'):
                self.non_file_references[self.logging_capture(fact), value.get('target_appender')].append(fact)

    @staticmethod
    def logging_capture(fact):
        source = fact.get('source') or {}
        return (json.dumps(fact.get('scope'), sort_keys=True),
                *(source.get(key) for key in ('source_id', 'path', 'sha256', 'collected_at')))

    def non_file_rows(self, host, components):
        """Present configured non-file routes without inventing OS file paths."""
        from .component_scope import metadata_snapshot, current_component_source
        from .report import _source_record
        classes = {'UNXFacilityAppender': ('syslog', 'System logger (syslog)'),
                   'sLogAppender': ('sas_session', 'SAS session log'),
                   'ARMAppender': ('arm', 'ARM instrumentation')}
        result = []
        for fact in self.non_file_records:
            value = fact.get('value')
            path = fact.get('source', {}).get('path') or ''
            if (fact.get('status') not in self.scope.accepted
                    or fact.get('evidence_class') != 'file_configuration'
                    or not self.scope.belongs(fact.get('scope', {}).get('host'), host)
                    or not isinstance(value, dict) or value.get('record_type') != 'non_file_appender'
                    or value.get('class') not in classes):
                continue
            if metadata_snapshot(path) and not any(
                    current_component_source(row, path, self.scope.accepted)
                    and self.scope.belongs(row.get('scope', {}).get('host'), host)
                    for row in self.r.inventory.get('discovered_components', [])):
                continue
            kind, label = classes[value['class']]
            if value.get('destination_kind') != kind or not valid_location(value.get('appender')):
                continue
            product = self.label_for_source(fact, host, components=components)
            if not product:
                continue
            count = value.get('reference_count')
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                continue
            linked = self.non_file_references[self.logging_capture(fact), value['appender']]
            # An unreferenced definition cannot satisfy a missing route. Keep it
            # in the mapping's explicit unassigned evidence for investigation.
            if count == 0 or len(linked) != count:
                continue
            parameters = value.get('parameters') or {}
            allowed_parameters = {'syslog': {'facility', 'facilitycode'}, 'sas_session': {'logname', 'level'},
                                  'arm': {'gettimes', 'appname', 'groupname'}}[kind]
            if (not isinstance(parameters, dict) or any(not isinstance(key, str) or key.casefold() not in allowed_parameters
                                                       for key in parameters)):
                continue
            details = '; '.join(str(key) + '=' + str(item) for key, item in sorted(parameters.items()))
            text = label + ' — configured appender ' + value['appender']
            if details:
                text += ' (' + details + ')'
            text += '; configuration: ' + path + '; runtime not verified'
            record = _source_record(text, [fact, *linked], derivation=
                'Selected non-file SAS appender with same-capture declared references. '
                'No file destination, effective filter or service activity is inferred.')
            record.update(highlight=False, location_scope='non_file', directory_resolved=False,
                          destination_kind=kind, runtime_verified=False, existence_verified=False)
            result.append({'product': product, 'component_id': path, 'property': value['appender'],
                           'path': record, 'evidence': [fact, *linked],
                           'non_file_destination': True, 'configured_parameters': value.get('parameters', {})})
        return result

    def query_records(self):
        from .capture_scope import query_capture_scope
        sources = {source['id']: source for source in self.r.bundle.get('sources', [])}
        groups = defaultdict(list)
        for row in self.r.inventory.get('metadata_rows', []):
            if row.get('status') == 'confirmed':
                groups[query_capture_scope(row, sources)].append(row)
        records = []
        for (_, _, query_host, _), rows in groups.items():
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
        return self.current_source(row, host) and self.ownership.assigned(row, host)

    def current_source(self, row, host):
        from .component_scope import simulation_workspace_template_root, current_component_source
        path = row.get('source', {}).get('path') or ''
        if not simulation_workspace_template_root(path):
            return True
        return any(current_component_source(c, path, self.scope.accepted)
                   and self.scope.belongs(c.get('scope', {}).get('host') or c.get('host'), host)
                   for c in self.r.inventory.get('discovered_components', []))

    def label_for_source(self, row, host, *, components=None):
        from .component_scope import identified_component
        if not self.current_source(row, host):
            return None
        if row.get('product') in catalog()['labels']:
            return row['product']
        path = row.get('source', {}).get('path', '')
        if components is None:
            components = self.scope.components(host)
        component = self.scope.source_component(path, host, components)
        if component and component['kind'] == POSTGRESQL_DATA_SERVER:
            return postgresql_label(component)
        candidates = [(c['root'], KINDS.get(c['kind'])) for c in components
                      if c.get('root') and path.startswith(c['root'].rstrip('/') + '/') and c['kind'] in KINDS
                      and c['kind'] != 'metadata_context'
                      and c['selection'] != 'standard_root_from_recorded_level']
        # ConfigurationData represents a Metadata context by the whole level.
        # That level must not assign unrelated Web/custom configurations to Metadata.
        for c in self.r.inventory.get('discovered_components', []):
            root = (c.get('paths') or {}).get('root')
            if (root and c.get('type') in KINDS and identified_component(c, self.scope.accepted)
                    and self.scope.belongs(c.get('scope', {}).get('host') or c.get('host'), host)
                    and path.startswith(root.rstrip('/') + '/')):
                candidates.append((root, KINDS[c['type']]))
        if candidates:
            longest = max(len(root) for root, _ in candidates)
            labels = {label for root, label in candidates if len(root) == longest}
            if len(labels) == 1:
                return labels.pop()
        return None

    def rows(self, host, *, _components=None):
        from .report import _source_record
        from .engagement import missing
        # Reuse one host snapshot within this read-only operation. A later
        # rows/mapping call rebuilds it, so changed evidence is re-evaluated.
        components = self.scope.components(host) if _components is None else _components
        groups = defaultdict(list)
        for row in self.records:
            if self.assigned(row, host):
                product = self.label_for_source(row, host, components=components)
                if product:
                    # Different owners/properties may legitimately use different destinations.
                    key = (product, row.get('component_id') or row.get('source', {}).get('path'),
                           row.get('property') or row.get('appender') or row.get('path'), row.get('appender'), row.get('record_type'))
                    groups[key].append(row)
        result = self.non_file_rows(host, components)
        for (product, component, key, appender, record_type), records in groups.items():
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
            item = {'product': product, 'component_id': component, 'property': key, 'appender': appender,
                    'record_type': record_type, 'path': record, 'evidence': records}
            owner = self.scope.source_component(records[0].get('source', {}).get('path'), host, components)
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
        expected.update(KINDS[c['kind']] for c in components if c['kind'] in KINDS)
        for component in components:
            if (component['kind'] == POSTGRESQL_DATA_SERVER
                    and not any(r.get('component_kind') == POSTGRESQL_DATA_SERVER
                                and r.get('configuration_root') == component['root'] for r in result)):
                result.append({'product': postgresql_label(component), 'component_id': component['root'],
                               'configuration_root': component['root'], 'component_kind': POSTGRESQL_DATA_SERVER,
                               'path': missing('No log destination has been collected for this PostgreSQL instance; '
                                               'no logging activation or default directory is inferred.'), 'evidence': []})
        # Each web instance needs its own destination. A path listing proves only
        # the listed directory, never a server.log example or a live service.
        for c in components:
            if c['kind'] != 'web_app_server' or not c['root']:
                continue
            configured, binding = self.web_application_logs(c['root'], host)
            destination = c['root'].rstrip('/') + '/logs'
            refs = [r for r in self.r.inventory.get('configuration_file_references', [])
                    if r.get('path') == destination and r.get('status') in self.scope.accepted
                    and self.scope.belongs(r.get('scope', {}).get('host'), host)]
            # Do not promote a conventional Tomcat runtime logs directory
            # without an explicit configured destination or file inventory.
            if not configured and not refs:
                continue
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
        for component in components:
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
            if not r['path'].get('value') and r.get('appender'):
                signature += (r['appender'], r.get('property'), r.get('record_type'))
            if r.get('non_file_destination'):
                signature += (r.get('component_id'), r.get('property'),
                              json.dumps(r.get('configured_parameters') or {}, sort_keys=True))
            if r.get('component_kind') == POSTGRESQL_DATA_SERVER:
                signature += (r['component_id'], r.get('property'))
            if r.get('property') in {WEB_APPLICATION_LOG_PROPERTY, 'application_assignment+' + WEB_APPLICATION_LOG_PROPERTY}:
                signature += (r.get('component_id'),)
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
        def old_identity(row):
            return [host,row['product'],row.get('property'),row.get('component_id'),row.get('application'),row['path'].get('value')]
        legacy_keys = Counter(scoped_answer_key(field, old_identity(row)) for row in rows)
        for row in rows:
            identity = old_identity(row)
            legacy = scoped_answer_key(field, identity)
            if row.get('appender'):
                identity.extend([row['appender'], row.get('record_type')])
            row['answer_key'] = scoped_answer_key(field, identity)
            aliases = [legacy] if legacy != row['answer_key'] and legacy_keys[legacy] == 1 else []
            if len(rows) == 1:
                aliases.append(field)
            row['path'] = self.r.manual_record(row['answer_key'], row['path'], field=field,
                                             aliases=tuple(aliases))
        from .web_editing import appended_rows
        extras = appended_rows(self.r,'logs',host)
        if extras and len(rows)==1 and rows[0]['product']==MISSING:
            rows=[]
        for added in extras:
            product,path = added['cells']['product'],added['cells']['path']
            rows.append({'product':product.get('value') or MISSING,'product_record':product,'property':None,
                         'path':path,'answer_key':path['answer_key'],'evidence':[]})
        return self.inventory_directory_rows(rows, host, components)

    def inventory_directory_rows(self, rows, host, components):
        """Summarize file-name inventories without turning them into configuration.

        Keep the original rows, including every source and old answer key, in
        each summary. Manual answers and configured destinations stay separate.
        """
        from .report import _source_record, scoped_answer_key
        grouped = defaultdict(list)
        retained = []
        for row in rows:
            record = row['path']
            filename = record.get('value')
            evidence = row.get('evidence') or []
            if (record.get('method') == 'manual' or record.get('status') == 'provided'
                    or record.get('status') not in self.scope.accepted or record.get('highlight')
                    or not absolute_location(filename) or not evidence
                    or not all(item.get('key') == 'sas.log_locations'
                               and item.get('evidence_class') == 'filesystem_inventory'
                               and item.get('status') in self.scope.accepted
                               and isinstance(item.get('value'), str)
                               and item['value'] == filename
                               and item.get('source', {}).get('path') == filename
                               and self.scope.belongs(item.get('scope', {}).get('host'), host)
                               for item in evidence)):
                retained.append(row)
                continue
            captures = {(item.get('scope', {}).get('source_group'),
                         item['source'].get('collected_at'),
                         json.dumps(item['source'].get('command'), sort_keys=True)) for item in evidence}
            if len(captures) != 1 or not next(iter(captures))[0]:
                retained.append(row)
                continue
            directory = str(PurePosixPath(filename).parent)
            owner = self.scope.source_component(filename, host, components)
            component = owner['root'] if owner else row.get('configuration_root')
            capture = next(iter(captures))
            grouped[(row['product'], component, directory, capture)].append(row)
        for (product, component, directory, capture), members in grouped.items():
            evidence = [item for row in members for item in row['evidence']]
            record = _source_record(directory, evidence, derivation=
                'Parent directory of host-bound filesystem log-file inventory entries. '
                'Observed filenames are retained in inventory_members; no configured destination or active logging is inferred.')
            record.update(display_value=directory + ' (observed files only; active logging not verified)',
                          highlight=False, directory_resolved=True, location_scope='observed_directory',
                          existence_verified=False, configured_destination_verified=False,
                          active_logging_verified=False, log_kind='observed_file_inventory_directory')
            field = 'servers[' + host + '].logs.item.path'
            identity = [host, product, component, directory, 'observed_file_inventory_directory', capture]
            answer_key = scoped_answer_key(field, identity)
            record = self.r.manual_record(answer_key, record, field=field)
            retained.append({'product': product, 'component_id': component, 'configuration_root': component,
                             'property': 'observed_inventory_directory', 'record_type': 'observed_file_inventory_directory',
                             'path': record, 'evidence': evidence, 'inventory_members': members,
                             'observed_file_count': len({row['path']['value'] for row in members}),
                             'inventory_source_capture': {'source_group': capture[0], 'collected_at': capture[1],
                                                          'command': json.loads(capture[2])},
                             'answer_key': answer_key})
        return sorted(retained, key=lambda row: (row['product'].casefold(), row['path'].get('value') or '',
                                                row.get('component_id') or '', row.get('record_type') or '',
                                                row.get('answer_key') or ''))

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
        from .product_names import application_entry, catalogue_source, canonical_name
        if not hasattr(self, '_application_name_model'):
            self._application_name_model = RemainingData(self.r)
        entry = application_entry(application)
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
        original = next(iter(labels)) if len(labels) == 1 else entry.get('name')
        value = canonical_name(original, identifier=application)
        basis = ('recorded_legal_name_with_catalogue_association' if len(labels) == 1 else
                 'catalogue_label_with_recorded_context' if contexts else 'catalogue_label')
        if not value:
            value = application
            basis = 'unmapped_identifier_preserved'
        refs = [r['source'] for r in evidence]
        for record in legal + contexts:
            refs.extend(s for s in record.get('sources', []) if s not in refs)
        if entry:
            refs.append({**catalogue_source(),
                         'locator': 'applications[' + application + ']'})
        return {'value': value, 'status': 'inferred', 'method': 'derived', 'basis': basis,
                'sources': refs, 'recorded_legal_name': next(iter(labels)) if len(labels) == 1 else None,
                'original_identifier': application,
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

    def report_projection(self, host, *, rows=None, components=None):
        """Separate useful locations from the complete editable evidence view.

        No files are opened here. Every substitution uses collected, host-bound
        configuration or an explicitly identified application context. Omitted
        rows, conflicts, manual answers and all source coordinates remain in
        the mapping; omission is not a claim that a collection gap was solved.
        """
        from .report import _source_record
        components = self.scope.components(host) if components is None else components
        rows = self.rows(host, _components=components) if rows is None else rows
        configured = [item for item in self.r.inventory.get('configuration', [])
                      if self.scope.belongs(item.get('scope', {}).get('host'), host)]
        owner_cache = {}
        binding_cache = {}
        sources = {source.get('id'): source for source in self.r.bundle.get('sources', [])}

        def owner(path):
            if path not in owner_cache:
                owner_cache[path] = self.scope.source_component(path, host, components)
            return owner_cache[path]

        def same_capture(first, second):
            from .capture_scope import same_capture as matches_capture
            return matches_capture(first, second, sources)

        def related(item, evidence):
            source = item.get('source', {}).get('path')
            other = evidence.get('source', {}).get('path')
            left, right = owner(source), owner(other)
            return (same_capture(item, evidence) and
                    (source == other or (left and right and left['root'] == right['root'])))

        def bindings(evidence):
            cache_key = self.logging_capture(evidence)
            if cache_key in binding_cache:
                return binding_cache[cache_key]
            result = defaultdict(list)
            for item in configured:
                if related(item, evidence) and isinstance(item.get('key'), str):
                    result[item['key']].append(item)
            # A context root must be directly identified, not a standard-root
            # inference or a similarly named context on another host.
            component = owner(evidence.get('source', {}).get('path'))
            if component:
                contexts = [c for c in components if c['kind'] == 'application_context'
                            and c.get('root') and component.get('root')
                            and same_capture(c['evidence'], evidence)
                            and component['root'].startswith(c['root'].rstrip('/') + '/')
                            and c['selection'] not in {'standard_root_from_recorded_level',
                                                      'declared_tier_file_verification_required'}]
                roots = {c['root'] for c in contexts}
                if len(roots) == 1:
                    for context in contexts:
                        result['config.lev.appservercontext.dir'].append({
                            **context['evidence'], 'value': context['root'],
                            'context_binding': True})
            binding_cache[cache_key] = result
            return result

        def substitute(value, options):
            used = []
            pattern = re.compile(r'@([A-Za-z_][A-Za-z0-9_.]*)@|\$\{([A-Za-z_][A-Za-z0-9_.]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)')
            def replacement(match):
                name = next(part for part in match.groups() if part is not None)
                # HOSTNAME in the basename is a runtime filename placeholder.
                if name == 'HOSTNAME':
                    return match[0]
                candidates = options.get(name, [])
                values = {item.get('value') for item in candidates if isinstance(item.get('value'), str)}
                if (len(values) == 1 and all(valid_location(v) for v in values)
                        and all(item.get('status') in self.scope.accepted for item in candidates)):
                    used.extend(item for item in candidates if item not in used)
                    return next(iter(values))
                return match[0]
            for _ in range(8):
                updated = pattern.sub(replacement, value)
                if updated == value:
                    break
                value = updated
            return value, used

        def selected(evidence, options):
            """Explicit launcher selection wins; named alternatives need it."""
            source = evidence.get('source', {}).get('path') or ''
            from .component_scope import retained_configuration
            if evidence.get('evidence_class') == 'file_configuration' and retained_configuration(source):
                return False, []
            name = PurePosixPath(source).name.lower()
            if not re.fullmatch(r'logconfig(?:\.[^.]+)*\.xml', name):
                return True, []
            selectors = [item for key, items in options.items()
                         if key.lower().lstrip('-') in {'logconfigloc', 'sas_log_config'} for item in items]
            if any(item.get('status') not in self.scope.accepted for item in selectors):
                return False, selectors
            values = set()
            used = []
            for item in selectors:
                value = item.get('value')
                if not isinstance(value, str):
                    return False, selectors
                value, variables = substitute(value, options)
                if absolute_location(value):
                    values.add(str(PurePosixPath(value)))
                    used.extend([item, *variables])
                else:
                    return False, selectors
            if values:
                return values == {str(PurePosixPath(source))}, used
            # A default filename establishes a configured source only. It is
            # never advertised as proof of active or effective logging.
            return name == 'logconfig.xml', []

        included, omitted = [], []
        for row in rows:
            record = row['path']
            value = record.get('value')
            reason = None
            supporting = []
            resolved_values = set()
            manual = record.get('method') == 'manual' and record.get('status') in self.scope.accepted
            evidence_rows = row.get('evidence', [])
            eligible_evidence = [e for e in evidence_rows if not ambiguous_inventory_filename(e)]
            if row.get('non_file_destination'):
                reason = 'non_file_appender'
            elif record.get('status') not in self.scope.accepted or record.get('highlight') and not value:
                reason = 'unresolved_or_conflicting_destination'
            elif not valid_location(value):
                reason = 'missing_or_invalid_destination'
            elif manual:
                resolved_values.add(value)
            elif evidence_rows and not eligible_evidence:
                reason = 'ambiguous_inventory_filename'
            else:
                for evidence in eligible_evidence:
                    options = bindings(evidence)
                    eligible, selectors = selected(evidence, options)
                    if not eligible:
                        continue
                    candidate, variables = substitute(value, options)
                    # PostgreSQL explicitly defines log_filename relative to
                    # log_directory. Other relative settings have no universal
                    # base and are not joined to their source-file directory.
                    if not candidate.startswith('/') and str(row.get('property')).lower() == 'log_filename':
                        bases = options.get('log_directory', [])
                        directories = {item.get('value') for item in bases if report_location(item.get('value'))}
                        if len(directories) == 1 and all(item.get('status') in self.scope.accepted for item in bases):
                            candidate = next(iter(directories)).rstrip('/') + '/' + candidate
                            variables.extend(bases)
                    if report_location(candidate):
                        resolved_values.add(str(PurePosixPath(candidate)))
                        supporting.extend([evidence, *variables, *selectors])
                if not resolved_values:
                    reason = ('unselected_logging_configuration' if any(
                        not selected(e, bindings(e))[0] for e in row.get('evidence', []))
                        else 'unresolved_directory_or_invalid_location')
            if not reason and (len(resolved_values) != 1 or not all(report_location(v) for v in resolved_values)):
                reason = 'conflicting_or_invalid_resolved_location'
            if not reason:
                resolved = next(iter(resolved_values))
                if any(e.get('evidence_class') != 'filesystem_inventory'
                       and e.get('source', {}).get('path') == resolved for e in row.get('evidence', [])):
                    reason = 'configuration_source_is_not_a_log_destination'
            if reason:
                omitted.append({'answer_key': row.get('answer_key'), 'product': row['product'],
                                'reason': reason, 'required': bool(row.get('required')),
                                'row': row})
                continue
            projected = deepcopy(row)
            projected['path'].pop('display_value', None)
            if resolved != value or len(eligible_evidence) != len(evidence_rows) and not manual:
                projected['path'] = _source_record(resolved, supporting,
                    derivation='Deterministic host/component-bound configuration-variable or documented relative-base resolution.')
                projected['path']['original_record'] = deepcopy(record)
            projected['path'].update(value=resolved, display_value=resolved,
                                     directory_resolved=True, location_scope='absolute')
            # A provisional manual value stays visibly provisional. An exact
            # deterministic resolution does not need a yellow directory flag.
            if not manual:
                projected['path']['highlight'] = False
            projected['path']['active_logging_verified'] = False
            projected['evidence'] = supporting or projected.get('evidence', [])
            included.append(projected)

        unique = {}
        from .product_names import normalize_product_row
        # Prefer an independently configured destination when an inventory
        # summary names the same directory. Retain all supporting records.
        for row in sorted(included, key=lambda r: r.get('property') == 'observed_inventory_directory'):
            row = normalize_product_row(row)
            if row['product'].casefold().endswith('.war'):
                omitted.append({'answer_key': row.get('answer_key'), 'product': row['product'],
                                'reason': 'unmapped_deployment_artifact', 'row': row})
                continue
            web_instance = row.get('instance')
            if row.get('property') in {WEB_APPLICATION_LOG_PROPERTY, 'application_assignment+' + WEB_APPLICATION_LOG_PROPERTY}:
                web_instance = PurePosixPath(row.get('component_id') or '').name
            location = PurePosixPath(row['path']['value'])
            if (row['product'] == KINDS['web_server'] and location.parent.name == 'logs'
                    and row['path'].get('method') != 'manual' and location.name.endswith('.log')):
                row['path'] = dict(row['path'], value=str(location.parent), display_value=str(location.parent),
                                   configured_file=str(location),
                                   derivation='Directory of the configured Web Server log destination.')
            signature = row['product'], row['path']['value'], web_instance
            if signature not in unique:
                unique[signature] = row
                row['presentation_members'] = []
            else:
                target = unique[signature]
                target['presentation_members'].append(row)
                target['evidence'].extend(e for e in row.get('evidence', []) if e not in target['evidence'])
                for key in ('sources', 'fact_ids', 'evidence_classes'):
                    target['path'].setdefault(key, []).extend(item for item in row['path'].get(key, [])
                        if item not in target['path'].get(key, []))
                target['path']['highlight'] = bool(target['path'].get('highlight') or row['path'].get('highlight'))
        files = defaultdict(list)
        applications = set()
        for row in unique.values():
            path = PurePosixPath(row['path']['value'])
            if (row.get('property') or '').casefold() in {'filenamepattern', 'log_filename', 'file', 'wrapper.logfile'}:
                files[row['product'], str(path.parent)].append(row)
            if row.get('property') in {'war_inventory_application_directory',
                                       'application_assignment+' + WEB_APPLICATION_LOG_PROPERTY}:
                applications.add((str(path), row.get('component_id')))

        visible = []
        for row in unique.values():
            path = row['path']['value']
            component = PurePosixPath(row.get('component_id') or '/')
            candidates = files.get((row['product'], path), [])
            # A different instance can write to the same physical directory.
            same_component = any(component == origin or component in origin.parents
                                 for other in candidates
                                 if (origin := PurePosixPath(other.get('component_id') or '/')).is_absolute()
                                 and component.is_absolute() and component != PurePosixPath('/'))
            prop = row.get('property')
            reason = None
            if row['path'].get('method') != 'manual':
                if prop in {'log_directory', 'observed_inventory_directory'} and same_component:
                    reason = 'directory_covered_by_configured_file'
                    # An inventoried console or wrapper output is a separate
                    # destination from the configured rolling application log.
                    for member in row.get('inventory_members', []):
                        name = member['path']['value']
                        if (re.search(r'(?:^|[_.-])(?:console|wrapper)(?:[_.-]|$)', PurePosixPath(name).name, re.I)
                                and all(other['path']['value'] != name for other in candidates)):
                            visible.append(deepcopy(member))
                elif prop == WEB_APPLICATION_LOG_PROPERTY and (path, row.get('component_id')) in applications:
                    reason = 'shared_directory_covered_by_applications'
                elif prop == 'observed_inventory_directory':
                    # File names alone never establish an active destination.
                    reason = ('executable_directory_with_only_filename_inventory'
                              if PurePosixPath(path).name.casefold() == 'bin' else 'unverified_log_directory')
            if reason:
                omitted.append({'answer_key': row.get('answer_key'), 'product': row['product'],
                                'reason': reason, 'row': row})
            else:
                visible.append(row)

        by_destination = defaultdict(list)
        for row in visible:
            by_destination[row['product'], row['path']['value']].append(row)
        for shared in by_destination.values():
            if len(shared) > 1:
                for row in shared:
                    instance = row.get('instance') or PurePosixPath(row.get('component_id') or '').name
                    if instance:
                        row['product'] += ' (' + instance + ')'
        return sorted(visible, key=lambda row: log_sort_key(row['product'], row['path']['value'])), omitted

    def report_rows(self, host):
        return self.report_projection(host)[0]

    def mapping(self):
        hosts = []
        contexts = []
        for h in self.r.hosts or [{'hostname': 'unidentified'}]:
            host = h.get('hostname') or h.get('fqdn')
            components = self.scope.components(host)
            contexts.append((host, components))
            rows = self.rows(host, _components=components)
            report_rows, omitted = self.report_projection(host, rows=rows, components=components)
            hosts.append({'host': host, 'rows': rows, 'path_statuses': dict(Counter(r['path']['status'] for r in rows)),
                          'report_rows': report_rows, 'omitted_rows': omitted,
                          'absolute_locations': sum(bool(r['path'].get('directory_resolved')) for r in rows),
                          'relative_locations': sum(r['path'].get('location_scope') == 'relative_or_variable' for r in rows),
                          'status': 'recorded' if all(r['path'].get('value') and not r['path'].get('highlight') for r in rows) else 'partial'})
        unassigned = [r for r in self.records if not any(self.assigned(r, host)
                      and self.label_for_source(r, host, components=components) for host, components in contexts)]
        return {'section_id': '4.1.6 Location of SAS log files', 'language': 'en', 'hosts': hosts,
                'status': 'partial' if unassigned or any(h['status'] == 'partial' for h in hosts) else 'recorded',
                'unassigned_locations': unassigned, 'source_template_sha256': catalog()['source_template_sha256'],
                'non_file_appender_definitions': self.non_file_records,
                'deployment': self.scope.topology,
                'limitations': ['The complete evidence view retains unresolved directories and missing values; report_rows contains only useful absolute destinations.',
                    'No template example destinations, filename versions or server instance numbers are used as evidence.',
                    'Directory listings and configuration values do not establish live service operation or log completeness.',
                    'Non-file destinations identify declared appender routes; OS destinations, effective filters and runtime activity are not inferred.',
                    'PostgreSQL settings retain their observed instance and source; logging activation and effective runtime configuration are not verified.',
                    'Rotation tokens remain literal. Relative destinations are not joined to conventional directories.',
                    'Multi-Machine Metadata values require an explicit owning host; the query host is not object ownership.',
                    'Unassigned records remain in this mapping and are not silently attributed to a product.']}


def render(model, host):
    from .report import NS, TAG
    data = catalog()
    nodes = [etree.fromstring(data[k].encode()) for k in ('intro_xml','blank_xml','table_xml')]
    table = nodes[-1]; prototype = table.findall('w:tr', NS)[1]; table.remove(prototype)
    rows = model.report_rows(host)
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
                value = row['product'] if m[1] == 'product' else row['path'].get('display_value', row['path'].get('value')) or MISSING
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
    hosts = model.r.chapter_hosts([text_of(body[i]) for i in positions])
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
    from .word_integrity import write_docx
    write_docx(parts, output)
    return {'document': str(output.resolve()), 'page_mapping': model.mapping(),
            'validation': {'status': 'passed', 'replaced_body_ranges': [[a, b] for a, b, _ in patches],
                           'other_body_xml_byte_identical': True, 'other_zip_members_byte_identical': True,
                           'formatting': audits, 'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}

"""Evidence packages, provenance and conservative multi-host consolidation.

This module interprets files; it does not contact SAS, execute supplied code or
load example Word values. A confirmed fact is an exact supported observation,
not a claim that recorded configuration is currently operational.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from lxml import etree

from .. import CollectionScopeError

from app import json_storage

from .parsers import SECRET_KEY, safe_value, parse_source, _sas_date, sas_query_timestamp


SCHEMA = 'sas94-evidence-v1'
MAX_FILES = 10000
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
# Only the versioned, length/hash-checked normalized JSON envelope may exceed
# the raw member limit. Its logical expansion uses json_storage's explicit cap.
MAX_NORMALIZED_STORED_BYTES = 128 * 1024 * 1024
_ENCODED_PREFIX = ('{"' + json_storage.ENCODING_KEY + '":"' + json_storage.ENCODING + '"').encode('ascii')
EXCLUDED = {'reports', 'reference', 'diagnostics', 'report-templates', 'collectors',
            '.git', '.venv', '__pycache__', '.pytest_cache', 'node_modules'}
STATUSES = {'confirmed', 'inferred', 'not_found', 'not_applicable', 'error', 'conflict'}
_UNSET = object()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'))


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _identifier(*values):
    return _hash(_json(values).encode('utf-8'))[:24]


def _package_reference(package):
    """Keep one full verification in collection_packages, with a checked link."""
    reference = {key: value for key, value in package.items() if key != 'verification'}
    if 'verification' in package:
        reference['verification_ref'] = {'path': package.get('path'), 'sha256': package.get('sha256'),
            'verification_sha256': _hash(_json(package['verification']).encode('utf-8'))}
    return reference


def _blank_bundle(client, environment, *, allow_missing_client=False):
    if not (allow_missing_client and client is None) and (not client or safe_value(client) is None):
        raise ValueError('A non-secret client/project identity is required')
    if safe_value(environment) is None:
        raise ValueError('Invalid environment identity')
    return {'schema': SCHEMA, 'client': str(client) if client is not None else None, 'environment': environment or 'unknown',
            'analyzed_utc': _now(), 'sources': [], 'facts': [], 'hosts': [], 'inventories': {},
            'events': [], 'validation': {},
            'policy': {'confirmation': 'Extraction integrity; consult evidence_class for planning/configuration/licence/live scope.',
                       'template_values_used': False, 'source_programs_executed': False,
                       'missing_is_not_not_applicable': True,
                       'source_collection_dates_not_inferred_from_mtime': True}}


class _Output:
    def __init__(self, bundle, source, binding=None):
        self.bundle, self.source = bundle, source
        self.scope = {'host': None, 'component': None, 'source_group': source['source_group']}
        self.binding_conflict = False
        if isinstance(binding, str):
            binding = {'host': binding, 'status': 'manual', 'reason': 'Explicit caller source binding'}
        if binding:
            host = safe_value(binding.get('host'))
            status = binding.get('status', 'inferred')
            if not host:
                raise ValueError('Source binding requires a non-secret host')
            source['host_binding'] = {'host': host, 'status': status,
                                      'reason': safe_value(binding.get('reason')),
                                      'actor': safe_value(binding.get('actor'))}
            if status in {'confirmed', 'manual'}:
                self.scope['host'] = host
            else:
                source['candidate_host'] = host

    def event(self, kind, **detail):
        self.bundle['events'].append({'source_id': self.source['id'], 'kind': kind,
                                      **safe_value(detail)})

    def set_host(self, hostname, fqdn, basis):
        hostname, fqdn = safe_value(hostname), safe_value(fqdn)
        if not hostname:
            return
        if self.scope['host'] and self.scope['host'].lower() not in {hostname.lower(), (fqdn or '').lower()}:
            self.event('configured_identity_differs_from_binding', configured_hostname=hostname,
                       configured_fqdn=fqdn, bound_host=self.scope['host'])
            self.source['host_binding_conflict'] = True
            self.binding_conflict = True
            self.scope['host'] = None
        if not self.scope['host'] and not self.binding_conflict:
            self.scope['host'] = hostname
        self.source['configured_hostname'] = hostname
        self.source['configured_fqdn'] = fqdn
        existing = next((h for h in self.bundle['hosts'] if h['hostname'].lower() == hostname.lower()), None)
        if existing:
            if fqdn and existing.get('fqdn') and existing['fqdn'].lower() != fqdn.lower():
                self.event('configured_fqdn_conflict', hostname=hostname)
            if fqdn and not existing.get('fqdn'):
                existing['fqdn'] = fqdn
            if self.source['id'] not in existing['source_ids']:
                existing['source_ids'].append(self.source['id'])
        else:
            self.bundle['hosts'].append({'hostname': hostname, 'fqdn': fqdn, 'roles': [],
                                         'identity_basis': basis, 'source_ids': [self.source['id']]})

    def reference(self, locator=None, line=None, **extra):
        reference = {'source_id': self.source['id'], 'path': self.source['path'],
                     'relative_path': self.source['relative_path'], 'sha256': self.source['sha256'],
                     'locator': locator, 'line': line, 'command': self.source.get('command'),
                     'collected_at': self.source.get('collected_at'), **extra}
        if self.source.get('hash_basis'):
            reference.setdefault('hash_basis', self.source['hash_basis'])
        if self.source.get('sanitized_from'):
            reference['sanitized_from'] = self.source['sanitized_from']
        if self.source.get('input_sources'):
            reference['input_sources'] = self.source['input_sources']
        return reference

    def fact(self, key, value, *, locator=None, line=None, host=_UNSET, component=None,
             evidence_class='file_configuration', status=None, method='automatic', recorded_at=None, **extra):
        if SECRET_KEY.search(key):
            self.event('sensitive_field_omitted')
            return None
        clean = safe_value(value)
        if value is not None and clean is None:
            self.event('sensitive_value_omitted', locator=locator, line=line)
            return None
        scope = {**self.scope, 'component': component or self.scope['component']}
        if host is not _UNSET:
            scope['host'] = host
        status = status or ('not_found' if clean is None or clean == '' else 'confirmed')
        if self.binding_conflict and status == 'confirmed':
            status = 'conflict'
        ref = self.reference(locator, line)
        if recorded_at:
            ref['recorded_at'] = recorded_at
            ref['recorded_time_basis'] = 'Explicit SAS query timestamp; timezone preserved as supplied, never inferred.'
        ident = _identifier(key, clean, scope, ref)
        fact = {'id': ident, 'key': key, 'value': clean, 'scope': scope, 'source': ref,
                'status': status, 'method': method, 'evidence_class': evidence_class,
                'collected_at': self.source.get('collected_at'), 'analyzed_at': self.bundle['analyzed_utc'],
                'validation': {'status': ('operator_asserted' if method == 'manual' else 'source_extracted') if status == 'confirmed' else status},
                **safe_value(extra)}
        self.bundle['facts'].append(fact)
        return fact

    def record(self, category, values, *, field_sources=None, **kw):
        reserved = {'status', 'source', 'scope', 'fact_id', 'field_sources', 'evidence_class'}
        values = {('record_' + key if key in reserved else key): value for key, value in values.items()}
        field_sources = {('record_' + key if key in reserved else key): value
                         for key, value in (field_sources or {}).items()}
        fact = self.fact('inventory.' + category, values, **kw)
        if not fact:
            return
        row = {**fact['value'], 'fact_id': fact['id'], 'scope': fact['scope'],
               'source': fact['source'], 'evidence_class': fact['evidence_class'],
               'status': fact['status'],
               'field_sources': {key: self.reference(**ref) for key, ref in field_sources.items()}}
        self.bundle['inventories'].setdefault(category, []).append(row)


def _operator_context(bundle, *, package_source=None, collected_at=None):
    values = {'client': bundle['client'], 'environment': bundle['environment']}
    raw = _json(values).encode('utf-8')
    when = collected_at or bundle['analyzed_utc']
    source = {'id': _identifier('operator-context', _hash(raw), when, package_source),
              'path': (package_source or {}).get('path', 'operator:analysis-context'),
              'relative_path': 'operator-context', 'source_group': 'operator-context',
              'type': 'manual', 'parser': 'operator_context', 'status': 'parsed',
              'sha256': _hash(raw), 'hash_basis': 'canonical_client_environment_arguments',
              'bytes': len(raw), 'collected_at': when, 'analyzed_at': bundle['analyzed_utc'],
              'note': 'Explicit client/environment selections; not a server observation or authenticity proof.'}
    if package_source:
        source['package'] = _package_reference(package_source)
    bundle['sources'].append(source)
    out = _Output(bundle, source)
    if values['client'] is not None:
        out.fact('identity.client', values['client'], locator='operator-argument:client',
                 method='manual', evidence_class='operator_assertion')
    environment = values['environment']
    if str(environment).strip().casefold() in {'', 'unknown', 'por confirmar', 'unspecified'}:
        environment = None
    out.fact('identity.environment', environment, locator='operator-argument:environment',
             method='manual', evidence_class='operator_assertion')


def _session_sidecar(path):
    sidecar = path.parent / 'runtime-context.csv'
    if not sidecar.is_file():
        return None
    _check_local_path(sidecar)
    before = sidecar.stat()
    if before.st_size > 2 * 1024 * 1024:
        return None
    with sidecar.open('rb') as stream:
        raw = stream.read(2 * 1024 * 1024 + 1)
    after = sidecar.stat()
    if len(raw) > 2 * 1024 * 1024 or before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
        return None
    rows = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    hosts = {safe_value(row.get('host')) for row in rows if row.get('host')}
    if len(hosts) == 1 and None not in hosts:
        return {'host': next(iter(hosts)), 'path': str(sidecar), 'sha256': _hash(raw),
                'locator': 'runtime-context.csv/host column',
                'interpretation': 'Recorded SAS session host; copied files are not authenticated as a live host query.'}
    return None


def _binding(relative, bindings):
    if not bindings:
        return None
    matches = [(str(key), value) for key, value in bindings.items()
               if relative == str(key).rstrip('/') or relative.startswith(str(key).rstrip('/') + '/')]
    return max(matches, key=lambda pair: len(pair[0]))[1] if matches else None


def _check_local_path(path):
    absolute = Path(path).absolute()
    if any(p.is_symlink() for p in (absolute, *absolute.parents)):
        raise ValueError('Symbolic links are not accepted as evidence roots')
    return absolute


def _walk_sources(root):
    for parent, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(name for name in dirs if name not in EXCLUDED and not name.startswith('.')
                         and not (Path(parent) / name).is_symlink())
        for name in sorted(files):
            path = Path(parent) / name
            if name.startswith('.') or path.is_symlink() or not path.is_file():
                continue
            yield path


def analyze_sources(path, *, client, environment='unknown', source_bindings=None):
    """Analyze originals recursively, excluding reports/references/generated trees.

    A binding string is an explicit operator assertion. An object with
    status='inferred' records only a candidate and cannot fill per-host facts.
    """
    root = _check_local_path(path)
    if root.is_file() and root.suffix.lower() in {'.zip', '.json', '.7z'}:
        bundle = load_collection(root)
        if bundle.get('client') is not None and str(bundle['client']).casefold() != str(client).casefold():
            raise ValueError('Collection client does not match the requested case')
        if environment != 'unknown' and bundle.get('environment') != environment:
            raise ValueError('Collection environment does not match the requested case')
        return bundle
    if root.is_dir() and (root / 'collection.json').is_file():
        return analyze_sources(root / 'collection.json', client=client, environment=environment)
    if not root.exists():
        raise FileNotFoundError('Evidence root does not exist')
    bundle = _blank_bundle(client, environment)
    total, count = 0, 0
    paths = _walk_sources(root) if root.is_dir() else [root]
    for item in paths:
        count += 1
        if count > MAX_FILES:
            bundle['events'].append({'kind': 'file_count_limit', 'limit': MAX_FILES})
            break
        relative = item.relative_to(root).as_posix() if root.is_dir() else item.name
        size = item.stat().st_size
        if size > MAX_FILE_BYTES or total + size > MAX_TOTAL_BYTES:
            bundle['events'].append({'kind': 'source_size_limit', 'relative_path': relative,
                                      'bytes': size, 'source_id': None})
            continue
        before = item.stat()
        with item.open('rb') as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
        after = item.stat()
        total += len(raw)
        if len(raw) > MAX_FILE_BYTES or before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
            bundle['events'].append({'kind': 'source_changed_or_limit', 'relative_path': relative})
            continue
        source = {'id': _identifier(relative, _hash(raw)), 'path': str(item), 'relative_path': relative,
                  'source_group': str(PurePosixPath(relative).parent), 'bytes': len(raw), 'sha256': _hash(raw),
                  'collected_at': None, 'analyzed_at': bundle['analyzed_utc'], 'status': 'inventoried'}
        bundle['sources'].append(source)
        out = _Output(bundle, source, _binding(relative, source_bindings))
        if item.name.lower() == 'instructions.html':
            source['parser'] = 'excluded_instructions_html'
            source['status'] = 'not_used'
            out.event('source_excluded', detail='Instructions.html is not an accepted source for this workflow.')
            continue
        try:
            if item.name.lower() in {'setinit.log', 'product-status.log'}:
                sidecar = _session_sidecar(item)
                if sidecar:
                    source['session_host_binding'] = sidecar
            parse_source(raw, out, item.name)
            source['status'] = 'parsed' if source.get('parser') not in {None, 'inventory_only'} else 'inventory_only'
        except (ValueError, UnicodeError, OSError, csv.Error, etree.LxmlError) as exc:
            source['status'] = 'parser_error'
            # Exception messages may contain rejected source content.
            out.event('parser_error', error_type=type(exc).__name__)
    bundle['source_bytes_read'] = total
    _operator_context(bundle)
    _finish(bundle)
    return bundle


def _derive_metadata_csv(bundle):
    """Join selected SAS query attributes without guessing deployment hosts.

    A URI is meaningful only within its exported query set. The parent source
    group (including the package ID for remote collections) and recorded query
    session distinguish sets. Neither establishes the physical host of a
    library or a connection. Rebuilding our own derived rows makes consolidation
    idempotent while allowing attributes arriving in separate files to join.
    """
    from .capture_scope import query_capture_scope
    marker = 'metadata_csv_join_v1'
    derived_ids = {fact['id'] for fact in bundle['facts']
                   if isinstance(fact.get('value'), dict) and fact['value'].get('derivation') == marker}
    bundle['facts'][:] = [fact for fact in bundle['facts'] if fact['id'] not in derived_ids]
    for category, rows in bundle['inventories'].items():
        rows[:] = [row for row in rows if row['fact_id'] not in derived_ids]
    bundle['events'][:] = [event for event in bundle['events'] if event.get('derivation') != marker]
    sources = {source['id']: source for source in bundle['sources']}
    sets = defaultdict(lambda: defaultdict(list))
    for row in bundle['inventories'].get('metadata_rows', []):
        if not row.get('uri') or not row.get('query_type') or row.get('status') != 'confirmed':
            continue
        if not (row.get('attribute') or row.get('association')
                or PurePosixPath(row['source']['path']).name == 'metadata-objects.csv'):
            # Status probes can retain the previous URI while a different
            # query type is being enumerated. They are not object definitions.
            continue
        capture, group, host, collected_at = query_capture_scope(row, sources)
        context = (group, host, collected_at, capture)
        sets[context][row['uri']].append(row)

    def reference(row, *related, derivation=None):
        ref = dict(row['source'])
        refs = [dict(item['source']) for item in related if item['source'] != row['source']]
        if refs:
            ref['related_sources'] = list({_json(item): item for item in refs}.values())
        if derivation:
            ref['derivation'] = derivation
        return ref

    for context, objects in sorted(sets.items(), key=lambda item: _json(item[0])):
        attributes, types, conflicts, associations = {}, {}, {}, {}
        for uri, rows in objects.items():
            declared = {row['query_type'] for row in rows}
            types[uri] = next(iter(declared)) if len(declared) == 1 else None
            values = defaultdict(list)
            associations[uri] = defaultdict(list)
            for row in rows:
                if row.get('attribute') and str(row.get('return_code')) in {'0', '0.0'} and row.get('record_status') in {'ok', 'empty'}:
                    values[row['attribute']].append(row)
                elif row.get('association') and row.get('target_uri'):
                    associations[uri][row['association']].append(row)
            attributes[uri], conflicts[uri] = {}, []
            for attribute, observations in values.items():
                distinct = {_json(row.get('value')) for row in observations}
                if len(distinct) == 1:
                    attributes[uri][attribute] = observations[0]
                else:
                    conflicts[uri].append(attribute)
                    bundle['events'].append({'kind': 'metadata_attribute_conflict', 'derivation': marker,
                                             'source_group': context[0], 'query_session_host': context[1],
                                             'uri': uri, 'attribute': attribute,
                                             'fact_ids': [row['fact_id'] for row in observations],
                                             'resolution': 'No value selected from contradictory query rows.'})
            if len(declared) != 1:
                bundle['events'].append({'kind': 'metadata_type_conflict', 'derivation': marker,
                                         'source_group': context[0], 'uri': uri, 'types': sorted(declared)})

        _derive_query_configuration(bundle, context, objects, attributes, types, conflicts, associations, sources, reference, marker)
        for uri in sorted(objects):
            kind = types[uri]
            if kind not in {'IdentityGroup', 'SASLibrary', 'TCPIPConnection', 'SASClientConnection'}:
                continue
            attr = attributes[uri]
            def value(key):
                return attr.get(key, {}).get('value')
            def fields(mapping):
                return {key: reference(attr[name]) for key, name in mapping.items() if name in attr}
            base = {'object_id': uri, 'derivation': marker, 'query_session_host': context[1],
                    'conflicting_attributes': sorted(conflicts[uri])}
            first = next(iter(attr.values()), objects[uri][0])
            out = _Output(bundle, sources[first['source']['source_id']])
            common = {'host': None, 'line': first['source'].get('line'),
                      'locator': first['source'].get('locator'), 'evidence_class': 'configured_metadata',
                      'recorded_at': sas_query_timestamp(first.get('timestamp'))}
            if kind == 'IdentityGroup':
                out.record('groups', {**base, 'name': value('Name'), 'purpose': None},
                           field_sources=fields({'name': 'Name'}), **common)
            elif kind == 'SASLibrary':
                row = {**base, 'name': value('Name'), 'libref': value('Libref'),
                       'engine': value('Engine'), 'path': None, 'associated_directories': []}
                refs = fields({'name': 'Name', 'libref': 'Libref', 'engine': 'Engine'})
                complete, paths, path_rows = True, [], []
                edges = associations[uri].get('UsingPackages', [])
                for edge in edges:
                    target = edge['target_uri']
                    if types.get(target) != 'Directory' or 'DirectoryName' not in attributes.get(target, {}):
                        complete = False
                        continue
                    directory = attributes[target]['DirectoryName']
                    if not directory.get('value'):
                        complete = False
                        continue
                    paths.append(directory['value'])
                    path_rows.extend([directory, edge])
                    row['associated_directories'].append({'object_id': target, 'path': directory['value'],
                                                         'source': reference(directory, edge)})
                if paths and complete:
                    distinct = sorted(set(paths))
                    row['path'] = distinct[0] if len(distinct) == 1 else distinct
                    refs['path'] = reference(path_rows[0], *path_rows[1:],
                                             derivation='SASLibrary.UsingPackages -> Directory.DirectoryName; all exported targets resolved')
                row['exported_directory_targets_resolved'] = bool(edges) and complete
                out.record('libraries', row, field_sources=refs, **common)
            else:
                row = {**base, 'name': value('Name'), 'product': None, 'host': value('HostName'),
                       'port': value('Port'), 'protocol': value('CommunicationProtocol'),
                       'service': value('Service'), 'url': None, 'operationally_tested': False}
                refs = fields({'name': 'Name', 'host': 'HostName', 'port': 'Port',
                               'protocol': 'CommunicationProtocol', 'service': 'Service'})
                required = ('HostName', 'Port', 'CommunicationProtocol', 'Service')
                if all(name in attr for name in required):
                    host, port, protocol, service = (value(name) for name in required)
                    valid = bool(host and re.fullmatch(r'[A-Za-z0-9_.:-]+', host)
                                 and port and re.fullmatch(r'\d+', port) and 0 < int(port) < 65536
                                 and protocol and re.fullmatch(r'[A-Za-z][A-Za-z0-9+.-]*', protocol)
                                 and (service == '' or service.startswith('/')) and not re.search(r'\s', service))
                    row['syntactically_valid'] = valid
                    if valid:
                        url_host = '[' + host + ']' if ':' in host and not host.startswith('[') else host
                        row['url'] = protocol + '://' + url_host + ':' + port + service
                        refs['url'] = reference(attr['HostName'], *(attr[name] for name in required[1:]),
                                                derivation='CommunicationProtocol://HostName:Port+Service; configured endpoint, not a connectivity test')
                out.record('endpoints', row, field_sources=refs, **common)


def _derive_query_configuration(bundle, context, objects, attributes, types, conflicts, associations, sources, reference, marker):
    """Configuration roots require a selected launcher and explicit owner host.

    The query session host never becomes the component host. Unknown bindings
    remain unassigned just as in the offline XML configuration inventory.
    """
    from .parsers import metadata_component_kind
    from .report_metadata import projected_launch_script
    for uri in sorted(objects):
        if types[uri] != 'ServerComponent' or set(conflicts[uri]) & {'PublicType', 'ClassIdentifier'}:
            continue
        attr = attributes[uri]
        kind = metadata_component_kind(attr.get('PublicType', {}).get('value'),
                                       attr.get('ClassIdentifier', {}).get('value'))
        if not kind:
            continue
        # Cite only attributes that actually establish the selected kind. A
        # generic PublicType may coexist with a recognized ClassIdentifier.
        kind_sources = [row for name, row in attr.items()
                        if (name == 'PublicType' and metadata_component_kind(row.get('value')) == kind)
                        or (name == 'ClassIdentifier' and metadata_component_kind(
                            class_identifier=row.get('value')) == kind)]
        owner = kind_sources[0]
        machine_edges = associations[uri].get('AssociatedMachine', [])
        host_rows, display_rows = [], []
        for edge in machine_edges:
            target = edge['target_uri']
            if (types.get(target) != 'Machine'
                    or set(conflicts.get(target, [])) & {'DNSName', 'HostName', 'Name'}):
                continue
            for key in ('DNSName', 'HostName'):
                row = attributes[target].get(key)
                if row and row.get('value'):
                    host_rows.append((row, edge))
            row = attributes[target].get('Name')
            if row and row.get('value'):
                display_rows.append((row, edge))
        basis = 'AssociatedMachine explicit DNSName/HostName'
        if not host_rows:
            for edge in associations[uri].get('SourceConnections', []):
                target = edge['target_uri']
                if types.get(target) != 'TCPIPConnection':
                    continue
                address = attributes[target].get('HostName')
                if address:
                    host_rows.extend((row, machine_edge, address, edge)
                                     for row, machine_edge in display_rows
                                     if row['value'] == address.get('value'))
            basis = 'AssociatedMachine Name corroborated by the same component SourceConnection HostName; recorded Metadata association, not observed locality'
        names = {rows[0]['value'] for rows in host_rows}
        resolved_machines = {rows[1]['target_uri'] for rows in host_rows}
        complete_host = bool(machine_edges) and all(edge['target_uri'] in resolved_machines for edge in machine_edges)
        host = next(iter(names)) if len(names) == 1 and complete_host else None
        roots, complete_roots = [], True
        for association in ('Properties', 'CustomizedProperties'):
            for edge in associations[uri].get(association, []):
                target = edge['target_uri']
                if types.get(target) != 'Property':
                    continue
                name = attributes[target].get('PropertyName')
                default = attributes[target].get('DefaultValue')
                if 'PropertyName' in conflicts.get(target, []):
                    complete_roots = False
                if not name or name.get('value') not in {'Command', 'CmdLine'}:
                    continue
                script = projected_launch_script(default or {})
                if script:
                    roots.append((str(PurePosixPath(script).parent), default, name, edge))
                else:
                    complete_roots = False
        directories = {row[0] for row in roots}
        root = next(iter(directories)) if len(directories) == 1 and complete_roots else None
        refs = {'kind': reference(owner, *kind_sources[1:])}
        if host:
            primary, *related = host_rows[0]
            related.extend(row for group in host_rows[1:] for row in group)
            refs['registered_host'] = reference(primary, *related, derivation=basis)
        if root:
            _, primary, *related = roots[0]
            related.extend(row for group in roots[1:] for row in group[1:])
            refs['configuration_root'] = reference(primary, *related,
                derivation='Parent of the typed absolute launch-script projection, joined through explicit PropertyName and owner association; file existence not tested')
        if 'Name' in attr:
            refs['component_name'] = reference(attr['Name'])
        for field, values in (('registered_host', names), ('configuration_root', directories)):
            if len(values) > 1:
                bundle['events'].append({'kind': 'metadata_component_binding_conflict', 'derivation': marker,
                    'source_group': context[0], 'query_session_host': context[1], 'uri': uri, 'field': field,
                    'resolution': 'No value selected from contradictory owner bindings.'})
        out = _Output(bundle, sources[owner['source']['source_id']])
        out.record('metadata_configuration_components',
            {'component_id': uri, 'component_name': attr.get('Name', {}).get('value'), 'kind': kind,
             'registered_host': host, 'configuration_root': root, 'host_association_basis': basis,
             'configuration_root_basis': 'Parent of the recorded absolute SAS launch script; file existence not tested',
             'operationally_tested': False, 'derivation': marker, 'query_session_host': context[1]},
            host=host, evidence_class='configured_metadata', field_sources=refs,
            line=owner['source'].get('line'), locator=owner['source'].get('locator'),
            recorded_at=sas_query_timestamp(owner.get('timestamp')))


_FILE_RECORD_CONTEXT_FIELDS = {
    'sas.startup.guard_observation': ('path', 'test', 'negated'),
    'sas.service.source_effects': ('kind', 'name', 'statement_line'),
    'sas.library_startup': ('kind', 'name', 'statement_line'),
    'sas.log_locations': ('appender', 'property', 'record_type'),
    'system.resource_limits': ('domain', 'limit_type', 'item'),
    'collection.file_parse': ('mode',),
    'sas.metadata_backup': ('record_type', 'configuration_element', 'property'),
    'sas.deployment_backup': ('record_type', 'property'),
    'sas.logging.appenders': ('record_type', 'appender'),
    'sas.logging.references': ('record_type', 'owner_type', 'owner', 'target_appender'),
    'sas.environment_references': ('record_type', 'environment_element', 'interface_type'),
}


def _scalar_identity(fact):
    """Compare settings within their declared file/record applicability.

    Host facts (OS, identity, SAS version, etc.) still conflict across files.
    A setting in one server's configuration cannot invalidate another server
    instance's setting on the same physical machine.
    """
    scope, key = fact.get('scope', {}), fact['key']
    path, item = None, None
    value = fact.get('value')
    if key.startswith('configuration.') or key in _FILE_RECORD_CONTEXT_FIELDS:
        path = fact.get('source', {}).get('path')
        if key.startswith('configuration.'):
            locator = fact.get('source', {}).get('locator') or ''
            # Ant task branches declare alternative/conditional values. Their
            # recorded branch is context, never proof a condition executed.
            branches = list(re.finditer(r'/(?:if|then|else|elseif|target|condition)\[\d+\]', locator))
            if locator.startswith('/') and branches:
                item = _json({'xml_declaration_context': locator[:branches[-1].end()],
                              'applicability_evaluated': False})
        if isinstance(value, dict):
            names = _FILE_RECORD_CONTEXT_FIELDS.get(key, ())
            item = _json({name: value.get(name) for name in names}) if names else None
    return (key, scope.get('host'), scope.get('component'),
            scope.get('source_group') if not scope.get('host') else None,
            fact.get('evidence_class'), path, item)


def _finish(bundle):
    # A supplied directory binding contradicted by a local-host declaration is
    # not a trustworthy binding for the adjacent unlabelled registry either.
    rejected_bindings = {(s['source_group'], s.get('host_binding', {}).get('host'))
                         for s in bundle['sources'] if s.get('host_binding_conflict')}
    rejected_sources = set()
    for source in bundle['sources']:
        if (source['source_group'], source.get('host_binding', {}).get('host')) in rejected_bindings:
            source['host_binding_conflict'] = True
            rejected_sources.add(source['id'])
    changed_ids = {}
    for fact in bundle['facts']:
        if fact['source']['source_id'] in rejected_sources:
            old_id = fact['id']
            fact['scope']['host'] = None
            if fact['status'] == 'confirmed':
                fact['status'] = 'conflict'
            fact['validation'] = {'status': 'source_binding_conflict'}
            fact['id'] = _identifier(fact['key'], fact['value'], fact['scope'], fact['source'])
            changed_ids[old_id] = fact['id']
    for rows in bundle['inventories'].values():
        for row in rows:
            if row['fact_id'] in changed_ids:
                row['fact_id'] = changed_ids[row['fact_id']]
                if row['status'] == 'confirmed':
                    row['status'] = 'conflict'
    _derive_metadata_csv(bundle)
    # Keep all observations. Duplicate reports identify redundancy without
    # erasing independent evidence or choosing a preferred source silently.
    source_groups = defaultdict(list)
    source_origins = defaultdict(set)
    for source in bundle['sources']:
        # A package fingerprint is a fallback provenance anchor, not evidence
        # that every unhashed original file has identical content.
        if source.get('hash_basis') != 'collection_payload':
            origin = (source['path'], source.get('collection_host'))
            # Legacy collectors kept one source record per field locator.
            # Repeated coordinates are not additional duplicate files.
            if origin not in source_origins[source['sha256']]:
                source_origins[source['sha256']].add(origin)
                source_groups[source['sha256']].append(source['id'])
    duplicate_sources = [ids for ids in source_groups.values() if len(ids) > 1]
    facts_by_value, scalar_groups = defaultdict(list), defaultdict(list)
    for fact in bundle['facts']:
        scope = fact.get('scope', {})
        facts_by_value[_json([fact['key'], scope, fact.get('value'), fact.get('evidence_class')])].append(fact['id'])
        if (not fact['key'].startswith('inventory.')
                and fact['key'] not in {'sas.plan_step', 'configuration.MACHINE_SELECTION'}
                and not (fact['key'] == 'configuration.include'
                         and fact.get('source', {}).get('locator') == '%include literal')
                and fact['status'] in {'confirmed', 'conflict'}):
            ident = _scalar_identity(fact)
            scalar_groups[ident].append(fact)
    conflicts = []
    for ident, facts in scalar_groups.items():
        if len({_json(f['value']) for f in facts}) > 1:
            conflicts.append({'key': ident[0], 'host': ident[1], 'component': ident[2],
                              'source_group': ident[3], 'evidence_class': ident[4],
                              'source_path': ident[5], 'record_context': ident[6],
                              'fact_ids': [f['id'] for f in facts],
                              'resolution': 'No automatic winner; source context and explicit confirmation required.'})
            for fact in facts:
                fact['status'] = 'conflict'
                fact['validation'] = {**fact.get('validation', {}), 'status': 'conflicting_observations'}
    comparisons = []
    sources = {s['id']: s for s in bundle['sources']}
    by_group = defaultdict(lambda: defaultdict(set))
    for row in bundle['inventories'].get('products', []):
        source = sources.get(row['source']['source_id'], {})
        parser = source.get('parser')
        if parser in {'deployment_registry_xml', 'deployment_registry_text'}:
            by_group[row['scope']['source_group']][parser].add((row.get('platform'), row.get('product_id'), row.get('version')))
    for group, views in by_group.items():
        left, right = views.get('deployment_registry_xml'), views.get('deployment_registry_text')
        if left is not None and right is not None:
            comparisons.append({'source_group': group, 'kind': 'registry_xml_vs_formatted_text',
                                'xml_product_keys': len(left), 'text_product_keys': len(right),
                                'xml_only': [list(x) for x in sorted(left - right)],
                                'text_only': [list(x) for x in sorted(right - left)],
                                'status': 'consistent' if left == right else 'different',
                                'interpretation': 'Same supplied group, not proof of a shared physical source or snapshot date.'})
    for source in bundle['sources']:
        source['record_sha256'] = _hash(_json({k: v for k, v in source.items() if k != 'record_sha256'}).encode('utf-8'))
    for fact in bundle['facts']:
        fact['record_sha256'] = _hash(_json({k: v for k, v in fact.items() if k != 'record_sha256'}).encode('utf-8'))
    bundle['validation'] = {'duplicate_sources': duplicate_sources,
                             'duplicate_observations': [ids for ids in facts_by_value.values() if len(ids) > 1],
                             'conflicts': conflicts, 'inventory_comparisons': comparisons,
                             'source_status_counts': dict(Counter(s['status'] for s in bundle['sources'])),
                             'fact_status_counts': dict(Counter(f['status'] for f in bundle['facts'])),
                             'inventory_counts': {k: len(v) for k, v in bundle['inventories'].items()},
                             'source_count': len(bundle['sources']),
                             'input_source_count': sum(s.get('parser') != 'operator_context' for s in bundle['sources']),
                             'fact_count': len(bundle['facts']),
                             'configured_host_count': len(bundle['hosts'])}
    bundle['validation']['integrity'] = validate_bundle(bundle)


def validate_bundle(bundle):
    errors = []
    # Every record still undergoes the same safety and integrity checks. Only
    # repeated immutable strings share sanitation work inside this one call;
    # dictionaries/lists and subsequent validations are always re-evaluated.
    string_cache = {}
    def checked_value(value):
        return safe_value(value, _string_cache=string_cache)
    if bundle.get('schema') != SCHEMA:
        errors.append('unsupported_schema')
    verification_records = set()
    for number, package in enumerate(bundle.get('collection_packages', [])):
        if not isinstance(package, dict) or checked_value(package) != package:
            errors.append('unsafe_collection_package:' + str(number))
        if not isinstance(package, dict):
            continue
        if 'verification' in package:
            verification_records.add(_json([package.get('path'), package.get('sha256'),
                _hash(_json(package['verification']).encode('utf-8'))]))
    sources = {}
    for source in bundle.get('sources', []):
        if source.get('id') in sources:
            errors.append('duplicate_source_id:' + str(source.get('id')))
        sources[source.get('id')] = source
        if checked_value(source) != source:
            errors.append('unsafe_source_metadata:' + str(source.get('id')))
        package = source.get('package') or {}
        if 'verification_ref' in package:
            ref = package['verification_ref']
            if (not isinstance(ref, dict) or ref.get('path') != package.get('path')
                    or ref.get('sha256') != package.get('sha256')
                    or _json([ref.get('path'), ref.get('sha256'), ref.get('verification_sha256')]) not in verification_records):
                errors.append('source_package_verification_mismatch:' + str(source.get('id')))
        if source.get('record_sha256'):
            expected = _hash(_json({k: v for k, v in source.items() if k != 'record_sha256'}).encode('utf-8'))
            if source['record_sha256'] != expected:
                errors.append('source_record_integrity:' + str(source.get('id')))
    source_ids = set(sources)
    fact_ids = set()
    facts = {}
    for fact in bundle.get('facts', []):
        if fact.get('status') not in STATUSES:
            errors.append('invalid_fact_status:' + str(fact.get('id')))
        if fact.get('method') not in {'automatic', 'manual'}:
            errors.append('invalid_fact_method:' + str(fact.get('id')))
        if not fact.get('source', {}).get('source_id') in source_ids:
            errors.append('missing_fact_source:' + str(fact.get('id')))
        else:
            declared = sources[fact['source']['source_id']]
            if fact['source'].get('sha256') != declared.get('sha256'):
                errors.append('fact_source_hash_mismatch:' + str(fact.get('id')))
            if fact['source'].get('path') != declared.get('path'):
                errors.append('fact_source_path_mismatch:' + str(fact.get('id')))
            if (fact['source'].get('hash_basis')
                    and fact['source']['hash_basis'] != declared.get('hash_basis')):
                errors.append('fact_source_hash_basis_mismatch:' + str(fact.get('id')))
        if fact.get('id') in fact_ids:
            errors.append('duplicate_fact_id:' + str(fact.get('id')))
        fact_ids.add(fact.get('id'))
        facts[fact.get('id')] = fact
        if fact.get('id') != _identifier(fact.get('key'), fact.get('value'), fact.get('scope'), fact.get('source')):
            errors.append('fact_identity_mismatch:' + str(fact.get('id')))
        if fact.get('record_sha256'):
            expected = _hash(_json({k: v for k, v in fact.items() if k != 'record_sha256'}).encode('utf-8'))
            if fact['record_sha256'] != expected:
                errors.append('fact_record_integrity:' + str(fact.get('id')))
        if SECRET_KEY.search(fact.get('key', '')) or checked_value(fact.get('value')) != fact.get('value'):
            errors.append('unsafe_fact_value:' + str(fact.get('id')))
        if checked_value(fact.get('scope')) != fact.get('scope') or checked_value(fact.get('source')) != fact.get('source'):
            errors.append('unsafe_fact_context:' + str(fact.get('id')))
    for category, rows in bundle.get('inventories', {}).items():
        for row in rows:
            if row.get('fact_id') not in fact_ids:
                errors.append('missing_inventory_fact:' + category)
            else:
                fact = facts[row['fact_id']]
                row_payload = {k: v for k, v in row.items() if k not in
                               {'fact_id', 'scope', 'source', 'evidence_class', 'status', 'field_sources'}}
                if not isinstance(fact['value'], dict) or row_payload != fact['value']:
                    errors.append('inventory_fact_value_mismatch:' + category)
                if row.get('source') != fact['source'] or row.get('scope') != fact['scope']:
                    errors.append('inventory_fact_context_mismatch:' + category)
                if row.get('status') != fact['status'] or row.get('evidence_class') != fact['evidence_class']:
                    errors.append('inventory_fact_status_mismatch:' + category)
                for key, ref in row.get('field_sources', {}).items():
                    references = [ref]
                    # A joined field can depend on attributes and associations
                    # from separate files; every referenced file must be part
                    # of the declared, hash-linked source set.
                    checked = 0
                    while references:
                        current = references.pop()
                        checked += 1
                        if checked > MAX_FILES or not isinstance(current, dict):
                            errors.append('invalid_inventory_field_source:' + category)
                            break
                        declared = sources.get(current.get('source_id'))
                        if (key not in fact['value'] or not declared
                                or checked_value(current) != current
                                or current.get('sha256') != declared.get('sha256')
                                or current.get('path') != declared.get('path')
                                or (current.get('hash_basis')
                                    and current['hash_basis'] != declared.get('hash_basis'))
                                or not (current.get('locator') or current.get('line') or current.get('command'))):
                            errors.append('inventory_field_source_mismatch:' + category)
                        related = current.get('related_sources', [])
                        if not isinstance(related, list):
                            errors.append('invalid_inventory_related_sources:' + category)
                            break
                        references.extend(related)
    return {'passed': not errors, 'errors': errors,
            'checks': ['schema', 'source_links', 'fact_statuses', 'fact_identity', 'selected_value_safety', 'inventory_links']}


KEY_ALIASES = {
    'system.cpu_count': 'system.cpu.count', 'system.cores': 'system.cpu.cores',
    'system.logical_cpus': 'system.cpu.logical', 'system.processor_mhz': 'system.cpu.speed',
    'system.memory_bytes': 'system.memory.bytes', 'system.filesystems': 'system.storage',
    'system.interfaces': 'system.network', 'sas.paths.home': 'sas.home',
    'sas.paths.config': 'sas.config_root', 'sas.paths.plan': 'sas.plan_file',
    'sas.paths.depot': 'sas.depot', 'sas.version': 'sas.version', 'sas.maintenance': 'sas.release',
    'sas.order': 'software_order.order_number', 'sas.installer_recorded': 'sas.installer_account',
}
COLLECTION_CATEGORIES = {'sas.products': 'products', 'sas.hotfixes': 'hotfixes',
                         'sas.startup.services': 'startup_services',
                         'sas.startup.statements': 'startup_statements',
                         'sas.service.source_effects': 'service_source_effects',
                         'sas.service.actions': 'service_actions',
                         'sas.service.runtime_identity': 'service_runtime_identities',
                         'sas.startup.assessment': 'startup_assessments',
                         'sas.components': 'discovered_components',
                         'sas.web_application_inventory': 'web_application_inventory',
                         'sas.log_directory_inventory': 'configuration_file_references',
                         'sas.maintenance': 'maintenance',
                         'sas.configuration': 'configuration', 'sas.services': 'services',
                         'sas.jvm.options': 'jvm_options', 'inventory.jvm_options': 'jvm_options',
                         'sas.configuration.expressions': 'configuration_expressions',
                         'sas.configuration.source_text': 'configuration_source_text',
                         'inventory.configuration_source_text': 'configuration_source_text',
                         'inventory.configuration_expressions': 'configuration_expressions',
                         'inventory.configuration_instructions': 'configuration_instructions',
                         'security.authentication': 'authentication',
                         'inventory.authentication_configuration': 'authentication_configuration',
                         'sas.ports': 'ports', 'sas.libraries': 'libraries',
                         'sas.runtime': 'runtime_rows', 'sas.metadata': 'metadata_rows',
                         'sas.license': 'licenses', 'sas.supplied_license': 'licenses',
                         'sas.licensed_products': 'licensed_products',
                         'sas.planned_machines': 'planned_machines',
                         'sas.planned_components': 'planned_components',
                         'sas.planned_deployments': 'planned_deployments',
                         'security.certificates': 'certificates', 'sas.installation_logs': 'installation_logs'}


def _adapt_collection(collection, package_source):
    deferred = package_source.get('report_identity_deferred') is True
    bundle = _blank_bundle(collection.get('client'), collection.get('environment'),
                           allow_missing_client=deferred)
    if deferred:
        bundle['report_identity_pending'] = True
    hostname = collection.get('hostname')
    when = collection.get('collected_utc')
    package_id = collection.get('collection_id') or _identifier(package_source, when)
    package_reference = _package_reference(package_source)
    source_index = {}
    configuration_by_file = defaultdict(lambda: defaultdict(list))
    for item in collection.get('facts', []):
        value = item.get('value')
        if item.get('key') == 'sas.configuration' and isinstance(value, dict) and value.get('key'):
            configuration_by_file[(item.get('source') or {}).get('file')][value['key']].append(value.get('value'))
    for item in collection.get('facts', []):
        src = item.get('source') or {}
        host = item.get('host')
        # A source identifies one captured file/command. Per-observation
        # coordinates belong in fact references, not repeated catalog entries.
        # Joined input graphs can include distinct source coordinates and stay
        # separate so their full provenance remains attached unchanged.
        capture = src if src.get('related_sources') else {k: v for k, v in src.items() if k not in {'line', 'locator'}}
        source_key = _json([capture, package_id, package_source.get('path'),
                            package_source.get('sha256'), when])
        source = source_index.get(source_key)
        if source is None:
            command = src.get('command')
            source_path = safe_value(src.get('file') or src.get('path') or 'command:' + _json(command))
            source_path = source_path or 'omitted_unsafe_source_location'
            filename = PurePosixPath(source_path).name.lower()
            parser = ('deployment_registry_text' if filename == 'deploymentregistry.txt' else
                      'deployment_registry_xml' if filename == 'registry.xml' or filename.startswith('registry_') and filename.endswith('.xml') else
                      'linux_collector_fact')
            source_group = package_id + ':' + str(PurePosixPath(source_path).parent) if src.get('file') else package_id
            source = {'id': _identifier(package_id, source_key), 'path': source_path,
                      'relative_path': source_path, 'source_group': source_group,
                      'sha256': src.get('sha256') or package_source.get('sha256'),
                      'hash_basis': 'source_content' if src.get('sha256') else 'collection_payload',
                      'bytes': None, 'parser': parser, 'status': 'parsed',
                      'collected_at': src.get('collected_utc') or when, 'analyzed_at': bundle['analyzed_utc'],
                      'collection_host': src.get('collection_host') or hostname,
                      'package': package_reference, 'command': safe_value(command)}
            if src.get('sanitized_from'):
                source['sanitized_from'] = src['sanitized_from']
            if isinstance(src.get('related_sources'), list) and src['related_sources']:
                primary = {key: value for key, value in src.items() if key != 'related_sources'}
                payload = (item.get('validation') or {}).get('shell_payload')
                if payload:
                    primary['payload'] = payload
                # Linux joins use original capture identities rather than the
                # source_id references used by normalized Metadata joins. Keep
                # every input in both the source and fact reference so hashes
                # and paths survive adaptation, conflicts and JSON round trips.
                source['input_sources'] = safe_value([primary, *src['related_sources']])
            source_index[source_key] = source
            bundle['sources'].append(source)
        out = _Output(bundle, source)
        out.scope['host'] = host
        original_key = item.get('key')
        key = (original_key if original_key == 'sas.maintenance' and isinstance(item.get('value'), dict)
               else KEY_ALIASES.get(original_key, original_key))
        if not key:
            continue
        status = item.get('status', 'not_found')
        if status not in STATUSES:
            status = 'error'
        common = {'host': host, 'locator': src.get('locator'), 'line': src.get('line'),
                  'status': status, 'method': item.get('method', 'automatic'),
                  'evidence_class': item.get('evidence_class') or ('live_system' if host else 'offline_file_observation'),
                  'validation': safe_value(item.get('validation') or {})}
        category = COLLECTION_CATEGORIES.get(key)
        if category and isinstance(item.get('value'), dict):
            values = dict(item['value'])
            if category in {'runtime_rows', 'metadata_rows'}:
                common['recorded_at'] = sas_query_timestamp(values.get('timestamp'))
            if category == 'products':
                values.setdefault('name', values.get('displayname') or values.get('display_name'))
                values.setdefault('installation_path', values.get('location'))
                values.setdefault('registry_status', values.get('status'))
                values.setdefault('order_number', values.get('order'))
                values.setdefault('registry_timestamp', values.get('timestamp'))
                values.setdefault('installation_log', values.get('logfile'))
            elif category in {'hotfixes', 'maintenance'}:
                values.setdefault('version', values.get('product_version'))
                values.setdefault('name', values.get('displayname'))
                if category == 'hotfixes' and not values.get('id'):
                    match = re.search(r'(?i)hotfix\s+(\S+)', values.get('displayname') or '')
                    values['id'] = match[1] if match else None
            elif category == 'services':
                values.setdefault('name', values.get('Id'))
                values.setdefault('run_as', values.get('User'))
                values.setdefault('depends_on', values.get('Requires'))
                values.setdefault('state', values.get('ActiveState'))
                values.setdefault('start_mode', values.get('UnitFileState'))
                values.setdefault('script_location', values.get('init_script'))
                if isinstance(values.get('arguments'), dict):
                    values.setdefault('operands', values['arguments'].get('options'))
                    values['arguments_omitted'] = values['arguments'].get('omitted_arguments', False)
            elif category == 'ports':
                setting_key = values.get('key') or values.get('property') or ''
                prefix = setting_key.rsplit('.', 1)[0]
                candidates = configuration_by_file[src.get('file')]
                def single(key):
                    choices = {_json(v): v for v in candidates.get(key, [])}
                    return next(iter(choices.values())) if len(choices) == 1 else None
                target = values.get('target_host') or single(prefix + '.host') or single(prefix + '.hostname')
                values.setdefault('port', values.get('value'))
                values.setdefault('product', None)
                values['target_host'] = target
                values['source_host'] = host
                common['host'] = target
            elif category == 'licenses':
                if values.get('expiry_date'):
                    values['expiry_date'] = _sas_date(values['expiry_date'])
                values.setdefault('products', [])
                values['applied_to_host'] = None
                if original_key == 'sas.supplied_license':
                    common.update(host=None, evidence_class='supplied_license')
                    values.pop('reported_session_host', None)
                    if values.get('birthday'):
                        values['birthday'] = _sas_date(values['birthday'])
                    values['interpretation'] = 'Supplied licence file, not proof of application, installation or support entitlement.'
                    source['authorization_material_exported'] = False
                else:
                    values['reported_session_host'] = host
                    values['interpretation'] = 'Selected SETINIT output in the recorded SAS session; source ownership and query errors remain explicit.'
            elif category == 'licensed_products':
                common.update(host=None, evidence_class='supplied_license')
                if values.get('expiry_date'):
                    values['expiry_date'] = _sas_date(values['expiry_date'])
            elif category.startswith('planned_'):
                common.update(host=None, evidence_class='planned_configuration')
            elif category == 'runtime_rows' and values.get('kind') == 'product_status':
                category = 'products'
                values['name'] = values.get('product')
                values['version'] = '; '.join(label + ': ' + values[key] for key, label in
                                               [('custom_version', 'Custom'), ('image_version', 'Image')]
                                               if values.get(key))
            field_sources = {key: {'line': line, 'locator': 'selected-log-field:' + key}
                             for key, line in values.get('field_lines', {}).items()}
            field_sources.update({key: {'locator': locator} for key, locator in values.get('field_locators', {}).items()})
            if original_key == 'sas.supplied_license':
                products = []
                for product in values.get('products', []):
                    if not isinstance(product, dict):
                        continue
                    fields = product.get('field_lines', {})
                    selected_product = {key: value for key, value in product.items() if key not in {'field_lines', 'line'}}
                    if selected_product.get('expiry_date'):
                        selected_product['expiry_date'] = _sas_date(selected_product['expiry_date'])
                    product_source = {**common, 'line': product.get('line') or src.get('line'),
                                      'locator': 'tletter:line:' + str(product['line']) if product.get('line') else src.get('locator')}
                    out.record('licensed_products', selected_product,
                               field_sources={key: {'line': line, 'locator': 'tletter-field:' + key}
                                              for key, line in fields.items()}, **product_source)
                    products.append(selected_product)
                values['products'] = products
            out.record(category, values, field_sources=field_sources, **common)
            if original_key == 'sas.supplied_license':
                for field, normalized in [('site_name', 'identity.customer_name'), ('order_number', 'software_order.order_number')]:
                    if values.get(field):
                        selected = {**common, **field_sources.get(field, {})}
                        out.fact(normalized, values[field], **selected)
            if category == 'configuration' and values.get('key'):
                out.fact('configuration.' + values['key'], values.get('value'), **common)
                mapped = {'SAS_HOME': 'sas.home', 'CUSTOMIZED_PLAN_PATH': 'sas.plan_file',
                          'SAS_INSTALLATION_DATA': 'sas.sid_file', 'MACHINE_SELECTION': 'sas.plan_step'}.get(values['key'])
                if mapped:
                    out.fact(mapped, values.get('value'), **common)
            elif category == 'runtime_rows' and values.get('status') in {'ok', 'information'}:
                runtime_key = values.get('key')
                if runtime_key:
                    mapped = {'SYSVLONG4': 'sas.release', 'SYSVER': 'sas.version'}.get(runtime_key, 'configuration.' + runtime_key)
                    out.fact(mapped, values.get('value'), **common)
                if values.get('libref'):
                    out.record('libraries', {'name': None, 'libref': values['libref'],
                               'engine': values.get('engine'), 'path': values.get('path')}, **common)
        elif key == 'sas.plan' and isinstance(item.get('value'), dict):
            common.update(host=None, evidence_class='planned_configuration')
            value = item['value']
            if value.get('key'):
                out.fact('plan.' + value['key'], value.get('value'), **common)
                mapped = {'CustomerName': 'identity.customer_name', 'OrderNumber': 'software_order.order_number',
                          'SiteID': 'software_order.site_number', 'TSSiteNumber': 'software_order.technical_support_site',
                          'SasVersion': 'sas.version', 'MaintLevel': 'sas.release',
                          'plan_name': 'sas.plan_name'}.get(value['key'])
                if mapped:
                    out.fact(mapped, value.get('value'), **common)
        else:
            out.fact(key, item.get('value'), **common)
    if hostname and collection.get('mode') != 'offline_files_only' and any(f['scope'].get('host') for f in bundle['facts']):
        bundle['hosts'].append({'hostname': hostname, 'fqdn': None, 'roles': collection.get('roles', []),
                                'identity_basis': 'collector_host', 'source_ids': [s['id'] for s in bundle['sources']]})
    for event in collection.get('events', collection.get('validation', {}).get('events', [])):
        bundle['events'].append({'kind': 'collector_event', 'package_id': package_id, 'event': safe_value(event)})
    bundle['collection_packages'] = [{**package_source, 'collection_id': package_id,
                                      'hostname': hostname, 'mode': collection.get('mode'),
                                      'collected_utc': when,
                                      'collector_version': collection.get('collector_version')}]
    bundle['collector_validation'] = safe_value(collection.get('validation', {}))
    from .registry_details import enrich_current_registry
    enrich_current_registry(bundle, package_id)
    _operator_context(bundle, package_source=package_source, collected_at=when)
    _finish(bundle)
    return bundle


def _valid_member(name):
    path = PurePosixPath(name)
    return bool(name) and bool(path.parts) and not (path.is_absolute() or '..' in path.parts or '\\' in name or '\x00' in name
                               or ':' in path.parts[0] or name.rstrip('/') != str(path))


def _package_files(root):
    count = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            if (Path(parent) / name).is_symlink():
                raise ValueError('Symbolic links are not accepted in collection packages')
        for name in sorted(files):
            count += 1
            if count > MAX_FILES:
                raise ValueError('Package file count limit')
            path = Path(parent) / name
            if not path.is_file():
                raise ValueError('Special files are not accepted in collection packages')
            yield path


def _encoded_prefix(raw):
    return raw.startswith(_ENCODED_PREFIX)


def _normalized_envelope_path(path):
    candidate = path / 'collection.json' if path.is_dir() else path
    if candidate.suffix.lower() != '.json' or not candidate.is_file():
        return False
    _check_local_path(candidate)
    with candidate.open('rb') as stream:
        return _encoded_prefix(stream.read(len(_ENCODED_PREFIX)))


def _member_limit(name, prefix):
    if PurePosixPath(name).name == 'collection.json' and _encoded_prefix(prefix):
        return min(MAX_NORMALIZED_STORED_BYTES, MAX_TOTAL_BYTES)
    return MAX_FILE_BYTES


def _collection_json(raw):
    collection = json_storage.decode_database_json(raw)
    if not isinstance(collection, dict):
        raise ValueError('Collection JSON must contain an object')
    if _encoded_prefix(raw) and collection.get('schema') != SCHEMA:
        raise ValueError('Compressed collection must contain normalized evidence')
    return collection


def write_collection_json(bundle, path):
    """Keep legacy small JSON and encode large normalized evidence losslessly."""
    encoded = json_storage.encode_database_json(bundle).encode('utf-8')
    limit = (min(MAX_NORMALIZED_STORED_BYTES, MAX_TOTAL_BYTES)
             if _encoded_prefix(encoded) else MAX_FILE_BYTES)
    if len(encoded) + 1 > limit:
        raise ValueError('Normalized collection exceeds its stored byte limit')
    path = Path(path)
    with path.open('xb') as stream:
        path.chmod(0o600)
        stream.write(encoded)
        stream.write(b'\n')
    return path


def _verified_payloads(path):
    """Read a package without extraction; verify manifest and all SHA256SUMS."""
    path = _check_local_path(path)
    payloads = {}
    if path.is_dir():
        for file in _package_files(path):
            relative = file.relative_to(path).as_posix()
            before = file.stat()
            total = sum(len(v) for v in payloads.values())
            if total + before.st_size > MAX_TOTAL_BYTES:
                raise ValueError('Package total byte limit')
            with file.open('rb') as handle:
                prefix = handle.read(len(_ENCODED_PREFIX))
                limit = _member_limit(relative, prefix)
                if before.st_size > limit:
                    raise ValueError('Package member byte limit')
                raw = prefix + handle.read(min(limit, MAX_TOTAL_BYTES - total) + 1 - len(prefix))
            after = file.stat()
            if len(raw) > limit or total + len(raw) > MAX_TOTAL_BYTES:
                raise ValueError('Package byte limit while reading')
            if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
                raise ValueError('Package changed while reading')
            payloads[relative] = raw
    else:
        with ZipFile(path) as archive:
            if len(archive.infolist()) > MAX_FILES:
                raise ValueError('Package file count limit')
            names = set()
            for entry in archive.infolist():
                if not _valid_member(entry.filename) or entry.filename in names:
                    raise ValueError('Invalid or duplicate ZIP member path')
                names.add(entry.filename)
                mode = (entry.external_attr >> 16) & 0o170000
                if mode not in {0, 0o100000, 0o040000}:
                    raise ValueError('Links and special ZIP members are not supported')
                if entry.is_dir():
                    continue
                if sum(len(v) for v in payloads.values()) + entry.file_size > MAX_TOTAL_BYTES:
                    raise ValueError('Package expanded byte limit')
                with archive.open(entry) as stream:
                    prefix = stream.read(len(_ENCODED_PREFIX))
                    limit = _member_limit(entry.filename, prefix)
                    if entry.file_size > limit:
                        raise ValueError('Package member byte limit')
                    raw = prefix + stream.read(limit + 1 - len(prefix))
                if len(raw) != entry.file_size or len(raw) > limit:
                    raise ValueError('Package member byte limit while reading')
                payloads[entry.filename] = raw
    if sum(len(v) for v in payloads.values()) > MAX_TOTAL_BYTES:
        raise ValueError('Package total byte limit')
    if 'collection.json' not in payloads:
        prefixes = {name.split('/')[0] for name in payloads}
        if len(prefixes) == 1:
            prefix = next(iter(prefixes)) + '/'
            payloads = {name[len(prefix):]: raw for name, raw in payloads.items() if name.startswith(prefix)}
    if any(name != 'collection.json' and len(raw) > MAX_FILE_BYTES for name, raw in payloads.items()):
        raise ValueError('Package member byte limit outside normalized collection')
    if not {'collection.json', 'manifest.json', 'SHA256SUMS'}.issubset(payloads):
        raise ValueError('Collection package requires collection.json, manifest.json and SHA256SUMS')
    manifest = json.loads(payloads['manifest.json'])
    if manifest.get('schema') not in {'sas94-collection-manifest-v1', 'sas94-delivery-v1'}:
        raise ValueError('Unsupported collection manifest')
    seen = set()
    for row in manifest.get('files', []):
        name = row.get('path')
        if not name or not _valid_member(name) or name in seen:
            raise ValueError('Invalid or duplicate manifest path')
        seen.add(name)
        if name not in payloads or len(payloads[name]) != row.get('bytes') or _hash(payloads[name]) != row.get('sha256'):
            raise ValueError('Collection manifest integrity mismatch')
    if seen != set(payloads) - {'manifest.json', 'SHA256SUMS'}:
        raise ValueError('Collection manifest does not cover all payloads')
    checksum_names = set()
    for line in payloads['SHA256SUMS'].decode('utf-8-sig').splitlines():
        digest, separator, name = line.partition('  ')
        if not separator or name in checksum_names or name not in payloads or _hash(payloads[name]) != digest:
            raise ValueError('Collection checksum mismatch')
        checksum_names.add(name)
    if checksum_names != set(payloads) - {'SHA256SUMS'}:
        raise ValueError('Checksum list does not cover all collection files')
    return payloads


def load_collection(path, *, temp_parent=None, _package_origin=None):
    """Load verified Linux packages or normalized local evidence JSON."""
    path = _check_local_path(path)
    if path.is_file() and path.suffix.lower() == '.7z':
        from .sevenzip import load_sevenzip
        return load_sevenzip(path, temp_parent=temp_parent)
    from .shell_collection import is_shell_collection, read_shell_collection
    if not _normalized_envelope_path(path) and is_shell_collection(path):
        collection, source = read_shell_collection(path)
        if _package_origin:
            source.update(_package_origin)
        bundle = _adapt_collection(collection, source)
        if not validate_bundle(bundle)['passed']:
            raise ValueError('Shell collection failed normalized evidence integrity checks')
        bundle['package_verification'] = copy.deepcopy(source['verification'])
        return bundle
    if path.is_file() and path.name == 'collection.json' and (path.parent / 'manifest.json').exists():
        # Authenticate packaged bytes before allocating the normalized object;
        # do not decode a large collection twice to recognize its envelope.
        payloads = _verified_payloads(path.parent)
    elif path.is_file() and path.suffix.lower() == '.json':
        limit = (min(MAX_NORMALIZED_STORED_BYTES, MAX_TOTAL_BYTES)
                 if _normalized_envelope_path(path) else MAX_FILE_BYTES)
        before = path.stat()
        if before.st_size > limit:
            raise ValueError('Evidence JSON exceeds byte limit')
        with path.open('rb') as stream:
            raw = stream.read(limit + 1)
        after = path.stat()
        if len(raw) > limit or before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
            raise ValueError('Evidence JSON changed or exceeded its byte limit while reading')
        data = _collection_json(raw)
        if data.get('schema') == SCHEMA and not (path.parent / 'manifest.json').exists():
            report = validate_bundle(data)
            if not report['passed']:
                raise ValueError('Normalized evidence JSON failed integrity checks')
            data['package_verification'] = {'verified': False, 'reason': 'Standalone JSON; structural checks only, no package envelope.'}
            return data
        if path.name == 'collection.json' or data.get('schema') == SCHEMA:
            del data
            payloads = _verified_payloads(path.parent)
        else:
            raise ValueError('Unsupported JSON source')
    else:
        payloads = _verified_payloads(path)
    collection = _collection_json(payloads['collection.json'])
    if collection.get('schema') == SCHEMA:
        report = validate_bundle(collection)
        if not report['passed']:
            raise ValueError('Normalized package failed structural validation')
        collection['package_verification'] = {'verified': True, 'manifest_sha256': _hash(payloads['manifest.json'])}
        return collection
    if collection.get('schema') != 'sas94-collection-v1':
        raise ValueError('Unsupported collection schema')
    source = {'path': str(path), 'sha256': _hash(payloads['collection.json']),
              'manifest_sha256': _hash(payloads['manifest.json']), 'integrity_verified': True}
    if _package_origin:
        source.update(_package_origin)
    return _adapt_collection(collection, source)


def validate_consolidation_identities(bundles):
    """Refuse ambiguous shared host scopes in every interface.

    A host-record ``fqdn`` is only a configured name and may be a SAS alias.
    Matching original OS facts can prove that different configured names refer
    to one physical host. Without that evidence, contradictory names cannot
    safely be collapsed into a single short-name scope.
    """
    canonical = lambda value: str(value or '').strip().casefold().rstrip('.')
    grouped = defaultdict(list)
    for bundle in bundles:
        for host in bundle.get('hosts', []):
            name = canonical(host.get('hostname'))
            if not name:
                continue
            scope_names = {name, canonical(host.get('fqdn'))} - {''}
            physical = {canonical(fact.get('value')) for fact in bundle.get('facts', [])
                        if fact.get('key') == 'system.fqdn' and fact.get('status') == 'confirmed'
                        and fact.get('evidence_class') in {'live_system', 'supplied_linux_capture'}
                        and canonical(fact.get('scope', {}).get('host')) in scope_names
                        and isinstance(fact.get('value'), str) and fact['value']}
            grouped[name].append((canonical(host.get('fqdn')), physical))
    for claims in grouped.values():
        if len(claims) < 2:
            continue
        physical = set().union(*(claim[1] for claim in claims))
        hints = {claim[0] for claim in claims if claim[0]}
        if len(physical) > 1 or (len(hints) > 1 and not all(len(claim[1]) == 1 for claim in claims)):
            raise CollectionScopeError('Conflicting machine identities share one host scope; '
                             'resolve the original hostname/FQDN evidence before consolidation.')


def consolidate(packages, *, copy_inputs=True):
    """Merge observations after matching client/environment, retaining conflicts."""
    # Normal callers retain independently mutable inputs. The shared loader can
    # transfer ownership of newly loaded bundles to avoid a second full copy.
    bundles = [(copy.deepcopy(item) if copy_inputs else item) if isinstance(item, dict)
               else load_collection(item) for item in packages]
    if not bundles:
        raise ValueError('At least one collection is required')
    validate_consolidation_identities(bundles)
    environments = {str(b.get('environment', '')).strip().casefold() for b in bundles}
    clients = {str(b['client']).strip().casefold() for b in bundles if b.get('client')}
    if (len(environments) != 1 or not next(iter(environments)) or len(clients) > 1
            or any(not b.get('client') and b.get('report_identity_pending') is not True for b in bundles)):
        raise CollectionScopeError('Cannot consolidate different or unspecified client/environment identities')
    owner = next((b for b in bundles if b.get('client')), bundles[0])
    result = _blank_bundle(owner.get('client'), owner['environment'], allow_missing_client=not clients)
    if not clients:
        result['report_identity_pending'] = True
    source_ids, fact_ids, row_ids, hosts = {}, {}, set(), {}
    def stable_body(record):
        return {k: v for k, v in record.items() if k not in {'analyzed_at', 'record_sha256'}}
    for bundle in bundles:
        if not validate_bundle(bundle)['passed']:
            raise ValueError('Cannot consolidate an invalid evidence bundle')
        for source in bundle['sources']:
            if source['id'] not in source_ids:
                result['sources'].append(source); source_ids[source['id']] = source
            elif stable_body(source) != stable_body(source_ids[source['id']]):
                raise ValueError('Different source bodies share one identity')
        for fact in bundle['facts']:
            if fact['id'] not in fact_ids:
                result['facts'].append(fact); fact_ids[fact['id']] = fact
            elif stable_body(fact) != stable_body(fact_ids[fact['id']]):
                raise ValueError('Different fact bodies share one identity')
        for category, rows in bundle['inventories'].items():
            for row in rows:
                if row['fact_id'] not in row_ids:
                    result['inventories'].setdefault(category, []).append(row); row_ids.add(row['fact_id'])
        for host in bundle['hosts']:
            name = host['hostname'].casefold().rstrip('.')
            if name not in hosts:
                hosts[name] = host
            else:
                hosts[name]['source_ids'] = sorted(set(hosts[name]['source_ids']) | set(host['source_ids']))
                hosts[name]['roles'] = sorted(set(hosts[name].get('roles', [])) | set(host.get('roles', [])))
        result['events'].extend(bundle.get('events', []))
        result.setdefault('collection_packages', []).extend(bundle.get('collection_packages', []))
    result['hosts'] = list(hosts.values())
    result['consolidation'] = {'input_count': len(bundles), 'identical_observations_deduplicated':
                                sum(len(b['facts']) for b in bundles) - len(result['facts']),
                               'policy': 'Exact identity deduplication only; conflicting values retained.'}
    _finish(result)
    return result


def add_manual_answers(bundle, answers, actor='operator'):
    """Attach explicit answers with provenance; never silently replace facts."""
    result = copy.deepcopy(bundle)
    content = safe_value(answers)
    if content != answers:
        raise ValueError('Manual answers contain unsupported secret material')
    raw = _json(content).encode('utf-8')
    source = {'id': _identifier('manual', _hash(raw)), 'path': 'manual-answers', 'relative_path': 'manual-answers',
              'source_group': 'manual', 'sha256': _hash(raw), 'bytes': len(raw), 'status': 'parsed',
              'parser': 'manual_answers', 'collected_at': _now(), 'actor': actor}
    result['sources'].append(source)
    out = _Output(result, source)
    for key, answer in answers.items():
        value = answer.get('value') if isinstance(answer, dict) else answer
        status = answer.get('status', 'confirmed') if isinstance(answer, dict) else 'confirmed'
        host = answer.get('host') if isinstance(answer, dict) else None
        if status not in STATUSES:
            raise ValueError('Unsupported manual answer status')
        out.fact(key, value, host=host, status=status, method='manual',
                 evidence_class='operator_assertion', locator='answer:' + key, actor=actor)
    _finish(result)
    return result


def write_bundle(bundle, output_dir):
    """Write structured evidence to a new directory, without raw originals."""
    if not validate_bundle(bundle)['passed']:
        raise ValueError('Cannot write invalid evidence bundle')
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    write_collection_json(bundle, output / 'collection.json')
    json_storage.write_json_artifact(output / 'validation.json', bundle['validation'])
    json_storage.write_json_artifact(output / 'sources.json', bundle['sources'])
    files = [{'path': path.name, 'sha256': _hash(path.read_bytes()), 'bytes': path.stat().st_size}
             for path in sorted(output.iterdir()) if path.is_file()]
    manifest = {'schema': 'sas94-collection-manifest-v1', 'files': files}
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    (output / 'SHA256SUMS').write_text(''.join(_hash(path.read_bytes()) + '  ' + path.name + '\n'
                                      for path in sorted(output.iterdir()) if path.is_file()), encoding='utf-8')
    return output

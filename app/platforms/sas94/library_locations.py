"""Metadata library locations with bounded, non-executing startup resolution."""
from collections import defaultdict
import posixpath
import re

from .capture_scope import capture_identity
from .engagement import missing
from .parsers import safe_value


WORKSPACE_CLASS = '440196d4-90f0-11d0-9f41-00a024bb830c'


def literal_path(value, *, absolute=False):
    return (isinstance(value, str) and bool(value) and safe_value(value) == value
            and not re.search(r'[\x00-\x1f\x7f$`%&{};|<>\\]', value)
            and (not absolute or value.startswith('/')))


class StartupDirectories:
    """Interpret only the Collector's complete, typed source projection.

    File choices use captured existence observations, never absence from an
    inventory. A missing/changed source, unknown statement or unresolved variable
    leaves the configured relative path intact. Runtime SAS is never executed.
    """
    def __init__(self, model):
        self.model = model
        self.catalog = model.m.source_catalog
        self.files = defaultdict(list)
        for fact in model.r.facts:
            src = fact.get('source', {})
            if fact.get('key') == 'sas.library_startup':
                host = fact.get('scope', {}).get('host') or fact.get('host')
                capture = capture_identity(fact, self.catalog)
                if (capture[0] not in {'package', 'original_files'} or not all(capture)
                        or not host or not src.get('collected_at')
                        or not literal_path(src.get('path'), absolute=True)):
                    continue
                key = (capture, host, src['collected_at'], src['path'])
                self.files[key].append(fact)

    def resolve(self, launcher, host):
        from .remaining_data import rec
        script = launcher.get('value')
        if not literal_path(script, absolute=True) or launcher.get('status') != 'confirmed':
            return []
        captures = set()
        for source in launcher.get('sources', []):
            capture = capture_identity({'source': source}, self.catalog)
            if capture[0] in {'package', 'original_files'} and all(capture):
                captures.add((capture, source.get('collected_at')))
        results = []
        for key, initial in self.files.items():
            if (key[3] != script or not self.model.scope.belongs(key[1], host)
                    or not any(capture == key[0] and (capture[0] == 'package' or when == key[2])
                               for capture, when in captures)):
                continue
            context = posixpath.dirname(posixpath.dirname(script))
            level = posixpath.dirname(context)
            if not self.complete_file(initial):
                continue
            assessment = [f for f in initial if f['value'].get('kind') == 'assessment']
            if len(assessment) != 1:
                continue
            presence = {}
            observations = [f['value'] for f in initial if f['value'].get('kind') in {'assessment','presence'}]
            presence_conflict = False
            for path, field in ((context + '/level_env.sh', 'context_level_file_present'),
                                (level + '/hadoop_env.sh', 'level_hadoop_file_present')):
                recorded = {v[field] for v in observations if isinstance(v.get(field), bool)}
                if len(recorded) == 1:
                    presence[path] = next(iter(recorded))
                elif len(recorded) > 1:
                    presence_conflict = True
            if presence_conflict:
                continue
            state = {'LAUNCHER_DIR': posixpath.dirname(script)}
            evidence, active = [], set()

            def expand(value, *, quoted=True):
                if not isinstance(value, str):
                    raise ValueError('Invalid expression')
                def variable(match):
                    name = match.group(1) or match.group(2)
                    if name not in state:
                        raise ValueError('Unresolved variable')
                    return state[name]
                value = re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)', variable, value)
                if not literal_path(value, absolute=True):
                    raise ValueError('Unresolved or nonabsolute path')
                if not quoted and re.search(r'\s', value):
                    raise ValueError('Unquoted expansion would split into shell words')
                return posixpath.normpath(value)

            def visit(path):
                file_key = (*key[:3], path)
                rows = self.files.get(file_key, [])
                if path in active or len(active) >= 12 or not self.complete_file(rows):
                    raise ValueError('Incomplete or conflicting startup source')
                active.add(path); evidence.extend(rows)
                for fact in sorted(rows, key=lambda f: f['source']['line']):
                    value = fact['value']; kind = value.get('kind')
                    if kind in {'assessment', 'presence'}:
                        continue
                    expression = expand(value.get('expression'),
                        quoted=kind == 'assignment' or value.get('expression_quoted') is True)
                    if kind == 'assignment' and value.get('name') in {'LEVEL_ROOT', 'APPSERVER_ROOT', 'CONFIGDIR'}:
                        state[value['name']] = expression
                    elif kind == 'cd':
                        state['cwd'] = expression
                    elif kind == 'source':
                        visit(expression)
                    elif kind == 'source_if_file':
                        present = presence.get(expression)
                        if present is None and (*key[:3], expression) in self.files:
                            present = True
                        if present is None:
                            raise ValueError('Source condition has no captured file observation')
                        if present:
                            visit(expression)
                        elif value.get('else_expression'):
                            visit(expand(value['else_expression'], quoted=value.get('else_expression_quoted') is True))
                    else:
                        raise ValueError('Unsupported startup statement')
                active.remove(path)

            try:
                visit(script)
            except ValueError:
                continue
            if state.get('cwd'):
                value = rec(state['cwd'], evidence,
                    'Configured launch directory from a complete static source chain; source files and shell commands were not executed.')
                value.update(runtime_verified=False, resolution='configured_startup_directory')
                results.append(value)
        return results

    @staticmethod
    def complete_file(rows):
        if not rows or any(f.get('status') != 'confirmed' or not isinstance(f.get('value'),dict)
                or f['source'].get('hash_basis') != 'source_content'
                or not re.fullmatch(r'[0-9a-f]{64}',f['source'].get('sha256') or '')
                or not isinstance(f['source'].get('line'),int) or f['source']['line'] < 1 for f in rows):
            return False
        checks = [f for f in rows if f['value'].get('kind') == 'assessment']
        return (len(checks) == 1 and checks[0]['value'].get('complete') is True
                and len({f['source']['sha256'] for f in rows}) == 1)


def context_servers(model, library):
    """Only collected owning context/UsingComponents edges establish scope."""
    m = model.m
    for context in m.targets(library, 'DeployedComponents'):
        if context not in m.ids('ServerContext'):
            continue
        context_evidence = [m.attr(context, 'Name'), *m.refs(library, 'DeployedComponents', context)]
        found = False
        for logical in m.targets(context, 'UsingComponents'):
            if logical not in m.ids('LogicalServer'):
                continue
            for server in m.targets(logical, 'UsingComponents'):
                if (server not in m.ids('ServerComponent') or
                        str(m.attr(server, 'ClassIdentifier').get('value') or '').lower() != WORKSPACE_CLASS):
                    continue
                found = True
                yield context, server, [*context_evidence,
                    *m.refs(context, 'UsingComponents', logical), *m.refs(logical, 'UsingComponents', server)]
        if not found:
            yield context, None, context_evidence


def directory_location(model, library, directory, startup):
    from .remaining_data import rec
    m = model.m; path = m.attr(directory, 'DirectoryName')
    links = m.refs(library, 'UsingPackages', directory)
    if path.get('value') is None:
        return path
    configured = rec(path['value'], [path, *links], 'Exact configured library directory.')
    configured.update(configured_value=path['value'], runtime_verified=False,
                      path_kind='absolute' if path['value'].startswith('/') else 'configured_relative')
    if path['value'].startswith('/') or not literal_path(path['value']):
        return configured
    candidates, contexts, unresolved = [], [], []
    for context, server, association in context_servers(model, library):
        host = model.host_record(server) if server else missing('No collected owning Workspace Server association.')
        label = m.attr(context, 'Name')
        contexts.append({'context_id': context, 'context': label.get('value'), 'server_id': server,
                         'host': host.get('value'), 'sources': [*association, host]})
        if not host.get('value'):
            unresolved.append((context, server))
            continue
        working = m.prop(server, 'WorkingDirectory')
        bases = [working] if literal_path(working.get('value'), absolute=True) else []
        launcher = m.prop(server, 'LaunchScript')
        # A configured override with unsupported semantics must not be ignored
        # in favor of the launcher's otherwise provable default directory.
        if not bases and working.get('value') is not None:
            unresolved.append((context, server))
            continue
        if not bases and working.get('status') != 'conflict' and launcher.get('value'):
            bases = startup.resolve(launcher, host['value'])
        if len({b['value'] for b in bases if b.get('value')}) != 1:
            unresolved.append((context, server))
            continue
        for base in bases:
            value = posixpath.normpath(posixpath.join(base['value'], path['value']))
            evidence = [configured, base, host, *association]
            if base is not working:
                evidence.append(launcher)
            result = rec(value, evidence,
                         'Configured relative library directory resolved against this owning Workspace Server startup directory.')
            result.update(configured_value=path['value'], runtime_verified=False,
                          path_kind='resolved_configured_relative', resolution_base=base['value'],
                          context_id=context, context=label.get('value'), host=host['value'])
            candidates.append(result)
    configured['contexts'] = contexts
    distinct = {candidate['value'] for candidate in candidates}
    if distinct and not unresolved:
        result = rec('\n'.join(sorted(distinct)), candidates,
                     'Every collected owning Workspace association has an unambiguous configured base; distinct locations are retained.')
        result.update(configured_value=path['value'], path_kind='resolved_configured_relative',
                      contexts=contexts, runtime_verified=False, resolutions=candidates)
        return result
    if candidates:
        configured['resolution_candidates'] = candidates
        configured['resolution_status'] = 'incomplete_or_conflicting_server_bases'
    else:
        configured['resolution_status'] = 'base_unavailable'
    # The source value remains confirmed configuration. Unknown effective CWD
    # does not turn the recorded relative value into a missing or invalid path.
    return configured


def libraries(model):
    from .remaining_data import rec, unique
    m = model.m; rows = []; startup = StartupDirectories(model)
    for oid in m.ids('SASLibrary'):
        name = m.attr(oid, 'Name'); engine = m.attr(oid, 'Engine'); locations = []; unresolved = []
        for target in m.targets(oid, 'UsingPackages'):
            if target in m.ids('Directory'):
                value = directory_location(model, oid, target, startup)
                if value.get('value'):
                    locations.append(value)
                else:
                    gap = {**value, 'directory_id': target,
                           'association_sources': m.refs(oid, 'UsingPackages', target)}
                    unresolved.append(gap)
                    model.issues.append({'section': 'libraries', 'object_id': oid,
                        'directory_id': target,
                        'reason': 'A referenced library directory has no unambiguous configured location.',
                        'sources': [gap, *gap['association_sources']]})
            elif target in m.ids('DatabaseSchema'):
                schema = m.attr(target, 'SchemaName')
                if schema.get('value'):
                    locations.append(rec('Schema: ' + schema['value'],
                        [schema, *m.refs(oid, 'UsingPackages', target)], 'Explicit library database schema association.'))
                for catalog in m.owners(target, 'DataPackages'):
                    database = m.attr(catalog, 'Name')
                    if catalog in m.ids('DatabaseCatalog') and database.get('value'):
                        locations.append(rec('Database: ' + database['value'],
                            [database, *m.refs(catalog, 'DataPackages', target)], 'Explicit database catalogue containing this schema.'))
        for connection in m.targets(oid, 'LibraryConnection'):
            h=m.attr(connection,'HostName');p=m.attr(connection,'Port');n=m.attr(connection,'Name')
            if connection in m.ids('SASClientConnection'):
                remote=m.attr(connection,'RemoteAddress'); addresses=[v for v in (h,remote) if v.get('value')]
                if any(v.get('status')=='conflict' for v in (h,remote)):
                    h=missing('Conflicting Metadata connection address attributes.')
                elif addresses:
                    h=m.record(addresses,[v['value'] for v in addresses],
                        'HostName / RemoteAddress of this library SASClientConnection; no name or cross-library host inference.')
            if h.get('value') and re.fullmatch(r'[0-9]+',str(p.get('value') or '')) and 0<int(p['value'])<65536:
                label=n.get('value') or h['value']
                if not label.lower().startswith('connection:'):label='Connection: '+label
                evidence=[h,p,*([n] if n.get('value') else []),*m.refs(oid,'LibraryConnection',connection)]
                text=label+'\nHost: '+h['value']+'\nPort: '+str(p['value'])
                service=m.attr(connection,'Service')
                if service.get('value'):
                    text+='\nService: '+service['value'];evidence.append(service)
                locations.append(rec(text,evidence,'Recorded library connection attributes; no connectivity test.'))
            else:
                unresolved.append({'value': None, 'status': 'unresolved',
                    'connection_id': connection, 'sources': [h, p, *m.refs(oid, 'LibraryConnection', connection)],
                    'reason': 'Library connection has no unambiguous address and valid port.'})
                model.issues.append({'section':'libraries','object_id':oid,'connection_id':connection,
                    'reason':'Library connection has no unambiguous address and valid port.',
                    'sources':[h,p,*m.refs(oid,'LibraryConnection',connection)]})
        distinct = {}
        for value in locations:
            distinct.setdefault(value['value'], []).append(value)
        location=rec('\n'.join(distinct),locations,'All distinct collected directory/connection references for this library.') if locations else missing('Library location or connection details were not collected.')
        location['locations']=locations
        if unresolved:
            location['unresolved_locations'] = unresolved
            if location.get('value'):
                # Known members retain their evidence and plain formatting.
                # The missing fragment is highlighted by the shared Word rule;
                # a successful member cannot conceal another failed reference.
                location.update(value=location['value']+'\nTo be confirmed',
                                status='partial', highlight=False)
        if any(v.get('highlight') for v in locations):location['highlight']=True
        contexts=[{'context_id':context,'name':m.attr(context,'Name'),
                   'server_id':server,'host':model.host_record(server) if server else None}
                  for context,server,_ in context_servers(model,oid)]
        name['library_contexts']=contexts
        name['library_id']=oid
        name['library_ids']=[oid]
        rows.append({'name':name,'engine':engine,'location':location})
    # One identical technical row may represent several explicit contexts/hosts.
    # Keep every scope and location resolution when combining duplicate display
    # tuples; generic row deduplication alone loses these structured details.
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[k].get('value') for k in ('name', 'engine', 'location'))].append(row)
    result = []
    for group in grouped.values():
        merged = unique(group)[0]
        for cell, key in (('name','library_contexts'), ('name','library_ids'), ('location','locations'),
                          ('location','unresolved_locations')):
            values = []
            for row in group:
                for value in row[cell].get(key, []):
                    if value not in values:
                        values.append(value)
            merged[cell][key] = values
        result.append(merged)
    return sorted(result,key=lambda r:(r['name'].get('value') or '',r['engine'].get('value') or '',r['location'].get('value') or ''))

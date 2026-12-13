"""Evidence-only URL assembly; no network requests or conventional paths."""
import re
from collections import defaultdict
from urllib.parse import urlsplit


def valid_url(value):
    if not isinstance(value,str) or re.search(r'[\s\\\x00-\x1f\x7f]',value):return False
    try:
        parsed=urlsplit(value)
        return bool(parsed.scheme in {'http','https'} and parsed.hostname and
                    parsed.port != 0 and not parsed.username and not parsed.password and
                    not parsed.query and not parsed.fragment)
    except ValueError:return False


def root_endpoint(record, *, confirmed=False, source=None):
    """Classify a root URI without confusing an application origin with entry."""
    from copy import deepcopy
    result = deepcopy(record)
    value = result.get('value')
    if valid_url(value) and urlsplit(value).path in {'', '/'}:
        result['root_endpoint_confirmed'] = bool(confirmed)
        result['endpoint_role'] = 'configured_product_endpoint' if confirmed else 'configured_origin'
        if source:
            result['root_endpoint_basis'] = source
    return result


def application_url(model, oid, key, record):
    """A generic webapp URL at / requires the same app's explicit root context.

    A typed owning TCPIPConnection with Service=/ is independently kept by the
    caller. No context, hostname, port or protocol is supplied by convention.
    """
    from .remaining_data import rec
    context = model.m.prop(oid, key.removesuffix('url') + 'contextroot')
    confirmed = context.get('value') == '/' and context.get('status') in model.scope.accepted
    if confirmed:
        record = rec(record.get('value'), [record, context],
                     'Explicit application URL and same application prefix root context; no HTTP request.')
    return root_endpoint(record, confirmed=confirmed,
                         source='same_application_root_context' if confirmed else 'webapp_origin_property_only')


def prefer_external(rows):
    """Mark only exact internal endpoints paired by Metadata owner and service."""
    connections = defaultdict(list)
    owners = defaultdict(set)
    protected = set()
    for row in rows:
        endpoint = row['url']
        value = endpoint.get('value')
        if not value:
            continue
        owner = endpoint.get('connection_owner')
        if endpoint.get('management_console') or endpoint.get('ambiguous_owner'):
            protected.add(value)
        if owner:
            owners[value].add(owner)
            connections[owner, urlsplit(value).path].append(endpoint)
    replaced = {}
    for endpoints in connections.values():
        external = [e for e in endpoints if re.search(r'\bexternal\b', e['connection_name']['value'], re.I)]
        if not external:
            continue
        alternatives = {e['value'] for e in external}
        if endpoints[0]['connection_owner'].startswith('tcp-log:') and len({e['value'] for e in endpoints}) != 2:
            continue
        for e in endpoints:
            if e['value'] not in alternatives and len(owners[e['value']]) == 1:
                replaced[e['value']] = sorted(alternatives)
    for row in rows:
        endpoint = row['url']
        value = endpoint.get('value')
        if value in replaced and value not in protected:
            endpoint['external_connections'] = replaced[value]


def context_rows(model):
    """Build only when this configured app explicitly supplies every URL part."""
    from .remaining_data import rec
    rows=[]
    for oid,key in model.m.properties:
        if not key.startswith('webapp.') or not key.endswith('.contextroot'):continue
        prefix=key.removesuffix('contextroot')
        host=model.m.prop(oid,prefix+'host');port=model.m.prop(oid,prefix+'port')
        protocol=model.m.prop(oid,prefix+'protocol');context=model.m.prop(oid,key)
        enabled=model.m.prop(oid,prefix+'is_enabled')
        if enabled.get('status')=='conflict' or str(enabled.get('value')).lower() in {'false','no','0'}:continue
        if not all(r.get('value') for r in (host,port,protocol,context)):continue
        if not re.fullmatch(r'[0-9]+',str(port['value'])) or not 0<int(port['value'])<65536:continue
        if not model.assigned(oid,host['value']):continue
        path='/'+str(context['value']).lstrip('/')
        if any(x in path for x in ('?','#','..','\\')):continue
        h=host['value'];h='['+h+']' if ':' in h and not h.startswith('[') else h
        value=protocol['value'].lower()+'://'+h+':'+str(port['value'])+path
        if not valid_url(value):continue
        label=model.m.prop(oid,prefix+'legal.name')
        if not label.get('value'):label=model.product(oid)
        rows.append({'product':label,'url':root_endpoint(rec(value,[host,port,protocol,context],
            'Assembled from this configured application prefix\'s explicit host, port, protocol and contextroot; no default URL parts or live test.'),
            confirmed=True, source='explicit_application_context')})
    return rows


def relative_url(model,oid,key,value,rows):
    """Bind a root-relative path only to this app's evidenced, unique origin."""
    from .remaining_data import rec
    from .engagement import missing
    path=value.get('value') or '';prefix=key.removesuffix('url')
    context=model.m.prop(oid,prefix+'contextroot')
    root='/'+str(context.get('value') or '').strip('/')
    candidates=[]
    if path.startswith('/') and not path.startswith('//') and root!='/' and (path==root or path.startswith(root+'/')):
        for row in rows:
            endpoint=row['url']
            if not valid_url(endpoint.get('value')):continue
            parsed=urlsplit(endpoint['value'])
            if not (parsed.path==root or parsed.path.startswith(root+'/')):continue
            if not model.assigned(oid,parsed.hostname):continue
            candidates.append((parsed.scheme+'://'+parsed.netloc,endpoint))
    origins={origin for origin,_ in candidates}
    if len(origins)==1:
        url=next(iter(origins))+path
        if valid_url(url):return rec(url,[value,context,*[c for _,c in candidates]],
            'Root-relative URL joined to the unique collected origin of this configured app/context on its evidenced host; no origin guessed.')
    result=missing('Relative URL has no unique evidenced origin for this configured app/context.')
    result['sources']=value.get('sources',[])+context.get('sources',[])
    return result


def management_rows(model):
    from .remaining_data import rec
    rows=[]
    for oid in model.m.class_ids('vfabrchyperc'):
        value=model.m.prop(oid,'vfabrchyperc.server.url')
        if valid_url(value.get('value')):
            label=rec('SAS Environment Manager Configuration',model.m.attr(oid,'ClassIdentifier'),
                'Standard product label for the recorded vfabrchyperc component, consistent with the port table.')
            rows.append({'product':label,'url':root_endpoint(value, confirmed=True,
                source='typed_environment_manager_console_property')})
            rows[-1]['url']['management_console'] = True
    return rows


def reconcile_management_labels(model, rows):
    """Reconcile the registered and standard names of one proved query owner.

    URL equality is only a candidate index. The portable query must also supply
    both owning edges and all attributes in one package/query-host/capture. XML
    and legacy URL-only evidence keep their existing interpretation here.
    """
    from .remaining_data import rec
    from .capture_scope import query_capture_scope

    standard = 'SAS Environment Manager Configuration'
    property_key = 'ReportProperty:vfabrchyperc.server.url'
    contexts = defaultdict(list)
    metadata_source_ids = set()
    source_catalog = {source['id']: source for source in model.r.bundle.get('sources', [])}

    def source_key(source):
        if (not source.get('source_id') or not source.get('path')
                or not re.fullmatch(r'[0-9a-f]{64}', source.get('sha256') or '')
                or not isinstance(source.get('line'), int) or source['line'] < 1
                or not source.get('collected_at')):
            return None
        return tuple(source.get(key) for key in
                     ('source_id', 'path', 'sha256', 'line', 'locator', 'collected_at'))

    def keys(record):
        found = {source_key(source) for source in record.get('sources', [])}
        return found if found and None not in found else None

    def record_keys(observations):
        return {source_key(row['source']) for row in observations}

    for row in model.r.inventory.get('metadata_rows', []):
        if row.get('source', {}).get('source_id'):
            metadata_source_ids.add(row['source']['source_id'])
        capture, group, host, collected_at = query_capture_scope(row, source_catalog)
        context = (group, host, collected_at, capture)
        if (all(context) and row.get('uri') and source_key(row.get('source', {}))
                and (row.get('attribute') or row.get('association'))):
            contexts[context].append(row)

    candidates = defaultdict(list)
    for context, observations in contexts.items():
        attributes, associations, object_rows = defaultdict(list), defaultdict(list), defaultdict(list)
        types, descriptive_owners, connection_owners = defaultdict(set), defaultdict(set), defaultdict(set)
        for row in observations:
            uri = row['uri']
            object_rows[uri].append(row)
            types[uri].add(row.get('query_type'))
            if row.get('attribute'):
                attributes[(uri, row['attribute'])].append(row)
            if row.get('association'):
                associations[(uri, row['association'])].append(row)
                if row['association'] == 'DescriptiveComponent':
                    descriptive_owners[row.get('target_uri')].add(uri)
                if row['association'] == 'SourceConnections':
                    connection_owners[row.get('target_uri')].add(uri)

        def one(uri, attribute):
            found = attributes.get((uri, attribute), [])
            if not found or any(row.get('status') != 'confirmed'
                                or row.get('record_status') != 'ok'
                                or str(row.get('return_code')) not in {'0', '0.0'}
                                or not isinstance(row.get('value'), str) or not row['value']
                                for row in found):
                return None, []
            values = {row['value'] for row in found}
            return (next(iter(values)), found) if len(values) == 1 else (None, [])

        def edge(uri, association):
            found = associations.get((uri, association), [])
            if not found or any(row.get('status') != 'confirmed' or not row.get('target_uri')
                                for row in found):
                return None, []
            targets = {row['target_uri'] for row in found}
            return (next(iter(targets)), found) if len(targets) == 1 else (None, [])

        for (owner, attribute), _ in attributes.items():
            if attribute != property_key or types[owner] != {'SoftwareComponent'}:
                continue
            cls, class_rows = one(owner, 'ClassIdentifier')
            name, name_rows = one(owner, 'Name')
            value, property_rows = one(owner, property_key)
            if cls != 'vfabrchyperc' or not name or not valid_url(value):
                continue
            for deployed in descriptive_owners[owner]:
                if types[deployed] != {'DeployedComponent'}:
                    continue
                target, descriptive_rows = edge(deployed, 'DescriptiveComponent')
                connection, connection_rows = edge(deployed, 'SourceConnections')
                if (target != owner or types[connection] != {'TCPIPConnection'}
                        or connection_owners[connection] != {deployed}):
                    continue
                parts = [one(connection, key) for key in
                         ('CommunicationProtocol', 'HostName', 'Port', 'Service')]
                if any(part is None for part, _ in parts):
                    continue
                protocol, host, port, service = (part for part, _ in parts)
                if not port.isdigit() or not 0 < int(port) < 65536 or not service.startswith('/'):
                    continue
                url_host = '[' + host + ']' if ':' in host and not host.startswith('[') else host
                assembled = protocol.lower() + '://' + url_host + ':' + port + service
                if not valid_url(assembled) or assembled != value:
                    continue
                endpoint_rows = [row for _, selected in parts for row in selected]
                proof = [*class_rows, *name_rows, *property_rows, *descriptive_rows,
                         *connection_rows, *endpoint_rows]
                candidates[value].append({
                    'context': context, 'owner': owner, 'deployed': deployed,
                    'connection': connection, 'name': name, 'proof': proof,
                    'name_rows': name_rows, 'class_rows': class_rows,
                    'connection_product': record_keys([*name_rows, *descriptive_rows]),
                    'connection_url': record_keys([*endpoint_rows, *connection_rows]),
                    'management_product': record_keys(class_rows),
                    'management_url': record_keys(property_rows),
                    'unlabelled_url_sources': record_keys(object_rows[connection]),
                })

    by_url = defaultdict(list)
    for index, row in enumerate(rows):
        by_url[row['url'].get('value')].append((index, row))
    replacements, replaced = [], set()
    for value, proofs in candidates.items():
        # Multiple owners or captures remain separate even when URLs match.
        if len(proofs) != 1:
            continue
        proof = proofs[0]
        selected, kinds = [], set()
        for index, row in by_url[value]:
            product = row['product']
            if not product.get('value'):
                # An unnamed/conflicting Metadata owner is still an owner.
                # Only the same connection's derived URL-only inventory may
                # lack a product label; another edge/capture must block this
                # reconciliation before the existing legacy URL enrichment.
                if (any(source.get('source_id') in metadata_source_ids
                        for source in row['url'].get('sources', []))
                        and (keys(row['url']) is None
                             or not keys(row['url']) <= proof['unlabelled_url_sources'])):
                    selected = []
                    break
                continue
            product_sources, url_sources = keys(product), keys(row['url'])
            kind = None
            if (product.get('status') == 'confirmed' and row['url'].get('status') == 'confirmed'):
                if (product['value'] == proof['name']
                        and product_sources == proof['connection_product']
                        and url_sources == proof['connection_url']):
                    kind = 'connection'
                elif (product['value'] == standard
                      and product_sources == proof['management_product']
                      and url_sources == proof['management_url']):
                    kind = 'management'
            if kind is None:
                selected = []
                break
            selected.append((index, row)); kinds.add(kind)
        if kinds != {'connection', 'management'} or not selected:
            continue
        label = rec(standard, proof['proof'],
                    'Standard vfabrchyperc label and registered Name identify the same explicit '
                    'deployed/descriptive owner in one Metadata query capture; all aliases retained.')
        if not label.get('value'):
            continue
        label['product_aliases'] = [rec(proof['name'], proof['name_rows'], 'Recorded owner Name.'),
                                    rec(standard, proof['class_rows'], 'Standard label for recorded vfabrchyperc class.')]
        label['metadata_owner_binding'] = {
            'source_group': proof['context'][0], 'query_session_host': proof['context'][1],
            'collected_at': proof['context'][2], 'software_component': proof['owner'],
            'deployed_component': proof['deployed'], 'connection': proof['connection'],
        }
        endpoint = rec(value, [*[row['url'] for _, row in selected], *proof['proof']],
                       'Identical recorded URL property and connection attributes with explicit common owner; no HTTP test.')
        endpoint['management_console'] = True
        replacements.append({'product': label, 'url': endpoint})
        replaced.update(index for index, _ in selected)
    # Keep enriched aliases on the first row if the later legacy URL-only
    # enrichment/duplicate merger adds its sources to this same proved record.
    return [*replacements, *(row for index, row in enumerate(rows) if index not in replaced)]

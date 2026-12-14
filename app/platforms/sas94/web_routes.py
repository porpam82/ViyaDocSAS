"""Static server resources and reverse-proxy routes, without connection strings."""
import re
from collections import defaultdict
from urllib.parse import urlsplit, urlunsplit

from .parsers import xml_tree, xml_ref


def configured_routes(path, raw):
    if re.search(r'/Web/WebAppServer/[^/]+/conf/startup\.prerequisites$', path):
        # SAS prerequisite server rows contain a timeout, not a second port.
        for line, text in enumerate(raw.decode('utf-8-sig', 'replace').splitlines(), 1):
            fields = re.fullmatch(
                r'\s*([\w.-]+)\s+([0-9]{1,5})\s+([0-9]{1,9})\s+'
                r'(SAS (?:Cache Locator|JMS Broker|Web Server)|The database server for [\w.-]+)\s*',
                text, re.ASCII)
            if fields and 0 < int(fields[2]) <= 65535:
                yield dict(kind='prerequisite', host=fields[1], port=str(int(fields[2])),
                           timeout=int(fields[3]), name=fields[4]), {'line':line}
        return
    if re.search(r'/Web/WebAppServer/[^/]+/conf/catalina\.properties$', path):
        for line, text in enumerate(raw.decode('utf-8', 'replace').splitlines(), 1):
            prop = re.fullmatch(r'\s*([\w.]+\.port)\s*=\s*(\d{1,5})\s*',text)
            if prop:
                yield dict(kind='port', name=prop[1], port=prop[2]), {'line':line}
    if path.endswith('/Web/WebServer/conf/sas.conf'):
        group = None
        for line, text in enumerate(raw.decode('utf-8', 'replace').splitlines(), 1):
            text = text.strip()
            if text.startswith(('<Proxy', '</Proxy')):
                group = re.fullmatch(r'<Proxy\s+balancer://([\w.-]+)>', text)
            member = re.fullmatch(r'BalancerMember\s+https?://([\w.-]+):(\d{1,5})/?(?:\s+.*)?', text)
            if group and member:
                yield dict(kind='member', group=group[1], host=member[1], port=member[2]), {'line':line}
            route = re.fullmatch(r'ProxyPass\s+(/[\w.-]+)\s+balancer://([\w.-]+)\1/?', text)
            if route:
                yield dict(kind='context', group=route[2], context=route[1]), {'line':line}
    if not re.search(r'/Web/WebAppServer/[^/]+/conf/server\.xml$', path):
        return
    try:
        root = xml_tree(raw)
    except (SyntaxError, ValueError):
        return
    for node in root.iter('Connector'):
        yield dict(kind='connector', port=node.get('port'), proxy=node.get('proxyName'),
                   external_port=node.get('proxyPort'), scheme=node.get('scheme')), xml_ref(node)
    for node in root.iter('Resource'):
        for key in ('url','xaProperties.url','brokerURL','xaProperties.brokerURL'):
            endpoint = re.match(r'(jdbc:postgresql|ssl|tcp)://([\w.-]+):(\d{1,5})(?:[/?]|$)', node.get(key,''))
            if (endpoint and 0 < int(endpoint[3]) < 65536
                    and (endpoint[1]=='jdbc:postgresql') == key.endswith('url')):
                name = node.get('name','').split('/')[-1] if endpoint[1]=='jdbc:postgresql' else 'JMS'
                yield dict(kind='resource', name=name, host=endpoint[2], port=endpoint[3]), xml_ref(node,key)


def routes(model):
    """Match an actual member to a unique configured connector, with paths and owners."""
    if hasattr(model, '_web_routes'):
        return model._web_routes
    index = defaultdict(list)
    for f in model.r.facts_by_key({'inventory.web_routes'}):
        value = f.get('value')
        if (f.get('status')!='confirmed' or f.get('evidence_class')!='file_configuration'
                or not isinstance(value,dict) or not f.get('scope',{}).get('host')
                or not f.get('source',{}).get('path') or not f['source'].get('source_id')):
            continue
        required = {'prerequisite':('name','host','port'), 'port':('name','port'), 'member':('host','group','port'),
                    'connector':('port',), 'context':('context','group'), 'resource':('name','host','port')}
        kind = value.get('kind')
        if isinstance(kind,str) and kind in required and all(isinstance(value.get(k),str) for k in required[kind]):
            index[kind].append(f)
    connectors = []
    for c in index['connector']:
        port = c['value']['port'] or ''
        if port.startswith('${'):
            props = [p for p in index['port'] if p['scope']['host']==c['scope']['host']
                     and p['source']['path']==c['source']['path'].removesuffix('server.xml')+'catalina.properties'
                     and '${'+p['value']['name']+'}'==port]
            if len(props)!=1:
                continue
            c = dict(c,value=dict(c['value'],port=props[0]['value']['port']),sources=[props[0]['source']])
        connectors.append(c)
    result = []
    for member in index['member']:
        value = member['value']
        matches = [c for c in connectors if c['value']['port']==value['port']
                   and model.scope.belongs(value['host'],c['scope']['host'])]
        if len(matches)==1:
            contexts = [f for f in index['context'] if f['value']['group']==value['group']
                        and f['source']['source_id']==member['source']['source_id']]
            result.append((matches[0],member,contexts))
    model._web_routes = index, result
    return index, result


def proxy_urls(model, rows):
    from .remaining_data import rec
    _, pairs = routes(model)
    if not pairs:
        return
    # A configured listener may serve unrelated applications. Require a
    # recorded Metadata pairing of the same internal and external origins too.
    origins = defaultdict(list)
    for row in rows:
        endpoint = row['url']
        for target in endpoint.get('external_connections',[]):
            source = urlsplit(endpoint['value'])
            destination = urlsplit(target)
            origins[(source.scheme,source.netloc.lower(),destination.scheme,
                     destination.hostname,destination.port or 443)].append(endpoint)
    for row in rows:
        record = row['url']
        if not record.get('value') or any(record.get(k) for k in (
                'external_connections','connection_name','management_console','ambiguous_owner')):
            continue
        url = urlsplit(record['value'])
        if url.query or url.fragment or not url.hostname or record.get('status')=='provided':
            continue
        choices = defaultdict(list)
        for connector, member, contexts in pairs:
            route = connector['value']
            if not model.scope.belongs(url.hostname,member['scope']['host']):
                continue
            for context in contexts:
                if context['value']['context']!=url.path.rstrip('/'):
                    continue
                scheme, domain, port = (route.get(k) for k in ('scheme','proxy','external_port'))
                if (scheme!='https' or not isinstance(domain,str) or not isinstance(port,str)
                        or not re.fullmatch(r'[\w.-]+',domain or '')
                        or not re.fullmatch('[0-9]{1,5}',port or '') or not 0<int(port)<65536):
                    continue
                paired = origins.get((url.scheme,url.netloc.lower(),scheme,domain.lower(),int(port)))
                if not paired:
                    continue
                authority = domain if port=='443' else domain+':'+port
                choices[urlunsplit((scheme,authority,url.path,'',''))].extend([connector,member,context,paired[0]])
        if len(choices)==1 and record['value'] not in choices:
            value, refs = next(iter(choices.items()))
            external = rec(value,[record,*refs],'Exact ProxyPass context, backend member and connector proxy settings.')
            if external.get('value'):
                row['url']=dict(external,internal_endpoint=record)

"""Evidence-only URL assembly; no network requests or conventional paths."""
import re
from urllib.parse import urlsplit


def valid_url(value):
    if not isinstance(value,str) or re.search(r'[\s\\\x00-\x1f\x7f]',value):return False
    try:
        parsed=urlsplit(value)
        return bool(parsed.scheme in {'http','https'} and parsed.hostname and
                    parsed.port != 0 and not parsed.username and not parsed.password and
                    not parsed.query and not parsed.fragment)
    except ValueError:return False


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
        if path=='/' or any(x in path for x in ('?','#','..','\\')):continue
        h=host['value'];h='['+h+']' if ':' in h and not h.startswith('[') else h
        value=protocol['value'].lower()+'://'+h+':'+str(port['value'])+path
        if not valid_url(value):continue
        label=model.m.prop(oid,prefix+'legal.name')
        if not label.get('value'):label=model.product(oid)
        rows.append({'product':label,'url':rec(value,[host,port,protocol,context],
            'Assembled from this configured application prefix\'s explicit host, port, protocol and contextroot; no default URL parts or live test.')})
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
            rows.append({'product':label,'url':value})
    return rows

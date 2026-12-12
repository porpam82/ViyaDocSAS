"""LASR property evidence, distinct from the overall deployment topology."""
from collections import defaultdict
import re

LASR_PROPERTIES = {'SMPMODE', 'INSTALL', 'PATH'}


def lasr_property_allowed(key, value):
    from .parsers import safe_value
    if key not in LASR_PROPERTIES or not isinstance(value,str) or safe_value(value)!=value:
        return False
    if key=='SMPMODE':return value in {'0','1'}
    return value.startswith('/') and not re.search(r'[\x00-\x1f`$\\]|(^|/)\.\.(/|$)',value)


def import_lasr_properties(metadata):
    """Join selected Property rows only through a SASIOLA owner's Properties edge."""
    from .capture_scope import query_capture_scope
    def ident(uri):
        match=re.search(r'([A-Za-z0-9]+\.[A-Za-z0-9]+)$',uri or '')
        return match[1] if match else uri
    attrs=defaultdict(list);links=[]
    for row in metadata.r.inventory.get('metadata_rows',[]):
        if row.get('status')!='confirmed':continue
        scope=query_capture_scope(row,metadata.source_catalog)
        # A query host is an evidence boundary, not the LASR machine identity.
        if not scope[1] or not scope[2]:continue
        if (row.get('association')=='Properties' and row.get('query_type')=='ServerComponent'
                and row.get('uri') and row.get('target_uri')):
            links.append((scope,row))
        if (row.get('query_type')=='Property' and row.get('record_status')=='ok'
                and str(row.get('return_code')) in {'0','0.0'}):
            attrs[(scope,ident(row.get('uri')),row.get('attribute'))].append(row)
    for scope,link in links:
        original_oid=ident(link.get('uri'))
        oid=metadata.object_id(original_oid,link);target=ident(link.get('target_uri'))
        owner=metadata.attr(oid,'ClassIdentifier')
        if str(owner.get('value')).lower()!='sasiola':continue
        names=attrs[(scope,target,'PropertyName')]
        key=metadata.record(names,[r.get('value') for r in names],'Explicit LASR PropertyName')
        key=key.get('value')
        if key not in LASR_PROPERTIES:continue
        for value in attrs[(scope,target,'DefaultValue')]:
            if not lasr_property_allowed(key,value.get('value')):continue
            sources=[*owner.get('sources',[]),*[r['source'] for r in [link,*names] if r.get('source')]]
            metadata.properties[(oid,key)].append({**value,'object_id':oid,'original_object_id':original_oid,'key':key,
                'sources':sources,'property_object_id':target,'evidence_class':'configured_metadata'})


def lasr_modes(model):
    result=[]
    for oid in model.m.class_ids('sasiola'):
        result.append({'object_id':oid,'name':model.m.attr(oid,'Name'),
                       'mode':model.m.prop(oid,'SMPMODE'),
                       'install':model.m.prop(oid,'INSTALL'),'path':model.m.prop(oid,'PATH')})
    return result


def worker_hosts(model):
    from .remaining_data import rec
    from .engagement import missing
    modes=lasr_modes(model)
    if modes and all(row['mode'].get('value')=='1' for row in modes):
        value=rec('Not applicable (non-distributed LASR)',[row['mode'] for row in modes],
            'Every recorded SASIOLA server has SMPMODE=1: these configured servers have no distributed worker nodes. This is not inferred from Single Machine Deployment.')
        value['applicability']='not_applicable'
        return value
    return missing('Distributed, mixed, missing or conflicting LASR modes require worker-host evidence for each applicable server; overall deployment topology does not identify workers.')


def monitor_host(model):
    from urllib.parse import urlsplit
    from .remaining_data import rec
    from .engagement import missing
    endpoint=model.property('bihpgrdc','bihpgrdc.hpmc.url')
    if endpoint.get('status')=='conflict':return endpoint
    if endpoint.get('value'):
        try:
            url=urlsplit(endpoint['value'])
            valid=url.scheme in {'http','https'} and url.hostname and not url.username and not url.password
            valid=valid and not re.search(r'\s',url.netloc) and (url.port is None or 0<url.port<65536)
        except ValueError:valid=False
        if valid:return rec(url.hostname,endpoint,'Hostname in the explicit High-Performance Monitor URL bihpgrdc.hpmc.url; not the LASR host or a worker count.')
    else:
        workers=worker_hosts(model)
        storage=model.property('bihpgrdc','bihpgrdc.lasrserver.dataserver.type')
        if workers.get('applicability')=='not_applicable' and storage.get('value')=='None':
            result=rec('Not applicable (non-distributed LASR)',[workers,storage],
                'All captured LASR servers use SMPMODE=1 with no distributed data server. '
                'The distributed high-performance monitor does not apply to this configuration.')
            result['applicability']='not_applicable'
            return result
    return missing('No valid High-Performance Monitor endpoint is supplied (bihpgrdc.hpmc.url). Obtain its configured URL/host or owner-confirmed non-applicability; an empty URL alone does not establish absence.')

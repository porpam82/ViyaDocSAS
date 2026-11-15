"""Resolve component Note ports with explicit ownership and per-value provenance."""
import re

from .port_rules import RULES, WEB_ALIASES


def owner_records(model, oid):
    """Use owning machines/containers or this object's own deployment-level edge.

    Never bind a remote object to the machine that executed the Metadata query.
    Never follow arbitrary dependencies (e.g. a remote database) as ownership.
    """
    m=model.m
    direct=model.host_record(oid)
    if direct.get('value') or direct.get('status')=='conflict':return [direct]
    records=[]
    for target in m.targets(oid,'DependsOnComponents'):
        cls=(m.attr(target,'ClassIdentifier').get('value') or '').casefold()
        if cls=='webappsrv':
            r=model.host_record(target)
        elif cls=='levdirroot':
            r=m.prop(target,'os.localhost.fqdn.host.name')
        else:continue
        if r.get('value') or r.get('status')=='conflict':
            from .remaining_data import rec
            if r.get('value'):
                r=rec(r['value'],[r,*m.refs(oid,'DependsOnComponents',target)],'Explicit owning container or deployment-level relationship.')
            records.append(r)
    return records


def component_ports(model, host):
    from .remaining_data import rec
    m=model.m;rows=[]

    def issue(oid,key,reason):
        model.issues.append(dict(section='ports',object_id=oid,property=key,reason=reason))

    def append(oid,key,spec,label=None):
        port=m.prop(oid,key)
        if port.get('value') is None:
            if port.get('status')=='conflict':issue(oid,key,'Conflicting configured port values; no value selected.')
            return
        if not re.fullmatch('[0-9]+',str(port['value'])) or not 0<int(port['value'])<65536:
            issue(oid,key,'Configured port is not an integer in 1–65535.');return
        evidence=[port,*m.sources(oid)]
        enabled=m.prop(oid,spec['enabled']) if spec.get('enabled') else {}
        if spec.get('enabled'):
            if str(enabled.get('value')).lower() in {'false','no','0'}:return
            if str(enabled.get('value')).lower() not in {'true','yes','1'}:
                issue(oid,key,'Enablement for this component has not been confirmed.');return
            evidence.append(enabled)
        endpoint=m.prop(oid,spec['host']) if spec.get('host') else {}
        if endpoint.get('status')=='conflict':
            issue(oid,key,'Conflicting endpoint host values.');return
        binding=owner_records(model,oid)
        # Endpoint host establishes location for local services; a published
        # front-end or external dependency is associated with its owning client.
        if spec['kind']=='endpoint' and endpoint.get('value'):
            binding=[endpoint]
        if not binding or any(not r.get('value') for r in binding):
            issue(oid,key,'Owning host could not be established from collected relationships.');return
        if not all(model.scope.belongs(r['value'],host) for r in binding):return
        if spec['kind']=='dependency' and spec.get('host') and not endpoint.get('value'):
            issue(oid,key,'External dependency host has not been collected.');return
        evidence.extend(binding)
        if endpoint.get('value'):evidence.append(endpoint)
        if spec.get('protocol_evidence'):evidence.append(spec['protocol_evidence'])
        product=label or rec(spec['product'],m.sources(oid),'Standard product label for this selected component port property.')
        endpoint_host=endpoint.get('value') or (binding[0]['value'] if spec['kind']=='endpoint' else None)
        result=rec(str(int(port['value'])),evidence,'Explicit configured component port; not a listening-port or connectivity test.')
        result['port_assignments']=[dict(object_id=oid,property=key,purpose=spec['purpose'],
            protocol=spec.get('protocol') or 'not specified',kind=spec['kind'],
            report_host=host,endpoint_host=endpoint_host,operationally_tested=False)]
        rows.append({'product':product,'port':result})

    for spec in RULES:
        ids=m.class_ids(spec['cls']) if spec['cls'] else m.ids('ServiceComponent')
        for oid in ids:append(oid,spec['key'],spec)

    for oid in m.ids('SoftwareComponent'):
        cls=(m.attr(oid,'ClassIdentifier').get('value') or '').casefold()
        keys=[k for owner,k in m.properties if owner==oid and re.fullmatch(r'webapp\.[A-Za-z0-9_.-]+\.port',k)]
        for key in keys:
            appid=key.split('.')[1]
            if appid not in {cls,*WEB_ALIASES.get(cls,set())}:
                issue(oid,key,'Web property identifier does not match this component or a documented alias.');continue
            # A global/default Note cannot establish an installed application.
            if not m.targets(oid,'DependsOnComponents') and not m.targets(oid,'DeployedComponents'):
                issue(oid,key,'Configured application relationships are missing.');continue
            prefix=key[:-len('.port')];base='webapp.'+appid
            hostkey=prefix+'.host' if m.prop(oid,prefix+'.host').get('value') else base+'.host'
            enabledkey=prefix+'.is_enabled' if (oid,prefix+'.is_enabled') in m.properties else ''
            protocol=m.prop(oid,prefix+'.protocol')
            spec=rule_for_web(hostkey,enabledkey,protocol)
            append(oid,key,spec,model.product(oid,host))
    return rows


def rule_for_web(hostkey,enabledkey,protocol):
    return dict(host=hostkey,enabled=enabledkey,kind='published_endpoint',
                purpose='Published Web application endpoint',protocol=protocol.get('value') or '',
                protocol_evidence=protocol if protocol.get('value') else None)

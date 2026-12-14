"""SAS 9.4 Intelligence Platform, System Administration Guide, Table 6.1."""
import re

from .remaining_data import rec


GUIDE = {
    'type': 'sas_documentation',
    'path': 'https://go.documentation.sas.com/api/docsets/bisag/9.4/content/bisag.pdf#page=84',
    'locator': 'Starting Servers in the Correct Order, Table 6.1, Dependencies and footnotes',
}
METADATA = 'SAS Metadata Server'
DATA = 'SAS Web Infrastructure Platform Data Server'
WEB = 'SAS Web Application Server'
CACHE = 'SAS Cache Locator'
DIP = 'SAS Web Infrastructure Platform Scheduling Services - DIP Job Runner'
PREREQUISITES = {
    'SAS OLAP Server': (METADATA,), 'SAS Object Spawner': (METADATA,),
    'SAS/CONNECT Spawner': (METADATA,), 'SAS Deployment Tester Server': (METADATA,),
    DIP: (METADATA,), WEB: (CACHE,),
    'SAS Environment Manager Configuration': (DATA, WEB),
}
NO_LISTED = {METADATA, DATA, 'SAS JMS Broker', 'SAS Web Server Configuration',
             'SAS Environment Manager Agent Configuration', 'SAS Deployment Agent'}


def apply_documented_dependencies(model, host, rows):
    # Limit the guide to actual 9.4 releases with host-bound version evidence.
    versions = [fact for fact in model.r.facts if fact.get('key') in {'sas.version', 'sas.release'}
                and model.scope.belongs(fact.get('scope', {}).get('host'), host)
                and fact.get('evidence_class') != 'planned_configuration'
                and isinstance(fact.get('value'), str) and fact.get('status') == 'confirmed'
                and re.fullmatch(r'(?:9[.]0?4(?:[.]\d+)?|94)(?:M\d+(?:P\d+)?)?', fact['value'], re.I)]
    if not versions:
        return
    installed = {}
    for row in rows:
        name = row['type'].get('value')
        if name and row['script'].get('value') and row['type'].get('status') in model.scope.accepted:
            installed.setdefault(name.split(': ', 1)[0], row['type'])
    local = set(installed)
    local_cache = CACHE in installed
    local_web = WEB in installed
    local_job_runner = DIP in installed
    # A configured service may be on another supplied tier. Keep dependencies
    # at product level: the guide does not identify a particular peer instance.
    for remote, members in getattr(model, '_service_members', {}).items():
        if model.scope.belongs(remote, host):
            continue
        for member in members:
            evidence = member['type']
            name = evidence.get('value')
            if name and evidence.get('status') in model.scope.accepted and member['script'].get('value'):
                installed.setdefault(name.split(': ', 1)[0], evidence)
    for row in rows:
        dependency = row['depends_on']
        name = (row['type'].get('value') or '').split(': ', 1)[0]
        if (not name or row['type'].get('status') not in model.scope.accepted
                or dependency.get('value') or dependency.get('status') == 'conflict'):
            continue
        required = PREREQUISITES.get(name, ())
        sources = [versions[0], row['type']]
        extra = {}
        if name == WEB and row['script'].get('value') and hasattr(model,'_service_members'):
            for target, refs in configured_targets(model,row,host):
                extra.setdefault(target, []).extend(refs)
            if extra:
                previous = rec('SAS prerequisite: '+CACHE,[*sources,installed[CACHE]],
                               'Original guide entry.') if CACHE in installed else dependency
                required = tuple(dict.fromkeys([*(t for t in required if t in installed), *extra]))
                sources.extend(item for refs in extra.values() for item in refs)
        if name == CACHE and not local_web and local_job_runner and WEB in installed:
            # Table 6.1 distinguishes the server-tier locator on a separate
            # compute machine from middle-tier locator instances.
            required = (METADATA,)
        if name in NO_LISTED or (name == CACHE and local_web):
            text = 'None listed by SAS'
        elif required and all(target in installed for target in required):
            sources.extend(installed[target] for target in required)
            if name == 'SAS Environment Manager Configuration':
                text = 'For full functionality: ' + ', '.join(required)
            else:
                text = 'SAS prerequisite: ' + ', '.join(required)
            if name == DIP and local_cache:
                text += '\nStart Cache Locator first to avoid log errors.'
                sources.append(installed[CACHE])
        else:
            for target in required:
                if target not in installed:
                    model.issues.append({'section':'services','host':host,'kind':'unlisted_prerequisite',
                                         'service':name,'prerequisite':target})
            dependency['display_value'] = 'Not established'
            dependency['dependency_assessment'] = 'unknown'
            continue
        row['depends_on'] = rec(text, sources, 'SAS 9.4 documented dependency guidance for installed components; local unit dependencies take precedence.')
        row['depends_on']['ordering_targets'] = [target for target in required if target in local]
        row['depends_on']['remote_prerequisites'] = [target for target in required if target not in local]
        row['depends_on'].update(mapping_basis='sas94_documented_dependencies', documentation=GUIDE, runtime_tested=False)
        if extra:
            explicit = [name for name, refs in extra.items() if any(
                ref.get('source', {}).get('path', '').endswith('/startup.prerequisites') for ref in refs)]
            row['depends_on'].update(configured_targets=list(extra), startup_prerequisites=explicit,
                                     previous_identity=previous,
                derivation='Configured service endpoints plus applicable SAS guidance. Startup sequence unverified.')


def configured_targets(model, row, host):
    """Only add a named service at the configured instance endpoint."""
    from .web_routes import routes
    from pathlib import PurePosixPath
    path = str(PurePosixPath(row['script']['value']).parent.parent / 'conf/server.xml')
    index, pairs = routes(model)
    def local(f):
        return f['source']['path']==path and model.scope.belongs(f['scope']['host'],host)

    def target(name, owner):
        return [s for h, services in model._service_members.items() if model.scope.belongs(owner,h)
                for s in services if (s['type'].get('value') or '').split(': ',1)[0]==name and s['script'].get('value')]

    # Resolve each configured endpoint against an installed service and an
    # independently recorded port on its owner. No reference port defaults.
    from .port_rules import RULES
    prerequisite_path = path.removesuffix('server.xml') + 'startup.prerequisites'
    for f in index.get('prerequisite', []):
        if (f['source']['path'] != prerequisite_path or not model.scope.belongs(f['scope']['host'], host)
                or not re.fullmatch(r'[0-9a-f]{64}', f['source'].get('sha256') or '')):
            continue
        endpoint = f['value']
        description = endpoint['name']
        if description.startswith('The database server for '):
            candidates = [(r['product'], r['key']) for r in RULES if r['purpose'] == 'Database endpoint']
        elif description == 'SAS Web Server':
            candidates = [('SAS Web Server Configuration', r['key']) for r in RULES
                          if r['product'] == description]
        elif description in {CACHE, 'SAS JMS Broker'}:
            purpose = 'Cache locator' if description == CACHE else 'JMS broker'
            candidates = [(description, r['key']) for r in RULES if r['purpose'] == purpose]
        else:
            continue
        matched = {}
        for name, key in candidates:
            services = [s for s in target(name, endpoint['host'])
                        if s['type'].get('status') in model.scope.accepted and s['script'].get('status') in model.scope.accepted]
            ports = [p for p in model.r.facts_by_key({'configuration.' + key})
                     if model.scope.belongs(endpoint['host'], p['scope']['host'])
                     and p['evidence_class'] == 'file_configuration']
            if (len(services) == 1 and ports and all(p['status'] == 'confirmed'
                    and str(p['value']) == endpoint['port'] for p in ports)):
                matched[name] = [f, *ports, services[0]['type']]
        if len(matched) == 1:
            yield next(iter(matched.items()))

    web = 'SAS Web Server Configuration'
    for connector, member, contexts in pairs:
        if local(connector) and contexts:
            matches = [s for s in target(web,member['scope']['host']) if
                       s['script']['value'].split('/Web/WebServer/')[0]==member['source']['path'].split('/Web/WebServer/')[0]]
            if len(matches)==1:
                yield web, [connector,member,contexts[0],matches[0]['type']]
    database = 'SAS Decision Manager Common Data Server'
    kinds = {'SharedServices':(DATA,'iomsrv.webinfdsvrc.port'),
             'DecisionManagerDS':(database,'dcmcomdsvrc.port'), 'ModelManagerDS':(database,'dcmcomdsvrc.port'),
             'DMServices':('SAS Advanced Analytics Common Data Server','aacmndbsvrc.port'),
             'JMS':('SAS JMS Broker','webappsrv.jms.server.port')}
    for f in index['resource']:
        endpoint = f['value']
        if not local(f) or endpoint['name'] not in kinds:
            continue
        name, key = kinds[endpoint['name']]
        services = target(name, endpoint['host'])
        ports = [p for p in model.r.facts_by_key({'configuration.'+key}) if
                 model.scope.belongs(endpoint['host'],p['scope']['host']) and p['evidence_class']=='file_configuration']
        if (len(services)==1 and ports and all(p['status']=='confirmed' and str(p['value'])==endpoint['port'] for p in ports)):
            yield name, [f,ports[0],services[0]['type']]

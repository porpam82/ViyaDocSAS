"""SAS 9.4 Intelligence Platform, System Administration Guide, Table 6.1."""
import re
from pathlib import PurePosixPath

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
    DIP: (METADATA,),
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
        if not name or row['type'].get('status') not in model.scope.accepted:
            continue
        if dependency.get('status') == 'conflict':
            continue
        if dependency.get('value') and (name != WEB or 'after_units' not in dependency
                                        or dependency.get('mapping_basis') == 'startup_prerequisites'):
            continue
        if name == WEB:
            # Only the owning instance's startup file establishes prerequisites.
            targets, local_targets, remote_targets = {}, set(), set()
            if row['script'].get('value') and hasattr(model, '_service_members'):
                for target, refs in configured_targets(model, row, host):
                    targets.setdefault(target, []).extend(refs)
                    if model.scope.belongs(refs[0]['value']['host'], host):
                        local_targets.add(target)
                    else:
                        remote_targets.add(target)
            if targets:
                refs = [item for evidence in targets.values() for item in evidence]
                result = rec('\n'.join(targets), [row['script'], *refs],
                             'Instance startup.prerequisites matched to a unique service owner and configured port.')
                result.update(mapping_basis='startup_prerequisites', runtime_tested=False,
                              configured_targets=list(targets), startup_prerequisites=list(targets),
                              ordering_targets=[target for target in targets if target in local_targets & local],
                              remote_prerequisites=[target for target in targets if target in remote_targets])
                if 'after_units' in dependency:
                    result['after_units'] = dependency['after_units']
                    result['display_value'] = result['value']
                result['previous_identity'] = dependency
                row['depends_on'] = result
            else:
                dependency.update(display_value='Not established', dependency_assessment='unknown')
            continue
        if not versions:
            continue
        required = PREREQUISITES.get(name, ())
        sources = [versions[0], row['type']]
        if name == CACHE and not local_web and local_job_runner and WEB in installed:
            # Table 6.1 distinguishes the server-tier locator on a separate
            # compute machine from middle-tier locator instances.
            required = (METADATA,)
        if name in NO_LISTED or (name == CACHE and local_web):
            # Absence of a documented dependency is represented by an empty
            # report cell. Never write a synthetic "None listed by SAS" value.
            continue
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


def _data_servers(model, owner):
    """Join one SDW component file to its local PostgreSQL instance in the same capture."""
    from .startup_declarations import _Evidence
    files = {}
    for fact in model.r.facts_by_key({'inventory.data_server_setting'}):
        source = fact.get('source') or {}
        path = PurePosixPath(source.get('path', ''))
        if (fact.get('status') != 'confirmed' or fact.get('evidence_class') != 'file_configuration'
                or not model.scope.belongs(fact.get('scope', {}).get('host'), owner)
                or path.parent.name != 'Utilities' or not path.name.endswith('.configuration.properties')
                or not isinstance(fact.get('value'), dict)):
            continue
        files.setdefault(source.get('source_id'), []).append(fact)
    if not files:
        return
    evidence = _Evidence(model, owner)
    for facts in files.values():
        capture = evidence.capture(facts[0])
        if not capture or any(evidence.capture(f) != capture for f in facts):
            continue
        settings = {f['value'].get('key'): f['value'].get('value') for f in facts}
        if len(settings) != len(facts) or not all(isinstance(v, str) for v in settings.values()):
            continue
        name = next((settings[k] for k in ('legal.name', 'configobj.name')
                     if re.fullmatch(r'[\w .&()-]+ Data Server', settings.get(k, ''))), None)
        short = settings.get('short.name', '')
        if not name or not re.fullmatch(r'[\w-]+', short):
            continue
        pairs = {(settings.get(h), settings.get(p)) for h, p in
                 [('host', 'port'), ('webinfdsvrc.dbhost', 'webinfdsvrc.dbport')]
                 if h in settings or p in settings}
        if len(pairs) != 1:
            continue
        target, port = pairs.pop()
        if not target or not port or not model.scope.belongs(target, owner):
            continue
        level = PurePosixPath(facts[0]['source']['path']).parent.parent
        config = evidence.file(capture, str(level / short / 'data/postgresql.conf'))
        if config and config['value']['bytes']:
            yield port, name, [*facts, config]


def configured_targets(model, row, host):
    """Only add a named service at the configured instance endpoint."""
    from .web_routes import routes
    script = PurePosixPath(row['script']['value'])
    from .service_configuration import service_label
    instance = service_label(str(script))
    if not instance or not instance.startswith(WEB + ': '):
        return
    label = row.get('type', {}).get('value')
    if label and label not in {WEB, instance}:
        return
    prerequisite_path = str(script.parent.parent / 'conf/startup.prerequisites')
    index, _ = routes(model)
    # Resolve each configured endpoint against an installed service and an
    # independently recorded port on its owner. No reference port defaults.
    from .port_rules import RULES
    entries = [f for f in index.get('prerequisite', []) if f['source']['path'] == prerequisite_path
               and model.scope.belongs(f['scope']['host'], host)]
    hashes = {f['source'].get('sha256') for f in entries}
    if len(hashes) != 1 or not re.fullmatch(r'[0-9a-f]{64}', next(iter(hashes)) or ''):
        return
    for f in entries:
        endpoint = f['value']
        description = endpoint['name']
        if description.startswith('The database server for '):
            candidates = [(r['product'], r) for r in RULES if r['purpose'] == 'Database endpoint']
        elif description == 'SAS Web Server':
            candidates = [('SAS Web Server Configuration', r) for r in RULES if r['product'] == description]
        elif description in {CACHE, 'SAS JMS Broker'}:
            purpose = 'Cache locator' if description == CACHE else 'JMS broker'
            candidates = [(description, r) for r in RULES if r['purpose'] == purpose]
        else:
            continue
        owners = [h for h in model._service_members if model.scope.belongs(endpoint['host'], h)]
        if len(owners) != 1:
            continue
        owner = owners[0]
        def settings(key):
            return [p for p in model.r.facts_by_key({'configuration.' + key})
                    if model.scope.belongs(p['scope']['host'], owner)
                    and p['evidence_class'] == 'file_configuration']
        matched = {}
        if description.startswith('The database server for '):
            if not hasattr(model, '_data_servers'):
                model._data_servers = {}
            if owner not in model._data_servers:
                model._data_servers[owner] = list(_data_servers(model, owner))
            for port, name, refs in model._data_servers[owner]:
                if port == endpoint['port']:
                    matched.setdefault(name, [f]).extend(refs)
        for name, rule in candidates:
            services = [s for s in model._service_members[owner]
                        if (s['type'].get('value') or '').split(': ',1)[0] == name
                        and s['type'].get('status') in model.scope.accepted
                        and s['script'].get('value') and s['script'].get('status') in model.scope.accepted]
            ports = settings(rule['key'])
            if name == CACHE:
                # The scheduler can reference a remote locator. Prefer each
                # locator's own control script when its literal port is visible.
                local = [(service, p) for service in services for p in settings('LOCATOR_PORT')
                         if p['source'].get('path') == service['script']['value']
                         and service_label(p['source']['path']) == service['type']['value']
                         and p['source'].get('source_id') and p['source'].get('line')
                         and re.fullmatch('[a-f0-9]{64}', p['source'].get('sha256') or '')
                         and service['script'].get('observed_script_sha256') in (None, p['source']['sha256'])]
                if local:
                    hits = [(service, p) for service, p in local
                            if p['status'] == 'confirmed' and str(p['value']) == endpoint['port']]
                    if len(hits) == 1:
                        service, setting = hits[0]
                        matched[name] = [f, setting, service['type'], service['script']]
                    continue
            hosts = settings(rule['host']) if rule['host'] else []
            enabled = settings(rule['enabled']) if rule['enabled'] else []
            if (len(services) == 1 and ports and all(p['status'] == 'confirmed'
                    and str(p['value']) == endpoint['port'] for p in ports)
                    and all(h['status'] == 'confirmed' and model.scope.belongs(h['value'], owner) for h in hosts)
                    and all(s['status'] == 'confirmed' and str(s['value']).lower() in {'true','yes','1'} for s in enabled)):
                matched.setdefault(name, [f]).extend([*ports, *hosts, *enabled, services[0]['type'], services[0]['script']])
        if len(matched) == 1:
            yield next(iter(matched.items()))

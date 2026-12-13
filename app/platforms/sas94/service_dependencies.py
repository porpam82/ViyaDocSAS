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

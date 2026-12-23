"""Source-backed diagram for section 3.4, in the original Word picture slot.

Registry presence, supplied configuration and live operation are different
claims. No machine, connection or port is inferred from a licence or plan.
"""
from collections import Counter
from copy import deepcopy
from io import BytesIO
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of
from ...documents.word import body_child_spans
from .deployment import DeploymentData
from .cover import environment_label
from .engagement import missing
from .template import DEFAULT_TEMPLATE, load_contract

MISSING = 'To be confirmed'
# Architecture-level packages, not documentation, clients or every registry DLL.
PRIMARY_PRODUCTS = {'base', 'lasr', 'erssvr', 'tcsvr', 'biprepmid'}
RULE = ('Observed Linux identities and host-bound registry/configuration evidence; '
        'operator declaration confirms complete single-machine scope. Plans, licences '
        'and endpoint names never create physical machines or service relationships.')
COLLECTION = ('Run the existing collector on every SAS host with the actual SASHome and '
              'configuration roots. Retain hostname/FQDN, Linux release, registry.xml, '
              'setenv.sh CATALINA_BASE and component discovery records. For unresolved '
              'service placement, retain omaconfig.xml, ObjectSpawner and server-context '
              'configuration projections and the read-only Metadata machine/server '
              'associations. Endpoint aliases require explicit machine associations; '
              'a TCP endpoint or licence alone is insufficient.')

ROLE_NAMES = {'metadata': 'Metadata', 'compute': 'Compute', 'workspace': 'Workspace',
              'object-spawner': 'Object Spawner', 'stored-process': 'Stored Process',
              'grid-control': 'Grid Control', 'grid-controller': 'Grid Control',
              'grid-master': 'Grid Control', 'grid-node': 'Grid Node', 'grid-execution': 'Grid Node',
              'grid': 'Grid (controller/node role not specified)',
              'middle-tier': 'Midtier', 'midtier': 'Midtier', 'web': 'Web',
              'shared-infrastructure': 'Shared infrastructure', 'database': 'Database',
              'storage': 'Shared storage', 'visual-analytics': 'Visual Analytics', 'lasr': 'LASR', 'vaar': 'VAAR'}

# Broad host roles from identified component placement, never product licensing
# or arbitrary directory names. Logical instances remain inside their host.
COMPONENT_ROLES = {
    'metadata_server': 'Metadata',
    **{kind: 'Compute' for kind in ('workspace_server', 'pooled_workspace_server',
       'stored_process_server', 'batch_server', 'object_spawner', 'connect_server',
       'connect_spawner', 'olap_server', 'scheduling_server')},
    **{kind: 'Midtier' for kind in ('web_app_server', 'web_server',
       'cache_locator', 'jms_broker', 'remote_services', 'environment_manager')},
    'web_database': 'Database', 'postgresql_data_server': 'Database', 'lsf_control': 'Grid Control',
    'lsf_execution': 'Grid Node', 'lsf_cluster': 'Grid (controller/node role not specified)',
    'sas_grid_server': 'Grid (controller/node role not specified)',
    'lasr_server': 'LASR', 'visual_analytics': 'Visual Analytics', 'vaar': 'VAAR',
}


def evidence_state(rows):
    classes = {row.get('evidence_class') for row in rows}
    if classes & {'operator_assertion', 'manual_user', 'document_control'}:
        return 'operator-declared'
    if classes <= {'live_system', 'supplied_linux_capture'}:
        return 'observed'
    return 'configured'


def _english(record, reason):
    return record if record.get('value') is not None else dict(record, reason=reason)


def machine_order(machine):
    roles = [row['value'] for row in machine['roles']]
    for rank, labels in enumerate((('Metadata',), ('Compute', 'Grid Control'), ('Grid Node',), ('Midtier', 'Web'))):
        if any(role.startswith(labels) for role in roles):
            return rank
    return 4


class ArchitectureData:
    def __init__(self, resolver):
        from .report import ACCEPTED, _source_record
        self.resolver = resolver
        self.accepted, self.record = ACCEPTED, _source_record
        self.deployment = DeploymentData(resolver)

    def scheduler_roles(self, machines):
        """Attribute scheduler rows to uniquely identified machines, never the query client."""
        from .host_identity import canonical
        from .installation_distribution import DistributionData
        probes = [f for f in self.resolver.facts
                  if f.get('key') in {'inventory.grid_observations', 'sas.grid'}
                  and f.get('status') in self.accepted and f.get('source')
                  and f.get('evidence_class') in {'live_system', 'supplied_linux_capture'}
                  and isinstance(f.get('value'), dict) and f['value'].get('probe') in {'lsid', 'bhosts'}]
        roles = [{} for _ in machines]
        if not probes:
            return roles
        names = {}
        for index, aliases in enumerate(machines):
            for alias in aliases:
                names.setdefault(canonical(alias), set()).add(index)
            media = DistributionData(self.resolver).recorded_media(aliases[0])
            short = media.get('recorded_hostname')
            fqdn = media.get('presentation_hostname')
            if short and fqdn and canonical(fqdn).split('.')[0] == canonical(short):
                names.setdefault(canonical(short), set()).add(index)
        for fact in probes:
            value = fact['value']
            for row in value.get('records') or []:
                if not isinstance(row, dict):
                    continue
                if value['probe'] == 'lsid' and row.get('key') == 'master name':
                    name, role = row.get('value'), 'Grid Control (LSF master)'
                elif value['probe'] == 'bhosts' and row.get('STATUS') == 'ok':
                    name, role = row.get('HOST_NAME'), 'Grid Node (LSF execution)'
                else:
                    continue
                matches = names.get(canonical(name), set()) if isinstance(name, str) else set()
                if len(matches) == 1:
                    roles[next(iter(matches))].setdefault(role, []).append(fact)
        return roles

    def hosts(self):
        r = self.resolver
        machines = self.deployment.deployment_evidence()['observed_sas_machines']
        # A separately observed shared-infrastructure host may have no SASHome.
        # Its explicit role and independent machine identity are both required.
        for role in r.facts:
            if (role.get('key') != 'infrastructure.roles' or role.get('status') not in self.accepted
                    or role.get('evidence_class') not in {'live_system', 'file_configuration', 'operator_assertion', 'manual_user'}):
                continue
            host = role.get('scope', {}).get('host')
            values = role.get('value') if isinstance(role.get('value'), list) else [role.get('value')]
            if not host or not any(isinstance(value, str) and value in {'shared-infrastructure', 'storage', 'database'} for value in values):
                continue
            identities = [f for f in r.facts if f.get('key') in {'system.hostname', 'system.fqdn'}
                          and f.get('status') in self.accepted and f.get('value')
                          and f.get('evidence_class') in {'live_system', 'supplied_linux_capture'}
                          and r.same_host(f.get('scope', {}).get('host'), host)]
            if identities and not any(host in aliases for aliases in machines):
                machines.append(sorted({host, *(str(f['value']) for f in identities)}))
        result = []
        for aliases, scheduler in zip(machines, self.scheduler_roles(machines)):
            name = max(aliases, key=lambda x: ('.' in x, len(x)))
            belongs = lambda row: any(r.same_host(row.get('scope', {}).get('host'), a) for a in aliases)
            local = [f for f in r.facts if belongs(f) and f.get('status') in self.accepted]
            identities = [f for f in local if f.get('key') in {'system.hostname','system.fqdn'}
                          and f.get('evidence_class') in {'supplied_linux_capture','live_system'}]
            host_resolver = type(r)(dict(r.bundle, facts=local), {})
            os_record = DeploymentData(host_resolver).resolve('deployment.operating_systems')
            home = _english(host_resolver.pick('sas.home'), 'No unambiguous host-bound SASHome supplied.')
            configured = []
            for row in r.rows('configuration'):
                if (belongs(row) and row.get('status') in self.accepted
                        and row.get('key') == 'CATALINA_BASE'
                        and row.get('evidence_class') in {'literal_source_not_executed', 'file_configuration'}
                        and re.fullmatch(r'/[^\r\n$@{}]+/Web/WebAppServer/[^/]+', str(row.get('value', '')))):
                    configured.append(row)
            unique = {}
            for row in configured:
                unique.setdefault(row['value'], []).append(row)
            instances = [self.record(path, rows, derivation='Literal CATALINA_BASE assignment; script not executed.')
                         for path, rows in unique.items()]
            roots = {}
            for row in configured:
                roots.setdefault(row['value'].split('/Web/WebAppServer/')[0], []).append(row)
            levels = [self.record(path, rows, derivation='Configuration root before /Web/WebAppServer in CATALINA_BASE.')
                      for path, rows in roots.items()]
            registry = [p for p in r.rows('products') if belongs(p)
                        and p.get('status') in self.accepted and p.get('evidence_class') == 'installation_registry'
                        and p.get('installation_path') and p.get('name')]
            primary = {}
            for row in registry:
                if row.get('product_id') in PRIMARY_PRODUCTS:
                    primary.setdefault((row['name'],row.get('version'),row['installation_path']), []).append(row)
            products = [dict(self.record(f'{n} {v or ""}'.strip(), rows,
                                        derivation='Named primary component in host-bound installation registry; not proof of a running service.'),
                             installation_path=path, diagram_name=n)
                        for (n,v,path),rows in primary.items()]
            # Prefer the reviewed host identity resolver, never the longest alias.
            from .installation_distribution import DistributionData
            scope_host = identities[0].get('scope', {}).get('host') if identities else name
            identity = DistributionData(r).hostname(scope_host)
            roles = []
            # The collector's identity.roles is a broad collection context.  It
            # can mention every component reachable through a shared SASHome or
            # SASConfig and therefore must not create physical roles in the
            # architecture picture.  Explicit collection/system/infrastructure
            # role records remain valid physical declarations.  Component
            # placement evidence is retained below for configuration chapters.
            physical_role_rows = [f for f in local if f.get('key') in {
                'collection.roles', 'system.roles', 'infrastructure.roles'
            } and f.get('evidence_class') in {
                'live_system', 'supplied_linux_capture', 'file_configuration',
                'operator_assertion', 'manual_user', 'document_control'
            }]
            supplied_roles = [f for f in local if f.get('key') == 'web.roles'
                              and f.get('evidence_class') in {'manual_user','operator_assertion'}]
            # A manual web.roles declaration is also a physical declaration when
            # present.  Prefer it over discovery, as before, while keeping the
            # generic collection role records available as evidence.
            declared_rows = supplied_roles or physical_role_rows
            for row in declared_rows:
                value = row.get('value')
                names = value if isinstance(value, list) else re.split('[,;]', value) if isinstance(value, str) else []
                for key in names:
                    normalized_key = str(key).strip()
                    if normalized_key in ROLE_NAMES:
                        label = ROLE_NAMES[normalized_key]
                        if not any(rec['value'] == label for rec in roles):
                            rec = dict(self.record(label, [row]), evidence_state=evidence_state([row]))
                            if supplied_roles:
                                rec['resolution'] = {'type':'explicit_manual_roles','previous':deepcopy(declared_rows)}
                            roles.append(rec)
            # A Grid Worker is a compute host by definition for the physical
            # diagram.  Keep the literal Grid Node role and add the Compute tier
            # label only when the declaration did not already contain it.
            if declared_rows and any(role['value'] == 'Grid Node' for role in roles) \
                    and not any(role['value'] == 'Compute' for role in roles):
                source_rows = [row for row in declared_rows
                               if any(str(value).strip() in {'grid-node', 'grid-execution'}
                                      for value in (row.get('value') if isinstance(row.get('value'), list)
                                                    else re.split('[,;]', row.get('value'))
                                                    if isinstance(row.get('value'), str) else []))]
                if source_rows:
                    roles.append(dict(self.record('Compute', source_rows),
                                      evidence_state=evidence_state(source_rows),
                                      derivation='Grid Worker/Grid Node declaration identifies the Compute tier.'))
            from .component_scope import component_reference, identified_component, retained_configuration
            components = []
            for row in r.inventory.get('discovered_components', []):
                state = identified_component(row, self.accepted)
                if (not state or not belongs(row) or row.get('type') not in COMPONENT_ROLES
                        or (row.get('host') and not r.same_host(row['host'], row.get('scope', {}).get('host')))):
                    continue
                if COMPONENT_ROLES[row['type']] == 'Database' and state != 'observed':
                    # Require server-side evidence, not client or JDBC settings.
                    if not any(PurePosixPath(f.get('path', '')).name in {
                            'postgresql.conf', 'postgresql.auto.conf', 'pg_hba.conf', 'PG_VERSION'}
                            and f.get('lifecycle') == 'runtime' and f.get('kind') == 'file'
                            and f.get('status') in (None, 'completed')
                            and re.fullmatch(r'[0-9a-f]{64}', f.get('sha256') or '')
                            and not retained_configuration(f['path'])
                            and '..' not in PurePosixPath(f['path']).parts
                            and f['path'].startswith(row['paths']['root'].rstrip('/') + '/')
                            for f in row.get('files', [])):
                        continue
                components.append((row, state))
            grouped = {}
            for row, state in components:
                grouped.setdefault(COMPONENT_ROLES[row['type']], []).append((row, state))
            # When a physical role declaration exists, discovered components
            # remain placement evidence but cannot add Metadata, Database,
            # Midtier or other local roles to the architecture picture.  This is
            # essential on shared filesystems where every host can see the same
            # configuration tree.  With no declaration, retain the established
            # source-qualified component-role fallback.
            if not declared_rows:
                for label, observations in grouped.items():
                    existing = next((record for record in roles if record['value'] == label), None)
                    evidence = [component_reference(row) for row, _ in observations]
                    record = dict(self.record(label, evidence, derivation=
                        'Identified local component markers or explicitly attributed process evidence; '
                        'no service-health or complete-deployment claim.'),
                        evidence_state='observed' if any(state == 'observed' for _, state in observations) else 'configured')
                    if existing:
                        record['corroborated_declaration'] = existing
                        roles[roles.index(existing)] = record
                    else:
                        roles.append(record)
            # Scheduler probes are host-specific live evidence and may refine a
            # declared role.  They are independent of shared configuration
            # placement, so they remain eligible even when collection.roles is
            # present.
            for label, facts in sorted(scheduler.items()):
                roles = [role for role in roles if role['value'] != label.split(' (')[0]]
                roles.append(dict(self.record(label, facts, derivation=
                    'Unique machine match in LSF lsid master name or bhosts execution host with status ok.'),
                    evidence_state='observed'))
            if any(role['value'].startswith(('Grid Control', 'Grid Node')) for role in roles):
                roles = [role for role in roles if role['value'] != ROLE_NAMES['grid']]
            for row, _ in components:
                level = (row.get('paths') or {}).get('level')
                if isinstance(level, str) and level.startswith('/') and not any(rec['value'] == level for rec in levels):
                    levels.append(self.record(level, [component_reference(row)], derivation='Configuration level recorded for an identified local component.'))
            coverage = (self.record('Local roles evidenced: ' + ', '.join(sorted(grouped)) +
                                   '. Exhaustive installation coverage is not established.',
                                   [component_reference(row) for row, _ in components], derivation=
                                   'Positive source-qualified placement; component collection status is retained without declaring complete discovery.')
                        if components else missing('Local Metadata, Object Spawner, Workspace and other service placements require component-specific configuration/Metadata associations; registry and licence names are insufficient.'))
            result.append({'hostname': identity,
                           'aliases': aliases, 'operating_system': os_record, 'sas_home': home,
                           'roles': roles,
                           'configuration_roots': levels, 'installed_components': products,
                           'web_instances': instances, 'registry_component_count':len(registry),
                           'configuration_coverage': coverage,
                           'component_placement_evidence': [row for row, _ in components]})
        from .product_names import instance_key
        for machine in result:
            machine['web_instances'].sort(key=lambda row: instance_key(row['value']))
        return sorted(result, key=machine_order)

    def mapping(self):
        r = self.resolver
        for fact in r.facts:
            if fact.get('key') != 'web.roles':
                continue
            scope = fact.get('scope', {}).get('host')
            matches = [h for h in r.hosts if r.same_host(scope, h.get('hostname') or h.get('fqdn'))]
            values = fact.get('value')
            if (len(matches) != 1 or not isinstance(values, list) or not values
                    or any(value not in ROLE_NAMES for value in values)):
                raise ValueError('Manual role declaration has an unknown/ambiguous host or unsupported role.')
        deployment = self.deployment.resolve('deployment.topology')
        environment = _english(r.pick('identity.environment'), 'Environment not supplied or conflicting.')
        if environment.get('value'):
            environment = dict(environment, value=environment_label(environment['value']))
        fields = [{'field':'deployment.topology','record':deployment,'rule':RULE},
                  {'field':'deployment.environment','record':environment,'rule':'Collector/project environment answer.'}]
        hosts = self.hosts()
        for i,host in enumerate(hosts):
            for key in ['hostname','operating_system','sas_home','roles','configuration_roots','installed_components','web_instances','configuration_coverage']:
                records = host[key] if isinstance(host[key],list) else [host[key]]
                for j,record in enumerate(records or [missing('No host-bound evidence supplied for this element.')]):
                    fields.append({'field':f'hosts[{i}].{key}[{j}]','record':record,
                                   'rule':record.get('derivation') or record.get('reason') or RULE})
        endpoints = [e for e in r.rows('endpoints') if e.get('status') in self.accepted]
        relationships, unresolved = [], []
        for fact in r.facts:
            if fact.get('key') != 'topology.relationship':
                continue
            value = fact.get('value')
            if (fact.get('status') not in self.accepted or not isinstance(value, dict)
                    or fact.get('evidence_class') not in {'live_system', 'file_configuration', 'operator_assertion', 'manual_user'}):
                unresolved.append(fact.get('id')); continue
            targets = []
            for side in ('from', 'to'):
                matches = [h['hostname'].get('value') for h in hosts if h['hostname'].get('value')
                           and any(r.same_host(value.get(side), alias) for alias in h['aliases'])]
                targets.append(matches[0] if len(matches) == 1 else None)
            if not all(targets) or not isinstance(value.get('type'), str) or not value['type'].strip():
                unresolved.append(fact.get('id')); continue
            relationships.append({'from': targets[0], 'to': targets[1], 'type': value['type'],
                                  'evidence_state': evidence_state([fact]), 'record': self.record(value, [fact])})
            fields.append({'field': f'relationships[{len(relationships) - 1}]', 'record': relationships[-1]['record'],
                           'rule': 'Explicit attributed relationship between independently observed machines; no operational reachability claim.'})
        return {'schema':'sas94-page-mapping-v1','template_page':10,'section_id':'deployed-physical-architecture',
                'language':'en','generated_at':r.now,'deployment':deployment,'environment':environment,
                'hosts':hosts,'relationships':relationships, 'unresolved_relationships': unresolved,
                'fields':fields,'summary':dict(Counter(f['record']['status'] for f in fields)),
                'status':'partial','collection_rule':COLLECTION,
                'exclusions':{'planned_machine_count':len(r.rows('planned_machines')),
                              'metadata_endpoint_count':len(endpoints),
                              'endpoint_hosts':sorted({str(e['host']) for e in endpoints if e.get('host')}),
                              'reason':'Plans describe intended machines. Endpoint names can be aliases or remote targets; neither establishes a local physical machine or connection.'},
            'limits':'Architecture overview of supplied observations, not live service validation. Role declarations retain their evidence state. Relationships require explicit source-bound endpoints; no default ports, hardware sizes or additional hosts are invented. Missing placement and relationships remain explicit gaps.',
                'source_catalog':r.bundle.get('sources',[])}


def diagram_png(mapping):
    """Deterministic PNG, bundled Pillow font; no OS font or external renderer."""
    from PIL import Image, ImageDraw, ImageFont
    hosts = mapping['hosts']
    if len(hosts) > 4:
        from .physical_diagram import render
        return render(mapping)
    scale = 2
    width,height = 1600,716  # Original slot ratio 6583680 / 2943860.
    image = Image.new('RGB',(width*scale,height*scale),'white')
    draw = ImageDraw.Draw(image)
    blue,ink = '#277e91','#26343a'
    def box(rect,fill,outline=None):
        draw.rectangle(tuple(int(v*scale) for v in rect),fill=fill,outline=outline,width=2*scale)
    def label(x,y,value,*,size=25,color=ink,maximum=None,yellow=False):
        value = str(value)
        font = ImageFont.load_default(size=size*scale)
        # Never silently clip long names: shrink to a minimum, then fail explicitly.
        while maximum and draw.textlength(value,font=font)>maximum*scale and size>16:
            size -= 1; font=ImageFont.load_default(size=size*scale)
        if maximum and draw.textlength(value,font=font)>maximum*scale:
            raise ValueError('Architecture label exceeds the original diagram slot; review layout: '+value)
        if yellow or MISSING in value:
            bounds=draw.textbbox((x*scale,y*scale),value,font=font)
            draw.rectangle((bounds[0]-3*scale,bounds[1]-2*scale,bounds[2]+3*scale,bounds[3]+2*scale),fill='#ffff00')
        draw.text((x*scale,y*scale),value,font=font,fill=color)
    title=mapping['deployment'].get('value') or MISSING
    label(18,10,title,size=32,color=blue,maximum=1535)
    label(18,51,mapping['environment'].get('value') or MISSING,size=25,maximum=1535)
    if not hosts:
        box((18,103,1580,625),'#eef6f8',blue)
        label(45,150,'Observed SAS machines: '+MISSING,yellow=True,maximum=1470)
    elif len(hosts)==1:
        host=hosts[0]
        box((18,97,1580,647),'#f6fbfc',blue)
        label(40,115,host['hostname'].get('value') or MISSING,size=31,color=blue,maximum=1500)
        label(40,158,host['operating_system'].get('value') or MISSING,maximum=1490)
        label(40,197,'SASHome: '+(host['sas_home'].get('value') or MISSING),maximum=1490)
        roots='; '.join(r['value'] for r in host['configuration_roots']) or MISSING
        label(40,232,'SAS configuration: '+roots,maximum=1490)
        box((40,285,826,568),'#e0f0f4');box((848,285,1555,568),'#e0f0f4')
        label(55,300,'Installed components (registry)',color=blue,maximum=751)
        products=host['installed_components']
        if len(products)>6:
            raise ValueError('Too many primary components for the original architecture slot; review layout.')
        for i,row in enumerate(products or [missing('No installed primary components supplied.')]):
            label(55,342+i*34,row.get('value') or MISSING,size=24,maximum=751)
        label(865,300,'Web instances (configuration)',color=blue,maximum=670)
        instances=host['web_instances']
        if len(instances)>5:
            raise ValueError('Too many web instances for the original architecture slot; review layout.')
        for i,row in enumerate(instances or [missing('No web instance configuration supplied.')]):
            label(865,342+i*34,PurePosixPath(row['value']).name if row.get('value') else MISSING,size=25,maximum=670)
        label(40,592,'Other service placement and relationships: '+MISSING,size=24,maximum=1490)
    else:
        for i,host in enumerate(hosts):
            x=18+(i%2)*790;y=100+(i//2)*270
            box((x,y,x+772,y+250),'#eef6f8',blue)
            label(x+14,y+14,host['hostname'].get('value') or MISSING,maximum=740)
            label(x+14,y+54,host['operating_system'].get('value') or MISSING,size=22,maximum=740)
            label(x+14,y+93,'SASHome: '+(host['sas_home'].get('value') or MISSING),size=21,maximum=740)
            label(x+14,y+135,f"Primary registry packages: {len(host['installed_components'])}; web instances: {len(host['web_instances'])}",size=21,maximum=740)
            label(x+14,y+183,'Service relationships: '+MISSING,size=22,maximum=740)
    label(18,670,'Evidence overview; installed/configured does not certify running services. See Page_10_Mapping.',size=22,maximum=1540)
    output=BytesIO();image.save(output,format='PNG');return output.getvalue()


def architecture_bounds(tree):
    from .report import NS
    nodes=list(tree.find('w:body',NS))
    starts=[i for i,n in enumerate(nodes) if text_of(n)=='Deployed Physical Architecture']
    if len(starts)!=1:
        raise ValueError('Expected exactly one Deployed Physical Architecture section.')
    start=starts[0]
    end=next((i for i in range(start+1,len(nodes)) if text_of(nodes[i])=='Software Installation Distribution and Details'),None)
    if end is None: raise ValueError('Architecture end boundary missing.')
    return start,end


def apply_architecture(parts, tree, mapping):
    """Reuse controlled picture styling; insert one consolidated inline diagram."""
    from .report import NS
    from .physical_diagram import render_pages
    start, end = architecture_bounds(tree)
    body = tree.find('w:body', NS)
    nodes = list(body)[start + 1:end]
    anchors = [a for node in nodes for a in node.findall('.//wp:anchor', NS)]
    # Also accept our generated layout during an explicit new-version revision.
    if not anchors:
        anchors = [a for node in nodes for a in node.findall('.//wp:inline', NS)
                   if a.find('wp:docPr', NS) is not None and
                   a.find('wp:docPr', NS).get('name', '').startswith('SAS94 Architecture panel ')]
    if not anchors:
        raise ValueError('Expected a controlled architecture picture prototype.')
    prototype = deepcopy(anchors[0])
    width = int(prototype.find('wp:extent', NS).get('cx'))
    rels = etree.fromstring(parts['word/_rels/document.xml.rels'])
    rel_ns = '{http://schemas.openxmlformats.org/package/2006/relationships}'
    image_type = NS['r'] + '/image'
    # Remove only earlier architecture-generated relationships/media.
    for rel in list(rels):
        if rel.get('Target', '').startswith('media/architecture-panel-'):
            parts.pop('word/' + rel.get('Target'), None)
            rels.remove(rel)
    used_ids = {node.get('Id') for node in rels}
    doc_ids = [int(node.get('id')) for node in tree.findall('.//wp:docPr', NS) if node.get('id', '').isdigit()]
    next_doc_id = max(doc_ids, default=0) + 1
    for node in nodes:
        body.remove(node)
    pages = render_pages(mapping)
    heading = body[start]
    anchor = heading
    w = '{' + NS['w'] + '}'
    props = heading.find(w + 'pPr')
    if props is None:
        props = etree.Element(w + 'pPr'); heading.insert(0, props)
    for number, page in enumerate(pages, 1):
        paragraph = etree.Element(w + 'p')
        panel_props = etree.SubElement(paragraph, w + 'pPr')
        etree.SubElement(panel_props, w + 'spacing', {w + 'before': '120', w + 'after': '120',
                                                     w + 'line': '240', w + 'lineRule': 'auto'})
        etree.SubElement(panel_props, w + 'jc', {w + 'val': 'center'})
        drawing = etree.SubElement(etree.SubElement(paragraph, w + 'r'), w + 'drawing')
        picture = deepcopy(prototype)
        picture.tag = '{' + NS['wp'] + '}inline'
        picture.attrib.clear()
        allowed = {'extent', 'effectExtent', 'docPr', 'cNvGraphicFramePr', 'graphic'}
        for child in list(picture):
            if etree.QName(child).localname not in allowed:
                picture.remove(child)
        height = round(width * page['plan']['size'][1] / page['plan']['size'][0])
        picture.find('wp:extent', NS).set('cy', str(height))
        for extent in picture.xpath('.//*[local-name()="xfrm"]/*[local-name()="ext"]'):
            extent.set('cx', str(width)); extent.set('cy', str(height))
        name = f'architecture-panel-{number}.png'
        rid = f'rIdArchitecturePanel{number}'
        while rid in used_ids:
            rid += 'x'
        used_ids.add(rid)
        etree.SubElement(rels, rel_ns + 'Relationship', Id=rid, Type=image_type, Target='media/' + name)
        for blip in picture.xpath('.//*[local-name()="blip"]'):
            blip.set('{' + NS['r'] + '}embed', rid)
        prop = picture.find('wp:docPr', NS)
        prop.set('id', str(next_doc_id)); next_doc_id += 1
        prop.set('name', f'SAS94 Architecture panel {number}')
        prop.set('descr', json.dumps({'hosts': page['plan']['hosts'], 'kind': page['plan']['kind'],
                                     'sha256': page['sha256']}, sort_keys=True))
        for cprop in picture.xpath('.//*[local-name()="cNvPr"]'):
            cprop.set('id', str(next_doc_id)); next_doc_id += 1
            cprop.set('name', name)
        drawing.append(picture)
        anchor.addnext(paragraph); anchor = paragraph
        parts['word/media/' + name] = page['png']
    parts['word/_rels/document.xml.rels'] = etree.tostring(rels, encoding='UTF-8', xml_declaration=True)
    # Keep the original media member for template compatibility; it is no longer referenced.
    mapping['diagram_pages'] = [{'number': i, 'kind': p['plan']['kind'], 'hosts': p['plan']['hosts'],
                                 'sha256': p['sha256']} for i, p in enumerate(pages, 1)]
    return 'word/media/architecture-panel-1.png'


def validate_architecture(parts, mapping):
    """Check the final package, after all TOC and confidentiality mutations."""
    from .report import NS
    from .physical_diagram import render_pages
    tree = etree.fromstring(parts['word/document.xml'])
    rels = etree.fromstring(parts['word/_rels/document.xml.rels'])
    targets = {r.get('Id'): r.get('Target') for r in rels}
    start, end = architecture_bounds(tree)
    panels = [item for node in list(tree.find('w:body', NS))[start:end]
              for item in node.findall('.//wp:inline', NS)]
    expected = render_pages(mapping)
    if len(panels) != len(expected):
        raise ValueError('Final Word architecture panel count differs from evidence.')
    for panel, page in zip(panels, expected):
        paragraph = next(parent for parent in panel.iterancestors() if parent.tag == '{' + NS['w'] + '}p')
        spacing = paragraph.find('w:pPr/w:spacing', NS)
        if spacing is None or spacing.get('{' + NS['w'] + '}lineRule') != 'auto':
            raise ValueError('Final Word architecture paragraph would clip its inline picture.')
        extent = panel.find('wp:extent', NS)
        width, height = int(extent.get('cx')), int(extent.get('cy'))
        if height != round(width * page['plan']['size'][1] / page['plan']['size'][0]):
            raise ValueError('Final Word architecture picture proportions changed.')
        prop = panel.find('wp:docPr', NS)
        metadata = json.loads(prop.get('descr', '{}'))
        blip = panel.xpath('.//*[local-name()="blip"]')[0]
        target = targets.get(blip.get('{' + NS['r'] + '}embed'))
        data = parts.get('word/' + (target or ''))
        if (not data or hashlib.sha256(data).hexdigest() != page['sha256']
                or metadata.get('sha256') != page['sha256'] or metadata.get('hosts') != page['plan']['hosts']):
            raise ValueError('Final Word architecture differs from rendered source evidence.')
    return {'status': 'passed', 'panel_count': len(panels), 'host_count': len(mapping['hosts']),
            'embedded_png_hashes_verified': True, 'checked_after_final_mutations': True}


def write_diagram_artifacts(mapping, document):
    from .physical_diagram import render_pages, combined_svg
    folder = Path(document).with_suffix('.architecture')
    folder.mkdir(exist_ok=False)
    pages = render_pages(mapping)
    svg = folder / 'architecture.svg'; svg.write_bytes(combined_svg(pages))
    manifest = {'schema': 'sas94-diagram-artifacts-v1', 'pages': [], 'svg_sha256': hashlib.sha256(svg.read_bytes()).hexdigest()}
    for number, page in enumerate(pages, 1):
        png = folder / f'panel-{number}.png'; png.write_bytes(page['png'])
        vector = folder / f'panel-{number}.svg'; vector.write_bytes(page['svg'])
        manifest['pages'].append({'png': png.name, 'svg': vector.name, 'sha256': page['sha256'],
                                  'hosts': page['plan']['hosts'], 'kind': page['plan']['kind']})
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return {'directory': str(folder), 'svg': str(svg), 'manifest': str(folder / 'manifest.json')}


def revise_architecture(bundle,base_docx,output_docx):
    from .evidence import validate_bundle
    from .report import Resolver, NS
    if not validate_bundle(bundle)['passed']: raise ValueError('Evidence validation failed.')
    output=Path(output_docx)
    if output.exists(): raise FileExistsError(output)
    contract=load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest()!=contract['neutral_template_sha256']:
        raise ValueError('The controlled template has changed.')
    with ZipFile(base_docx) as z: parts={n:z.read(n) for n in z.namelist()}
    for n,digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[n]).hexdigest()!=digest: raise ValueError('Original formatting resource differs: '+n)
    original=parts['word/document.xml'];tree=etree.fromstring(original)
    start,end=architecture_bounds(tree);spans=body_child_spans(original)
    mapping=ArchitectureData(Resolver(bundle,{})).mapping()
    media=apply_architecture(parts,tree,mapping)
    serialized=etree.tostring(tree,encoding='UTF-8');new=body_child_spans(serialized)
    new_start,new_end=architecture_bounds(tree)
    parts['word/document.xml']=original[:spans[start][0]]+serialized[new[new_start][0]:new[new_end-1][1]]+original[spans[end-1][1]:]
    etree.fromstring(parts['word/document.xml'])
    from ...documents.confidentiality import sanitize_docx, validate_docx_confidentiality
    confidentiality = sanitize_docx(parts, source_records=bundle.get('sources', []))
    architecture_check = validate_architecture(parts, mapping)
    output.parent.mkdir(parents=True,exist_ok=True)
    from .word_integrity import write_docx
    write_docx(parts, output)
    confidentiality['validation'] = validate_docx_confidentiality(output)
    artifacts = write_diagram_artifacts(mapping, output)
    return {'document':str(output.resolve()),'page_mapping':mapping,'architecture_artifacts':artifacts,'validation':{
        'status':'passed','evidence_coverage':'partial','outside_architecture_xml_byte_identical':True,
        'architecture':architecture_check, 'confidentiality':confidentiality,
        'changed_zip_members':['word/document.xml','word/_rels/document.xml.rels',media], 'controlled_template_preserved':True,
        'layout_change':'Overview and source-backed host panels paginate inside section 3.4; later content is unchanged.',
        'base_document_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}}


def mapping_markdown(mapping):
    cell=lambda value:str(value).replace('|','\\|').replace('\n','<br>')
    lines=['# Deployed Physical Architecture — original template page 10','',
           '| Element | Value / status | Actual source | Rule |','|---|---|---|---|']
    for field in mapping['fields']:
        r=field['record']
        sources='; '.join(f"{s.get('path',s.get('type'))}, {s.get('locator','')}, line {s.get('line') or 'not recorded'}" for s in r.get('sources',[]))
        lines.append('| '+' | '.join(map(cell,(field['field'],str(r.get('value') or MISSING)+' ('+r['status']+')',sources,field['rule'])))+' |')
    return '\n'.join(lines+['',mapping['collection_rule'],'',mapping['limits'],''])

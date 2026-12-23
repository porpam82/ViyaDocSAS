"""Sourced cells for the remaining installation report sections."""
from collections import defaultdict
from pathlib import PurePosixPath
import re
from urllib.parse import urlsplit

from .engagement import missing
from .product_names import instance_key
from .key_configuration import ConfigurationData
from .report_metadata import Metadata

SERVER_LABELS = {
    '0217e202-b560-11db-ad91-001083ff6836': 'SAS Metadata Server',
    'iom spawner': 'SAS Object Spawner',
    '620963ee-32bf-4128-bf5f-4b0df8ff90eb': 'SAS Pooled Workspace Server',
    '15931e31-667f-11d5-8804-00c04f35ac8c': 'SAS Stored Process Server',
    '440196d4-90f0-11d0-9f41-00a024bb830c': 'SAS Workspace Server',
    'e20e54b3-e5f4-47ed-b21d-03109bf9a4b8': 'SAS DATA Step Batch Server',
    'sasinfrastructuredata': 'SAS Web Infrastructure Platform Data Server',
    'b379c9c1-89e0-4e72-ba43-6a416899b5dd': 'Operating System Services Scheduling Server',
}


def rec(value, evidence, reason=None):
    from .report import _source_record
    result = _source_record(value, evidence, derivation=reason)
    if result.get('value') is None:
        result['reason'] = reason or 'An unambiguous supported source value has not been collected.'
    return result


def unique(rows):
    found={}
    for row in rows:
        key=tuple((k,str(v.get('value'))) for k,v in row.items())
        if key in found:
            for k,v in row.items():
                found[key][k].setdefault('sources',[]).extend(s for s in v.get('sources',[]) if s not in found[key][k]['sources'])
                for assignment in v.get('port_assignments',[]):
                    if assignment not in found[key][k].setdefault('port_assignments',[]):
                        found[key][k]['port_assignments'].append(assignment)
                for alias in v.get('account_aliases',[]):
                    if alias not in found[key][k].setdefault('account_aliases',[]):
                        found[key][k]['account_aliases'].append(alias)
                for field in ('naming_audit', 'fact_ids', 'evidence_classes'):
                    for item in v.get(field, []):
                        if item not in found[key][k].setdefault(field, []):
                            found[key][k][field].append(item)
        else:found[key]=row
    return list(found.values())


class RemainingData:
    def __init__(self,resolver):
        self.r=resolver;self.m=Metadata(resolver);self.scope=ConfigurationData(resolver)
        self.issues=[]

    def declared_rows(self,key,columns,host=None):
        rows=[]
        for fact in self.r.facts:
            if fact.get('key')!=key or fact.get('evidence_class') not in {'manual_user','operator_assertion'}:continue
            if host and not self.scope.belongs(fact.get('scope',{}).get('host'),host):continue
            value=fact.get('value')
            if not isinstance(value,str):continue
            for entry in value.split(';'):
                parts=[p.strip() for p in entry.split('|')]
                if len(parts)!=len(columns):
                    self.issues.append({'section':key,'reason':'Malformed owner declaration; row not used.'});continue
                record={k:rec(v,fact,'Explicit operator declaration; not an automatic observation.') for k,v in zip(columns,parts)}
                for r in record.values():
                    if r.get('value'):r.update(status='provided',method='manual')
                rows.append(record)
        return rows

    def product(self,oid,host=None,_seen=None):
        from .product_names import normalize_product_record
        return normalize_product_record(self._product(oid,host,_seen))

    def _product(self,oid,host=None,_seen=None):
        seen=set(_seen or ())
        if oid in seen:return missing('Cyclic Metadata product relationship; product ownership is unresolved.')
        seen.add(oid)
        cls=(self.m.attr(oid,'ClassIdentifier').get('value') or '').casefold()
        if cls in SERVER_LABELS:
            return rec(SERVER_LABELS[cls],self.m.sources(oid),'Standard product label for the recorded SAS Metadata class.')
        refs=[t for t in self.m.targets(oid,'DescriptiveComponent') if t != oid and t in self.m.ids('SoftwareComponent')]
        if len(refs)==1:
            label=self._product(refs[0],host,seen)
            if label.get('value'):return rec(label['value'],[label,*self.m.refs(oid,'DescriptiveComponent')],'Recorded deployed-to-descriptive component association.')
        products=[p for p in self.r.rows('products',host) if p.get('product_id')==cls and p.get('evidence_class')=='installation_registry'
                  and p.get('status') in self.scope.accepted]
        names={p.get('name') for p in products if p.get('name')}
        if len(names)==1:return rec(next(iter(names)),[*products,*self.m.sources(oid)],'Recorded component class matched to installation registry product ID.')
        for key in ('webapp.'+cls+'.legal.name',cls+'.software.component.name'):
            label=self.m.prop(oid,key)
            if label.get('value'):return label
        return self.m.attr(oid,'Name')

    def host_record(self,oid):
        records=[]
        for machine in self.m.targets(oid,'AssociatedMachine'):
            for key in ('DNSName','HostName'):
                v=self.m.attr(machine,key)
                if v.get('value'):records.append(v)
            # A Machine Name is accepted only when corroborated by this server's
            # explicitly registered connection host, not by its display label alone.
            n=self.m.attr(machine,'Name')
            if n.get('value') and any(self.m.attr(c,'HostName').get('value')==n['value'] for c in self.m.targets(oid,'SourceConnections')):
                records.append(n)
        if not records:
            for key in ('webappsrv.host.actual','webappsrv.host'):
                v=self.m.prop(oid,key)
                if v.get('value'):records.append(v)
        # Short names and aliases may identify the same collected physical host.
        if records:
            owners=[h for h in self.r.hosts if all(self.scope.belongs(r['value'],h['hostname']) for r in records)]
            if len(owners)==1:
                return rec(records[0]['value'],records,'Recorded machine names matched through evidenced host aliases.')
        return self.m.record(records,[r['value'] for r in records],'Explicit owning-machine/connection association.')

    def assigned(self,oid,host):
        registered=self.host_record(oid)
        if registered.get('value'):return self.scope.belongs(registered['value'],host)
        if registered.get('status')=='conflict':return False
        for target in self.m.targets(oid,'DependsOnComponents'):
            if (self.m.attr(target,'ClassIdentifier').get('value') or '').lower()!='webappsrv':continue
            owner=self.host_record(target)
            if owner.get('value') and self.scope.belongs(owner['value'],host):return True
        # Complete, owner-declared Single Machine may bind otherwise unassigned
        # definitions only to its recorded local deployment identity.
        if self.scope.topology.get('value')!='Single Machine Deployment' or len(self.r.hosts)!=1:return False
        declarations=[self.m.prop(d,'os.localhost.fqdn.host.name') for d in self.m.class_ids('levdirroot')]
        names={r.get('value') for r in declarations if r.get('value')}
        return len(names)==1 and self.scope.belongs(next(iter(names)),host)

    def ports(self,host):
        rows=[]
        for cid in self.m.ids('TCPIPConnection')+self.m.ids('SASClientConnection'):
            h=self.m.attr(cid,'HostName');p=self.m.attr(cid,'Port')
            if not h.get('value') or not self.scope.belongs(h['value'],host):continue
            if not re.fullmatch(r'[0-9]+',p.get('value') or '') or not 0<int(p['value'])<65536:continue
            owners=self.m.owners(cid,'SourceConnections')+self.m.owners(cid,'ProviderConnections')
            if not owners:
                self.issues.append({'section':'ports','object_id':cid,'reason':'Connection has no collected owning product association.'})
                rows.append({'product':missing('Owning product relationship not collected.'),'port':p});continue
            for owner in owners:
                label=self.product(owner,host)
                if label.get('value'):
                    label=rec(label['value'],[label,*self.m.refs(owner,'SourceConnections',cid),*self.m.refs(owner,'ProviderConnections',cid)],'Product explicitly owns this recorded connection.')
                rows.append({'product':label,'port':rec(p['value'],[p,h],'Configured port on the recorded host; no listening-port test.')})
        for oid in self.m.class_ids('webappsrv'):
            if not self.assigned(oid,host):continue
            for owner,key in self.m.properties:
                match=re.fullmatch(r'(webappsrv\.server[A-Za-z0-9_-]*)\.((?:http|https)\.port\.actual|jmx\.port)',key)
                if owner!=oid or not match:continue
                enabled=self.m.prop(oid,match[1]+'.is_enabled')
                if str(enabled.get('value')).lower() not in {'true','yes','1'}:continue
                name=self.m.prop(oid,match[1]+'.name');port=self.m.prop(oid,key)
                if not name.get('value') or not re.fullmatch(r'[0-9]+',port.get('value') or ''):continue
                if not 0<int(port['value'])<65536:continue
                rows.append({'product':rec('SAS Web Application Server '+name['value'],[name,enabled],
                    'Recorded enabled web-server definition; not a count of running instances.'),
                    'port':rec(port['value'],[port,enabled],'Explicit actual web port or configured JMX port; not a listening-port check.')})
        from .port_assignments import component_ports
        rows.extend(component_ports(self,host))
        # The portable collector also records configured port properties from
        # local files.  These rows are source-backed evidence and must feed
        # section 4.1.7 even when Metadata queries are unavailable.  They are
        # deliberately kept separate from Metadata ownership logic because a
        # property source already identifies the collecting host and exact
        # file/line.  No listening-port or network test is inferred.
        from .port_rules import RULES
        rule_labels = {rule['key']: rule['product'] for rule in RULES}
        key_labels = {
            'sas.meta.port': 'SAS Metadata Server',
            'iomsrv.metadatasrv.port': 'SAS Metadata Server',
            'server.connectsrv.port': 'SAS/CONNECT Server',
            'spawner.connectsrv.operator.port': 'SAS/CONNECT Spawner',
            'metadatasrv.spawner.connectsrv.port': 'SAS/CONNECT Spawner',
            'spawner.objectspawnr.operator.port': 'SAS Object Spawner',
            'iomsrv.workspacesrv.port': 'SAS Workspace Server',
            'metadatasrv.iomsrv.workspacesrv.port': 'SAS Workspace Server',
            'iomsrv.storprocsrv.port': 'SAS Stored Process Server',
            'iomsrv.webinfdsvrc.port': 'SAS Web Infrastructure Platform Data Server',
            'webinfdsvrc.dbms.port': 'SAS Web Infrastructure Platform Data Server',
            'server.webapp.port': 'SAS Environment Manager',
            'server.webapp.secure.port': 'SAS Environment Manager',
            'nio.http.port': 'SAS Web Application Server',
            'nio.https.port': 'SAS Web Application Server',
            'base.jmx.port': 'SAS Web Application Server',
            'base.shutdown.port': 'SAS Web Application Server',
        }
        role_names = set()
        for fact in self.r.facts:
            if (fact.get('key') in {'collection.roles', 'system.roles', 'infrastructure.roles', 'web.roles'}
                    and fact.get('status') in self.scope.accepted
                    and self.scope.belongs(fact.get('scope', {}).get('host'), host)):
                values = fact.get('value') if isinstance(fact.get('value'), list) else re.split('[,;]', str(fact.get('value') or ''))
                role_names.update(str(value).strip().casefold() for value in values)
        compute_scope = bool(role_names & {'compute', 'grid-execution', 'grid-node', 'grid-control', 'grid-controller', 'grid-master'})
        for item in self.r.inventory.get('ports', []):
            if item.get('status') not in self.scope.accepted:
                continue
            source_host = item.get('source_host') or item.get('scope', {}).get('host')
            if not source_host or not self.scope.belongs(source_host, host):
                continue
            value = item.get('port') or item.get('value')
            if not re.fullmatch(r'[0-9]+', str(value or '')) or not 0 < int(value) < 65536:
                continue
            key = item.get('key') or item.get('property') or ''
            # The collector may retain a wider diagnostic inventory.  Only the
            # approved port catalogue and explicit SAS server properties feed
            # the report table.  Generic DBMS, JMX or template defaults do not
            # become product assignments merely because they contain a number.
            if key not in rule_labels and key not in key_labels:
                continue
            product = item.get('product') or rule_labels.get(key) or key_labels.get(key)
            source_path = str((item.get('source') or {}).get('path') or '')
            instance_match = re.search(r'/WebAppServer/(SASServer[^/]+)', source_path)
            if key == 'webappsrv.jms.server.port' and not instance_match:
                # Shared Utility properties do not identify a local web
                # application instance by themselves.
                continue
            if key in {'nio.http.port', 'nio.https.port', 'base.jmx.port', 'base.shutdown.port'}:
                if not instance_match:
                    continue
                instance = re.sub(r'_\d+$', '', instance_match.group(1))
                product = 'SAS Web Application Server ' + instance
            if product == 'SAS Metadata Server' and 'metadata' not in role_names:
                continue
            if product in {'SAS Workspace Server', 'SAS/CONNECT Server', 'SAS/CONNECT Spawner'} and not compute_scope:
                continue
            if product == 'SAS Foundation Services' and not (compute_scope or 'metadata' in role_names):
                continue
            port_record = rec(str(int(value)), [item],
                              'Configured port property collected from the host; not a listening-port test.')
            port_record['port_assignments'] = [{
                'object_id': item.get('fact_id'), 'property': key,
                'purpose': 'Configured port property', 'protocol': item.get('protocol') or 'not specified',
                'kind': 'recorded_configuration', 'report_host': host,
                'endpoint_host': item.get('target_host'), 'operationally_tested': False,
            }]
            product_record = rec(product, [item],
                                 'Source-derived product label for the collected port property.')
            rows.append({'product': product_record, 'port': port_record})
        return sorted(unique(rows),key=lambda r:(instance_key(r['product'].get('value')),int(r['port'].get('value') or 0)))

    def webapps(self,host):
        rows=[]
        roots=[oid for oid in self.m.class_ids('webappsrv') if self.assigned(oid,host)]
        registry={p.get('product_id') for p in self.r.rows('products',host) if p.get('evidence_class')=='installation_registry'
                  and p.get('status') in self.scope.accepted}
        for oid in self.m.ids('SoftwareComponent'):
            cls=(self.m.attr(oid,'ClassIdentifier').get('value') or '').casefold()
            if not cls or cls not in registry:continue
            # Both a configured component and host's installed product are needed;
            # global default assignments alone never create a row.
            if not self.m.targets(oid,'DependsOnComponents') and not self.m.targets(oid,'DeployedComponents'):continue
            links=[self.m.prop(g,'webappsrv.'+cls+'.server') for g in self.m.class_ids('globalroot')]
            links=[v for v in links if v.get('value')]
            assignment=self.m.record(links,[r['value'] for r in links],'Recorded application-to-web-server assignment.')
            if not assignment.get('value'):continue
            for root in roots:
                if root not in self.m.targets(oid,'DependsOnComponents'):continue
                prefix='webappsrv.'+assignment['value']
                enabled=self.m.prop(root,prefix+'.is_enabled');name=self.m.prop(root,prefix+'.name')
                if str(enabled.get('value')).lower() in {'false','no','0'}:
                    self.issues.append({'section':'webapps','object_id':oid,'reason':'Assignment points to a disabled server definition.'});continue
                server=rec(name.get('value'),[name,assignment,*([enabled] if enabled.get('value') is not None else []),*self.m.refs(oid,'DependsOnComponents',root)],
                           'Configured product depends on this web container; assignment and enablement recorded. Not service validation.')
                if enabled.get('value') not in {'true','yes','1'}:
                    server.update(status='inferred',highlight=True,reason='Server enablement is not confirmed.')
                rows.append({'server':server,'product':self.product(oid,host)})
        return sorted(unique(rows),key=lambda r:(instance_key(r['server'].get('value')),r['product'].get('value') or ''))

    def libraries(self):
        from .library_locations import libraries
        return libraries(self)

    def identities(self):
        from .identity_data import identities
        return identities(self)

    def groups(self):
        from .os_groups import groups
        return groups(self)

    def metadata_groups(self):
        from .group_data import groups
        return groups(self)

    def services(self,host):
        from .service_configuration import startup_rows
        return startup_rows(self,host)

    def custom(self,host):
        from .custom_configuration import custom_row, apply_defaults
        rows=self.declared_rows('report.custom_changes',['type','directory','filename','change','reason'],host)
        if rows:return unique([apply_defaults(row) for row in rows])
        for candidate in self.custom_candidates(host):
            if not candidate['selection']['included_in_current_configuration']:
                issue={'section':'custom','host':host,'kind':'retained_configuration_evidence',
                       'reason':candidate['selection']['reason'],'candidate':candidate}
                if issue not in self.issues:self.issues.append(issue)
                continue
            path=candidate['source_path']
            name=PurePosixPath(path).name.lower()
            if candidate['baseline'] or candidate['projected'] or name in {
                    'sasenv_local','level_env.sh','sasv9_local.cfg','sasv9_usermods.cfg','sasauth.conf','sasauth'}:
                if not candidate['setting_lines']:
                    continue
            elif not candidate['web_heap']:
                continue
            rows.append(custom_row(candidate))
        return sorted(unique(rows),key=lambda row: instance_key(row['directory'].get('value')))

    def custom_candidates(self,host):
        """Current settings and original-file evidence, separate from change history."""
        from .key_configuration import absolute
        groups=defaultdict(list)
        from .configuration_baseline import trusted_change
        from .custom_configuration import relevant, setting_lines, source_selection
        components=[row for row in self.r.inventory.get('discovered_components',[])
                    if self.scope.belongs(row.get('scope',{}).get('host'),host)]
        file_references=list(self.r.inventory.get('configuration_file_references',[]))
        for fact in self.r.facts:
            if fact.get('key')=='inventory.collection_files' and isinstance(fact.get('value'),dict):
                file_references.append({**fact['value'],'record_status':fact['value'].get('status'),
                    **{k:fact.get(k) for k in ('status','scope','source','evidence_class')}})
        for category in ('configuration_instructions','jvm_options','configuration','configuration_expressions','authentication','authentication_configuration','service_source_effects'):
            for row in self.r.inventory.get(category,[]):
                source=row.get('source',{});path=source.get('path') or ''
                if not path:continue
                if not relevant(category,path,row):continue
                # This is emitted as a standard Middle Tier level variable on
                # every installation. Keep it in collected evidence, but do
                # not publish it as a custom configuration change.
                if (category == 'service_source_effects'
                        and row.get('name') == 'SASWebInfrastructurePlatform_HOME'):
                    continue
                if category == 'service_source_effects':
                    # The Collector's source-effect projection can omit the
                    # right-hand side. Recover it from an observed component
                    # root on the same host, without customer-specific paths.
                    variable = str(row.get('name') or '')
                    component_name = variable[:-5]
                    roots=[]
                    for component in components:
                        root=(component.get('paths') or {}).get('root') or ''
                        if PurePosixPath(root).name.casefold() == component_name.casefold():
                            roots.append(root.rstrip('/'))
                    if not roots:
                        continue
                    version = None
                    for component in components:
                        root=(component.get('paths') or {}).get('root') or ''
                        if root.rstrip('/') not in roots: continue
                        for item in component.get('files') or []:
                            item_path=item.get('path') if isinstance(item,dict) else None
                            if not isinstance(item_path,str): continue
                            prefix=root.rstrip('/')+'/'
                            if item_path.startswith(prefix):
                                candidate=item_path[len(prefix):].split('/',1)[0]
                                if re.fullmatch(r'\d+(?:\.\d+)+',candidate):
                                    version=candidate; break
                        if version: break
                    if not version:
                        continue
                    row={**row, 'key':variable,
                         'value':roots[0]+'/'+version}
                    from .custom_configuration import baseline_setting_status
                    baseline_status = baseline_setting_status(path, variable)
                    if baseline_status == 'ABSENT':
                        row['_baseline_diff'] = {
                            'status': 'different',
                            'reason': 'Additional active parameter absent from baseline.',
                            'baseline_name': PurePosixPath(path).name,
                            'baseline_key': variable,
                        }
                if category=='configuration_instructions' and 'reference_sha256' in row and not trusted_change(row):
                    continue
                if row.get('status') not in self.scope.accepted or not self.scope.belongs(row.get('scope',{}).get('host'),host):continue
                groups[(path,source.get('sha256'))].append(row)
        absence = defaultdict(list)
        for fact in self.r.facts:
            if (fact.get('key') != 'sas.jvm.xms_absence' or fact.get('status') not in self.scope.accepted
                    or fact.get('evidence_class') != 'file_configuration'
                    or fact.get('value') != 'no_explicit_xms_in_file'
                    or not self.scope.belongs(fact.get('scope', {}).get('host'), host)):
                continue
            src = fact.get('source') or {}
            if src.get('sha256'):
                absence[src.get('path'), src['sha256']].append(fact)
        result=[]
        for (path,digest),observations in groups.items():
            # A renamed workstation file must not supply an installed directory.
            # Use its own CATALINA_BASE plus explicit local original-file evidence.
            bases=[r for r in self.r.inventory.get('configuration',[]) if r.get('key')=='CATALINA_BASE'
                   and r.get('status') in self.scope.accepted and self.scope.belongs(r.get('scope',{}).get('host'),host)
                   and r.get('source',{}).get('path')==path and r.get('source',{}).get('sha256')==digest]
            roots={r.get('value') for r in bases if absolute(r.get('value'))}
            original=None
            if len(roots)==1:
                root=next(iter(roots))
                candidate=root.rstrip('/')+'/bin/setenv.sh'
                refs=[r for r in file_references
                      if r.get('path')==candidate and r.get('status') in self.scope.accepted
                      and self.scope.belongs(r.get('scope',{}).get('host'),host)]
                if path==candidate:refs.extend(observations)
                if refs:original=rec(candidate,[*refs,*bases],
                    'Explicit original file path on this host and the source snapshot\'s own CATALINA_BASE; no original/copy byte-equivalence claim.')
            # A collector can supply the original path directly. Require a matching
            # file inventory/reference; an arbitrary absolute staging path is insufficient.
            if not original:
                refs=[r for r in file_references
                      if r.get('path')==path and (r.get('status') in self.scope.accepted or
                         (r.get('evidence_class')=='collection_inventory' and r.get('record_status')=='partial'
                          and r.get('content_status')=='sanitized_fields' and digest and r.get('sha256')==digest))
                      and self.scope.belongs(r.get('scope',{}).get('host'),host)]
                if refs:
                    original=rec(path,[*observations,*[{'source':r.get('source'),
                        'evidence_class':'collection_inventory_path'} for r in refs]],
                        'Exact host-bound path in confirmed field observations and matching inventory; partial parser status does not imply complete file extraction.')
            if not original:
                # Offline copies may carry a separately recorded operator binding.
                # Require the exact snapshot hash and host; never match basename alone.
                refs=[r for r in self.r.inventory.get('configuration_source_bindings',[])
                      if r.get('copy_path')==path and r.get('copy_sha256')==digest
                      and absolute(r.get('original_path')) and r.get('status') in self.scope.accepted
                      and self.scope.belongs(r.get('scope',{}).get('host'),host)]
                names={r['original_path'] for r in refs}
                if len(names)==1:original=rec(next(iter(names)),refs,'Explicit host/snapshot-bound original path; binding provenance retained.')
            if not original and PurePosixPath(path).name=='sasv9_usermods.cfg':
                # Metadata trusted-peer reference in this file identifies its
                # component; the local inventory must corroborate the exact file.
                paths={m[1].rsplit('/',1)[0]+'/sasv9_usermods.cfg' for r in observations
                       if r.get('key','').lower()=='objectserverparms'
                       for m in re.finditer(r"trustsaspeer='([^']+/MetadataServer/trustedPeers.xml)'",r.get('value',''))}
                refs=[r for r in file_references
                      if r.get('path') in paths and r.get('status') in self.scope.accepted
                      and self.scope.belongs(r.get('scope',{}).get('host'),host)]
                if len({r['path'] for r in refs})==1:
                    original=rec(refs[0]['path'],[*refs,*observations],'Same-file Metadata trusted-peer path corroborated by same-host file inventory.')
            if original:
                directory=rec(str(PurePosixPath(original['value']).parent),[original,*bases],
                              'Original file path recorded for this host/instance; not a claim about when its contents changed.')
                filename=rec(PurePosixPath(original['value']).name,original,'Original filename from the recorded server file path.')
            else:
                directory=missing('Original server path has not been established; retain the source copy in diagnostics.')
                filename=rec(PurePosixPath(path).name,observations,'Supplied source filename; original directory is unresolved.')
            projected=[row for row in observations if row.get('statement')]
            baseline = next(({k:v for k,v in row.items() if k.startswith('reference_')}
                             for row in projected if row.get('reference_sha256')),None)
            if baseline is None:
                baseline = next((row.get('_baseline_diff') for row in observations
                                 if row.get('_baseline_diff')), None)
            web_heap = bool(any(r.get('option') in ('-Xms','-Xmx') for r in observations)
                            and any('/Web/WebAppServer/' in p for p in (path,*roots))
                            and re.fullmatch(r'setenv(?:\d+_\d+)?[.]sh',PurePosixPath(path).name,re.I))
            if projected and not web_heap:
                observations=projected
            settings={}
            for obs in observations:
                key=obs.get('option') or obs.get('key')
                settings.setdefault(key,[]).append(obs)
            snapshots=[r for r in self.r.inventory.get('configuration_source_text',[])
                       if r.get('complete') is True and r.get('status') in self.scope.accepted
                       and r.get('source',{}).get('path')==path and r.get('source',{}).get('sha256')==digest
                       and self.scope.belongs(r.get('scope',{}).get('host'),host)]
            result.append({'directory':directory,'filename':filename,'source_path':path,'source_sha256':digest,
                           'web_heap':web_heap,'baseline':baseline,'projected':bool(projected),
                           'selection':source_selection([path,original.get('value') if original else None],
                                                       components,self.scope.accepted),
                           'setting_lines':setting_lines(observations), 'xms_absence':absence.get((path,digest), []),
                           'source_text':self.m.record(snapshots,[r.get('value') for r in snapshots],
                               'Complete original file text with whitespace and quotes preserved; not executed.'),
                           'current_settings':{k:self.m.record(v,[r.get('value') for r in v],
                               'Literal current file setting; not a historical change or runtime-effective value.') for k,v in settings.items()},
                           'change_during_engagement_confirmed':False})
        return result

    def balancing(self):
        rows=[]
        # Section 8 labels follow the original template. Enumerate actual
        # objects/contexts instead of copying the template's example topology.
        labels={'0217e202-b560-11db-ad91-001083ff6836':'Metadata Server',
                '620963ee-32bf-4128-bf5f-4b0df8ff90eb':'SAS Pooled Workspace',
                '15931e31-667f-11d5-8804-00c04f35ac8c':'SAS Stored Process',
                '440196d4-90f0-11d0-9f41-00a024bb830c':'SAS Workspace'}
        for oid in self.m.ids('ServerComponent'):
            cls=(self.m.attr(oid,'ClassIdentifier').get('value') or '').casefold()
            if cls not in labels:continue
            machine=self.host_record(oid)
            if machine.get('value'):
                # Retain the registered identity and its owning edges; never
                # silently substitute a physical OS hostname for a SAS alias.
                connections=[self.m.attr(c,'HostName') for c in self.m.targets(oid,'SourceConnections')]
                machine=rec(machine['value'],[machine,*self.m.refs(oid,'AssociatedMachine'),
                    *self.m.refs(oid,'SourceConnections'),*[c for c in connections if c.get('value')]],
                    'Registered owning-machine identity, corroborated by a connection when only Machine.Name is available; not a live DNS test.')
            targets=set(self.m.targets(oid,'UsingComponents')) | set(self.m.owners(oid,'UsedByComponents'))
            spawners=[t for t in sorted(targets) if (self.m.attr(t,'ClassIdentifier').get('value') or '').casefold()=='iom spawner']
            refs=[self.m.attr(t,'Name') for t in spawners]
            evidence=[item for t in spawners for item in [self.m.attr(t,'ClassIdentifier'),
                *self.m.refs(oid,'UsingComponents',t),*self.m.refs(t,'UsedByComponents',oid)]]
            if refs and all(r.get('value') for r in refs):
                spawner=rec('\n'.join(dict.fromkeys(r['value'] for r in refs)),[*refs,*evidence],
                    'Explicit UsingComponents or reciprocal UsedByComponents association to an IOM Spawner; no policy or operational validation inferred.')
            elif not spawners and cls=='0217e202-b560-11db-ad91-001083ff6836':
                spawner=rec('Not applicable',self.m.attr(oid,'ClassIdentifier'),
                    'Metadata Server is not launched by an Object Spawner; preserve the original template blank cell.')
                spawner.update(status='not_applicable',display_value='')
            else:
                spawner=self.m.record([*refs,*evidence],[],
                    'No complete, named Object Spawner association collected for this server.')
            rows.append({'host':machine,'spawner':spawner,
                'server':rec(labels[cls],self.m.attr(oid,'ClassIdentifier'),'Original template label for this recorded Metadata server class.'),
                'name':self.m.attr(oid,'Name'),'machine':machine})
        return unique(rows)

    def urls(self):
        from .product_urls import (valid_url, context_rows, relative_url, management_rows,
                                  reconcile_management_labels, root_endpoint, application_url)
        from .product_names import normalize_product_record
        rows=[]
        for row in self.r.inventory.get('endpoints',[]):
            value=row.get('url')
            if not value or row.get('status') not in self.scope.accepted:continue
            valid=valid_url(value)
            if valid:
                parsed=urlsplit(value)
                product=rec(row.get('product'),row)
                if not product.get('value'):
                    matches=[]
                    for (oid,key),observations in self.m.properties.items():
                        if not key.startswith('webapp.') or not key.endswith('.contextroot'):continue
                        context=self.m.prop(oid,key)
                        context_path='/'+str(context.get('value') or '').strip('/')
                        if context_path=='/' or not (parsed.path==context_path or parsed.path.startswith(context_path+'/')):continue
                        if not self.assigned(oid,parsed.hostname):continue
                        label=self.m.prop(oid,key.removesuffix('contextroot')+'legal.name')
                        if not label.get('value'):label=self.product(oid)
                        if label.get('value'):matches.append(rec(label['value'],[label,context,row],
                            'Exact URL path boundary matched to this host\'s recorded application context root; no name inferred from the URL.'))
                    if matches:product=self.m.record(matches,[m['value'] for m in matches],'Unambiguous recorded application context association.')
                endpoint=root_endpoint(rec(value,row,
                    'Exact collected application endpoint; no live URL test.'), source='untyped_root_uri')
                if (row.get('name') in {'Internal URI','External URI'} and parsed.path.strip('/')
                        and row.get('evidence_class')=='metadata_query_output' and row.get('source',{}).get('source_id')):
                    endpoint['connection_owner']='tcp-log:'+row['source']['source_id']
                    endpoint['connection_name']=rec(row['name'],row)
                rows.append({'product':product,'url':endpoint})
        for cid in self.m.ids('TCPIPConnection'):
            proto=self.m.attr(cid,'CommunicationProtocol');host=self.m.attr(cid,'HostName');port=self.m.attr(cid,'Port');service=self.m.attr(cid,'Service')
            protocol=str(proto.get('value') or '').lower()
            if protocol not in {'http','https'} or not host.get('value') or not port.get('value'):continue
            if not str(service.get('value') or '').startswith('/'):
                self.issues.append({'section':'urls','object_id':cid,'reason':'Service path absent or not absolute; no URL guessed.'});continue
            h=host['value'];h='['+h+']' if ':' in h and not h.startswith('[') else h
            url=protocol+'://'+h+':'+port['value']+service['value']
            valid=valid_url(url)
            if not valid:continue
            owners=self.m.owners(cid,'SourceConnections')
            name=self.m.attr(cid,'Name')
            for owner in owners:
                endpoint=root_endpoint(rec(url,[proto,host,port,service,*self.m.refs(owner,'SourceConnections',cid)],
                        'Assembled from explicit registered protocol, host, port and service. No live URL test.'),
                        confirmed=True, source='owning_registered_connection_service')
                if len(owners)>1:
                    endpoint['ambiguous_owner']=True
                if len(owners)==1 and name.get('value'):
                    endpoint['connection_owner']=owner
                    endpoint['connection_name']=name
                rows.append({'product':self.product(owner),'url':endpoint})
        rows.extend(context_rows(self))
        rows.extend(management_rows(self))
        for (oid,key),observations in self.m.properties.items():
            if not key.startswith('webapp.') or not key.endswith('.url'):continue
            value=self.m.prop(oid,key)
            valid=valid_url(value.get('value'))
            label=self.m.prop(oid,key.removesuffix('url')+'legal.name')
            rows.append({'product':label if label.get('value') else self.product(oid),
                         'url':application_url(self,oid,key,value) if valid else relative_url(self,oid,key,value,rows)})
        rows = reconcile_management_labels(self, rows)
        for row in rows:
            row['product'] = normalize_product_record(row['product'])
        # Enrich URL-only legacy logs from an exact independently owned URL,
        # retaining both sources. Never associate applications by port alone.
        for row in rows:
            if row['product'].get('value') or not row['url'].get('value'):continue
            matches=[r['product'] for r in rows if r['url'].get('value')==row['url']['value'] and r['product'].get('value')]
            if matches:row['product']=self.m.record(matches,[r['value'] for r in matches],'Exact URL matched to an explicitly configured product endpoint.')
        # Owner confirmations bind to the exact URL, never a mutable table-row
        # number or a shared context on a different host. Do not create endpoints.
        declared=self.declared_rows('report.url_product_names',['product','url'])
        for row in rows:
            matches=[r['product'] for r in declared if r['url'].get('value')==row['url'].get('value')]
            if matches:
                approved=self.m.record(matches,[r.get('value') for r in matches],
                    'Report owner supplied the product display name for this exact collected URL; not a Metadata ownership query.')
                approved['previous_product']=row['product']
                row['product']=approved
            row['product']=normalize_product_record(row['product'])
        # An independently configured endpoint retains its classification when
        # an identical legacy URI/origin row is merged into its source evidence.
        from .product_urls import prefer_external
        prefer_external(rows)
        from .web_routes import proxy_urls
        proxy_urls(self,rows)
        rows.sort(key=lambda row: (row['url'].get('root_endpoint_confirmed') is False,
                                   not row['url'].get('connection_name')))
        return sorted(unique(rows),key=lambda r:(r['product'].get('value') or '',r['url'].get('value') or ''))

    def support_sites(self):
        from .licensing import LicenseData
        model=LicenseData(self.r)
        values=[model.value(row,'site_number') for row in model.support_groups]
        known=[v for v in values if v.get('value')]
        if not known:return missing('Technical-support site numbers require the actual SID/order records.')
        result=rec(', '.join(dict.fromkeys(str(v['value']) for v in known)),known,
                   'Technical-support site numbers from this environment\'s supplied licences; no contract entitlement inferred.')
        if len(known)!=len(values):result.update(highlight=True,reason='Some licence groups have no confirmed technical-support site number.')
        return result

    def property(self,cls,key):
        records=[self.m.prop(oid,key) for oid in self.m.class_ids(cls)]
        conflicts=[r for r in records if r.get('status')=='conflict']
        if conflicts:
            return {'value':None,'status':'conflict','sources':[s for r in conflicts for s in r.get('sources',[])],
                    'candidates':[v for r in conflicts for v in r.get('candidates',[])],
                    'reason':'Conflicting recorded component properties require an explicit source resolution.'}
        records=[r for r in records if r.get('value')]
        return self.m.record(records,[r['value'] for r in records],'Explicit '+cls+' property '+key)

    def product_version(self,name):
        rows=[r for r in self.r.inventory.get('products',[]) if r.get('evidence_class')=='installation_registry'
              and r.get('name')==name and r.get('status') in self.scope.accepted]
        return self.m.record(rows,[r.get('display_version') or r.get('version') for r in rows],'Version in the supplied installation registry.')

    def va(self):
        from .solution_configuration import worker_hosts, monitor_host
        protocol=missing('No unambiguous configured VA protocol was collected.')
        urls=[r for r in self.urls() if 'Visual Analytics' in (r['product'].get('value') or '')]
        schemes={urlsplit(r['url']['value']).scheme for r in urls}
        if len(schemes)==1:protocol=rec(next(iter(schemes)),[r['url'] for r in urls],'Common explicit protocol of the collected VA application endpoints.')
        return [monitor_host(self),
            self.property('bihpgrdc','bihpgrdc.lasrserver.host'),
            worker_hosts(self),
            self.property('bihpgrdc','bihpgrdc.lasrserver.dataserver.type'),
            self.property('bihpgrdc','bihpgrdc.lasrserver.path'),protocol,
            self.property('bihpgrdc','bihpgrdc.lasrserver.sigfiles.path'),
            self.product_version('SAS Visual Analytics Services'),self.product_version('SAS Visual Data Builder')]

    def backup(self):
        from .deployment_backup import backup
        return backup(self)

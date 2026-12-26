"""Original Configuration Details / General Summary: host-scoped evidence."""
from collections import Counter
from copy import copy, deepcopy
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .engagement import EngagementData, missing
from .installation_distribution import DistributionData
from .template import DEFAULT_TEMPLATE, load_contract, normalize_field

MISSING='To be confirmed'
PREFIX='servers[].summary.'
LINUX={'live_system','supplied_linux_capture'}
CONFIG={'live_system','file_configuration','recorded_configuration','manual_user','operator_assertion','sas_session','sas_runtime'}
GUIDANCE={
 'machine_name':'Observed hostname; explicit operator hostname/alias assertion may identify the physical hostname recorded in install.properties.',
 'manufacturer_model':'Prefer lscpu Hypervisor vendor for a virtual platform (for example VMware); otherwise use DMI vendor/product. Hypervisor identity is not a physical chassis model.',
 'operating_system':'Read /etc/os-release or the supplied Linux release capture on this host.',
 'cpu_count':'Display only the OS-visible core count (for example 8 cores) from /proc/cpuinfo or lscpu Socket(s) * Core(s) per socket. Never substitute logical CPUs, licence limits or SAS CPUCOUNT.',
 'processor_speed':'Display the complete CPU Model name as requested by the report owner. Source: lscpu Model name or /proc/cpuinfo model name; this is not a clock measurement.',
 'memory_ram':'Read /proc/meminfo MemTotal; retain approximation when only a rounded free -h capture exists.',
 'disk_storage':'Display all filesystem rows: device, mount, size, used, available and usage percentage. Preserve supplied df -h precision; never filter to SAS mounts.',
 'ip_addresses':'Run ip -o address show; preserve supplied addresses without inventing interfaces/prefixes.',
 'network_domain':'DNS suffix of the observed FQDN; this does not establish Active Directory/domain membership.',
 'technical_support_site_numbers':'Prefer sid.site.num from the local SASHome/install.properties. Installation site alone does not establish a runtime licence.',
 'sas_operating_system':'SAS platform from the matching order/SID, distinct from the observed Linux distribution.',
 'sas_order_numbers':'Order numbers recorded by the host-bound installation registry.',
 'sas_order_description':'order.xml description.v from the same source that identifies this host\'s installed order.',
 'sas_release':'Host-bound installed release plus order.xml ship_event matched to installed order and maintenance.',
 'sas_hotfix_directory':'Prefer an observed hotfix path. Default to the evidenced Linux SASHome + /InstallMisc/HotFixes; an unverified default is inferred and yellow.',
 'web_authentication_provider':'Default to SAS Authentication in yellow, pending visual verification, as requested by the report owner. Keep SAS BI Web Services settings as separate observations; they do not establish the global web provider.',
 'sas_root_directory':'SAS Foundation installation location from its host-bound registry row or explicit session SASROOT.',
 'sas_executable':'Prefer the selected verified launcher. Default to the evidenced Linux SASHome + /SASFoundation/9.4/sas; an unverified default is inferred and yellow.',
 'sas_configuration_file':'Prefer the selected batch configuration, then a verified Foundation configuration. Default to <SASHome>/SASFoundation/9.4/sasv9.cfg in yellow; -config and NLS/server configurations may differ.',
}


def catalog():
    result=json.loads((Path(__file__).with_name('assets')/'general-summary-standard.json').read_text())
    if result['source_template_sha256']!=load_contract()['source_template_sha256']:
        raise ValueError('General Summary template contract mismatch.')
    return result


class SummaryData:
    def __init__(self,resolver):
        self.r=resolver;self.d=DistributionData(resolver)
        self.record=self.d.record;self.accepted=self.d.accepted

    def pick(self,keys,host,classes=CONFIG):
        return self.d.pick(keys,host,classes)

    def combine(self,records,separator='; ',derivation=None):
        if not records or any(not r.get('value') for r in records):
            return missing('Missing or conflicting evidence for at least one required source.',
                           'conflict' if any(r.get('status')=='conflict' for r in records) else 'not_found')
        return self.record(separator.join(dict.fromkeys(str(r['value']) for r in records)),records,derivation=derivation)

    def orders(self,host):
        from .software_order import report_orders
        facts=report_orders(self.r,host)
        if any(f.get('status')=='conflict' for f in facts):return [],missing('Installed-order observations conflict.','conflict')
        facts=[f for f in facts if f.get('status') in self.accepted and f.get('value')]
        values=sorted({str(f['value']) for f in facts})
        return values,self.record(', '.join(values),facts) if values else missing('No host-bound installed order.')

    def order_field(self,key,host):
        orders,order_record=self.orders(host)
        if not orders:return order_record
        from .software_order import preferred_media
        result=[]
        for order in orders:
            identities=[f for f in self.r.facts_by_key({'order.number'}) if f.get('value')==order
                        and f.get('status') in self.accepted and f.get('evidence_class')=='software_order']
            ids={f['source']['source_id'] for f in identities}
            rows=[f for f in self.r.facts_by_key({key}) if f.get('source',{}).get('source_id') in ids
                  and f.get('evidence_class')=='software_order']
            valid=preferred_media([f for f in rows if f.get('status') in self.accepted and f.get('value')])
            if any(f.get('status')=='conflict' for f in rows) or len({str(f['value']) for f in valid})>1:
                return missing('Matched order sources disagree for '+key,'conflict')
            if not valid:
                if key=='order.description.v' and len(orders)>1:
                    result.append(missing('No description for this order.'))
                    continue
                return missing('No '+key+' in an order.xml source matching installed order '+order)
            result.append(self.record(valid[0]['value'],[order_record,*identities,*valid],derivation='Match order.xml source identity to this host\'s installed registry order.'))
        if key=='order.description.v' and len(orders)>1:
            known=[r for r in result if r.get('value')]
            if not known:return missing('No matching commercial descriptions.')
            pairs=[order+': '+(row.get('value') or MISSING) for order,row in zip(orders,result)]
            record=self.record('\n'.join(pairs),[order_record,*known],derivation='Description per verified Order.')
            if len(known)!=len(orders):record['status']='partial'
            return record
        return self.combine(result,', ')

    def installation_site(self, host):
        from .capture_scope import same_capture
        from .key_configuration import absolute
        home = self.pick({'sas.home', 'sas.paths.home'}, host, CONFIG | {'installation_registry'})
        if not absolute(home.get('value')):
            return missing('No unique local SASHome.')
        path = str(Path(home['value']) / 'install.properties')
        catalog = {s['id']: s for s in self.r.bundle.get('sources', [])}
        sites = []
        for fact in self.r.facts_by_key({'configuration.sid.site.num'}):
            ref = fact.get('source') or {}
            source = catalog.get(ref.get('source_id'), {})
            if (fact.get('evidence_class') != 'file_configuration'
                    or not self.r.same_host(fact.get('scope', {}).get('host'), host)
                    or not self.r.same_host(source.get('collection_host'), host)
                    or ref.get('hash_basis') != 'source_content'
                    or ref.get('path') != path or source.get('path') != path
                    or not re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
                    or ref['sha256'] != source.get('sha256') or not ref.get('line')
                    or not any(same_capture(fact, {'source': s}, catalog) for s in home['sources'])):
                continue
            if fact.get('status') == 'conflict':
                return missing('Conflicting installation site numbers.', 'conflict')
            if fact.get('status') == 'confirmed' and re.fullmatch('[0-9]+', str(fact.get('value'))):
                sites.append(fact)
        if not sites:
            return missing('No verified installation site.')
        if len({s['value'] for s in sites}) != 1:
            return missing('Conflicting installation site numbers.', 'conflict')
        return self.record(str(sites[0]['value']), [*sites, home], derivation=GUIDANCE['technical_support_site_numbers'])

    def licence_field(self, column, host):
        from .licensing import LicenseData
        model = LicenseData(self.r)
        if column == 'site_number':
            return model.host_sites.get(host) or missing('No verified host licence site.')
        return self.combine([model.resolve('operating_system', group)
                             for group in model.host_groups.get(host, [])], ', ')

    def machine(self,host):
        # Report identity uses the evidenced machine FQDN consistently. The
        # short name remains a draft fallback when the source lacks an FQDN;
        # final host-identity validation will then refuse delivery.
        media=self.d.recorded_media(host)
        identity=self.d.hostname(host)
        if media.get('recorded_hostname') and (not identity.get('value') or
                str(identity['value']).split('.',1)[0] != media['recorded_hostname']):
            return dict(media,value=media['recorded_hostname'],derivation='Recorded machine hostname with exact identity or explicit operator-confirmed alias.')
        if identity.get('status')=='conflict' or (identity.get('value') and '.' in str(identity['value'])):
            return identity
        record=self.pick('system.hostname',host,LINUX)
        return record if record.get('value') or record['status']=='conflict' else self.d.hostname(host)

    def resolve(self,name,host):
        key=f'servers[{host}].summary.{name}'
        if name not in {'technical_support_site_numbers', 'sas_operating_system'} and (key in self.r.manual or self.r.facts_by_key({key})):
            from .document_history import explicit_record
            explicit=explicit_record(self.r,key)
            if explicit['status']!='not_found':return explicit
        if name=='web_authentication_provider':
            verified=self.pick('sas.web_authentication_provider',host,CONFIG|{'operator_assertion','manual_user'})
            if verified['status']!='not_found':
                return verified
            path=Path(__file__).with_name('assets')/'general-summary-standard.json'
            return {'value':catalog()['defaults'][name],'status':'inferred','method':'report_default',
                    'highlight':True,'fact_ids':[], 'validation_status':'pending_visual_review',
                    'reason':GUIDANCE[name],
                    'sources':[{'type':'report_rule','path':str(path.resolve()),
                                'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                                'locator':'/defaults/web_authentication_provider'}],
                    'related_observations':[f for f in self.r.facts if f.get('key')=='configuration.webappsrv.authentication.type'
                                            and self.r.same_host(f.get('scope',{}).get('host'),host)]}
        if name=='machine_name':return self.machine(host)
        if name=='technical_support_site_numbers':return self.licence_field('site_number',host)
        if name=='sas_order_numbers':return self.orders(host)[1]
        if name=='sas_order_description':return self.order_field('order.description.v',host)
        if name=='sas_operating_system':return self.licence_field('platform',host)
        if name=='sas_release':
            scoped=copy(self.r)
            scoped.facts=[f for f in self.r.facts if self.r.same_host(f.get('scope',{}).get('host'),host) or f.get('key','').startswith('order.')]
            if any(f.get('status')=='conflict' for f in scoped.facts if f.get('key') in {'sas.release','software_order.order_number','order.number','order.maintenance','order.ship_event'}):
                return missing('Release or installed-order revision observations conflict.','conflict')
            model=EngagementData(scoped);release=model.installed_release();revision=model.media_revision()
            if not release.get('value'):return release
            if not revision.get('value'):
                return dict(release,value=release['value']+' Rev. '+MISSING,status='partial',reason=revision.get('reason'))
            return self.record(release['value']+' Rev. '+revision['value'],[release,revision],derivation=GUIDANCE[name])
        if name in {'sas_root_directory','sas_configuration_file','sas_executable'}:
            from .licensing import without_foundation
            products = without_foundation(self.r, host)
            if products:
                return dict(self.record('Not applicable',products,derivation='Current registry has no Base SAS and no local Foundation path was supplied.'),
                            status='not_applicable',highlight=False)
        if name=='sas_root_directory':
            rec=self.pick({'sas.root','sas.root_directory','configuration.SASROOT'},host)
            if rec['status']!='not_found':return rec
            rows=[r for r in self.r.rows('products',host) if r.get('evidence_class')=='installation_registry'
                  and r.get('name')=='Base SAS' and r.get('status') in self.accepted and r.get('installation_path')]
            if len({r['installation_path'] for r in rows})>1:return missing('Multiple SAS Foundation roots; select the instance.','conflict')
            return self.record(rows[0]['installation_path'],[dict(r,source=r.get('field_sources',{}).get('installation_path') or r['source']) for r in rows],derivation=GUIDANCE[name]) if rows else missing(GUIDANCE[name])
        if name=='cpu_count':
            r=self.pick('system.cpu.cores',host,LINUX);count=r.get('value')
            if r['status']=='conflict':return r
            if isinstance(count,(int,float)) and not isinstance(count,bool) and count>0 and int(count)==count:
                return dict(r,value=f"{int(count)} {'core' if count==1 else 'cores'}",raw_value=count,derivation=GUIDANCE[name])
            return missing('OS-visible core count unavailable; logical CPUs are not a substitute.')
        if name=='processor_speed':
            model=self.pick({'system.processor_model','system.cpu.model'},host,LINUX)
            if model['status']!='not_found':return dict(model,derivation=GUIDANCE[name])
            count=self.pick('system.cpu.count',host,LINUX)
            if isinstance(count.get('value'),str) and '; CPU model: ' in count['value']:
                return dict(count,value=count['value'].split('; CPU model: ',1)[1],derivation=GUIDANCE[name])
            return model
        if name=='manufacturer_model':
            hypervisor=self.pick('system.hypervisor',host,LINUX)
            if hypervisor['status']!='not_found':
                return dict(hypervisor,derivation=GUIDANCE[name],identity_kind='virtualization_platform')
        keys={
          'manufacturer_model':{'system.model'},'operating_system':{'system.os'},
          'processor_speed':{'system.cpu.speed','system.processor_mhz'},'memory_ram':{'system.memory.bytes'},
          'disk_storage':{'system.storage'},'ip_addresses':{'system.network'},'network_domain':{'system.domain'},
          'sas_executable':{'sas.executable','sas.paths.executable'},
          'sas_configuration_file':{'sas.config_file','sas.paths.batch_config'},
          'sas_hotfix_directory':{'sas.hotfix_directory','sas.paths.hotfix_directory'},
        }
        if name not in keys:return missing('No General Summary mapping for '+name)
        r=self.pick(keys[name],host,LINUX if name in {'manufacturer_model','operating_system','processor_speed','memory_ram','disk_storage','ip_addresses','network_domain'} else CONFIG)
        if name in {'sas_hotfix_directory','sas_executable','sas_configuration_file'} and r['status']=='not_found':
            if name=='sas_configuration_file':
                for key in ['sas.paths.foundation_config','sas.paths.foundation_nls_config']:
                    found=self.pick(key,host)
                    if found['status']!='not_found':return dict(found,derivation=GUIDANCE[name])
            home=self.pick({'sas.home','sas.paths.home'},host,CONFIG|{'installation_registry'})
            if home['status']=='conflict':return home
            if isinstance(home.get('value'),str) and home['value'].startswith('/'):
                suffix={'sas_hotfix_directory':'/InstallMisc/HotFixes','sas_executable':'/SASFoundation/9.4/sas',
                        'sas_configuration_file':'/SASFoundation/9.4/sasv9.cfg'}[name]
                path=home['value'].rstrip('/')+suffix
                if name=='sas_executable':
                    from .licensing import LicenseData
                    import shlex
                    launchers=[]
                    for session in LicenseData(self.r).runtime:
                        if (session.get('evidence_class')!='sas_session' or session.get('status')!='confirmed'
                                or session.get('scope',{}).get('host')!=session.get('reported_session_host')
                                or not self.r.same_host(session.get('reported_session_host'),host)):
                            continue
                        command=session.get('source',{}).get('command')
                        if not isinstance(command,list) or len(command)!=1:continue
                        try:
                            args=shlex.split(command[0])
                        except ValueError:
                            continue
                        if args[:1]==['cd'] and args[2:3]==['&&']:args=args[3:]
                        if args and args[0].startswith('/'):launchers.append((args[0],session))
                    if {p for p,_ in launchers}=={path}:
                        return self.record(path,[s for _,s in launchers],derivation='Local SAS runtime query launcher.')
                if name=='sas_hotfix_directory':
                    instructions=self.pick('configuration.cfgwizard.hotFixConfigure.instructions.file',host)
                    if (instructions['status']=='confirmed'
                            and instructions['value']==path+'/Documents/HotFixInstructions.html'):
                        return self.record(path,[home,instructions],derivation='Configured HotFix directory in local wizard instructions.')
                if name=='sas_configuration_file':
                    captures=[f for f in self.r.facts_by_key({'inventory.collection_files'})
                              if f.get('status') in self.accepted and f.get('evidence_class')=='collection_inventory'
                              and self.r.same_host(f.get('scope',{}).get('host'),host)
                              and isinstance(item:=f.get('value'),dict) and item.get('rule')=='foundation_cfg'
                              and self.r.same_host(item.get('host'),host) and item.get('path')==path
                              and item.get('status')=='completed' and item.get('content_status') in {'original','sanitized'}
                              and re.fullmatch(r'[0-9a-f]{64}',item.get('sha256') or '')]
                    if captures:
                        return self.record(path,captures,derivation='Foundation path observed on this host. Active use unverified.')
                if name in {'sas_executable', 'sas_configuration_file'}:
                    return missing('The conventional path is not active-file evidence; omit this field until the collected installation proves the path.')
                return dict(home,value=path,status='inferred',method='derived',highlight=True,
                            derivation=GUIDANCE[name],validation={'status':'not_verified'},
                            path_basis='conventional_path_from_evidenced_sashome',
                            reason='Report-owner default; existence and active use have not been verified.')
        if name=='disk_storage':
            complete=self.pick('system.filesystems.complete',host,LINUX)
            if complete['status']!='not_found':r=complete
        if name=='network_domain' and r['status']=='not_found':
            fqdn=self.pick('system.fqdn',host,LINUX)
            if fqdn.get('value') and isinstance(fqdn['value'],str):
                import ipaddress
                value=fqdn['value'].rstrip('.')
                try:ipaddress.ip_address(value)
                except ValueError:
                    if '.' in value:r=dict(fqdn,value=value.split('.',1)[1],derivation=GUIDANCE[name])
        value=r.get('value')
        if value is None:return r
        if name=='sas_configuration_file' and any(
                fact.get('key')=='sas.paths.batch_config' for fact in self.r.facts_for(r)):
            # Selecting a readable Collector config does not establish the
            # active Workspace/Metadata configuration. Keep the path intact
            # for provenance and expose its narrower scope in rendered text.
            r=dict(r,evidence_scope='collector_batch_session',
                   scope_note='Collector batch session only; active server configuration not verified.')
        if name=='manufacturer_model':
            manufacturer=self.pick('system.manufacturer',host,LINUX)
            return self.combine([manufacturer,r],' / ') if manufacturer.get('value') else r
        if name=='memory_ram':
            if isinstance(value,(int,float)):value=f'{value/1024**3:.2f} GiB'
            elif isinstance(value,str):value=re.sub(r' \(rounded capture value:.*\)$','',value)
        if name=='network_domain' and isinstance(value,str):value=value.split(' (FQDN suffix;')[0]
        if name=='disk_storage':
            if isinstance(value,str):value=value.replace('Capacity / available space (rounded values as supplied):','Capacity / free space (rounded):')
            elif isinstance(value,list):
                lines=[]
                for row in value:
                    if 'size_display' in row:
                        lines.append(f"{row['source']} -> {row['mount_point']}\nSize: {row['size_display']} | Used: {row['used_display']} | Available: {row['available_display']} | Use: {row['capacity_percent']}")
                        continue
                    mount=row.get('mount_point');size=row.get('size_bytes');free=row.get('available_bytes')
                    if not mount or not isinstance(size,(int,float)) or not isinstance(free,(int,float)):
                        return missing('Filesystem observations lack mount, capacity or free space.')
                    used=row.get('used_bytes');percentage=row.get('capacity_percent')
                    used_text=f'{used/1024**3:.2f} GiB' if isinstance(used,(int,float)) else MISSING
                    lines.append(f"{row.get('source') or MISSING} -> {mount}\nSize: {size/1024**3:.2f} GiB | Used: {used_text} | Available: {free/1024**3:.2f} GiB | Use: {percentage or MISSING}"+
                                 (f" | Type: {row['filesystem_type']}" if row.get('filesystem_type') else ''))
                value='\n'.join(lines)
        if name=='ip_addresses' and isinstance(value,list):
            lines=[];incomplete=False
            for row in value:
                if not isinstance(row,dict) or not row.get('interface'):
                    return missing('Network observations lack interface identifiers.')
                addresses=row.get('addresses',[{'local':row.get('address'),'prefixlen':row.get('prefixlen')}])
                if not isinstance(addresses,list):return missing('Unsupported network address observations.')
                texts=[]
                for address in addresses:
                    if not isinstance(address,dict) or not address.get('local'):continue
                    prefix=address.get('prefixlen')
                    texts.append(str(address['local'])+(f'/{prefix}' if prefix is not None else ''))
                incomplete|=not texts
                lines.append(str(row['interface'])+': '+(', '.join(texts) if texts else MISSING))
            if not lines:return missing('No network address observations.')
            value='\n'.join(lines)
            if incomplete:r=dict(r,status='partial')
        return dict(r,value=value,raw_value=r['value'],derivation=GUIDANCE[name])

    def mapping(self):
        fields=[]
        for host in self.r.hosts or [{'hostname':'unidentified'}]:
            name=host.get('hostname') or host.get('fqdn')
            for field,guide in GUIDANCE.items():fields.append({'field':f'servers[{name}].summary.{field}','collection':guide,'record':self.resolve(field,name)})
            fields.extend([{'field':f'servers[{name}].fqdn','collection':'Observed FQDN / recorded host identity.','record':self.d.hostname(name)},
                           {'field':f'servers[{name}].role','collection':'Scoped roles or explicit single-machine scope.','record':self.d.role(name)}])
        return {'schema':'sas94-page-mapping-v1','section_id':'4.1.1 General Summary','language':'en','generated_at':self.r.now,
                'fields':fields,'summary':dict(Counter(f['record']['status'] for f in fields)),
                'rule':catalog()['rule'],'source_catalog':self.r.bundle.get('sources',[]),
                'standard_prose':{'value':text_of(etree.fromstring(catalog()['paragraphs']['337'].encode())),
                                  'source_template_sha256':catalog()['source_template_sha256'],
                                  'locator':'word/document.xml body child 337; standard prose, not installation evidence'}}


def summary_value(record):
    value=str(record.get('value') if record.get('value') is not None else MISSING)
    note=record.get('scope_note')
    return value+'\n'+note if note and record.get('value') is not None else value


def fill_paragraph(node,index,model,host):
    from .report import NS
    prototype=etree.fromstring(catalog()['paragraphs'][str(index)].encode())
    values={'fqdn':model.d.hostname(host),'role':model.d.role(host),'machine_name':model.machine(host)}
    for match in reversed(list(re.finditer(r'{{([^}]+)}}',text_of(prototype)))):
        value=str(values[match[1]].get('value') or MISSING).replace('{{','{ {').replace('}}','} }')
        replace_range(prototype,match.start(),match.end(),value)
    highlight_phrases(prototype,MISSING)
    for n in node.findall('w:bookmarkStart',NS):prototype.insert(1,deepcopy(n))
    for n in node.findall('w:bookmarkEnd',NS):prototype.append(deepcopy(n))
    node.clear();node.attrib.update(prototype.attrib);node.extend(list(prototype))


def revise_summary(bundle,base_docx,output_docx,*,manual_answers=None):
    from .report import Resolver,NS,_format_audit
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']:raise ValueError('Invalid evidence bundle.')
    output=Path(output_docx)
    if output.exists():raise FileExistsError(output)
    contract=load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest()!=contract['neutral_template_sha256']:raise ValueError('Controlled template changed.')
    with ZipFile(base_docx) as z:parts={n:z.read(n) for n in z.namelist()}
    for name,digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest()!=digest:raise ValueError('Original formatting resource differs: '+name)
    before=parts['word/document.xml'];tree=etree.fromstring(before);body=tree.find('w:body',NS);nodes=list(body)
    start=next(i for i,n in enumerate(nodes) if text_of(n).strip()=='Configuration Details')
    positions=[i for i in range(start+1,len(nodes)) if text_of(nodes[i]).startswith('General Summary (')]
    model=SummaryData(Resolver(bundle,manual_answers));hosts=model.r.hosts or [{'hostname':'unidentified'}]
    if len(positions)!=len(hosts):raise ValueError('Summary count does not match source hosts.')
    changes=[];prototypes=[]
    hosts = model.r.chapter_hosts([text_of(nodes[i]) for i in positions])
    for index,host in zip(positions,hosts):
        name=host.get('hostname') or host.get('fqdn')
        identities=[name,host.get('fqdn'),model.machine(name).get('value')]
        if name!='unidentified' and not any(s and s in text_of(nodes[index]) for s in identities):raise ValueError('Summary heading does not identify expected host.')
        for offset,original in [(-2,334),(-1,335),(0,336),(1,337)]:
            fill_paragraph(nodes[index+offset],original,model,name);changes.append(index+offset)
            prototypes.append(etree.fromstring(catalog()['paragraphs'][str(original)].encode()))
        table=nodes[index+3]
        if not table.tag.endswith('}tbl'):raise ValueError('Summary table is not in the original position.')
        prototype=etree.fromstring(catalog()['table_xml'].encode());expected=prototype.findall('w:tr',NS)
        actual=table.findall('w:tr',NS)
        actual_labels=[text_of(r.find('w:tc',NS)) for r in actual]
        expected_labels=[text_of(r.find('w:tc',NS)) for r in expected]
        if actual_labels != [label for label in expected_labels if label in actual_labels]:
            raise ValueError('Unexpected General Summary labels/rows.')
        if len(actual_labels) != len(expected_labels):
            expected=[row for row in expected if text_of(row.find('w:tc',NS)) in actual_labels]
            prototype[:] = [child for child in prototype if child.tag != '{'+NS['w']+'}tr']
            for row in expected: prototype.append(row)
        for row in expected:
            for p in row.findall('.//w:p',NS):
                for match in reversed(list(re.finditer(r'{{([^}]+)}}',text_of(p)))):
                    field=normalize_field(match[1]).removeprefix(PREFIX);record=model.resolve(field,name)
                    value=summary_value(record).replace('{{','{ {').replace('}}','} }')
                    replace_range(p,match.start(),match.end(),value)
                    if record.get('highlight'):highlight_phrases(p,value)
                highlight_phrases(p,MISSING)
        prototypes.append(etree.fromstring(catalog()['table_xml'].encode()))
        body.replace(table,prototype);nodes[index+3]=prototype;changes.append(index+3)
    audit=_format_audit(prototypes,[nodes[i] for i in changes])
    serialized=etree.tostring(tree,encoding='UTF-8');oldspans=body_child_spans(before);newspans=body_child_spans(serialized)
    final=before
    for i in sorted(changes,reverse=True):
        a,b=oldspans[i];c,d=newspans[i];final=final[:a]+serialized[c:d]+final[b:]
    etree.fromstring(final)
    finalspans=body_child_spans(final)
    if len(oldspans)!=len(finalspans) or any(before[a:b]!=final[c:d] for i,((a,b),(c,d)) in enumerate(zip(oldspans,finalspans)) if i not in changes):
        raise ValueError('XML outside General Summary changed.')
    parts['word/document.xml']=final;output.parent.mkdir(parents=True,exist_ok=True)
    from .word_integrity import write_docx
    write_docx(parts, output)
    return {'document':str(output.resolve()),'page_mapping':model.mapping(),'validation':{'status':'passed','changed_body_indices':changes,
            'other_body_xml_byte_identical':True,'other_zip_members_byte_identical':True,'formatting':audit,
            'base_document_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
            'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}}


def mapping_markdown(mapping):
    cell=lambda v:str(v).replace('|','\\|').replace('\n','<br>')
    lines=['# General Summary — mapping','',mapping['rule'],'','| Field | Value / status | Source | Collection / missing action |','|---|---|---|---|']
    for f in mapping['fields']:
        r=f['record'];source='; '.join(f"{s.get('path',s.get('type'))}: {s.get('locator','')}, line {s.get('line') or 'not recorded'}" for s in r.get('sources',[]))
        lines.append('| '+' | '.join(map(cell,(f['field'],summary_value(r)+' ('+r['status']+')',source,f['collection'])))+' |')
    return '\n'.join(lines+[''])

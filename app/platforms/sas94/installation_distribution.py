"""Original page 11: installation resources and products for each source host."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .deployment import DeploymentData
from .engagement import missing
from .template import DEFAULT_TEMPLATE, load_contract

MISSING='To be confirmed'
ROLES={'metadata':'Metadata Server','compute':'Compute Server','workspace':'Workspace Server',
       'object-spawner':'Object Spawner','stored-process':'Stored Process Server','middle-tier':'Middle Tier',
       'grid-control':'Grid Control / Management','grid-execution':'Grid Node','grid-node':'Grid Node',
       'visual-analytics':'Visual Analytics / VAAR','vaar':'VAAR','lasr':'LASR','web':'Web Server'}


def catalog():
    c=json.loads((Path(__file__).with_name('assets')/'installation-distribution-standard.json').read_text())
    if c['source_template_sha256']!=load_contract()['source_template_sha256']:
        raise ValueError('Installation-distribution standard differs from the original template contract.')
    return c


class DistributionData:
    def __init__(self,resolver):
        from .report import ACCEPTED,_source_record
        self.r=resolver;self.accepted=ACCEPTED;self.record=_source_record

    def pick(self,keys,host,classes):
        keys={keys} if isinstance(keys,str) else set(keys)
        candidates=[f for f in self.r.facts if f.get('key') in keys and self.r.same_host(f.get('scope',{}).get('host'),host)
                    and f.get('evidence_class') in classes]
        valid=[f for f in candidates if f.get('status') in self.accepted and f.get('value') not in (None,'',[])]
        values={json.dumps(f['value'],sort_keys=True) for f in valid}
        if len(values)>1 or any(f.get('status')=='conflict' for f in candidates):
            from ...redaction import sanitize_value
            # Preserve the exact host/class-scoped observations. A disagreement
            # does not select a winner or turn a candidate into a confirmed fact.
            alternatives=[]
            for fact in candidates:
                if fact.get('status') not in self.accepted|{'conflict'} or fact.get('value') in (None,'',[]):
                    continue
                alternatives.append(sanitize_value({'value':fact['value'],
                    'source':fact.get('source') or {},'fact_id':fact.get('id'),
                    'status':fact.get('status'),'evidence_class':fact.get('evidence_class')}))
            record=missing('Conflicting host-bound observations require source/context selection.','conflict')
            record.update(candidates=alternatives,
                sources=[row['source'] for row in alternatives if row['source']],
                fact_ids=[row['fact_id'] for row in alternatives if row.get('fact_id')])
            return record
        return self.record(valid[0]['value'],valid) if valid else missing('No accepted host-bound source supplied for this field.')

    def hostname(self,host):
        classes={'live_system','supplied_linux_capture','recorded_configuration'}
        record=self.pick('system.fqdn',host,classes)
        return record if record['status']=='conflict' or record.get('value') else self.pick('system.hostname',host,classes)

    def role(self,host):
        explicit=self.pick('web.roles',host,{'manual_user','operator_assertion'})
        if explicit.get('value'):
            from .architecture import ROLE_NAMES
            names=explicit['value']
            if not isinstance(names,list) or any(name not in ROLE_NAMES for name in names):
                return missing('Unsupported explicit host role declaration.','conflict')
            return dict(explicit,value=' / '.join(dict.fromkeys(ROLES.get(name,ROLE_NAMES[name]) for name in names)),
                        method='derived',derivation='Explicit operator role declaration; no running-service claim.')
        deployment=DeploymentData(self.r).resolve('deployment.topology')
        if len(self.r.hosts)==1 and deployment.get('value')=='Single Machine Deployment':
            return dict(deployment,derivation='Single-machine scope explicitly confirmed for this sole report host; not proof of running roles.')
        rec=self.pick({'identity.roles','system.roles','collection.roles'},host,{'manual_user','operator_assertion','live_system','document_control'})
        value=rec.get('value')
        names=value if isinstance(value,list) else re.split(r'[,;]',value) if isinstance(value,str) else []
        if not names or any(str(n).strip() not in ROLES for n in names):
            return missing('A concise host-specific role declaration is required; free-form diagnostics and auto/all selections are not tier names.')
        return dict(rec,value=' / '.join(dict.fromkeys(ROLES[str(n).strip()] for n in names)),method='derived')

    def recorded_media(self,host):
        """Join installer location to its own evidenced machine identity.

        This resolves these installation fields only. It does not rebind the
        source bundle or establish a new physical machine / live filesystem.
        """
        aliases=self.pick('system.host_aliases',host,{'manual_user','operator_assertion'})
        names=aliases.get('value') if isinstance(aliases.get('value'),list) else []
        canonical=lambda name:str(name).rstrip('.').casefold()
        names={canonical(n) for n in names if isinstance(n,str) and n}
        observation_classes={'live_system','supplied_linux_capture'}
        short=self.pick('system.hostname',host,observation_classes)
        fqdn=self.pick('system.fqdn',host,observation_classes)
        machine_pair=(short.get('status') in self.accepted and fqdn.get('status') in self.accepted
                      and isinstance(short.get('value'),str) and short['value']
                      and isinstance(fqdn.get('value'),str) and self.r.same_host(fqdn['value'],host))
        # The normalized host catalogue may retain only its FQDN. An explicitly
        # captured short hostname under that same host scope is still evidence;
        # never reconstruct the relationship by trimming a DNS suffix.
        if machine_pair and any(f.get('key')=='system.hostname'
                and f.get('evidence_class') in observation_classes
                and f.get('status') in self.accepted|{'conflict'}
                and canonical(f.get('value'))==canonical(short['value'])
                and f.get('scope',{}).get('host')
                and not self.r.same_host(f['scope']['host'],host) for f in self.r.facts):
            machine_pair=False
        pair_ids=set(short.get('fact_ids',[])+fqdn.get('fact_ids',[])) if machine_pair else set()
        pair_facts=[f for f in self.r.facts if f.get('id') in pair_ids]
        candidates=[]
        for location in self.r.facts:
            if location.get('key')!='configuration.sas.startup.location':continue
            if location.get('evidence_class') not in {'file_configuration','recorded_configuration'}:continue
            source=location.get('source') or {}
            if Path(source.get('path','')).name.lower()!='install.properties' or not source.get('source_id'):continue
            def same_file(f):
                other=f.get('source') or {}
                return (other.get('source_id')==source['source_id'] or
                        (location.get('scope',{}).get('source_group') is not None
                         and f.get('scope',{}).get('source_group')==location['scope']['source_group']
                         and all(other.get(k)==source.get(k) for k in ('path','sha256','collected_at'))))
            identities=[f for f in self.r.facts if f.get('key')=='configuration.os.localhost.host.name'
                        and same_file(f)
                        and f.get('evidence_class') in {'file_configuration','recorded_configuration'}]
            configured_fqdns=[f for f in self.r.facts if f.get('key')=='configuration.os.localhost.fqdn.host.name'
                              and same_file(f) and self.r.same_host(f.get('scope',{}).get('host'),host)
                              and f.get('evidence_class') in {'file_configuration','recorded_configuration'}]
            # uname -n can itself return the complete machine name. In that
            # case the same install.properties may explicitly pair its short
            # name with the independently observed FQDN. A service alias in
            # the configured fqdn property cannot pass this exact comparison.
            configured_pair=(machine_pair and canonical(short['value'])==canonical(fqdn['value'])
                and not any(f.get('status')=='conflict' for f in configured_fqdns)
                and {canonical(f.get('value')) for f in configured_fqdns
                     if f.get('status') in self.accepted and f.get('value')}=={canonical(fqdn['value'])})
            if any(f.get('status')=='conflict' for f in identities):continue
            for identity in identities:
                name=identity.get('value')
                if identity.get('status') not in self.accepted or not isinstance(name,str) or not name:continue
                direct=self.r.same_host(name,host)
                observed=(machine_pair and (canonical(name)==canonical(short['value']) or configured_pair)
                          and self.r.same_host(location.get('scope',{}).get('host'),host)
                          and self.r.same_host(identity.get('scope',{}).get('host'),host))
                # A scoped declaration must include the report host as well
                # as the alternate name; no transitive or suffix matching.
                declared=canonical(name) in names and any(self.r.same_host(n,host) for n in names)
                if not direct and not declared and not observed:continue
                if any(self.r.same_host(name,h.get('hostname')) and not self.r.same_host(host,h.get('hostname'))
                       for h in self.r.hosts):continue
                scoped=location.get('scope',{}).get('host')
                if scoped and not self.r.same_host(scoped,host) and canonical(scoped) not in names:continue
                uses_declared_alias=declared and not direct and not observed
                evidence=[location,identity]+([f for f in self.r.facts if f.get('id') in aliases.get('fact_ids',[])] if uses_declared_alias else [])
                if observed:evidence.extend(pair_facts)
                if observed and configured_pair:
                    evidence.extend(f for f in configured_fqdns if f.get('status') in self.accepted)
                candidates.append((location,name,evidence,fqdn['value'] if observed else None))
        if any(f.get('status')=='conflict' for f,_,_,_ in candidates):
            return missing('Conflicting recorded installer locations require selection.','conflict')
        valid=[(f,n,ev,presented) for f,n,ev,presented in candidates if f.get('status') in self.accepted and f.get('value')]
        if len({(str(f['value']),n) for f,n,_,_ in valid})>1:
            return missing('Recorded installer locations or hostnames disagree.','conflict')
        if not valid:return missing('No installer location with a same-source hostname bound to this report host.')
        location,name,_,presented=valid[0]
        record=self.record(location['value'],[item for _,_,ev,_ in valid for item in ev],
                           derivation='Recorded sas.startup.location joined to os.localhost.host.name in the same install.properties; captured machine names or explicit aliases retain their provenance. No new filesystem check.')
        return dict(record,resource_basis='recorded_installer_location',recorded_hostname=name,
                    presentation_hostname=presented)

    def path(self,field,host):
        answer_key=f'servers[{host}].installation.{field}'
        if answer_key in self.r.manual:
            supplied=self.r.manual.pop(answer_key)
            try:observed=self.path(field,host)
            finally:self.r.manual[answer_key]=supplied
            return self.r.manual_record(answer_key,observed)
        if field=='plan_file':
            keys={'sas.plan_file','sas.paths.plan'};classes={'manual_user','operator_assertion'}
            record=self.pick(keys,host,classes)
            # Never conceal a failed/conflicting actual selection behind an
            # older path. An absent/omitted selection permits recorded evidence.
            selected=any(f.get('key') in keys and f.get('evidence_class') in classes
                         and self.r.same_host(f.get('scope',{}).get('host'),host)
                         and f.get('value') not in (None,'',[]) for f in self.r.facts)
            if selected or record['status']!='not_found':return record
            record=self.pick(keys|{'configuration.CUSTOMIZED_PLAN_PATH'},host,{'recorded_configuration','file_configuration'})
            if record.get('value'):
                record=dict(record,resource_basis='recorded_installation_path',
                            derivation='CUSTOMIZED_PLAN_PATH recorded in the host-bound installation responsefile; collector selection absent. No new access or Plan-content validation.')
            return record
        keys={'media_location':{'sas.depot','sas.paths.depot','configuration.SAS_SOFTWARE_DEPOT','configuration.SOFTWARE_DEPOT'},
              'sid_file':{'sas.sid_file','configuration.SAS_INSTALLATION_DATA'}}[field]
        record=self.pick(keys,host,{'manual_user','operator_assertion','recorded_configuration','file_configuration','live_system','installation_registry'})
        if field=='media_location' and record['status']=='not_found':
            selected=any(f.get('key') in keys and f.get('evidence_class') in {'manual_user','operator_assertion'}
                         and self.r.same_host(f.get('scope',{}).get('host'),host)
                         and f.get('value') not in (None,'',[]) for f in self.r.facts)
            if not selected:return self.recorded_media(host)
        return record

    def products(self,host):
        rows=[p for p in self.r.rows('products',host) if p.get('evidence_class')=='installation_registry']
        grouped={};unresolved=[]
        for p in rows:
            if p.get('status') not in self.accepted or not p.get('name'):
                unresolved.append(p);continue
            name=str(p['name']).strip()
            grouped.setdefault(name.casefold(),(name,[]))[1].append(dict(p,source=p.get('field_sources',{}).get('name') or p.get('source')))
        result=[self.record(name,items,derivation='Distinct names from this host\'s installation registry, alphabetical as in the template; all contributing records retained.')
                for name,items in sorted(grouped.values(),key=lambda pair:pair[0].casefold())]
        if unresolved:result.append(missing('Some registry component observations are unresolved; see collection inventory.'))
        return result or [missing('No installed-product names with accepted registry evidence and source-host attribution.')]

    def host(self,host):
        values={'hostname':self.hostname(host),'role':self.role(host)}
        values.update({k:self.path(k,host) for k in ['media_location','plan_file','sid_file']})
        values['media_host']=dict(values['hostname'],derivation='Host of the explicit local Depot-path observation.') if values['media_location'].get('value') else missing('The Depot host is not established without a scoped Depot-path observation.')
        if values['media_location'].get('resource_basis')=='recorded_installer_location':
            values['media_host']=dict(values['media_location'],value=values['media_location'].get('presentation_hostname') or values['media_location']['recorded_hostname'],
                                      derivation='Hostname recorded with the installer startup location, associated with this report host by exact identity, captured machine-name evidence or an explicit operator alias declaration. A captured machine FQDN is used for presentation when available.')
        answer_key=f'servers[{host}].installation.media_host'
        if answer_key in self.r.manual:
            values['media_host']=self.r.manual_record(answer_key,values['media_host'])
        return {'host':host,'values':values,'products':self.products(host)}

    def mapping(self):
        hosts=[self.host(h.get('hostname') or h.get('fqdn') or 'unidentified') for h in self.r.hosts or [{}]]
        fields=[]
        for h in hosts:
            for key,r in h['values'].items():fields.append({'field':f"servers[{h['host']}].installation.{key}",'record':r})
            for i,r in enumerate(h['products']):fields.append({'field':f"servers[{h['host']}].installed_products[{i}].name",'record':r})
        return {'schema':'sas94-page-mapping-v1','template_page':11,'section_id':'per-host-installation-distribution',
                'language':'en','generated_at':self.r.now,'hosts':hosts,'fields':fields,
                'summary':dict(Counter(f['record']['status'] for f in fields)),
                'standard_rule':catalog()['rule'],
                'collector_rule':'Prefer the host-bound collector Plan answer (sas.paths.plan). If no selection is supplied, use the host-bound responsefile CUSTOMIZED_PLAN_PATH as recorded installation evidence; failed/conflicting selections remain unresolved. Collect the selected Plan before general scanning. Depot fallback uses sas.startup.location and os.localhost.host.name from the same install.properties, linked to the report host by exact identity, independently captured machine-name evidence or scoped system.host_aliases operator evidence. A configured FQDN must match the independently observed machine FQDN before it can link the same-file short hostname. Never derive a Depot from a SID pathname. Products remain the distinct host-bound registry names.',
                'limits':'Paths in responsefiles describe recorded installation choices, not a new filesystem test. Installed registry component names are not licensed solution names or proof of running services. Preserve all local product names even when the list spans multiple pages. A supplied plan copy may differ from the plan used at installation.',
                'historical_plan_paths':[{'fact_id':f.get('id'),'host':f.get('scope',{}).get('host'),
                                         'value':f.get('value'),'status':f.get('status'),'source':f.get('source'),
                                         'usage':'Recorded installation choice; fallback only when no collector selection is supplied, without claiming a new filesystem/content check.'}
                                        for f in self.r.facts if f.get('key')=='sas.plan_file'
                                        and f.get('evidence_class')=='recorded_configuration'],
                'excluded_diagnostics':[{'fact_id':f.get('id'),'key':f.get('key'),'source':f.get('source')} for f in self.r.facts
                                        if f.get('evidence_class')=='source_derived_summary' and f.get('key')=='identity.roles'],
                'source_catalog':self.r.bundle.get('sources',[])}


def render_host(model,host,heading):
    """Return original paragraph prototypes filled with this host's records."""
    from .report import NS
    from ...documents.text_ranges import shift_bound_ranges
    data=model.host(host);result=[]
    for spec in catalog()['paragraphs']:
        index=spec['original_body_index']
        for product in data['products'] if index==190 else [None]:
            node=etree.fromstring(spec['paragraph_xml'].encode());records=dict(data['values'],product=product)
            entries=[]
            for m in reversed(list(re.finditer(r'\{\{([^{}]+)\}\}',text_of(node)))):
                rec=records[m[1]];value=str(rec.get('value') or MISSING).replace('{{','{ {').replace('}}','} }')
                shift_bound_ranges([record for _, _, record in entries],m.start(),m.end(),value)
                replace_range(node,m.start(),m.end(),value)
                entries.append((m[1],value,dict(rec,rendered_character_ranges=[[m.start(),m.start()+len(value.replace('\n',''))]])))
            highlight_phrases(node,MISSING)
            if index==179:
                # Keep the existing heading bookmark/ID and its navigation target.
                starts=heading.findall('w:bookmarkStart',NS);ends=heading.findall('w:bookmarkEnd',NS)
                for mark in starts:node.insert(1,deepcopy(mark))
                for mark in ends:node.append(deepcopy(mark))
            result.append((node,index,entries))
    return result


def distribution_bounds(tree):
    from .report import NS
    nodes=list(tree.find('w:body',NS))
    sub=next(i for i,n in enumerate(nodes) if text_of(n).strip()=='Installation Distribution')
    end=next(i for i in range(sub+1,len(nodes)) if text_of(nodes[i]).strip()=='Configuration Details')
    # Preserve the original chapter spacer after the installation blocks.
    if not text_of(nodes[end-1]).strip():end-=1
    headings=[i for i in range(sub+1,end) if nodes[i].find('w:pPr/w:pStyle[@w:val="Heading4"]',NS) is not None]
    if not headings:raise ValueError('No original per-host installation headings found.')
    return headings[0],end,headings


def revise_distribution(bundle,base_docx,output_docx,*,manual_answers=None):
    from .report import Resolver,NS,_format_audit
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']:raise ValueError('Evidence validation failed.')
    output=Path(output_docx)
    if output.exists():raise FileExistsError(output)
    contract=load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest()!=contract['neutral_template_sha256']:raise ValueError('Controlled template changed.')
    with ZipFile(base_docx) as z:parts={n:z.read(n) for n in z.namelist()}
    for n,digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[n]).hexdigest()!=digest:raise ValueError('Original formatting resource differs: '+n)
    before=parts['word/document.xml'];tree=etree.fromstring(before);body=tree.find('w:body',NS)
    start,end,headings=distribution_bounds(tree);model=DistributionData(Resolver(bundle,manual_answers))
    hosts=model.r.hosts or [{'hostname':'unidentified'}]
    if len(headings)!=len(hosts):raise ValueError('Host count differs from the base report; regenerate explicitly for the new topology.')
    replacements=[]
    for h,index in zip(hosts,headings):
        name=h.get('hostname') or h.get('fqdn') or 'unidentified'
        # Prevent assigning a different case/host just by list position.
        if name!='unidentified' and not any(n and n in text_of(body[index]) for n in [name,h.get('fqdn')]):
            raise ValueError('Base installation heading does not identify the expected source host.')
        replacements.extend(n for n,_,_ in render_host(model,name,body[index]))
    formatting=_format_audit([etree.fromstring(p['paragraph_xml'].encode()) for p in catalog()['paragraphs']],replacements)
    spans=body_child_spans(before);lo,hi=spans[start][0],spans[end-1][1]
    for n in list(body)[start:end]:body.remove(n)
    for i,n in enumerate(replacements):body.insert(start+i,n)
    serialized=etree.tostring(tree,encoding='UTF-8');new=body_child_spans(serialized)
    parts['word/document.xml']=before[:lo]+serialized[new[start][0]:new[start+len(replacements)-1][1]]+before[hi:]
    etree.fromstring(parts['word/document.xml']);output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for n,data in parts.items():z.writestr(n,data)
    return {'document':str(output.resolve()),'page_mapping':model.mapping(),'validation':{
        'status':'passed','outside_installation_blocks_xml_byte_identical':True,'other_zip_members_byte_identical':True,
        'formatting':formatting,'base_document_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}}


def mapping_markdown(mapping):
    cell=lambda v:str(v).replace('|','\\|').replace('\n','<br>')
    lines=['# Original page 11 — installation distribution','',mapping['standard_rule'],'',
           '| Field | Value / status | Source |','|---|---|---|']
    for f in mapping['fields']:
        r=f['record'];sources='; '.join(f"{s.get('path',s.get('type'))}, {s.get('locator','')}, line {s.get('line') or 'not recorded'}" for s in r.get('sources',[]))
        lines.append('| '+' | '.join(map(cell,(f['field'],str(r.get('value') or MISSING)+' ('+r['status']+')',sources)))+' |')
    lines+=['',mapping['collector_rule'],'',mapping['limits']]
    if mapping.get('historical_plan_paths'):
        lines+=['','## Recorded Plan paths (fallback when collector selection is absent)','',
                '| Host | Recorded path | Source |','|---|---|---|']
        for item in mapping['historical_plan_paths']:
            source=item.get('source') or {}
            lines.append('| '+' | '.join(map(cell,(item['host'],item['value'],
                f"{source.get('path')}, {source.get('locator')}, line {source.get('line') or 'not recorded'}")))+' |')
    return '\n'.join(lines+[''])

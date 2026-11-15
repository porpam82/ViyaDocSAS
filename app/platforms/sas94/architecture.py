"""Source-backed diagram for section 3.4, in the original Word picture slot.

Registry presence, supplied configuration and live operation are different
claims. No machine, connection or port is inferred from a licence or plan.
"""
from collections import Counter
from io import BytesIO
import hashlib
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


def _english(record, reason):
    return record if record.get('value') is not None else dict(record, reason=reason)


class ArchitectureData:
    def __init__(self, resolver):
        from .report import ACCEPTED, _source_record
        self.resolver = resolver
        self.accepted, self.record = ACCEPTED, _source_record
        self.deployment = DeploymentData(resolver)

    def hosts(self):
        r = self.resolver
        machines = self.deployment.deployment_evidence()['observed_sas_machines']
        result = []
        for aliases in machines:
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
                             installation_path=path)
                        for (n,v,path),rows in primary.items()]
            result.append({'hostname': self.record(name,identities,derivation='Observed host; explicit aliases deduplicated.'),
                           'aliases': aliases, 'operating_system': os_record, 'sas_home': home,
                           'configuration_roots': levels, 'installed_components': products,
                           'web_instances': instances, 'registry_component_count':len(registry),
                           'configuration_coverage': missing('Local Metadata, Object Spawner, Workspace and other service placements require component-specific configuration/Metadata associations; registry and licence names are insufficient.')})
        return result

    def mapping(self):
        r = self.resolver
        deployment = self.deployment.resolve('deployment.topology')
        environment = _english(r.pick('identity.environment'), 'Environment not supplied or conflicting.')
        if environment.get('value'):
            environment = dict(environment, value=environment_label(environment['value']))
        fields = [{'field':'deployment.topology','record':deployment,'rule':RULE},
                  {'field':'deployment.environment','record':environment,'rule':'Collector/project environment answer.'}]
        hosts = self.hosts()
        for i,host in enumerate(hosts):
            for key in ['hostname','operating_system','sas_home','configuration_roots','installed_components','web_instances','configuration_coverage']:
                records = host[key] if isinstance(host[key],list) else [host[key]]
                for j,record in enumerate(records or [missing('No host-bound evidence supplied for this element.')]):
                    fields.append({'field':f'hosts[{i}].{key}[{j}]','record':record,
                                   'rule':record.get('derivation') or record.get('reason') or RULE})
        endpoints = [e for e in r.rows('endpoints') if e.get('status') in self.accepted]
        return {'schema':'sas94-page-mapping-v1','template_page':10,'section_id':'deployed-physical-architecture',
                'language':'en','generated_at':r.now,'deployment':deployment,'environment':environment,
                'hosts':hosts,'fields':fields,'summary':dict(Counter(f['record']['status'] for f in fields)),
                'status':'partial','collection_rule':COLLECTION,
                'exclusions':{'planned_machine_count':len(r.rows('planned_machines')),
                              'metadata_endpoint_count':len(endpoints),
                              'endpoint_hosts':sorted({str(e['host']) for e in endpoints if e.get('host')}),
                              'reason':'Plans describe intended machines. Endpoint names can be aliases or remote targets; neither establishes a local physical machine or connection.'},
                'limits':'Architecture overview of supplied observations, not live service validation. Only primary registry packages are drawn; all package evidence remains in collection.json. No network edges, default ports, hardware sizes or additional hosts are invented. Missing placement/relationships remain yellow.',
                'source_catalog':r.bundle.get('sources',[])}


def diagram_png(mapping):
    """Deterministic PNG, bundled Pillow font; no OS font or external renderer."""
    from PIL import Image, ImageDraw, ImageFont
    hosts = mapping['hosts']
    if len(hosts) > 4:
        raise ValueError('The original diagram slot supports at most four legible host cards; review the layout instead of truncating machines.')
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
    from .report import NS
    start,end=architecture_bounds(tree);body=tree.find('w:body',NS)
    anchors=[a for n in list(body)[start:end] for a in n.findall('.//wp:anchor',NS)]
    if len(anchors)!=1: raise ValueError('Expected the original single architecture picture slot.')
    anchor=anchors[0]
    blips=anchor.xpath('.//*[local-name()="blip"]')
    rid=blips[0].get('{'+NS['r']+'}embed')
    rels=etree.fromstring(parts['word/_rels/document.xml.rels'])
    rel=next(r for r in rels if r.get('Id')==rid)
    target=rel.get('Target','')
    if target!='media/template-architecture.png' or rel.get('TargetMode')=='External':
        raise ValueError('Unexpected architecture media target; refusing unrelated image replacement.')
    # Original floating picture extends off the page after shorter licence tables.
    # Keep its geometry and make only this section begin on a new page.
    w='{'+NS['w']+'}'
    props=body[start].find(w+'pPr')
    if props is None: props=etree.Element(w+'pPr');body[start].insert(0,props)
    if props.find(w+'pageBreakBefore') is None:
        pstyle=props.find(w+'pStyle');props.insert(1 if pstyle is not None else 0,etree.Element(w+'pageBreakBefore'))
    description='Evidence-backed architecture; partial. See Page_10_Mapping for source paths and unresolved service relationships.'
    for prop in anchor.xpath('.//*[local-name()="docPr" or local-name()="cNvPr"]'):
        prop.set('descr',description)
    parts['word/'+target]=diagram_png(mapping)
    return 'word/'+target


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
    parts['word/document.xml']=original[:spans[start][0]]+serialized[new[start][0]:new[end-1][1]]+original[spans[end-1][1]:]
    etree.fromstring(parts['word/document.xml'])
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for name,content in parts.items(): z.writestr(name,content)
    return {'document':str(output.resolve()),'page_mapping':mapping,'validation':{
        'status':'passed','evidence_coverage':'partial','outside_architecture_xml_byte_identical':True,
        'changed_zip_members':['word/document.xml',media],'original_picture_geometry_preserved':True,
        'layout_change':'Page break before section 3.4 prevents the original floating picture from extending beyond the page; later pagination may shift, later section content is unchanged.',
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

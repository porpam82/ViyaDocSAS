"""Selected Metadata object relationships required by installation report tables.

This is configuration evidence, not discovery of current host/service state.
Raw Notes and unrestricted Property defaults are never projected.
"""
from collections import defaultdict
import re
import shlex

from .parsers import METADATA_ATTRIBUTES, SECRET_KEY, properties, safe_value, xml_ref
from .port_rules import port_note_allowed
from .account_rules import account_note_allowed
from .group_data import group_note_allowed
from .solution_configuration import lasr_property_allowed

TYPES = {'SoftwareComponent', 'DeployedComponent', 'ServiceComponent', 'ServerComponent', 'ServerContext',
         'LogicalServer', 'TCPIPConnection', 'SASClientConnection', 'Machine', 'SASLibrary',
         'Directory', 'DatabaseSchema', 'DatabaseCatalog', 'IdentityGroup', 'Person', 'AuthenticationDomain'}
ATTRIBUTES = METADATA_ATTRIBUTES | {'ClassIdentifier', 'Major', 'Minor', 'IsDBMSLibname'}
ASSOCIATIONS = {'AssociatedMachine', 'SourceConnections', 'ProviderConnections', 'DescriptiveComponent',
                'DeployedComponents', 'ImplementedObjects', 'DependsOnComponents', 'DependentComponents',
                'UsingComponents', 'UsedByComponents', 'UsingPackages', 'LibraryConnection', 'DataPackages',
                'Domain', 'IdentityGroups', 'MemberIdentities'}
PROPERTY_NAMES = {'LogDir', 'LogExt', 'OutputDir', 'OutDir', 'WorkingDirectory', 'Directory',
                  'Command', 'CmdLine', 'LoadBalancing', 'LoadBalance', 'ServerType'}


def note_allowed(key, cls):
    """Field structure only; never client paths or a closed list of web instances."""
    if SECRET_KEY.search(key):
        return False
    if cls == 'vfabrchyperc' and key == 'vfabrchyperc.server.url':
        return True
    if port_note_allowed(key, cls):
        return True
    if group_note_allowed(key, cls):
        return True
    if account_note_allowed(key, cls):
        return True
    if cls == 'globalroot' and re.fullmatch(r'webappsrv\.[a-zA-Z0-9_-]+\.server', key):
        return True
    if cls == 'webappsrv' and (key in {'webappsrv.host', 'webappsrv.host.actual', 'webappsrv.web.dir'} or
            re.fullmatch(r'webappsrv\.server[a-zA-Z0-9_-]*\.(?:name|is_enabled|(?:http|https)\.port\.actual|protocol\.actual|jmx\.port)', key)):
        return True
    if cls == 'levdirroot' and key in {'os.localhost.fqdn.host.name', 'config.lev.dir', 'config.lev.web.logs.dir',
            'config.lev.logs.dir', 'config.lev.web.common.log_config.dir', 'oma.person.installer.login.userid'}:
        return True
    if key in {'svrbakupevm.retention.period.days', 'svrbakupevm.shared.vault.dir', 'svrbakupevm.configobj.version'}:
        return cls == 'svrbakupevm'
    if cls == 'bihpgrdc' and key in {'bihpgrdc.lasrserver.host','bihpgrdc.lasrserver.path',
            'bihpgrdc.lasrserver.dataserver.type','bihpgrdc.lasrserver.dataserver.host',
            'bihpgrdc.lasrserver.dataserver.port','bihpgrdc.lasrserver.port','bihpgrdc.lasrserver.name',
            'bihpgrdc.public.lasrserver.name','bihpgrdc.hpmc.url','bihpgrdc.release.number',
            'bihpgrdc.lasrserver.sigfiles.path'}:
        return True
    # Labels and technical URLs belong to an actual configured SoftwareComponent,
    # not a list of default products in Utilities or an installation plan.
    if re.fullmatch(r'webapp\.[a-zA-Z0-9_.-]+\.(?:legal\.name|software\.component\.name|url|contextroot)', key):
        return True
    if cls and key in {cls + '.software.component.name', cls + '.configobj.version'}:
        return True
    if re.fullmatch(r'oma\.person\.[a-zA-Z0-9_-]+\.login\.userid', key):
        return True
    if re.fullmatch(r'oma\.group\.[a-zA-Z0-9_-]+\.(?:display\.name|description)', key):
        return True
    return False


def project(objects, out):
    """Project configured object identities/edges with their own XML locators."""
    seen_nodes = set(); seen_edges = set(); seen_props = set()
    for o in objects.iter():
        if o.tag not in TYPES or not o.get('Id'):
            continue
        values = {k:o.get(k) for k in (ATTRIBUTES | ({'Desc'} if o.tag=='IdentityGroup' else set())) if o.get(k) is not None and not SECRET_KEY.search(k)
                  and safe_value(o.get(k)) == o.get(k)}
        signature = (o.tag, o.get('Id'), tuple(sorted(values.items())))
        if signature not in seen_nodes:
            out.record('report_metadata_nodes', {'type':o.tag,'object_id':o.get('Id'),'attributes':values},
                       host=None,evidence_class='configured_metadata',**xml_ref(o))
            seen_nodes.add(signature)
        for association in o:
            if association.tag in ASSOCIATIONS:
                for target in association:
                    if target.tag not in TYPES or not target.get('Id'):
                        continue
                    sig=(o.get('Id'),association.tag,target.get('Id'))
                    if sig in seen_edges:
                        continue
                    out.record('report_metadata_edges', {'object_id':o.get('Id'),'object_type':o.tag,
                        'association':association.tag,'target_id':target.get('Id'),'target_type':target.tag},
                        host=None,evidence_class='configured_metadata',**xml_ref(target))
                    seen_edges.add(sig)
        if o.tag not in {'SoftwareComponent','ServerComponent','LogicalServer','ServiceComponent'}:
            continue
        cls=(o.get('ClassIdentifier') or '').casefold()
        for note in o.findall('./Notes/TextStore'):
            rows,warnings,_=properties((note.get('StoredText') or '').encode(),
                                      allowed_key=lambda key: note_allowed(key, cls))
            if warnings:
                out.event('report_metadata_note_parse_limits',object_id=o.get('Id'),count=len(warnings))
            for row in rows:
                k=row['key'];v=row.get('value')
                if note_allowed(k,cls) and v not in (None,'') and safe_value(v)==v:
                    out.record('report_metadata_properties', {'object_id':o.get('Id'),'object_type':o.tag,
                        'class_identifier':cls,'key':k,'value':v,'property_line':row['line'],'textstore_id':note.get('Id')},
                        host=None,evidence_class='configured_metadata',**xml_ref(note,'StoredText'))
        for p in o.findall('./Properties/Property'):
            key=p.get('PropertyName') or p.get('Name');value=p.get('DefaultValue')
            if (key not in PROPERTY_NAMES and not (cls=='sasiola' and lasr_property_allowed(key,value))) or not value:
                continue
            if key in {'Command','CmdLine'}:
                try: words=shlex.split(value)
                except ValueError: continue
                if not words or not words[0].startswith('/') or not words[0].endswith('.sh'):
                    continue
                key='LaunchScript';value=words[0]
            if safe_value(value)!=value:
                continue
            sig=(o.get('Id'),key,value)
            if sig in seen_props:
                continue
            seen_props.add(sig)
            out.record('report_metadata_properties',{'object_id':o.get('Id'),'object_type':o.tag,
                'class_identifier':cls,'key':key,'value':value,'arguments_exported':False},
                host=None,evidence_class='configured_metadata',**xml_ref(p,'DefaultValue'))


class Metadata:
    def __init__(self,resolver):
        self.r=resolver
        self.nodes=defaultdict(list);self.edges=[];self.properties=defaultdict(list)
        for row in resolver.inventory.get('report_metadata_nodes',[]):
            if row.get('status')=='confirmed':self.nodes[row['object_id']].append(row)
        self.edges=[r for r in resolver.inventory.get('report_metadata_edges',[]) if r.get('status')=='confirmed']
        for row in resolver.inventory.get('report_metadata_properties',[]):
            if row.get('status')=='confirmed':self.properties[(row['object_id'],row['key'])].append(row)
        self.import_queries()
        from .solution_configuration import import_lasr_properties
        import_lasr_properties(self)

    def import_queries(self):
        """The portable query uses the same selected identities and edges."""
        def ident(value):
            # SAS URIs often prefix the repository object ID with OMSOBJ:type/.
            m=re.search(r'([A-Za-z0-9]+\.[A-Za-z0-9]+)$',value or '')
            return m[1] if m else value
        rows=self.r.inventory.get('metadata_rows',[])
        for row in rows:
            if row.get('status')!='confirmed':continue
            oid=ident(row.get('uri'));typ=row.get('query_type')
            if not oid or typ not in TYPES:continue
            attr=row.get('attribute');value=row.get('value')
            if (attr in ATTRIBUTES or typ=='IdentityGroup' and attr=='Desc') and row.get('record_status')=='ok' and str(row.get('return_code')) in {'0','0.0'}:
                self.nodes[oid].append({**row,'object_id':oid,'type':typ,'attributes':{attr:value}})
            if row.get('association') in ASSOCIATIONS and row.get('target_uri'):
                self.edges.append({**row,'object_id':oid,'object_type':typ,'target_id':ident(row['target_uri'])})
        for row in rows:
            attr=row.get('attribute') or '';oid=ident(row.get('uri'))
            if (row.get('status')=='confirmed' and attr.startswith(('ReportProperty:','RepositoryPath:')) and row.get('record_status')=='ok'
                    and str(row.get('return_code')) in {'0','0.0'}):
                key=attr.split(':',1)[1];cls=(self.attr(oid,'ClassIdentifier').get('value') or '').casefold()
                if note_allowed(key,cls):
                    self.properties[(oid,key)].append({**row,'object_id':oid,'key':key,'value':row.get('value')})

    def ids(self,typ):
        return sorted(oid for oid,rows in self.nodes.items() if any(r['type']==typ for r in rows))

    def record(self,rows,values,reason):
        from .report import _source_record
        from .engagement import missing
        distinct={str(v) for v in values if v not in (None,'')}
        if len(distinct)==1:return _source_record(next(iter(distinct)),rows,derivation=reason)
        result=missing('No unambiguous recorded value. '+reason)
        result['sources']=[]
        for row in rows:
            for source in ([row['source']] if row.get('source') else [])+row.get('sources',[]):
                if source not in result['sources']:result['sources'].append(source)
        if len(distinct)>1:result.update(status='conflict',candidates=sorted(distinct))
        return result

    def attr(self,oid,key):
        rows=[r for r in self.nodes.get(oid,[]) if key in r['attributes']]
        return self.record(rows,[r['attributes'][key] for r in rows],'Explicit Metadata attribute '+key)

    def prop(self,oid,key):
        rows=[]
        for row in self.properties.get((oid,key),[]):
            source=dict(row.get('source') or {})
            source.update(object_id=oid,property=key)
            if row.get('property_line') is not None:source['property_line']=row['property_line']
            if row.get('record_source'):source['record_source']=row['record_source']
            rows.append({**row,'source':source})
        return self.record(rows,[r['value'] for r in rows],'Explicit Metadata property '+key)

    def targets(self,oid,association):
        return sorted({r['target_id'] for r in self.edges if r['object_id']==oid and r['association']==association})

    def refs(self,oid,association,target=None):
        return [r for r in self.edges if r['object_id']==oid and r['association']==association
                and (target is None or r['target_id']==target)]

    def sources(self,oid):
        return self.nodes.get(oid,[])

    def owners(self,oid,association):
        return sorted({r['object_id'] for r in self.edges if r['target_id']==oid and r['association']==association})

    def class_ids(self,cls):
        return [oid for oid in self.nodes if (self.attr(oid,'ClassIdentifier').get('value') or '').casefold()==cls.casefold()]

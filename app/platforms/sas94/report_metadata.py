"""Selected Metadata object relationships required by installation report tables.

This is configuration evidence, not discovery of current host/service state.
Raw Notes and unrestricted Property defaults are never projected.
"""
from collections import defaultdict
import hashlib
import json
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
LAUNCH_PROJECTION = 'METADATA_GETATTR; launch-script projection only; command arguments omitted'


def projected_launch_script(row):
    """Read only the collector's typed literal path projection, never argv."""
    value = row.get('value')
    if (not isinstance(value, str) or row.get('record_source') != LAUNCH_PROJECTION
            or not value.startswith('/') or not value.endswith('.sh')
            or safe_value(value) != value
            or re.search(r'[\x00-\x1f\x7f`$\\;|&<>()\"\']|(^|/)\.\.(/|$)|\.sh\s', value)):
        return None
    return value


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
                explicit_empty_vault = (o.tag == 'SoftwareComponent' and cls == 'svrbakupevm'
                                        and k == 'svrbakupevm.shared.vault.dir' and v == '')
                if note_allowed(k,cls) and (v not in (None,'') or explicit_empty_vault) and safe_value(v)==v:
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
        self.source_catalog = {source['id']: source for source in resolver.bundle.get('sources', [])}
        self._object_scopes = defaultdict(set)
        self._object_aliases = defaultdict(set)
        self._qualified_literals = {}
        self._qualified_scopes = {}
        self._scope_content = defaultdict(set)
        self._scope_tokens = {}
        # Metadata object IDs are local to a repository/query capture. Retain
        # their ordinary spelling for a single capture, but isolate repeated
        # IDs before any graph traversal can join complementary old/new facts.
        for category in ('report_metadata_nodes', 'report_metadata_edges',
                         'report_metadata_properties', 'metadata_rows'):
            for row in resolver.inventory.get(category, []):
                if row.get('status') != 'confirmed':
                    continue
                scope = self.capture_scope(row)
                checksum = row.get('source', {}).get('sha256')
                if checksum:
                    self._scope_content[scope].add(checksum)
                for key in ('object_id', 'target_id', 'uri', 'target_uri'):
                    oid = self.literal_id(row.get(key))
                    if oid:
                        self._object_scopes[oid].add(scope)
        for oid, scopes in self._object_scopes.items():
            for scope in scopes:
                self._object_aliases[oid].add(self._qualified_id(oid, scope))
        self.nodes=defaultdict(list);self.edges=[];self.properties=defaultdict(list)
        self._attribute_rows = None
        for row in resolver.inventory.get('report_metadata_nodes',[]):
            if row.get('status')=='confirmed':
                oid = self.object_id(row['object_id'], row)
                self.nodes[oid].append({**row, 'object_id': oid, 'original_object_id': row['object_id']})
        for row in resolver.inventory.get('report_metadata_edges', []):
            if row.get('status') == 'confirmed':
                self.edges.append({**row, 'object_id': self.object_id(row['object_id'], row),
                    'target_id': self.object_id(row['target_id'], row),
                    'original_object_id': row['object_id'], 'original_target_id': row['target_id']})
        for row in resolver.inventory.get('report_metadata_properties',[]):
            if row.get('status')=='confirmed':
                oid = self.object_id(row['object_id'], row)
                self.properties[(oid,row['key'])].append({**row, 'object_id': oid, 'original_object_id': row['object_id']})
        self.import_queries()
        from .solution_configuration import import_lasr_properties
        import_lasr_properties(self)
        self._index_graph()

    def _index_graph(self):
        """Index this imported capture graph without caching resolved values.

        Positions retain the original evidence order, including duplicate and
        self edges. Every index key is already capture-qualified; literal IDs
        still use the existing aggregate lookup only when explicitly requested.
        A new Metadata operation imports its own evidence and builds new indexes.
        """
        self._attribute_rows = defaultdict(list)
        self._type_ids = defaultdict(list)
        self._class_candidates = defaultdict(list)
        for oid, rows in self.nodes.items():
            types, classes = set(), set()
            for row in rows:
                types.add(row['type'])
                for key, value in row['attributes'].items():
                    self._attribute_rows[(oid, key)].append(row)
                    if key == 'ClassIdentifier' and value not in (None, ''):
                        classes.add(str(value).casefold())
            for typ in types:
                self._type_ids[typ].append(oid)
            for cls in classes:
                self._class_candidates[cls].append(oid)
        # Stable sorts preserve original node order when two distinct captures
        # have the same content-based presentation key.
        for ids in self._type_ids.values():
            ids.sort(key=self.presentation_key)
        self._forward_edges = defaultdict(list)
        self._reverse_edges = defaultdict(list)
        for position, row in enumerate(self.edges):
            self._forward_edges[(row['object_id'], row['association'])].append(position)
            self._reverse_edges[(row['target_id'], row['association'])].append(position)

    def _edge_rows(self, index, identities, association):
        positions = [position for identity in identities
                     for position in index.get((identity, association), ())]
        # Aggregate literal-ID lookup may span several capture buckets. Return
        # their evidence in original edge-list order, not capture-bucket order.
        return [self.edges[position] for position in sorted(positions)]

    @staticmethod
    def literal_id(value):
        match = re.search(r'([A-Za-z0-9]+\.[A-Za-z0-9]+)$', value or '')
        return match[1] if match else value

    def capture_scope(self, row):
        from .capture_scope import query_capture_scope
        return query_capture_scope(row, self.source_catalog)

    def _qualified_id(self, oid, scope):
        if len(self._object_scopes.get(oid, ())) <= 1:
            return oid
        if scope not in self._scope_tokens:
            self._scope_tokens[scope] = hashlib.sha256(json.dumps(scope, ensure_ascii=False).encode()).hexdigest()
        qualified = oid + '@capture:' + self._scope_tokens[scope]
        self._qualified_literals[qualified] = oid
        self._qualified_scopes[qualified] = scope
        return qualified

    def object_id(self, value, row):
        oid = self.literal_id(value)
        return self._qualified_id(oid, self.capture_scope(row)) if oid else oid

    def _ids_for(self, oid):
        # A caller may ask for all direct observations of a literal ID. Graph
        # iterators return qualified IDs, so their subsequent lookups stay in
        # one capture and never use this aggregate compatibility view.
        return self._object_aliases.get(oid) or {oid}

    def _conflicting_observations(self, oid, local, select, value):
        """Scoping cannot turn conflicting versions of a scalar into facts.

        A missing local scalar stays missing. When this capture does contain
        the scalar, contradictory observations of the same literal object ID
        remain an explicit conflict with all evidence, as before graph scoping.
        """
        literal = self._qualified_literals.get(oid)
        if not literal or not local:
            return local
        observed = [row for identity in sorted(self._object_aliases[literal], key=self.presentation_key) for row in select(identity)]
        distinct = {str(value(row)) for row in observed if value(row) not in (None, '')}
        return observed if len(distinct) > 1 else local

    def import_queries(self):
        """The portable query uses the same selected identities and edges."""
        ident = self.literal_id
        rows=self.r.inventory.get('metadata_rows',[])
        for row in rows:
            if row.get('status')!='confirmed':continue
            original = ident(row.get('uri')); oid=self.object_id(original,row);typ=row.get('query_type')
            if not oid or typ not in TYPES:continue
            attr=row.get('attribute');value=row.get('value')
            if (attr in ATTRIBUTES or typ=='IdentityGroup' and attr=='Desc') and row.get('record_status')=='ok' and str(row.get('return_code')) in {'0','0.0'}:
                self.nodes[oid].append({**row,'object_id':oid,'original_object_id':original,
                                        'type':typ,'attributes':{attr:value}})
            if row.get('association') in ASSOCIATIONS and row.get('target_uri'):
                self.edges.append({**row,'object_id':oid,'original_object_id':original,'object_type':typ,
                    'target_id':self.object_id(row['target_uri'],row),'original_target_id':ident(row['target_uri'])})
        for row in rows:
            attr=row.get('attribute') or '';oid=self.object_id(row.get('uri'),row)
            if (row.get('status')=='confirmed' and attr.startswith(('ReportProperty:','RepositoryPath:')) and row.get('record_status')=='ok'
                    and str(row.get('return_code')) in {'0','0.0'}):
                key=attr.split(':',1)[1];cls=(self.attr(oid,'ClassIdentifier').get('value') or '').casefold()
                if note_allowed(key,cls):
                    self.properties[(oid,key)].append({**row,'object_id':oid,'original_object_id':ident(row.get('uri')),
                                                       'key':key,'value':row.get('value')})
        self.import_property_queries(rows, ident)

    def import_property_queries(self, rows, ident):
        """Join technical Property defaults through their recorded owner edge.

        Query source groups include the package and CSV directory. A URI from
        another package/query host cannot supply a missing name or value. The
        reported query host is a query boundary, not the object's physical host.
        """
        owner_types = {'SoftwareComponent', 'ServerComponent', 'LogicalServer', 'ServiceComponent'}
        attributes, links = defaultdict(list), []
        self.query_property_issues = []
        def context(row):
            group = row.get('scope', {}).get('source_group')
            host = row.get('host')
            if not group or not host:
                return None
            return self.capture_scope(row)
        for row in rows:
            if row.get('status') != 'confirmed':
                continue
            scope = context(row)
            if not scope:
                continue
            if (row.get('query_type') in owner_types
                    and row.get('association') in {'Properties', 'CustomizedProperties'}
                    and row.get('uri') and row.get('target_uri')):
                links.append((scope, row))
            if (row.get('query_type') == 'Property' and row.get('record_status') == 'ok'
                    and str(row.get('return_code')) in {'0', '0.0'}
                    and row.get('attribute') in {'PropertyName', 'DefaultValue'}):
                attributes[(scope, ident(row.get('uri')), row['attribute'])].append(row)
        for scope, link in links:
            oid, target = self.object_id(link['uri'], link), ident(link['target_uri'])
            names = attributes[(scope, target, 'PropertyName')]
            keys = {row.get('value') for row in names if isinstance(row.get('value'), str)}
            if len(keys) != 1:
                if keys:
                    self.query_property_issues.append({'object_id': oid, 'property_object_id': target,
                        'reason': 'conflicting_property_names', 'sources': [r['source'] for r in [link, *names]]})
                continue
            key = next(iter(keys))
            if key not in PROPERTY_NAMES:
                continue
            for row in attributes[(scope, target, 'DefaultValue')]:
                value = row.get('value')
                if not isinstance(value, str) or not value or safe_value(value) != value:
                    continue
                normalized_key = key
                if key in {'Command', 'CmdLine'}:
                    # The collector deliberately exports a typed executable
                    # projection. Do not accept old/arbitrary command operands.
                    if projected_launch_script(row) is None:
                        continue
                    normalized_key = 'LaunchScript'
                related = [r['source'] for r in [link, *names] if r.get('source')]
                reference = {**row['source'], 'related_sources': related,
                             'derivation': 'Property DefaultValue joined through explicit owner and PropertyName in one query set.'}
                self.properties[(oid, normalized_key)].append({**row, 'object_id': oid,
                    'original_object_id': ident(link['uri']),
                    'key': normalized_key, 'value': value, 'source': reference, 'sources': related,
                    'property_object_id': target, 'property_association': link['association'],
                    'arguments_exported': False, 'evidence_class': 'configured_metadata'})

    def presentation_key(self, oid):
        """Order technical observations independently of archive storage paths.

        Capture IDs retain their complete isolation boundary. Only presentation
        uses the original package hash (or original-file content hashes), query
        group/host and capture time; generated source IDs and upload paths have
        no effect on row order.
        """
        literal = self._qualified_literals.get(oid, oid)
        scope = self._qualified_scopes.get(oid)
        if scope is None:
            return literal, ''
        identity, group, host, when = scope
        content = identity[2] if identity[0] == 'package' else sorted(self._scope_content[scope])
        return literal, json.dumps((identity[0], content, group, host, when), ensure_ascii=False)

    def ids(self,typ):
        return list(self._type_ids.get(typ, ()))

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
        # Property imports query attributes before the graph is complete.
        select = (lambda identity: self._attribute_rows.get((identity, key), ())) if self._attribute_rows is not None else (
            lambda identity: [r for r in self.nodes.get(identity,[]) if key in r['attributes']])
        rows=[r for identity in sorted(self._ids_for(oid), key=self.presentation_key) for r in select(identity)]
        rows = self._conflicting_observations(oid, rows, select, lambda row: row['attributes'][key])
        return self.record(rows,[r['attributes'][key] for r in rows],'Explicit Metadata attribute '+key)

    def prop(self,oid,key):
        rows=[]
        select = lambda identity: self.properties.get((identity,key), [])
        local = [r for identity in sorted(self._ids_for(oid), key=self.presentation_key) for r in select(identity)]
        for row in self._conflicting_observations(oid, local, select, lambda row: row['value']):
            source=dict(row.get('source') or {})
            source.update(object_id=row.get('original_object_id',oid),property=key)
            if row.get('property_line') is not None:source['property_line']=row['property_line']
            if row.get('record_source'):source['record_source']=row['record_source']
            rows.append({**row,'source':source})
        return self.record(rows,[r['value'] for r in rows],'Explicit Metadata property '+key)

    def targets(self,oid,association):
        identities = self._ids_for(oid)
        return sorted({r['target_id'] for r in self._edge_rows(self._forward_edges, identities, association)}, key=self.presentation_key)

    def refs(self,oid,association,target=None):
        identities = self._ids_for(oid)
        targets = self._ids_for(target) if target is not None else None
        return [r for r in self._edge_rows(self._forward_edges, identities, association)
                if targets is None or r['target_id'] in targets]

    def sources(self,oid):
        return [row for identity in sorted(self._ids_for(oid), key=self.presentation_key) for row in self.nodes.get(identity,[])]

    def owners(self,oid,association):
        identities = self._ids_for(oid)
        return sorted({r['object_id'] for r in self._edge_rows(self._reverse_edges, identities, association)}, key=self.presentation_key)

    def class_ids(self,cls):
        cls = cls.casefold()
        # Empty classification historically includes absent, unsafe and
        # conflicting attributes; it must continue through the full policy.
        candidates = self._class_candidates.get(cls, ()) if cls else self.nodes
        return sorted((oid for oid in candidates if (self.attr(oid,'ClassIdentifier').get('value') or '').casefold()==cls), key=self.presentation_key)

"""Revise 4.1.7 onwards using the original template and explicit source cells."""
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
from .engagement import missing
from .remaining_data import RemainingData
from .template import load_contract

MISSING='To be confirmed'
HEADINGS={'ports':'SAS Product port assignments (','webapps':'SAS Applications by Web Application Server (',
 'custom':'Custom Configuration (','services':'Service Definitions (','libraries':'SAS Libraries Assigned in Metadata',
 'identities':'User IDs assigned to SAS Products','groups':'Groups Created','va':'SAS Solution Configuration Information',
 'balancing':'Load Balancing','urls':'SAS Product URLs','backup':'Backing up SAS 9.4 content','support':'Additional Support'}
FIELD_NAMES={
 'ports':{'product':'ports.item.product','port':'ports.item.port_number'},
 'webapps':{'server':'web_applications.item.web_application_server','product':'web_applications.item.product'},
 'custom':{'type':'custom_configuration.item.type','directory':'custom_configuration.item.directory',
           'filename':'custom_configuration.item.filename','change':'custom_configuration.item.change_text','reason':'custom_configuration.item.reason'},
 'services':{'type':'services.item.service_type','script':'services.item.script_location','operands':'services.item.operands',
             'run_as':'services.item.run_as','depends_on':'services.item.depends_on'},
 'libraries':{'name':'libraries[].name','engine':'libraries[].engine','location':'libraries[].location_or_connection'},
 'identities':{'usage':'identities[].sas_usage','user':'identities[].user_id'},
 'groups':{'name':'groups[].name','purpose':'groups[].purpose'},
 'balancing':{'host':'load_balancing[].host','spawner':'load_balancing[].spawner','server':'load_balancing[].server_type',
              'name':'load_balancing[].server_name','machine':'load_balancing[].machine'},
 'urls':{'product':'product_urls[].product','url':'product_urls[].url'},
 'backup':['backup.common_vault_location','backup.retention_days','backup.tool_version'],
 'va':['visual_analytics.monitor_host','visual_analytics.root_host','visual_analytics.worker_hosts[].name',
       'visual_analytics.data_server_type','visual_analytics.path','visual_analytics.protocol',
       'visual_analytics.product_repository','visual_analytics.services_version','visual_analytics.data_builder_version']}


def mapped_record(model,key,index,column,record,host=None,row_identity=None,previous_identity=None):
    field=FIELD_NAMES[key][column]
    if host:field='servers['+host+'].'+field
    legacy_key=field+('@row:'+str(index) if catalog()['sections'][key]['columns'] else '')
    from .report import scoped_answer_key
    answer_key=(field+'@row:'+record['manual_row_id'] if record.get('manual_row_id') else
                scoped_answer_key(field,row_identity) if row_identity is not None else legacy_key)
    aliases=(legacy_key,)
    if previous_identity is not None and not record.get('manual_row_id'):
        aliases=(scoped_answer_key(field,previous_identity),legacy_key)
    record=model.r.manual_record(answer_key,record,field=field,aliases=aliases)
    if key=='services' and column=='type':
        from .product_names import normalize_service_record
        record=normalize_service_record(record)
    return {'field':field,'answer_key':answer_key,**record}


def catalog():
    data=json.loads(Path(__file__).with_name('assets').joinpath('remaining-sections-standard.json').read_text())
    if data['source_template_sha256']!=load_contract()['source_template_sha256']:
        raise ValueError('Remaining-section template identity changed.')
    return data


def fill_cell(cell,record,*,missing_text=MISSING,clear_highlight=False):
    from .report import NS
    paragraphs=cell.findall('w:p',NS)
    for p in paragraphs[1:]:cell.remove(p)
    p=paragraphs[0];value=str(record.get('display_value',record.get('value')) or missing_text)
    if clear_highlight:
        for mark in p.findall('.//w:highlight',NS):mark.getparent().remove(mark)
    replacement=value if record.get('verbatim_source_text') else value.replace('{{','{ {').replace('}}','} }')
    replace_range(p,0,len(text_of(p)),replacement)
    if not record.get('value') or record.get('highlight') or record.get('status') in {'inferred','conflict'}:
        # The whole dynamic cell requires review. Mark its runs directly:
        # text_of omits line breaks, so phrase matching loses multiline cells.
        for run in p.findall('.//w:r',NS):
            if not text_of(run):continue
            props=run.find('w:rPr',NS)
            if props is None:
                props=etree.Element('{'+NS['w']+'}rPr');run.insert(0,props)
            mark=props.find('w:highlight',NS)
            if mark is None:mark=etree.SubElement(props,'{'+NS['w']+'}highlight')
            mark.set('{'+NS['w']+'}val','yellow')


def custom_column_widths(table, content=None):
    """User-approved 4.1.9 proportions; retain total width and existing styles."""
    from .report import NS
    paragraphs = content if content is not None else table
    long_change = any(len(text_of(cell))>90 for cell in paragraphs.xpath('./w:tr/w:tc[4]',namespaces=NS))
    percentages=(16,25,15,32,12) if long_change else (16,30,16,25,13)
    columns=table.findall('w:tblGrid/w:gridCol',NS)
    if len(columns)!=5:raise ValueError('Custom configuration must retain its five columns.')
    total=sum(int(c.get('{'+NS['w']+'}w')) for c in columns)
    widths=[total*p//100 for p in percentages[:-1]]
    widths.append(total-sum(widths))
    for column,width in zip(columns,widths):column.set('{'+NS['w']+'}w',str(width))
    for row in table.findall('w:tr',NS):
        for cell,percentage in zip(row.findall('w:tc',NS),percentages):
            width=cell.find('w:tcPr/w:tcW',NS)
            width.set('{'+NS['w']+'}type','pct');width.set('{'+NS['w']+'}w',str(percentage*50))
    return {'column_percentages':dict(zip(('type','directory','filename','change','reason'),percentages)),
            'total_width_twips':total,'basis':'User requested more File Directory space; other table and text styles preserved.'}


def service_column_widths(table, content=None):
    """Widen service/dependency labels without changing overall table geometry."""
    from .report import NS
    paragraphs = content if content is not None else table
    longest = max((len(text_of(c)) for c in paragraphs.xpath('./w:tr/w:tc[4]',namespaces=NS)),default=0)
    user = max(11,min(19,longest+3))
    percentages=(21,43-user,15,user,21)
    columns=table.findall('w:tblGrid/w:gridCol',NS)
    if len(columns)!=5:raise ValueError('Service table must retain its five columns.')
    total=sum(int(c.get('{'+NS['w']+'}w')) for c in columns)
    widths=[total*p//100 for p in percentages[:-1]]
    widths.append(total-sum(widths))
    for column,width in zip(columns,widths):column.set('{'+NS['w']+'}w',str(width))
    for row in table.findall('w:tr',NS):
        for cell,percentage in zip(row.findall('w:tc',NS),percentages):
            width=cell.find('w:tcPr/w:tcW',NS)
            width.set('{'+NS['w']+'}type','pct');width.set('{'+NS['w']+'}w',str(percentage*50))
    return {'column_percentages':dict(zip(('type','script','operands','run_as','depends_on'),percentages)),
            'total_width_twips':total,'basis':'Owner requested improved service-table readability; total width, styles, margins and static text retained.'}


def library_column_widths(table):
    """Owner-approved readable library label with unchanged table style/width."""
    from .report import NS
    percentages=(32,14,54)
    columns=table.findall('w:tblGrid/w:gridCol',NS)
    if len(columns)!=3:raise ValueError('Library table must retain its three columns.')
    total=sum(int(c.get('{'+NS['w']+'}w')) for c in columns)
    widths=[total*p//100 for p in percentages[:-1]];widths.append(total-sum(widths))
    for column,width in zip(columns,widths):column.set('{'+NS['w']+'}w',str(width))
    for row in table.findall('w:tr',NS):
        for cell,percentage in zip(row.findall('w:tc',NS),percentages):
            width=cell.find('w:tcPr/w:tcW',NS)
            width.set('{'+NS['w']+'}type','pct');width.set('{'+NS['w']+'}w',str(percentage*50))
    header=table.findall('w:tr',NS)[0].findall('w:tc',NS)[0]
    fill_cell(header,{'value':'SAS Library','status':'confirmed','highlight':False})
    return {'column_percentages':dict(zip(('name','engine','location'),percentages)),
            'total_width_twips':total,'basis':'Owner requested wider library labels and the SAS Library header; table style and structure retained.'}


def service_display(records):
    """Project names only, after binding answers to the original row identity."""
    from .product_names import normalize_service_record
    label, _, _, account, dependencies = records
    # Keep the captured service identity in ``value`` and answer keys, while
    # presenting Web Application Server instances in the approved report form.
    # SAS names the configured directory ``SASServerN_M``.  The report shows
    # the instance family and number, without the internal underscore suffix.
    import re
    # ``normalize_service_record`` may already have projected a catalogue
    # alias into display_value.  Instance identity is retained in value and
    # must be used for this more specific presentation rule.
    service_value = label.get('value')
    match = re.fullmatch(r'SAS Web Application Server: (SASServer\d+)_1', str(service_value or ''))
    if match:
        label['display_value'] = 'SAS Web Application Server ' + match.group(1)
    else:
        match = re.fullmatch(r'SAS Web Application Server: (SASServer\d+_\d+)', str(service_value or ''))
        if match:
            label['display_value'] = 'SAS Web Application Server ' + match.group(1)
    if account.get('mapping_basis') == 'script_account_declaration':
        account['display_value'] = (account.get('value') or '').removesuffix(' (script SERVERUSER)')
    names = dependencies.get('display_value', dependencies.get('value')) or ''
    if dependencies.get('mapping_basis') == 'sas94_documented_dependencies':
        names = '\n'.join(dependencies['ordering_targets'] + dependencies['remote_prerequisites'])
    if dependencies.get('after_units') is not None and 'display_value' not in dependencies:
        names = ''
    if label.get('value') == 'LSF' or names in ('Not established', 'None listed by SAS'):
        names = ''
    visible = []
    for name in names.splitlines():
        if name.startswith(('After:', 'Requires:', 'Wants:', 'Start Cache Locator first')):
            continue
        name = name.removeprefix('SAS prerequisite: ').removeprefix('For full functionality: ')
        visible.append(normalize_service_record({'value':name}).get('display_value', name))
    dependencies['display_value'] = '\n'.join(dict.fromkeys(visible))


def service_pagination(table):
    """Repeat the header and keep each compact service row together.

    Construct ordered row properties directly; do not rewrite or repair the
    template, change its geometry, or impose fixed row heights.
    """
    from .report import NS
    w='{'+NS['w']+'}'
    order='cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc hidden ins del trPrChange'.split()
    ranks={w+name:index for index,name in enumerate(order)}
    for index,row in enumerate(table.findall('w:tr',NS)):
        props=row.find('w:trPr',NS)
        if props is None:
            props=etree.Element(w+'trPr');row.insert(0,props)
        if index and (len(text_of(row))>=1200 or len(row.findall('.//w:br',NS))>=15):
            for flag in props.findall(w+'cantSplit'):
                props.remove(flag)
            continue
        for name in ('cantSplit','tblHeader') if index==0 else ('cantSplit',):
            node=props.find(w+name)
            if node is None:
                node=etree.Element(w+name)
                position=next((i for i,child in enumerate(props)
                               if ranks.get(child.tag,len(ranks))>ranks[node.tag]),len(props))
                props.insert(position,node)
            # CT_OnOffOnly uses "on"/"off", unlike CT_OnOff's broader
            # boolean lexical space. Omitted val is the schema default on.
            node.attrib.pop(w+'val',None)


def section_applicable(key, model, host, rows):
    # Explicit edits keep the original section available, even without automatic evidence.
    prefix = 'servers['+host+'].web_applications.' if host else 'visual_analytics.'
    if any(answer.startswith(prefix) for answer in model.r.manual):
        return True
    if key == 'webapps':
        return bool(rows)
    return bool(model.m.class_ids('sasiola') or model.m.class_ids('bihpgrdc')
                or any(r.get('value') or r.get('status')=='conflict' for r in rows[:7]))


def render(key,model,host=None):
    from .report import NS
    spec=catalog()['sections'][key]
    nodes=[etree.fromstring(n.encode()) for n in spec['nodes']]
    mapping={'section':key,'host':host,'cells':[],'static_text_source':'Original reference template',
             'source_template_sha256':catalog()['source_template_sha256']}
    if key=='support':
        from .document_history import explicit_record
        phrase='Technical support is included with this SAS software license.'
        entitlement=explicit_record(model.r,'support.entitlement_confirmed')
        # Owner-approved standard wording. It is presentation text, not a
        # missing environment field or an automatic contract-validation claim.
        mapping['cells'].append({'field':'support.entitlement_statement','value':phrase,
            'status':'standard','method':'template_standard','highlight':False,
            'sources':[{'type':'template_standard','sha256':catalog()['source_template_sha256'],
                'description':'Original reference template; standard wording approved by the report owner.',
                'locator':'word/document.xml: Additional Support / SAS Technical Support / introductory paragraph'}],
            'recorded_entitlement':entitlement,'contract_validation_performed':False,
            'reason':'Preserve the original sentence without highlighting by default in every report.'})
        site=model.support_sites()
        for node in nodes:
            for p in node.findall('.//w:p',NS):
                if '{{support.sites}}' in text_of(p):
                    text=text_of(p);start=text.index('{{support.sites}}')
                    value=str(site.get('value') or MISSING)
                    replace_range(p,start,start+len('{{support.sites}}'),value)
                    site = dict(site, rendered_character_ranges=[[start, start+len(value.replace('\n',''))]])
                    if not site.get('value') or site.get('highlight'):highlight_phrases(p,value)
        mapping['cells'].append({'field':'support.sites[].number',**site})
        pending=int(not site.get('value') or bool(site.get('highlight')))
        mapping.update(status='partial' if pending else 'recorded',pending_cells=pending,
                       statuses=dict(Counter(c['status'] for c in mapping['cells'])))
        return nodes,mapping
    rows=getattr(model,key)(host) if key in {'ports','webapps','custom','services'} else getattr(model,key)()
    if key=='services':
        incomplete=(not rows or any(not any(cell.get('value') not in (None,'') for cell in row.values())
                                    for row in rows)
                    or any(issue.get('kind')=='incomplete_startup_coverage' and issue.get('host')==host
                           for issue in model.issues))
        mapping['inventory_coverage']={
            'field':('servers['+host+'].' if host else '')+'services.inventory_coverage',
            'value':'',
            'status':'inferred' if incomplete else 'confirmed','highlight':False,
            'coverage_status':'partial' if incomplete else 'recorded',
            'method':'rule_based_coverage','sources':[],'fact_ids':[],'editable':False,'review_prompt':False,
            'reason':'Startup membership coverage is assessed separately from individual service fields.'}
        mapping['omitted_empty_rows']=0
    if spec['columns'] is not None:
        from .web_editing import appended_rows
        extra=appended_rows(model.r,key,host)
        if extra:
            prefixes=[('servers['+host+'].' if host else '')+field+'@row:' for field in FIELD_NAMES[key].values()]
            has_existing_answers=any(any(answer.startswith(prefix) for prefix in prefixes) and '@row:manual-' not in answer
                                     for answer in model.r.manual)
            if not has_existing_answers:
                rows=[row for row in rows if any(record.get('value') not in (None,'') or record.get('sources') or record.get('fact_ids')
                                                for record in row.values())]
        rows=[*rows,*[row['cells'] for row in extra]]
    if key in {'webapps','va'}:
        if not section_applicable(key, model, host, rows):
            mapping.update(status='not_applicable',pending_cells=0,statuses={})
            return [],mapping
    if key=='urls':
        from .url_audience import select_web_interfaces
        rows,mapping['url_selection']=select_web_interfaces(rows)
    if key in {'webapps','libraries','balancing','urls'}:
        columns=FIELD_NAMES[key]
        def publishable(row):
            return all(
                isinstance(row.get(column), dict)
                and row[column].get('status') in model.scope.accepted
                and row[column].get('value') not in (None, '', [])
                and MISSING not in str(row[column].get('value'))
                for column in columns
            )
        rows=[row for row in rows if publishable(row)]
        if not rows:
            mapping.update(status='not_applicable',pending_cells=0,statuses={})
            return [],mapping
    table=next(n for n in nodes if n.tag.endswith('tbl'))
    if key=='libraries':mapping['layout']=library_column_widths(table)
    if spec['columns'] is None:
        cells=[r.findall('w:tc',NS)[1] for r in table.findall('w:tr',NS)[1:]]
        if len(rows)!=len(cells):raise ValueError('Static template fields do not match the mapping.')
        for index,(cell,record) in enumerate(zip(cells,rows)):
            record=mapped_record(model,key,index,index,record,host)
            fill_cell(cell,record);mapping['cells'].append(record)
        if key == 'backup':
            from .deployment_backup import displayed_vaults, vault_narrative
            local_rows = rows[0].get('local_vaults', [])
            displayed = list(displayed_vaults(model, local_rows))
            marker = re.compile(r'SAS-configuration-directory/Lev[0-9]+/Backup/Vault')
            (paragraph, match), = [(node, m) for node in nodes if node.tag.endswith('}p')
                                   for m in marker.finditer(text_of(node))]
            start, end = match.span()
            narrative = vault_narrative(model, displayed)
            value = narrative.get('value') or MISSING
            replace_range(paragraph, start, end, value)
            if narrative.get('highlight'):
                highlight_phrases(paragraph, value)
            mapping['vault_narrative'] = dict(narrative, field='backup.local_vault',
                rendered=value, rendered_character_ranges=[[start, start + len(value)]],
                paragraph_index=nodes.index(paragraph))
            for offset, (owner, vault) in enumerate(displayed):
                label = 'Local Vault Location (configured)'
                if owner:
                    label += ' — ' + owner
                prototype = table.findall('w:tr', NS)[1]
                extra = deepcopy(prototype)
                first, second = extra.findall('w:tc', NS)
                fill_cell(first, {'value':label}, clear_highlight=True)
                if owner == MISSING:
                    highlight_phrases(first.find('w:p', NS), MISSING)
                field = 'backup.local_vault'
                if 'local_configurations' not in vault:
                    field += '[' + vault['host'] + '|' + vault['configuration_file'] + ']'
                record = {'field':field, 'answer_key':field, **vault}
                fill_cell(second, record, clear_highlight=True)
                table.insert(table.index(prototype) + 1 + offset, extra)
                mapping['cells'].insert(1 + offset, record)
    else:
        columns=spec['columns'];prototype=table.findall('w:tr',NS)[1];table.remove(prototype)
        for index,row in enumerate(rows):
            clone=deepcopy(prototype)
            def identity(items):
                return {column:{'value':value.get('value'),'fact_ids':sorted(value.get('fact_ids',[])),
                                'sources':value.get('sources',[])} for column,value in items.items()}
            current=identity(row)
            previous=None
            if key in {'services','urls'}:
                old={k:v.get('previous_identity',v.get('internal_endpoint',v)) for k,v in row.items()}
                if any(old[k] is not row[k] for k in old):
                    previous=identity(old)
            records=[mapped_record(model,key,index,column,row[column],host,row_identity=current,
                                   previous_identity=previous) for column in columns]
            if key=='custom':
                from .custom_configuration import technical_purpose
                technical_purpose(records, model, host)
            if key=='services':
                service_display(records)
            if key=='services' and not any(str(record.get('display_value',record.get('value')) or '').strip()
                                           for record in records):
                if any(record.get('manual_row_id') for record in records):
                    # An explicit operator-added row remains available for
                    # completion. One standard missing marker distinguishes it
                    # from an invisible automatic coverage placeholder.
                    records[0]['display_value']=MISSING
                    records[0]['highlight']=True
                else:
                    # Keep the model's coverage assessment, but never render an
                    # invisible row. Resolve legacy/manual keys before this filter.
                    mapping['omitted_empty_rows']+=1
                    continue
            for record,cell in zip(records,clone.findall('w:tc',NS)):
                if key=='services':
                    record['display_value']=str(record.get('display_value',record.get('value')) or '')
                    fill_cell(cell,record,missing_text='',clear_highlight=True)
                elif key=='balancing' and record.get('status')=='not_applicable':
                    fill_cell(cell,record,missing_text='',clear_highlight=True)
                else:fill_cell(cell,record)
                mapping['cells'].append(record)
            table.append(clone)
    if key=='custom':
        mapping['layout']=custom_column_widths(table)
    if key=='services':
        mapping['layout']=service_column_widths(table)
        service_pagination(table)
        mapping['layout'].update(repeat_header=True,keep_rows_together=all(r.find('w:trPr/w:cantSplit',NS) is not None for r in table.findall('w:tr',NS)))
        # The approved template already has a spacer directly before the table.
        # Reuse it, preserving node counts, styles and field/table coordinates.
        paragraph=nodes[nodes.index(table)-1]
        if paragraph.tag!='{'+NS['w']+'}p' or text_of(paragraph).strip():
            raise ValueError('Service coverage paragraph differs from the approved template.')
    statuses=Counter(c['status'] for c in mapping['cells'])
    pending=sum(not c.get('value') or bool(c.get('highlight')) for c in mapping['cells'])
    mapping.update(status='partial' if pending else 'recorded',pending_cells=pending,statuses=dict(statuses))
    if key=='services' and mapping['inventory_coverage']['coverage_status']=='partial':
        mapping['status']='partial'
    if key=='groups':
        group_issues=[issue for issue in model.issues if issue.get('section')=='groups']
        mapping['group_scope']='operating_system'
        mapping['membership_coverage']='partial' if group_issues else 'recorded'
        if group_issues:mapping['status']='partial'
    return nodes,mapping


def revise_remaining(bundle,base_docx,output_docx,*,manual_answers=None,sections=None):
    from .report import Resolver,NS
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']:raise ValueError('Invalid evidence collection.')
    selected=set(HEADINGS if sections is None else sections)
    if not selected or selected-set(HEADINGS):raise ValueError('Unknown or empty section selection.')
    output=Path(output_docx)
    if output.exists():raise FileExistsError(output)
    with ZipFile(base_docx) as z:parts={n:z.read(n) for n in z.namelist()}
    for name,digest in load_contract()['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest()!=digest:raise ValueError('Original format resource differs: '+name)
    before=parts['word/document.xml'];body=list(etree.fromstring(before).find('w:body',NS));spans=body_child_spans(before)
    start=next(i for i,n in enumerate(body) if text_of(n).strip()=='Configuration Details')
    model=RemainingData(Resolver(bundle,manual_answers or {}));patches=[];mappings=[]
    hosts=model.r.hosts or [{'hostname':'unidentified'}]
    # Per-host sections retain their existing, reviewed host heading identity.
    for key in ('ports','webapps','custom','services'):
        if key not in selected:continue
        starts=[i for i in range(start+1,len(body)) if text_of(body[i]).startswith(HEADINGS[key])
                or key=='services' and text_of(body[i]).startswith('Service Created (')]
        if len(starts)!=len(hosts):raise ValueError('Host section count mismatch: '+key)
        hosts = model.r.chapter_hosts([text_of(body[i]) for i in starts])
        for i,h in zip(starts,hosts):
            host=h.get('hostname') or h.get('fqdn')
            from .installation_distribution import DistributionData
            display=DistributionData(model.r).hostname(host).get('value')
            if not any(v and '('+v+'):' in text_of(body[i]) for v in (host,h.get('fqdn'),display)):
                raise ValueError('Section host identity differs: '+key)
            # Stop after the existing table, retaining page breaks between sections.
            if key=='webapps' and text_of(body[i+1]).startswith('No Web Application Server configuration'):
                end=i+2
            else:
                end=next(j for j in range(i+1,len(body)) if body[j].tag.endswith('tbl'))+1
            nodes,mapping=render(key,model,host);patches.append((i+1,end,nodes));mappings.append(mapping)
            if key == 'webapps' and not nodes:
                # Remove the complete unsupported subsection, including its
                # heading and notice, before the next approved subsection.
                next_heading = next((j for j in range(i + 1, len(body))
                                     if text_of(body[j]).startswith('Custom Configuration')
                                     or text_of(body[j]).startswith('Service Created (')
                                     or text_of(body[j]).startswith('Service Definitions')), end)
                patches[-1] = (i, next_heading, [])
            if key=='services':
                heading=deepcopy(body[i]);text=text_of(heading)
                for p in [heading]:replace_range(p,0,len(text),'Service Created '+text[text.index('('):])
                patches.append((i,i+1,[heading]))
    for key in ('libraries','identities','groups','va','balancing','urls','backup','support'):
        if key not in selected:continue
        i=next((i for i in range(start+1,len(body)) if text_of(body[i]).strip()==HEADINGS[key]),None)
        if i is None and key=='va':
            nodes,mapping=render(key,model)
            if nodes:
                raise ValueError('New solution evidence requires rebuilding the numbered document.')
            mappings.append(mapping)
            continue
        if i is None:
            raise ValueError('Expected section heading is absent.')
        if key=='backup':
            end=next(j for j in range(i+1,len(body)) if text_of(body[j]).strip()=='Additional Support')
            # Preserve the current blank/section-break nodes following the prose.
            while end>i+1 and not text_of(body[end-1]).strip():end-=1
        elif key=='va' and text_of(body[i+1]).startswith('No applicable solution-specific'):
            end=i+2
        elif key=='support':
            end=next(j+1 for j in range(i+1,len(body)) if text_of(body[j]).startswith('SAS offers public courses'))
        else:end=next(j for j in range(i+1,len(body)) if body[j].tag.endswith('tbl'))+1
        nodes,mapping=render(key,model);patches.append((i if key=='va' and not nodes else i+1,end,nodes));mappings.append(mapping)
    patches.sort(key=lambda p:p[0])
    # Optional evidence-free sections can occupy adjacent template ranges.
    # Coalesce those removals instead of allowing stale placeholder blocks to
    # survive or treating their shared boundary as a structural error.
    merged=[]
    for patch in patches:
        if merged and merged[-1][1] > patch[0] and (not merged[-1][2] or not patch[2]):
            previous=merged.pop()
            replacement = previous[2] if previous[2] else patch[2]
            merged.append((previous[0], max(previous[1], patch[1]), replacement))
        else:
            merged.append(patch)
    patches=merged
    if any(b>c for (_,b,_),(c,_,_) in zip(patches,patches[1:])):raise ValueError('Overlapping section revisions.')
    after=before
    for a,b,nodes in reversed(patches):
        after=after[:spans[a][0]]+b''.join(etree.tostring(n,encoding='UTF-8') for n in nodes)+after[spans[b-1][1]:]
    etree.fromstring(after);newspans=body_child_spans(after)
    excluded={i for a,b,_ in patches for i in range(a,b)};newexcluded=set();shift=0
    for a,b,nodes in patches:
        newexcluded.update(range(a+shift,a+shift+len(nodes)));shift+=len(nodes)-(b-a)
    if [before[a:b] for i,(a,b) in enumerate(spans) if i not in excluded] != [after[a:b] for i,(a,b) in enumerate(newspans) if i not in newexcluded]:
        raise ValueError('Content outside remaining sections changed.')
    parts['word/document.xml']=after;output.parent.mkdir(parents=True,exist_ok=True)
    from .word_integrity import write_docx
    write_docx(parts, output)
    return {'document':str(output.resolve()),'sections':mappings,'issues':model.issues,
        'validation':{'status':'passed','other_body_xml_byte_identical':True,'other_zip_members_byte_identical':True,
            'base_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
            'source_template_sha256':catalog()['source_template_sha256'],'replaced_body_ranges':[[a,b] for a,b,_ in patches],
            'operational_validation_performed':False}}


def mapping_markdown(review):
    def cell(v):return str(v or '').replace('|','\\|').replace('\n','<br>')
    lines=['# Remaining report sections — mapping and gaps','',
        'Values use collected evidence or explicit owner declarations. Cross-environment technical references require recorded owner authorization; their paths and topology are not copied. Original template text is presentation, not installation evidence.',
        'Yellow cells need evidence or review. Recorded configuration does not prove live service operation.','']
    for s in review['sections']:
        lines += ['## '+s['section']+(' — '+s['host'] if s.get('host') else ''),'',
                  '| Field | Value | Status | Source / remaining requirement |','|---|---|---|---|']
        for c in s['cells']:
            refs=[str(r.get('path',r.get('description','')))+' — '+str(r.get('locator',''))+' — line '+str(r.get('line',''))
                  +' — property '+str(r.get('property',''))+' — property line '+str(r.get('property_line',''))
                  +' — SHA-256 '+str(r.get('sha256','')) for r in c.get('sources',[])]
            lines.append('| '+' | '.join(map(cell,[c['field'],c.get('value') or MISSING,c['status'],
                '<br>'.join(refs) if refs and not c.get('highlight') else '<br>'.join(refs+[c.get('reason','Further evidence needed.')])]))+' |')
        lines.append('')
    return '\n'.join(lines)

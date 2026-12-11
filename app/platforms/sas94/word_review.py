"""Conservative SAS94 Word repair and presentation review on the workstation.

No customer files or macros are executed. Values change only under explicit
review options; correct technical paragraphs and table contents are preserved.
"""
from collections import Counter
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import hashlib
import re
from zipfile import ZipFile

from lxml import etree
from app.documents.text_ranges import text_of, replace_range
from .toc import entries, label_nodes, refresh_labels

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
NS = {'w': W[1:-1], 'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
ORDERS = {
    'style': 'name aliases basedOn next link autoRedefine hidden uiPriority semiHidden unhideWhenUsed qFormat locked personal personalCompose personalReply rsid pPr rPr tblPr trPr tcPr tblStylePr',
    'rPr': 'rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs em lang eastAsianLayout specVanish oMath rPrChange',
    'pPr': 'pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange',
    'tblPr': 'tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription tblPrChange',
    'trPr': 'cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc hidden ins del trPrChange',
    'tcPr': 'cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark headers cellIns cellDel cellMerge tcPrChange',
}


def props(parent, name):
    found = parent.find(W+name)
    if found is None:
        found = etree.Element(W+name)
        parent.insert(0, found)
    return found


def setprop(parent, name, **attributes):
    node = parent.find(W+name)
    if node is None: node = etree.SubElement(parent, W+name)
    node.attrib.clear()
    node.attrib.update({W+k: str(v) for k, v in attributes.items()})
    return node


def remove(parent, *names):
    for name in names:
        for node in list(parent.findall(W+name)): parent.remove(node)


def canonical_properties(root):
    changed = 0
    for tag, sequence in ORDERS.items():
        order = {W+n: i for i,n in enumerate(sequence.split())}
        for node in root.iter(W+tag):
            old = list(node)
            new = sorted(old, key=lambda n: order.get(n.tag, len(order)))
            if new != old:
                node[:] = new; changed += 1
    return changed


def inspect_fields(parts):
    result = {'fields': [], 'errors': [], 'external_relationships': []}
    for name, data in parts.items():
        if name.endswith('.rels'):
            for rel in etree.fromstring(data):
                if rel.get('TargetMode') == 'External':
                    result['external_relationships'].append({'part':name,'id':rel.get('Id'),
                        'type':rel.get('Type').rsplit('/',1)[-1],'target':rel.get('Target')})
        if not re.fullmatch(r'word/(?:document|header\d+|footer\d+)\.xml',name): continue
        stack = []
        for node in etree.fromstring(data).iter():
            if node.tag == W+'fldChar':
                kind = node.get(W+'fldCharType')
                if kind == 'begin': stack.append('')
                elif kind == 'separate' and not stack: result['errors'].append(name+': orphan separate')
                elif kind == 'end':
                    if stack: result['fields'].append({'part':name,'instruction':stack.pop().strip()})
                    else: result['errors'].append(name+': orphan end')
            elif node.tag == W+'instrText':
                if stack: stack[-1] += node.text or ''
                else: result['errors'].append(name+': orphan instruction')
            elif node.tag == W+'fldSimple':
                result['fields'].append({'part':name,'instruction':node.get(W+'instr','').strip()})
        if stack: result['errors'].append(name+': unclosed field')
    return result


def review_styles(styles):
    # A review must not redesign the manufacturer's typography to fit fewer
    # pages. Restore the controlled template definitions, including inheritance.
    from .template import DEFAULT_TEMPLATE
    with ZipFile(DEFAULT_TEMPLATE) as archive:
        reference = etree.fromstring(archive.read('word/styles.xml'))
    styles[:] = [deepcopy(node) for node in reference]
    styles.attrib.clear()
    styles.attrib.update(reference.attrib)


def format_toc(root):
    for paragraph,link,_ in entries(root):
        pp=props(paragraph,'pPr')
        for node in list(pp):
            if node.tag != W+'pStyle': pp.remove(node)
        begin=next((r for r in link if r.find('w:fldChar[@w:fldCharType="begin"]',NS) is not None),None)
        if begin is None: raise ValueError('TOC entry lacks a page field')
        # Keep Word's number/title separator, character formatting and page
        # tab. The old routine removed every tab, losing numbered TOC layout.
        prior=list(link)[:link.index(begin)]
        meaningful=[n for r in prior for n in r if n.tag in {W+'t',W+'tab'}
                    and (n.tag==W+'tab' or n.text)]
        if not meaningful or meaningful[-1].tag!=W+'tab':
            tabrun=etree.Element(W+'r');etree.SubElement(tabrun,W+'tab')
            link.insert(link.index(begin),tabrun)
    for instr in root.findall('.//w:instrText',NS):
        if re.match(r'\s*TOC\b',instr.text or ''): instr.text=' TOC \\o "1-4" \\h \\z \\u '
    # The outer TOC field used an otherwise empty BodyText paragraph for its
    # closing marker. That invisible line can overflow onto a blank page before
    # a page-breaking Heading1. Keep the field, close it in the final TOC entry.
    stack=[]
    last=next(reversed(list(entries(root))))[0]
    for node in list(root.iter()):
        if node.tag==W+'fldChar':
            kind=node.get(W+'fldCharType')
            if kind=='begin':stack.append('')
            elif kind=='end' and stack:
                instruction=stack.pop()
                if re.match(r'\s*TOC\b',instruction):
                    run=node.getparent();p=run.getparent()
                    if p.tag==W+'p' and not text_of(p).strip() and p is not last:
                        p.remove(run);last.append(run)
        elif node.tag==W+'instrText' and stack:stack[-1]+=node.text or ''


def structural_repair(root, settings):
    changes=[]
    # A DBSECTION bookmark opens at the section heading and ends at its boundary.
    # Never pair orphan IDs by position or assume they refer to each other.
    starts={m.get(W+'id'):m for m in root.findall('.//w:bookmarkStart',NS)}
    ends={m.get(W+'id'):m for m in root.findall('.//w:bookmarkEnd',NS)}
    for id in starts.keys()-ends.keys():
        mark=starts[id];name=mark.get(W+'name','')
        if not name.startswith('DBSECTION_'): raise ValueError('Unmatched non-section bookmark '+name)
        heading=mark.getparent();level=heading.find('w:pPr/w:pStyle',NS)
        if level is None: raise ValueError('No section heading for '+name)
        parent=heading.getparent();nodes=list(parent);start=nodes.index(heading)
        boundary=next((n for n in nodes[start+1:] if n.find('w:pPr/w:pStyle',NS) is not None and
            n.find('w:pPr/w:pStyle',NS).get(W+'val') in {'Heading1','DocBHead1'}),None)
        if boundary is None: boundary=parent.find(W+'sectPr')
        end=etree.Element(W+'bookmarkEnd',{W+'id':id})
        parent.insert(parent.index(boundary),end)
        changes.append({'repair':'close_named_section_bookmark','name':name,'id':id})
    for id in ends.keys()-starts.keys():
        mark=ends[id];mark.getparent().remove(mark)
        changes.append({'repair':'remove_orphan_bookmark_end','id':id})
    update=settings.find(W+'updateFields')
    if update is not None: settings.remove(update)
    update=etree.Element(W+'updateFields',{W+'val':'false'})
    boundary=next((n for n in settings if etree.QName(n).localname in
                   {'hdrShapeDefaults','footnotePr','endnotePr','compat','docVars','rsids'}),None)
    settings.insert(settings.index(boundary) if boundary is not None else len(settings),update)
    changes.append({'repair':'disable_open_time_field_update','value':False,'fields_retained':True})
    return changes


def table_with(root, first_cell):
    tables=[t for t in root.findall('.//w:tbl',NS) if t.find('w:tr/w:tc',NS) is not None
            and text_of(t.find('w:tr/w:tc',NS)).strip()==first_cell]
    if len(tables)!=1: raise ValueError('Table is absent or ambiguous: '+first_cell)
    return tables[0]


def apply_authorized_values(root, *, reuse_lasr_host=False, library_review=False):
    changes=[]
    if reuse_lasr_host:
        table=table_with(root,'Configuration Item')
        cells={text_of(row.find('w:tc',NS)).strip():row.findall('w:tc',NS)[1]
               for row in table.findall('w:tr',NS) if len(row.findall('w:tc',NS))==2}
        host=text_of(cells['Host name of SAS LASR root node']).strip()
        library=table_with(root,'SASLIBRARY')
        connections=set()
        for row in library.findall('w:tr',NS)[1:]:
            c=row.findall('w:tc',NS)
            if text_of(c[1]).strip()=='SASIOLA':
                connections.update(re.findall(r'Host:\s*([A-Za-z0-9._-]+?)(?=\s*Port:|$)',text_of(c[2])))
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]+',host) or connections!={host}:
            raise ValueError('Conflicting or missing LASR host evidence in the document')
        target=cells['Host name of SAS LASR monitor'];before=text_of(target)
        if before.strip() not in {'To be confirmed',host}: raise ValueError('Existing monitor hostname differs')
        p=target.find('w:p',NS);replace_range(p,0,len(text_of(p)),host)
        for h in list(target.findall('.//w:highlight',NS)):h.getparent().remove(h)
        changes.append({'field':'visual_analytics.monitor_host','before':before,'after':host,
            'method':'owner_directed_reuse_of_existing_document_value',
            'sources':['5.1 SASIOLA library connections','7.1 Host name of SAS LASR root node'],
            'monitor_url_or_runtime_verified':False})
    if library_review:
        table=table_with(root,'SASLIBRARY')
        for row in table.findall('w:tr',NS)[1:]:
            cells=row.findall('w:tc',NS);value=text_of(cells[-1])
            if value in {'Data','Data/valib'}:
                for h in list(cells[-1].findall('.//w:highlight',NS)):h.getparent().remove(h)
                changes.append({'field':'library.location','value':value,'method':'remove_temporary_review_highlight',
                    'value_preserved':True,'path_scope':'literal_relative_path','absolute_base_resolved':False})
    # The report's Document History is the authoritative in-document version.
    history_versions=set()
    for table in root.findall('.//w:tbl',NS):
        header=text_of(table.find('w:tr',NS))
        if ''.join(header.split())=='VersionDateReviewedBy':
            history_versions={text_of(r.find('w:tc',NS)).strip() for r in table.findall('w:tr',NS)[1:]}
    if len(history_versions)==1:
        version=next(iter(history_versions))
        if re.fullmatch(r'\d+\.\d+',version):
            for p in root.find('w:body',NS):
                if p.tag==W+'tbl': break
                text=text_of(p)
                match=re.fullmatch(r'Version:\s*v?(\d+\.\d+)',text.strip())
                if match and match[1]!=version:
                    pos=text.index(match[1]);replace_range(p,pos,pos+len(match[1]),version)
                    changes.append({'field':'cover.version','before':match[1],'after':version,'source':'1.2 Reviewers version'})
    return changes


def compact_architecture_panels(root):
    """Remove forced panel breaks only when the entire generated group fits."""
    body=root.find('w:body',NS)
    sections=root.findall('.//w:sectPr',NS)
    if body is None or len(sections)!=1 or sections[0].getparent() is not body:return 0
    size=sections[0].find('w:pgSz',NS);margin=sections[0].find('w:pgMar',NS)
    columns=sections[0].find('w:cols',NS)
    if size is None or margin is None:return 0
    if columns is not None and (columns.get(W+'num','1')!='1' or len(columns)):return 0
    try:
        edges={key:int(margin.get(W+key)) for key in ('top','bottom','left','right')}
        edges['gutter']=int(margin.get(W+'gutter','0'))
        if any(value<0 for value in edges.values()):return 0
        height=int(size.get(W+'h'))-edges['top']-edges['bottom']
        width=int(size.get(W+'w'))-edges['left']-edges['right']-edges['gutter']
    except (TypeError,ValueError):return 0
    # One inch remains for the chapter heading and paragraph line/spacing
    # variation. Larger multi-host groups keep their existing page boundaries.
    available=(height-1440)*635
    panels=[]
    for index,node in enumerate(body):
        named=[p for p in node.findall('.//wp:docPr',NS)
               if p.get('name','').startswith('SAS94 Architecture panel ')]
        if not named:continue
        # A changed/captioned panel cannot disappear from the group measurement.
        # Only the exact simple structure produced by apply_architecture qualifies.
        if len(named)!=1 or node.tag!=W+'p' or text_of(node).strip():return 0
        match=re.fullmatch(r'SAS94 Architecture panel ([1-9][0-9]*)',named[0].get('name',''))
        if not match:return 0
        drawings=node.findall('w:r/w:drawing/wp:inline',NS)
        if (len(drawings)!=1 or len(node.findall('.//w:drawing',NS))!=1
                or drawings[0].find('wp:docPr',NS) is not named[0]):return 0
        paragraph=node.find('w:pPr',NS)
        if (paragraph is None or any(p.tag not in {W+'spacing',W+'jc',W+'keepNext'} for p in paragraph)
                or any(p.tag not in {W+'pPr',W+'r'} for p in node)):return 0
        runs=node.findall('w:r',NS);number=int(match[1])
        if len(runs)!=(1 if number==1 else 2):return 0
        picture_run=runs[-1]
        if len(picture_run)!=1 or picture_run[0].tag!=W+'drawing' or len(picture_run[0])!=1:return 0
        page_break=None
        if number>1:
            if len(runs[0])!=1 or runs[0][0].tag!=W+'br' or runs[0][0].get(W+'type')!='page':return 0
            page_break=runs[0][0]
        extent=drawings[0].find('wp:extent',NS);effect=drawings[0].find('wp:effectExtent',NS)
        spacing=node.find('w:pPr/w:spacing',NS)
        if (spacing is None or spacing.get(W+'lineRule')!='auto' or spacing.get(W+'line')!='240'
                or any(key not in {W+'before',W+'after',W+'line',W+'lineRule'} for key in spacing.attrib)):
            return 0
        try:
            cy=int(extent.get('cy'));cx=int(extent.get('cx'))
            extra=[int(spacing.get(W+key,'0'))*635 for key in ('before','after')]
            effects=[int(effect.get(key,'0')) for key in ('t','b')] if effect is not None else []
        except (AttributeError,TypeError,ValueError):return 0
        if cy<=0 or cx<=0 or cx>width*635 or any(v<0 for v in [*extra,*effects]):return 0
        panels.append((index,number,node,cy+sum(extra)+sum(effects),page_break))
    if (len(panels)<2 or available<=0 or sum(p[3] for p in panels)>available
            or [p[1] for p in panels]!=list(range(1,len(panels)+1))
            or [p[0] for p in panels]!=list(range(panels[0][0],panels[0][0]+len(panels)))):
        return 0
    removed=0
    for _,_,node,_,br in panels[1:]:
        node.remove(br.getparent());removed+=1
    if removed:
        for _,_,node,_,_ in panels[:-1]:setprop(props(node,'pPr'),'keepNext')
    return removed


def format_body(root):
    body=root.find('w:body',NS);nodes=list(body);front_end=next(i for i,n in enumerate(nodes) if n.tag==W+'tbl')
    counts=Counter()
    for i,p in enumerate(nodes):
        if p.tag!=W+'p': continue
        if i<front_end:
            # Empty cover paragraphs position anchored artwork as well as text.
            # Their indices and heights are not redundant body spacing: changing
            # them can move Version/Date behind the customer-logo placeholder.
            continue
        pp=props(p,'pPr');style=pp.find(W+'pStyle');id=style.get(W+'val','') if style is not None else ''
        if re.fullmatch(r'(?:Heading|DocBHead)[1-4]',id) and text_of(p).strip():
            remove(pp,'spacing','rPr','ind','tabs')
            for rp in p.findall('w:r/w:rPr',NS):remove(rp,'rFonts','sz','szCs','b','bCs','color')
            if text_of(p).strip()=='Licensed Software Components':
                setprop(pp,'pageBreakBefore')
            counts['headings']+=1
        elif id=='BodyText' and text_of(p).strip():
            # Use the template's existing BodyText font, retaining emphasis and
            # hyperlink formatting. Historical direct font overrides had made
            # equivalent prose alternate between sizes and families.
            for rp in p.findall('w:r/w:rPr',NS):remove(rp,'rFonts','sz','szCs')
            counts['body_font_overrides_normalized']+=1
        meaningful=text_of(p).strip() or p.findall('.//w:drawing',NS) or p.findall('.//w:fldChar',NS)
        if not meaningful and not p.findall('.//w:br[@w:type="page"]',NS):
            setprop(pp,'spacing',before=0,after=0,line=20,lineRule='exact')
            setprop(pp,'keepNext',val=0);setprop(pp,'keepLines',val=0)
            if re.fullmatch(r'(?:Heading|DocBHead)[1-4]',id):
                setprop(pp,'pStyle',val='BodyText');remove(pp,'numPr','outlineLvl')
            counts['empty_paragraph_spacing']+=1
        if p.findall('.//w:br[@w:type="page"]',NS) and not text_of(p).strip():
            following=next((n for n in nodes[i+1:] if text_of(n).strip() or n.tag==W+'tbl'),None)
            s=following.find('w:pPr/w:pStyle',NS) if following is not None else None
            if s is not None and s.get(W+'val') in {'Heading1','DocBHead1'}:
                for br in list(p.findall('.//w:br[@w:type="page"]',NS)):br.getparent().remove(br)
                setprop(pp,'spacing',before=0,after=0,line=20,lineRule='exact')
                counts['redundant_page_breaks']+=1
    for table in body.findall('w:tbl',NS):
        rows=table.findall('w:tr',NS);grid=table.find('w:tblGrid',NS)
        if grid is None:continue
        cols=grid.findall('w:gridCol',NS);widths=[int(c.get(W+'w')) for c in cols];total=sum(widths)
        library=text_of(rows[0].find('w:tc',NS)).strip()=='SASLIBRARY'
        if library:widths=[3318,1244,5806];total=10368
        elif total>10368:
            widths=[round(w*10368/total) for w in widths];widths[-1]+=10368-sum(widths);total=10368
        else:continue
        for col,width in zip(cols,widths):col.set(W+'w',str(width))
        tp=props(table,'tblPr');setprop(tp,'tblW',w=total,type='dxa');setprop(tp,'tblInd',w=0,type='dxa')
        for row in rows:
            idx=0
            for cell in row.findall('w:tc',NS):
                cp=props(cell,'tcPr');span=cp.find(W+'gridSpan');size=int(span.get(W+'val')) if span is not None else 1
                setprop(cp,'tcW',w=sum(widths[idx:idx+size]),type='dxa');idx+=size
        counts['table_widths']+=1
    for table in body.findall('w:tbl',NS):
        rows=table.findall('w:tr',NS)
        if not rows:continue
        shadings=rows[0].findall('.//w:tcPr/w:shd',NS)
        dark=any(s.get(W+'fill','').upper() not in {'','AUTO','FFFFFF','F2F2F2','D9D9D9'} for s in shadings)
        if dark:
            setprop(props(rows[0],'trPr'),'tblHeader');setprop(props(rows[0],'trPr'),'cantSplit')
            counts['repeating_table_headers']+=1
        for row in rows:
            if len(text_of(row))<1200 and len(row.findall('.//w:br',NS))<15:
                setprop(props(row,'trPr'),'cantSplit')
    removed=compact_architecture_panels(root)
    if removed:counts['fitting_architecture_page_breaks_removed']=removed
    return dict(counts)


def _review_package(source):
    """Inspect the ZIP envelope before projecting it into a unique part map."""
    with ZipFile(source) as z:
        if z.testzip():raise ValueError('Input ZIP CRC error')
        infos=z.infolist();names=[info.filename for info in infos]
        if len(names)!=len(set(names)):raise ValueError('Duplicate document package parts.')
        if z.comment or any(info.comment or info.extra for info in infos):
            raise ValueError('Unprojected ZIP metadata in review input.')
        parts={info.filename:z.read(info.filename) for info in infos}
    return infos,parts


def review(source, output, *, reuse_lasr_host=False, library_review=False, architecture_reference=False):
    source,output=Path(source),Path(output)
    infos,parts=_review_package(source)
    field_audit=inspect_fields(parts)
    if field_audit['errors']:raise ValueError(field_audit['errors'])
    if any(r['type']!='hyperlink' for r in field_audit['external_relationships']):
        raise ValueError('External non-hyperlink relationship requires specific review')
    if any(re.match(r'(?:INCLUDETEXT|INCLUDEPICTURE|LINK|DDE|DDEAUTO|DATABASE)\b',f['instruction'],re.I)
           for f in field_audit['fields']):raise ValueError('External field requires specific review')
    root=etree.fromstring(parts['word/document.xml']);old=deepcopy(root)
    settings=etree.fromstring(parts['word/settings.xml']);styles=etree.fromstring(parts['word/styles.xml'])
    repairs=structural_repair(root,settings)
    values=apply_authorized_values(root,reuse_lasr_host=reuse_lasr_host,library_review=library_review)
    review_styles(styles);format_toc(root);layout=format_body(root)
    toc=refresh_labels(root)
    if toc['issues']:raise ValueError(toc['issues'])
    # Keep the existing architecture picture in its logical section, in flow.
    for drawing in root.findall('.//w:drawing',NS):
        prop=drawing.find('.//wp:docPr',NS)
        if prop is None or prop.get('name')!='deployment.architecture_diagram':continue
        anchor=drawing.find('wp:anchor',NS)
        if anchor is None:continue
        inline=etree.Element('{'+NS['wp']+'}inline',distT='0',distB='0',distL='0',distR='0')
        for tag in ['extent','effectExtent','docPr','cNvGraphicFramePr']:
            item=anchor.find('{'+NS['wp']+'}'+tag)
            if item is not None:inline.append(deepcopy(item))
        inline.append(deepcopy(anchor.find('a:graphic',NS)))
        drawing.replace(anchor,inline)
        p=next(a for a in drawing.iterancestors() if a.tag==W+'p')
        pp=props(p,'pPr');setprop(pp,'jc',val='center');setprop(pp,'spacing',before=120,after=120,line=240,lineRule='auto')
        layout['architecture_in_flow']=True
    image_change=None
    if architecture_reference:
        # Explicit review option for the existing generated overview. Retain all
        # technical labels, pixels and proportions outside its stale status strip.
        from PIL import Image, ImageDraw, ImageFont
        if not any(text_of(p).startswith('Service Created (') for p in root.findall('.//w:p',NS)):
            raise ValueError('The diagram service reference has no target section')
        name='word/media/template-architecture.png'
        picture=Image.open(BytesIO(parts[name])).convert('RGB')
        if picture.size!=(3200,1432):raise ValueError('Unrecognized architecture image layout')
        draw=ImageDraw.Draw(picture)
        draw.rectangle((78,1180,3114,1250),fill='#f6fbfc')
        caption='Service definitions and dependencies: see section 4.1.10.'
        draw.text((80,1184),caption,fill='#26343a',font=ImageFont.load_default(size=48))
        stream=BytesIO();picture.save(stream,format='PNG')
        image_change={'part':name,'before_sha256':hashlib.sha256(parts[name]).hexdigest(),
            'after_sha256':hashlib.sha256(stream.getvalue()).hexdigest(),
            'changed_rectangle':[78,1180,3114,1250],'dimensions_preserved':[3200,1432],
            'caption':caption,'source':'Existing 4.1.10 Service Created chapter; owner-directed final review',
            'runtime_validation_claimed':False}
        parts[name]=stream.getvalue()
        for prop in root.findall('.//wp:docPr',NS):
            if prop.get('name')=='deployment.architecture_diagram':
                prop.set('descr','Single Machine Deployment overview. '+caption)
    corrected=canonical_properties(root)+canonical_properties(styles)
    xml=lambda x:etree.tostring(x,encoding='UTF-8',xml_declaration=True,standalone=True)
    parts['word/document.xml']=xml(root);parts['word/settings.xml']=xml(settings)
    from .template import DEFAULT_TEMPLATE
    with ZipFile(DEFAULT_TEMPLATE) as archive:
        parts['word/styles.xml']=archive.read('word/styles.xml')
    metadata_changes=[]
    if 'docProps/core.xml' in parts:
        from datetime import datetime,timezone
        core=etree.fromstring(parts['docProps/core.xml'])
        details={}
        for table in root.findall('.//w:tbl',NS):
            if text_of(table.find('w:tr',NS)).strip()=='Document Details':
                for row in table.findall('w:tr',NS)[1:]:
                    cells=row.findall('w:tc',NS)
                    if len(cells)==2:details[text_of(cells[0]).strip()]=text_of(cells[1]).strip()
        for node in core:
            name=etree.QName(node).localname
            # The visible author belongs in Document Details. The generated
            # package deliberately clears its hidden creator property; a layout
            # review must not restore it from the visible table.
            value=details.get('Document Name:') if name=='title' else None
            if name=='modified':value=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            if value and node.text!=value:
                metadata_changes.append({'field':name,'before':node.text,'after':value,'source':'Document Details / current edit time'})
                node.text=value
        parts['docProps/core.xml']=xml(core)
    for name in list(parts):
        if re.fullmatch(r'word/(?:document|header\d+|footer\d+)\.xml',name):
            tree=etree.fromstring(parts[name])
            for field in tree.findall('.//w:fldChar',NS):
                if field.get(W+'dirty') is not None:field.set(W+'dirty','false')
            canonical_properties(tree);parts[name]=xml(tree)
    # Verify ordered technical paragraphs rather than comparing a lossy PDF.
    def technical(tree):
        ignored={p for p,_,_ in entries(tree)}
        return [text_of(p) for p in tree.findall('.//w:p',NS) if p not in ignored and text_of(p).strip()]
    expected=technical(old)
    for change in values:
        if change['field']=='visual_analytics.monitor_host':
            # Match the exact table cell, not every unrelated missing field.
            table=table_with(old,'Configuration Item')
            cell=table.findall('w:tr',NS)[1].findall('w:tc',NS)[1]
            replace_range(cell.find('w:p',NS),0,len(text_of(cell)),change['after'])
        elif change['field']=='cover.version':
            for p in old.find('w:body',NS):
                if p.tag==W+'tbl':break
                if text_of(p).strip().startswith('Version:'):
                    t=text_of(p);pos=t.index(change['before']);replace_range(p,pos,pos+len(change['before']),change['after'])
    assert technical(old)==technical(root),'Unexpected technical text change'
    starts=Counter(m.get(W+'id') for m in root.findall('.//w:bookmarkStart',NS))
    ends=Counter(m.get(W+'id') for m in root.findall('.//w:bookmarkEnd',NS));assert starts==ends
    from .word_integrity import repair_paragraph_ids
    paragraph_ids = repair_paragraph_ids(parts)
    from ...documents.confidentiality import validate_docx_confidentiality
    confidentiality = validate_docx_confidentiality(parts)
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x') as z:
        for info in infos:z.writestr(info.filename,parts[info.filename],compress_type=info.compress_type)
    return {'source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'output':str(output),'output_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
        'structural_repairs':repairs,'property_containers_reordered':corrected,'value_changes':values,
        'paragraph_identifier_repair':paragraph_ids,'styles_restored_from_controlled_template':True,
        'confidentiality':confidentiality,
        'core_metadata_changes':metadata_changes,
        'layout':layout,'toc':toc,'fields_before':field_audit,'fields_after':inspect_fields(parts),
        'technical_text_preserved_except_declared_changes':True,'image_bytes_preserved':image_change is None,
        'image_change':image_change,
        'bookmarks_balanced':True,'microsoft_word_desktop_tested':False}


def paginate(source, output, pagination):
    """Refresh internal page caches without re-enabling open-time field updates."""
    from .toc import refresh_pages
    source,output=Path(source),Path(output)
    if (pagination.get('source_sha256')!=hashlib.sha256(source.read_bytes()).hexdigest()
            or not pagination.get('source_unchanged') or pagination.get('status')!='passed'):
        raise ValueError('Pagination does not describe this unchanged document')
    infos,parts=_review_package(source)
    root=etree.fromstring(parts['word/document.xml'])
    changes=refresh_pages(root,pagination)
    xml=lambda x:etree.tostring(x,encoding='UTF-8',xml_declaration=True,standalone=True)
    parts['word/document.xml']=xml(root)
    for name in list(parts):
        if not re.fullmatch(r'word/(?:document|header\d+|footer\d+)\.xml',name):continue
        tree=etree.fromstring(parts[name]);stack=[]
        for node in tree.iter():
            if node.tag==W+'fldChar':
                kind=node.get(W+'fldCharType')
                if kind=='begin':stack.append({'instruction':'','nodes':[],'cache':False})
                elif kind=='separate' and stack:stack[-1]['cache']=True
                elif kind=='end' and stack:
                    field=stack.pop();instruction=field['instruction'].strip()
                    value=str(pagination['pages']) if instruction=='NUMPAGES' else '1' if instruction=='PAGE' else None
                    if value is not None:
                        if not field['nodes']:raise ValueError('Missing page-number cache')
                        field['nodes'][0].text=value
                        for n in field['nodes'][1:]:n.text=''
            elif node.tag==W+'instrText' and stack:stack[-1]['instruction']+=node.text or ''
            elif node.tag==W+'t' and stack and stack[-1]['cache']:stack[-1]['nodes'].append(node)
        parts[name]=xml(tree)
    if 'docProps/app.xml' in parts:
        app=etree.fromstring(parts['docProps/app.xml'])
        for node in app:
            if etree.QName(node).localname=='Pages':node.text=str(pagination['pages'])
        parts['docProps/app.xml']=xml(app)
    update=etree.fromstring(parts['word/settings.xml']).find(W+'updateFields')
    assert update is None or update.get(W+'val') in {'false','0','off'}
    from ...documents.confidentiality import validate_docx_confidentiality
    confidentiality = validate_docx_confidentiality(parts)
    with ZipFile(output,'x') as z:
        for info in infos:z.writestr(info.filename,parts[info.filename],compress_type=info.compress_type)
    return {'toc':changes,'pages':pagination['pages'],'source_sha256':pagination['source_sha256'],
            'output_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'open_time_update':False,
            'confidentiality':confidentiality}

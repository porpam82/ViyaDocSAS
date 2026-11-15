"""Apply the approved Lloyds typography without rebuilding Word field mechanics.

Paragraph text, fields, bookmarks and relationship identities remain intact.
Styles carry the hierarchy; direct formatting is reserved for inline semantics.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile
import hashlib
import re
from lxml import etree as E
from .word_review import props, setprop, remove, canonical_properties, inspect_fields
from .word_integrity import paragraph_id_issues
from .toc import entries
from app.documents.text_ranges import text_of

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
XMLSPACE = '{http://www.w3.org/XML/1998/namespace}space'
INK, BLUE, HEADER = '222222', '000080', '243F6B'
# Font sizes are in half-points; paragraph spacing is in twentieths of a point.
SPECS = {
 'BodyText': (22,276,0,120,False,INK),
 'Heading1': (40,264,360,200,True,BLUE),
 'Heading2': (32,264,320,160,True,INK),
 'Heading3': (26,264,240,120,True,INK),
 'Heading4': (22,264,200,80,True,INK),
 'UnnumberedH1': (40,264,360,200,True,BLUE),
 'ReportCoverTitle': (52,240,0,240,True,BLUE),
 'ReportCoverSubtitle': (28,264,0,160,False,INK),
 'ReportCoverDetail': (22,276,0,60,False,INK),
 'ReportCoverProduct': (22,264,0,0,False,INK),
 'ReportTable': (20,240,0,60,False,INK),
 'ReportTableHeader': (20,240,0,60,True,'FFFFFF'),
 'ReportList': (22,276,0,60,False,INK),
 'ReportIdentifier': (22,276,0,60,False,INK),
 'ReportCode': (19,264,120,120,False,INK),
 'ReportNote': (20,264,120,120,False,INK),
 'ReportCaption': (18,240,80,120,False,INK),
 'ReportLegal': (18,240,0,60,False,INK),
 'ReportSpacer': (2,240,0,0,False,INK),
 'Header': (17,240,0,0,False,INK),
 'Footer': (17,240,0,0,False,INK),
 'TOC1': (22,264,120,60,True,INK),
 'TOC2': (20,264,0,60,False,INK),
 'TOC3': (20,264,0,60,False,INK),
 'TOC4': (20,264,0,60,False,INK),
}
TECH = re.compile(r'''(?:https?://[^\s<>]+|(?<![\w:/])/(?:[A-Za-z0-9_.$@{}+*%-]+/?)+|\b(?:[A-Za-z0-9_-]+\.)+(?:onprem|cloud|test|group|sh|xml|cfg|conf|sas|log|txt|properties|ini|responsefile)\b|\b(?:(?:[A-Za-z0-9_-]+/){2,}|(?:Data|Web|bin|Lev[0-9])/)(?:[A-Za-z0-9_.$@{}+*%-]+)|\b(?:-Xm[xs]\S*|SASServer\d+_\d+|ins_\d+|Lev[12]|SASHome|SASROOT|SASIOLA)\b)''')
TECH_COLUMNS = {10:{1},12:{1},13:{1},14:{1},15:{1},16:{1},17:{1},20:{1,2,3},21:{1,2,3},22:{0,1,2},23:{1},26:{0,1,2,3,4},27:{1}}
NO_HEADER = {0,5,8,29,30}


def write_xml(root):
    return E.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)


def style_name(p):
    n=p.find(W+'pPr/'+W+'pStyle')
    return n.get(W+'val') if n is not None else 'Normal'


def text_payload(root):
    """Per-paragraph content with tabs/breaks and field instruction text preserved."""
    return [(''.join(n.text or '' for n in p.iter(W+'t')),
             tuple((E.QName(n).localname,tuple(n.attrib.items()),n.text or '') for n in p.iter()
                   if n.tag in {W+'tab',W+'br',W+'instrText',W+'fldChar',W+'bookmarkStart',W+'bookmarkEnd'}
                   and not any(a.tag==W+'pPr' for a in n.iterancestors()))) for p in root.iter(W+'p')]


def setup_styles(styles):
    defaults=styles.find(W+'docDefaults');rp=props(props(defaults,'rPrDefault'),'rPr')
    setprop(rp,'rFonts',ascii='Arial',hAnsi='Arial',eastAsia='Arial',cs='Arial')
    setprop(rp,'sz',val=22);setprop(rp,'szCs',val=22);setprop(rp,'color',val=INK)
    setprop(rp,'lang',val='en-US')
    # Remove inherited alternative font families throughout the style tree.
    for fonts in styles.iter(W+'rFonts'):
        fonts.attrib.clear();fonts.attrib.update({W+k:'Arial' for k in ['ascii','hAnsi','eastAsia','cs']})
    lookup={s.get(W+'styleId'):s for s in styles.findall(W+'style')}
    for sid,spec in SPECS.items():
        s=lookup.get(sid)
        if s is None:
            s=E.SubElement(styles,W+'style',{W+'type':'paragraph',W+'customStyle':'1',W+'styleId':sid})
            E.SubElement(s,W+'name',{W+'val':sid})
            E.SubElement(s,W+'basedOn',{W+'val':'Normal'})
            E.SubElement(s,W+'qFormat')
        size,line,before,after,bold,color=spec
        pp=props(s,'pPr');rp=props(s,'rPr')
        remove(pp,'spacing','ind','tabs','jc','contextualSpacing')
        setprop(pp,'spacing',before=before,after=after,line=line,lineRule='auto')
        setprop(pp,'ind',left=0,right=0,firstLine=0)
        setprop(pp,'widowControl',val=1);setprop(pp,'keepNext',val=int(sid.startswith('Heading') or sid=='UnnumberedH1'))
        setprop(pp,'keepLines',val=0);setprop(pp,'jc',val='left')
        remove(rp,'rFonts','b','bCs','color','sz','szCs','kern','caps','smallCaps','spacing','w')
        setprop(rp,'rFonts',**{k:('Consolas' if sid=='ReportCode' else 'Arial') for k in ['ascii','hAnsi','eastAsia','cs']})
        for k,v in [('sz',size),('szCs',size),('b',int(bold)),('bCs',int(bold)),('color',color)]:setprop(rp,k,val=v)
        if sid.startswith('Heading'):
            level=int(sid[-1])-1;setprop(pp,'outlineLvl',val=level)
            np=props(pp,'numPr');setprop(np,'ilvl',val=level);setprop(np,'numId',val=1)
        if sid=='UnnumberedH1':setprop(props(pp,'numPr'),'numId',val=0)
        if sid.startswith('TOC'):
            level=int(sid[-1])-1;left=level*283
            setprop(pp,'ind',left=left,right=0,firstLine=0)
            tabs=setprop(pp,'tabs');E.SubElement(tabs,W+'tab',{W+'val':'left',W+'pos':str(left+700)})
            E.SubElement(tabs,W+'tab',{W+'val':'right',W+'leader':'dot',W+'pos':'10368'})
        if sid=='ReportIdentifier':
            tabs=setprop(pp,'tabs');E.SubElement(tabs,W+'tab',{W+'val':'left',W+'pos':'850'})
        if sid=='ReportList':setprop(pp,'ind',left=425,right=0,hanging=283)
        if sid=='ReportCode':setprop(pp,'shd',val='clear',fill='F3F4F6');setprop(rp,'noProof')
        if sid=='ReportNote':
            setprop(pp,'shd',val='clear',fill='EEF4F8')
            borders=setprop(pp,'pBdr');E.SubElement(borders,W+'left',{W+'val':'single',W+'sz':'16',W+'space':'7',W+'color':BLUE})
    # Normal supplies defaults for unspecified paragraph styles.
    normal=lookup['Normal']
    for key in ['pPr','rPr']:
        remove(normal,key);normal.append(deepcopy(next(s for s in styles if s.get(W+'styleId')=='BodyText').find(W+key)))
    # Character styles must inherit the paragraph's font and size.
    for s in styles.findall(W+'style'):
        if s.get(W+'type')=='character':
            rp=s.find(W+'rPr')
            if rp is not None:remove(rp,'rFonts','sz','szCs','color')
    for np in styles.findall('.//'+W+'numPr'):
        order={W+'ilvl':0,W+'numId':1,W+'numberingChange':2,W+'ins':3}
        np[:]=sorted(np,key=lambda n:order.get(n.tag,99))
    canonical_properties(styles)


def normalize_run(run, *, heading=False, header=False, mono=False, size=20, label=False):
    rp=props(run,'rPr')
    remove(rp,'rFonts','sz','szCs','color','b','bCs','spacing','w','kern','fitText','caps','smallCaps')
    # Old character styles can reintroduce legacy font/weight overrides.
    remove(rp,'rStyle')
    linked=any(n.tag==W+'hyperlink' and n.get(W+'anchor') is None for n in run.iterancestors())
    if not linked:remove(rp,'u')
    if linked:
        setprop(rp,'color',val='0563C1' if not header else 'FFFFFF');setprop(rp,'u',val='single')
    if mono and not header and not heading:
        setprop(rp,'rFonts',**{k:'Consolas' for k in ['ascii','hAnsi','eastAsia','cs']})
        setprop(rp,'sz',val=size);setprop(rp,'szCs',val=size);setprop(rp,'noProof')
    if label and not heading and not header:setprop(rp,'b',val=1)


def inline_technical(p, whole=False, table=False):
    """Split text-only runs; never touch a run containing field/drawing mechanics."""
    for run in list(p.iter(W+'r')):
        content=[n for n in run if n.tag!=W+'rPr']
        if len(content)>1 and all(n.tag in {W+'t',W+'br',W+'tab'} for n in content):
            parent=run.getparent();position=parent.index(run)
            for node in content:
                fresh=E.Element(W+'r',dict(run.attrib));rp=run.find(W+'rPr')
                if rp is not None:fresh.append(deepcopy(rp))
                fresh.append(deepcopy(node));parent.insert(position,fresh);position+=1
            parent.remove(run)
    for run in list(p.iter(W+'r')):
        if any(n.tag not in {W+'rPr',W+'t'} for n in run):continue
        texts=run.findall(W+'t')
        if len(texts)!=1:continue
        value=texts[0].text or ''
        if not value.strip() or value.strip()=='To be confirmed':continue
        matches=[(0,len(value))] if whole else [m.span() for m in TECH.finditer(value)]
        if not matches:continue
        cuts=sorted({0,len(value),*[x for pair in matches for x in pair]});parent=run.getparent();pos=parent.index(run)
        for a,b in zip(cuts,cuts[1:]):
            fresh=deepcopy(run);n=fresh.find(W+'t');n.text=value[a:b];n.set(XMLSPACE,'preserve')
            if any(start<=a and b<=end for start,end in matches):normalize_run(fresh,mono=True,size=19 if table else 20)
            parent.insert(pos,fresh);pos+=1
        parent.remove(run)


def table_style(table,index):
    rows=table.findall(W+'tr');tp=props(table,'tblPr')
    if index==0:return
    setprop(tp,'tblW',w=10368,type='dxa');setprop(tp,'tblInd',w=0,type='dxa');setprop(tp,'jc',val='left')
    setprop(tp,'tblLayout',type='fixed');remove(tp,'tblpPr','tblCellSpacing')
    borders=setprop(tp,'tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:setprop(borders,side,val='single',sz=4,color='CBD2D9')
    remove(tp,'tblCellMar');margins=setprop(tp,'tblCellMar')
    for side,size in [('top',85),('left',113),('bottom',85),('right',113)]:setprop(margins,side,w=size,type='dxa')
    grid=table.find(W+'tblGrid');cols=grid.findall(W+'gridCol');old=[int(c.get(W+'w')) for c in cols];total=sum(old)
    widths=[round(x*10368/total) for x in old];widths[-1]+=10368-sum(widths)
    if index in {10,12,13,14,15,16,17,27} and len(widths)==2:widths=[3525,6843]
    if index==20:widths=[933,2177,1452,4355,1451]
    if index==21:widths=[2200,4000,1300,650,2218]
    if index==22:widths=[3318,1244,5806]
    for col,width in zip(cols,widths):col.set(W+'w',str(width))
    for ri,row in enumerate(rows):
        trp=props(row,'trPr');remove(trp,'trHeight','cantSplit','tblHeader')
        header=ri==0 and index not in NO_HEADER
        if header:setprop(trp,'tblHeader')
        if max((len(text_of(c)) for c in row.findall(W+'tc')),default=0)<650:setprop(trp,'cantSplit')
        ci=0
        for cell in row.findall(W+'tc'):
            cp=props(cell,'tcPr');span=cp.find(W+'gridSpan');span=int(span.get(W+'val')) if span is not None else 1
            setprop(cp,'tcW',w=sum(widths[ci:ci+span]),type='dxa');ci+=span
            remove(cp,'noWrap','tcFitText','tcBorders','tcMar')
            setprop(cp,'vAlign',val='top');setprop(cp,'shd',val='clear',fill=HEADER if header else 'FFFFFF')


def normalize_document(root):
    body=root.find(W+'body');nodes=list(body);table_lookup={id(t):i for i,t in enumerate(root.iter(W+'tbl'))}
    # lxml proxy identities are stable here because the tables are retained.
    tables=list(root.iter(W+'tbl'));table_lookup={t:i for i,t in enumerate(tables)}
    heading_levels={}
    for toc_p,link,anchor in entries(root):
        marks=root.findall('.//'+W+'bookmarkStart')
        for mark in marks:
            if mark.get(W+'name')==anchor:
                hp=next((n for n in mark.iterancestors() if n.tag==W+'p'),None)
                if hp is not None:heading_levels[hp]=style_name(toc_p)[-1]
    # The cover logo is behind the text. Its legacy tight-wrap contour can
    # separate a label from its value even when they occupy the same text run.
    wp='{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
    for anchor in root.iter(wp+'anchor'):
        identity=anchor.find(wp+'docPr')
        if identity is not None and identity.get('name')=='customer.logo':
            for child in list(anchor):
                if E.QName(child).localname.startswith('wrap'):
                    anchor.replace(child,E.Element(wp+'wrapNone'))
    counts=Counter()
    for p in root.iter(W+'p'):
        value=text_of(p);oldstyle=style_name(p);pp=props(p,'pPr')
        table=next((n for n in p.iterancestors() if n.tag==W+'tbl'),None)
        direct=p.getparent() is body;index=body.index(p) if direct else None
        cover=direct and index<46
        heading=re.fullmatch(r'(?:Heading|DocBHead)([1-4])',oldstyle)
        level=heading_levels.get(p) or (heading[1] if heading else None)
        toc=oldstyle.startswith('TOC')
        row=next((n for n in p.iterancestors() if n.tag==W+'tr'),None)
        cell=next((n for n in p.iterancestors() if n.tag==W+'tc'),None)
        ti=table_lookup.get(table);header=table is not None and row is table.find(W+'tr') and ti not in NO_HEADER
        ci=list(row.findall(W+'tc')).index(cell) if row is not None else None
        meaningful=value.strip() or p.findall('.//'+W+'drawing') or p.findall('.//'+W+'fldChar')
        if toc:newstyle=oldstyle
        elif cover:
            newstyle='ReportCoverTitle' if index==5 else 'ReportCoverSubtitle' if index in {6,9,11} else 'ReportCoverProduct' if 13<=index<=20 else 'ReportCoverDetail'
        elif not meaningful:newstyle='ReportSpacer'
        elif table is not None:newstyle='ReportLegal' if ti==0 else 'ReportTableHeader' if header else 'ReportTable'
        elif level:newstyle='Heading'+level
        elif oldstyle=='UnnumberedH1':newstyle=oldstyle
        elif oldstyle=='MachineSystemNameLong':newstyle='ReportIdentifier'
        elif value.strip().startswith(('Note:','Important:')):newstyle='ReportNote'
        elif oldstyle=='PSDPrepared' and value.strip().startswith('/'):newstyle='ReportCode'
        elif oldstyle=='PSDPrepared' or pp.find(W+'numPr') is not None:newstyle='ReportList'
        else:newstyle='BodyText'
        setprop(pp,'pStyle',val=newstyle)
        # Preserve genuine page breaks and all bookmarks; discard visual overrides.
        remove(pp,'spacing','rPr','contextualSpacing','keepNext','keepLines','jc','pBdr','shd')
        if not cover:remove(pp,'ind','tabs')
        if newstyle not in {'ReportList'} and not level and not toc:remove(pp,'numPr','outlineLvl')
        if cover:
            setprop(pp,'ind',left=2970,right=0,firstLine=0)
            if not value.strip():
                setprop(pp,'pStyle',val='ReportSpacer')
                # Space is attached to content below, not blank paragraphs.
            if index==5:setprop(pp,'spacing',before=1320,after=240,line=240,lineRule='auto')
            if index==9:setprop(pp,'spacing',before=160,after=160,line=264,lineRule='auto')
            if index==28:setprop(pp,'spacing',before=480,after=240,line=276,lineRule='auto')
            if index==44:
                setprop(pp,'spacing',before=2200,after=60,line=276,lineRule='auto')
                runs=p.findall(W+'r');combined=''.join(text_of(r) for r in runs)
                for r in runs:p.remove(r)
                r=E.SubElement(p,W+'r');E.SubElement(r,W+'t',{XMLSPACE:'preserve'}).text=combined
            if index in {44,45}:
                remove(pp,'tabs');tabs=setprop(pp,'tabs');setprop(tabs,'tab',val='left',pos=4000)
                existing=p.findall('.//'+W+'r/'+W+'tab')
                for tab in existing:tab.getparent().remove(tab)
        if not meaningful and not cover:
            # 1 pt mark avoids invisible paragraph spacer blocks while retaining identity.
            setprop(pp,'spacing',before=0,after=0,line=240,lineRule='auto')
        if toc and oldstyle=='TOC1' and 'Configuration Details' in value:setprop(pp,'pageBreakBefore',val=1)
        if newstyle=='BodyText' and value.strip().endswith(':'):setprop(pp,'keepNext',val=1)
        if newstyle=='ReportList' and pp.find(W+'numPr') is None:setprop(pp,'ind',left=0,right=0,firstLine=0)
        if newstyle=='ReportList' and pp.find(W+'numPr') is not None:
            n=pp.find(W+'numPr/'+W+'numId');nested=n is not None and n.get(W+'val')=='16'
            setprop(pp,'ind',left=850 if nested else 425,right=0,hanging=283)
        if newstyle in {'Header','Footer'}:setprop(pp,'jc',val='center')
        isheading=newstyle.startswith('Heading') or newstyle in {'UnnumberedH1','ReportCoverTitle'}
        if newstyle=='BodyText' and value.strip()=='About the Deployment Backup and Recovery Tool':
            setprop(pp,'pStyle',val='ReportNote');setprop(pp,'keepNext',val=1)
        for run in p.iter(W+'r'):
            label=text_of(run).strip() in {'Name:','Tier:'} or (table is None and value.strip().endswith(':') and len(value.strip())<75)
            normalize_run(run,heading=isheading,header=header,label=label)
        if cover and index in {44,45}:inline_technical(p)
        if not isheading and not header and not toc and not cover:
            inline_technical(p,whole=(ti in TECH_COLUMNS and ci in TECH_COLUMNS[ti]),table=table is not None)
        if newstyle=='ReportCode':
            for run in p.iter(W+'r'):
                normalize_run(run,mono=True,size=19)
        counts[newstyle]+=1
    for i,table in enumerate(tables):table_style(table,i)
    canonical_properties(root)
    return dict(counts)


def normalize_numbering(root):
    # Only the existing heading numbering definition changes presentation.
    for abstract in root.findall(W+'abstractNum'):
        for level in abstract.findall(W+'lvl'):
            ps=level.find(W+'pStyle');heading=ps is not None and re.fullmatch(r'Heading[1-4]',ps.get(W+'val',''))
            if not heading:continue
            i=int(ps.get(W+'val')[-1])-1;pp=props(level,'pPr');remove(pp,'tabs','ind');setprop(level,'suff',val='tab')
            pos=[720,700,880,1100][i];setprop(pp,'ind',left=pos,hanging=pos)
            tabs=setprop(pp,'tabs');setprop(tabs,'tab',val='num',pos=pos)
            rp=props(level,'rPr');remove(rp,'rFonts','sz','szCs','b','color')
            setprop(rp,'rFonts',ascii='Arial',hAnsi='Arial');setprop(rp,'b',val=1)
            setprop(rp,'sz',val=SPECS['Heading'+str(i+1)][0]);setprop(rp,'color',val=BLUE if i==0 else INK)
    order={W+n:i for i,n in enumerate('start numFmt lvlRestart pStyle isLgl suff lvlText lvlPicBulletId legacy lvlJc pPr rPr'.split())}
    for level in root.findall('.//'+W+'lvl'):level[:]=sorted(level,key=lambda n:order.get(n.tag,99))
    canonical_properties(root)


def revise(source, output):
    source,output=Path(source),Path(output)
    with ZipFile(source) as z:infos=z.infolist();old={i.filename:z.read(i.filename) for i in infos}
    parts=dict(old);styles=E.fromstring(parts['word/styles.xml']);setup_styles(styles);parts['word/styles.xml']=write_xml(styles)
    root=E.fromstring(parts['word/document.xml']);before=text_payload(root)
    counts=normalize_document(root)
    without_tabs=lambda payload:[(value,tuple(item for item in mechanics if item[0]!='tab')) for value,mechanics in payload]
    assert without_tabs(before)==without_tabs(text_payload(root)),'Visible text / structural fields changed during typography normalization.'
    parts['word/document.xml']=write_xml(root)
    numbering=E.fromstring(parts['word/numbering.xml']);normalize_numbering(numbering);parts['word/numbering.xml']=write_xml(numbering)
    for name in list(parts):
        if not re.fullmatch(r'word/(?:header|footer)\d+\.xml',name):continue
        tree=E.fromstring(parts[name]);payload=text_payload(tree)
        for p in tree.iter(W+'p'):
            pp=props(p,'pPr');remove(pp,'rPr','spacing');setprop(pp,'pStyle',val='Footer' if 'footer' in name else 'Header')
            for run in p.iter(W+'r'):normalize_run(run)
        canonical_properties(tree);assert text_payload(tree)==payload;parts[name]=write_xml(tree)
    theme=E.fromstring(parts['word/theme/theme1.xml'])
    for node in theme.xpath('//*[local-name()="majorFont" or local-name()="minorFont"]/*[local-name()="latin"]'):node.set('typeface','Arial')
    parts['word/theme/theme1.xml']=write_xml(theme)
    assert parts['word/settings.xml']==old['word/settings.xml']
    assert not inspect_fields(parts)['errors'];assert not paragraph_id_issues(parts)
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x') as z:
        for i in infos:z.writestr(i,parts[i.filename])
    return {'source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'output':str(output),
            'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'paragraphs_preserved':len(before),
            'visible_text_breaks_fields_bookmarks_preserved':True,'cover_version_date_inline_labels':True,'table_count':len(root.findall('.//'+W+'tbl')),
            'toc_entries':len(list(entries(root))),'settings_preserved':True,'styles_used':counts,
            'changed_parts':[n for n in parts if parts[n]!=old[n]],'word_desktop_tested':False}

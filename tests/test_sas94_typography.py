"""Protect Word mechanics while applying the approved visual hierarchy."""
from copy import deepcopy
from lxml import etree as E
from app.platforms.sas94.typography import W, TECH, inline_technical, normalize_document, text_payload


def paragraph(value, style='BodyText'):
    p=E.Element(W+'p');pp=E.SubElement(p,W+'pPr');E.SubElement(pp,W+'pStyle',{W+'val':style})
    r=E.SubElement(p,W+'r');E.SubElement(r,W+'t').text=value
    return p


def test_technical_run_splitting_preserves_text_tabs_and_breaks():
    p=paragraph('Path: /app/sas/config/Lev1');r=p.find(W+'r')
    E.SubElement(r,W+'br');E.SubElement(r,W+'t').text='Data/valib';E.SubElement(r,W+'tab');E.SubElement(r,W+'t').text='end'
    before=text_payload(p);inline_technical(p)
    assert text_payload(p)==before
    assert p.findall('.//'+W+'rFonts')
    assert all(n.get(W+'ascii')=='Consolas' for n in p.findall('.//'+W+'rFonts'))
    # Narrative slash-separated words must not become commands or paths.
    assert TECH.search('Machine Manufacturer/Model') is None
    assert TECH.search('user/content migration') is None


def test_complex_field_is_never_split_or_rebuilt():
    p=paragraph('')
    r=p.find(W+'r');r.clear()
    E.SubElement(r,W+'fldChar',{W+'fldCharType':'begin'})
    E.SubElement(r,W+'instrText').text=' PAGEREF _Toc1 \\h '
    E.SubElement(r,W+'fldChar',{W+'fldCharType':'separate'})
    E.SubElement(r,W+'t').text='14'
    E.SubElement(r,W+'fldChar',{W+'fldCharType':'end'})
    before=E.tostring(p);inline_technical(p,whole=True)
    assert E.tostring(p)==before


def test_toc_target_with_manual_formatting_receives_correct_heading_style():
    root=E.Element(W+'document');body=E.SubElement(root,W+'body')
    for _ in range(46):body.append(paragraph(''))
    toc=paragraph('',style='TOC1');link=E.SubElement(toc,W+'hyperlink',{W+'anchor':'_Toc1'});r=E.SubElement(link,W+'r');E.SubElement(r,W+'t').text='2 Software Order Information'
    body.append(toc)
    # Historical report has a numbered heading with an ordinary paragraph style.
    target=paragraph('Software Order Information',style='Normal')
    target.insert(1,E.Element(W+'bookmarkStart',{W+'id':'1',W+'name':'_Toc1'}));target.append(E.Element(W+'bookmarkEnd',{W+'id':'1'}));body.append(target)
    mechanics=text_payload(root);normalize_document(root)
    assert text_payload(root)==mechanics
    assert target.find(W+'pPr/'+W+'pStyle').get(W+'val')=='Heading1'
    assert toc.find(W+'pPr/'+W+'pStyle').get(W+'val')=='TOC1'

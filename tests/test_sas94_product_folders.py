"""The original table-based section is not a mix of separate template examples."""
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.documents.word import body_child_spans
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.report import generate_report, NS, W
from app.platforms.sas94.product_folders import catalog, revise_product_folders

ORIGINAL = ('This section documents the SAS Product Bundle installation folders that were created during the SAS installation process. '
            'This is a list of ALL installation folders associated with a Product Bundle. '
            'The locations provided are obtained from the SAS Registry and may not provide the complete path. '
            'The installation folders are sorted by SAS Product Bundle Name.')
PREFIXES = ('SAS installation folder:', 'SAS Product installation folder:', 'SAS configuration folder:')


def sample(path, host):
    path.mkdir()
    (path / (host + '.response')).write_text('os.localhost.host.name=' + host + '\n')
    xml = '<Registry><Key name="Machine"><Key name="INSTALL"><Key name="lax">'
    for product in ['Zeta', 'Alpha']:
        xml += ('<Key name="' + product + '"><Key name="9.4">'
                '<Value name="displayname" data="' + product + '"/>'
                '<Value name="location" data="/sas/' + host + '/' + product + '"/></Key></Key>')
    xml += '</Key></Key></Key></Registry>'
    (path / (host + '.xml')).write_text(xml)
    return analyze_sources(path, client='Example', environment='TEST', source_bindings={host + '.xml': host})


def sections(nodes):
    start = next(i for i,n in enumerate(nodes) if text_of(n).strip() == 'Configuration Details')
    return [i for i in range(start+1,len(nodes)) if text_of(nodes[i]).startswith('SAS Product Bundle installation folders (')]


@pytest.mark.parametrize('count', [1, 2])
def test_full_generation_literal_original_prose_no_transplanted_paragraphs(tmp_path, count):
    bundles = [sample(tmp_path / str(i), 'node-' + str(i)) for i in range(count)]
    bundle = consolidate(bundles) if count > 1 else bundles[0]
    doc = tmp_path / 'full.docx'; result = generate_report(bundle, doc)
    assert text_of(etree.fromstring(catalog()['paragraph_xml'].encode())) == ORIGINAL
    with ZipFile(doc) as z:
        nodes = list(etree.fromstring(z.read('word/document.xml')).find('w:body',NS))
    assert len(sections(nodes)) == count
    for i in sections(nodes):
        assert text_of(nodes[i+1]) == ORIGINAL
        assert text_of(nodes[i+2]) == ''
        assert text_of(nodes[i+4]).startswith('SAS Product Hot Fixes installed (')
        rows = nodes[i+3].findall('w:tr',NS)
        assert [text_of(r.find('w:tc',NS)) for r in rows] == ['SAS Product Bundle','Alpha','Zeta']
    assert not any(text_of(n).startswith(PREFIXES) for n in nodes)
    assert len(result['product_folders_mapping']['hosts']) == count


def legacy_document(tmp_path, extra_text=None):
    bundle = sample(tmp_path / 'input', 'node-a')
    doc = tmp_path / 'generated.docx'; generate_report(bundle,doc)
    with ZipFile(doc) as z:
        parts = {n:z.read(n) for n in z.namelist()}
    tree = etree.fromstring(parts['word/document.xml']);body=tree.find('w:body',NS);i=sections(list(body))[0]
    body[i+1].find('.//w:t',NS).text='Unauthorized abbreviated prose.'
    table=body[i+3];data_rows=table.findall('w:tr',NS)[1:]
    for r in data_rows:table.remove(r)
    for r in reversed(data_rows):table.append(r)
    for offset,prefix in enumerate(PREFIXES):
        p=etree.Element(f'{{{W}}}p');r=etree.SubElement(p,f'{{{W}}}r');t=etree.SubElement(r,f'{{{W}}}t');t.text=prefix+' /extra/path'
        if offset == 0 and extra_text:t.text=extra_text
        body.insert(i+4+offset,p)
    parts['word/document.xml']=etree.tostring(tree,encoding='UTF-8')
    base=tmp_path/'legacy.docx'
    with ZipFile(base,'x',ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
    return bundle,base


def test_targeted_correction_preserves_cells_styles_and_all_unrelated_content(tmp_path):
    bundle,base=legacy_document(tmp_path);output=tmp_path/'corrected.docx'
    result=revise_product_folders(bundle,base,output);validation=result['validation']
    assert validation['status']=='passed' and len(validation['removed_original_body_indices'])==3
    with ZipFile(base) as a,ZipFile(output) as b:
        assert all(a.read(n)==b.read(n) for n in a.namelist() if n!='word/document.xml')
        old,new=a.read('word/document.xml'),b.read('word/document.xml')
        oldspans,newspans=body_child_spans(old),body_child_spans(new)
        retained=[i for i in range(len(oldspans)) if i not in validation['removed_original_body_indices']]
        assert len(retained)==len(newspans)
        for i,(v,w) in zip(retained,newspans):
            x,y=oldspans[i]
            if i not in validation['changed_original_body_indices']:assert old[x:y]==new[v:w]
        nodes=list(etree.fromstring(new).find('w:body',NS));i=sections(nodes)[0]
        assert text_of(nodes[i+1])==ORIGINAL
        assert text_of(nodes[i+4]).startswith('SAS Product Hot Fixes installed (')
        rows=nodes[i+3].findall('w:tr',NS)
        assert [[text_of(c) for c in r.findall('w:tc',NS)] for r in rows[1:]]==[
            ['Alpha','/sas/node-a/Alpha'],['Zeta','/sas/node-a/Zeta']]
    with pytest.raises(FileExistsError):revise_product_folders(bundle,base,output)


def test_unknown_paragraph_cannot_be_silently_removed(tmp_path):
    bundle,base=legacy_document(tmp_path,extra_text='Owner-specific paragraph requiring review.')
    with pytest.raises(ValueError,match='Unrecognized content'):
        revise_product_folders(bundle,base,tmp_path/'not-created.docx')
    assert not (tmp_path/'not-created.docx').exists()

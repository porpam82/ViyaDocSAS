"""Original installation prose survives missing fields and old diagnostics."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree

from app.documents.text_ranges import text_of
from app.documents.word import body_child_spans
from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.installation import InstallationData, introduction_positions, revise_installation_introductions
from app.platforms.sas94.report import Resolver, NS, generate_report
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_licensing import data


def inputs(tmp_path):
    data(tmp_path)
    path=tmp_path/'registry.xml'
    path.write_text(path.read_text().replace('<Key name="COMMON">','<Key name="COMMON"><Value name="install_user" data="sas"/>'))
    return analyze_sources(tmp_path,client='Example Customer',environment='Pre-production')


def test_only_environment_specific_values_change_and_old_summary_cannot_override(tmp_path):
    bundle=inputs(tmp_path)
    for key in ['deployment.distribution_summary','engagement.installation_execution_summary']:
        bundle['facts'].append({'key':key,'value':'Replace the report with diagnostics','status':'confirmed'})
    model=InstallationData(Resolver(bundle,{'deployment.distribution_summary':'Manual free-form text'}))
    assert model.resolve('engagement.installation_execution_summary')['value']==(
        'The SAS software, and the required third party software, installations were performed using the SAS installation account (sas) on the Pre-production servers.  ')
    record=model.resolve('deployment.distribution_summary')
    assert record['value']=='The installation and configuration of SAS 9.4 TS1M9, Rev. 940_26w38 was distributed among the following machines and configurations: '
    assert record['method']=='template_standard' and record['sources'][0]['type']=='template_standard'
    assert all(r['sources'] for r in record['dynamic_fields'].values())


def test_missing_fields_keep_standard_sentences_and_highlight_only_gaps(tmp_path):
    bundle=inputs(tmp_path)
    bundle['facts']=[f for f in bundle['facts'] if f.get('key') not in {'sas.installer_account','order.ship_event'}]
    model=InstallationData(Resolver(bundle,{}))
    assert '(To be confirmed) on the Pre-production servers.  ' in model.resolve('engagement.installation_execution_summary')['value']
    assert 'SAS 9.4 TS1M9, Rev. To be confirmed was distributed' in model.resolve('deployment.distribution_summary')['value']
    # Missing-field formatting checked without modifying evidence consistency.
    from app.platforms.sas94.installation import fill_standard_paragraph
    p=etree.Element('{'+NS['w']+'}p')
    fill_standard_paragraph(p,'engagement.installation_execution_summary',model.resolve('engagement.installation_execution_summary'))
    marked=p.xpath('.//w:r[w:rPr/w:highlight[@w:val="yellow"]]',namespaces=NS)
    assert ''.join(text_of(r) for r in marked)=='To be confirmed'


def test_conflicting_or_unobserved_installer_is_not_collector_user(tmp_path):
    bundle=inputs(tmp_path);fact=next(f for f in bundle['facts'] if f['key']=='sas.installer_account')
    bundle['facts'].append(dict(deepcopy(fact),value='other-sas-user'))
    assert InstallationData(Resolver(bundle,{})).installer()['status']=='conflict'
    bundle['facts'].pop();fact['evidence_class']='live_system'
    assert InstallationData(Resolver(bundle,{})).installer()['value'] is None
    fact['evidence_class']='installation_registry'
    bundle['hosts'].append({'hostname':'unobserved-tier'})
    assert InstallationData(Resolver(bundle,{})).installer()['value'] is None


def test_only_two_paragraphs_change_and_original_run_format_is_restored(tmp_path, constructed_sas94_template):
    bundle=inputs(tmp_path/'inputs');out=tmp_path/'revised.docx'
    result=revise_installation_introductions(bundle,constructed_sas94_template,out)
    assert result['validation']['formatting']['status']=='passed'
    with ZipFile(constructed_sas94_template) as z:old={n:z.read(n) for n in z.namelist()}
    with ZipFile(out) as z:new={n:z.read(n) for n in z.namelist()}
    assert {n for n in old if old[n]!=new[n]}=={'word/document.xml'}
    a,b=old['word/document.xml'],new['word/document.xml']
    positions=introduction_positions(etree.fromstring(a));pa,pb=body_child_spans(a),body_child_spans(b)
    assert len(pa)==len(pb)
    for i in range(len(pa)):
        if i not in positions:assert a[slice(*pa[i])]==b[slice(*pb[i])]
    body=etree.fromstring(b).find('w:body',NS)
    assert len(body[max(positions)].findall('w:r',NS))==3


def test_full_generation_uses_identical_standard_paragraphs(tmp_path, constructed_sas94_template):
    bundle=inputs(tmp_path/'inputs');a=tmp_path/'full.docx';b=tmp_path/'targeted.docx'
    result=generate_report(bundle,a);revise_installation_introductions(bundle,constructed_sas94_template,b)
    paragraphs=[]
    for path in [a,b]:
        with ZipFile(path) as z:tree=etree.fromstring(z.read('word/document.xml'))
        body=tree.find('w:body',NS)
        paragraphs.append([text_of(body[i]) for i in introduction_positions(tree)])
    assert paragraphs[0]==paragraphs[1]
    assert result['installation_introductions_mapping']['fields'][0]['record']['dynamic_fields']['sas.installer_account']['value']=='sas'

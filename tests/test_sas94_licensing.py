"""Licence-site mapping, original table mechanics and portable input coverage."""
from copy import deepcopy
from zipfile import ZipFile
import json

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.documents.word import body_child_spans
from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.licensing import LicenseData, revise_licenses, licensing_bounds
from app.platforms.sas94.report import Resolver, generate_report, NS
from tests.test_sas94_engagement import revision_bundle


SID = """Order=TEST01
Release=9.4
SITEINFO NAME='Licensed Site' SITE=12345678 OSNAME='LIN X64';
BIRTHDAY='01JAN2026'D;
EXPIRE='14DEC2026'D;
$_Filename=tletter.txt
$_Stream=BEGIN
Base SAS\t14DEC2026
SAS Metadata Server\t14DEC2026
$_Stream=END
"""


def data(tmp_path):
    revision_bundle(tmp_path)
    (tmp_path/'SAS94_test.txt').write_text(SID)
    # Real-shaped registry release observation, bound to the same order source.
    (tmp_path/'registry.xml').write_text('''<Registry><Key name="Machine"><Key name="COMMON"><Value name="last_order" data="TEST01"/></Key>
    <Key name="INSTALL"><Key name="lax"><Key name="base"><Key name="9.4"><Key name="maintenance"><Key name="1"><Value name="displayname" data="9.4_M9"/></Key></Key></Key></Key></Key></Key></Key></Registry>''')
    return analyze_sources(tmp_path,client='Example Customer',environment='TEST', source_bindings={'SAS94_test.txt':'node-a'})


def test_licence_fields_preserve_their_meaning_and_source(tmp_path):
    bundle=data(tmp_path); model=LicenseData(Resolver(bundle,{})); row=model.groups[0]
    assert model.resolve('site_name',row)['value']=='Licensed Site'
    assert model.resolve('technical_support_site_number',row)['value']=='12345678'
    expiration=model.resolve('expiration_date',row)
    assert expiration['value']=='14DEC2026' and expiration['raw_value']=='2026-12-14'
    assert expiration['sources'][0]['locator']=='license-field:expiry_date'
    assert expiration['sources'][0]['line']==5
    assert model.resolve('operating_system',row)['value']=='Linux for x64'
    assert model.resolve('contracts_site_number',row)['value'] is None
    assert model.resolve('internal_reference',row)['value']=='SAS 9.4 TS1M9, Rev. 940_26w38'
    assert model.summary()['value']=='Example Customer has licensed the following SAS® Software for the Test Environment on Linux for x64 servers:'
    assert [r['value'] for r in model.products(row)]==['Base SAS','SAS Metadata Server']
    assert all(p['sources'][0]['locator'].startswith('tletter:line:') for p in model.products(row))


def test_contract_identifier_is_explicit_and_bound_to_order_and_site(tmp_path):
    bundle=data(tmp_path)
    answers={'licenses[TEST01/12345678].contracts_site_number':{'value':'998877','provided_by':'Contract contact'}}
    model=LicenseData(Resolver(bundle,answers)); record=model.contracts(model.groups[0])
    assert record['value']=='998877' and record['sources'][0]['provided_by']=='Contract contact'
    other=LicenseData(Resolver(bundle,{'licenses[OTHER01/12345678].contracts_site_number':'112233'}))
    assert other.contracts(other.groups[0])['value'] is None
    invalid=LicenseData(Resolver(bundle,{'licenses[TEST01/12345678].contracts_site_number':'000'}))
    assert invalid.contracts(invalid.groups[0])['value'] is None


def test_duplicate_files_do_not_duplicate_sites_or_products_but_keep_sources(tmp_path):
    bundle=data(tmp_path)
    second=deepcopy(bundle['inventories']['licenses'][0]); second['source']['source_id']='copy-of-sid'
    bundle['inventories']['licenses'].append(second)
    for product in deepcopy(bundle['inventories']['licensed_products']):
        product['source']['source_id']='copy-of-sid'
        bundle['inventories']['licensed_products'].append(product)
    model=LicenseData(Resolver(bundle,{})); assert len(model.groups)==1
    assert [p['value'] for p in model.products(model.groups[0])]==['Base SAS','SAS Metadata Server']
    assert len(model.products(model.groups[0])[0]['sources'])==2
    second['expiry_date']='2027-12-14'
    model=LicenseData(Resolver(bundle,{}))
    assert model.resolve('expiration_date',model.groups[0])['status']=='conflict'
    assert model.products(model.groups[0])[0]['value'] is None


def test_licences_for_different_tiers_are_not_merged_or_cross_populated(tmp_path):
    bundle=data(tmp_path)
    row=deepcopy(bundle['inventories']['licenses'][0]); row.update(site_number='87654321',order_number='OTHER01')
    row['source']['source_id']='other-source'; bundle['inventories']['licenses'].append(row)
    product=deepcopy(bundle['inventories']['licensed_products'][0]); product.update(name='Other Licensed Product',site_number='87654321')
    product['source']['source_id']='other-source';bundle['inventories']['licensed_products'].append(product)
    model=LicenseData(Resolver(bundle,{})); assert len(model.groups)==2
    assert [p['value'] for p in model.products(model.groups[1])]==['Other Licensed Product']
    reference=model.internal_reference(model.groups[1])
    assert reference['status']=='partial' and '940_26w38' not in reference['value']


def test_targeted_and_full_generation_share_rules_and_preserve_other_pages(tmp_path):
    bundle=data(tmp_path/'input'); base=tmp_path/'base.docx'; revised=tmp_path/'revised.docx'
    full=generate_report(bundle,base); result=revise_licenses(bundle,base,revised)
    assert full['licensing_mapping']['template_page']==9
    assert result['validation']['formatting']['status']=='passed'
    with ZipFile(base) as b,ZipFile(revised) as a:
        assert b.namelist()==a.namelist()
        assert all(a.read(n)==b.read(n) for n in b.namelist() if n!='word/document.xml')
        before,after=b.read('word/document.xml'),a.read('word/document.xml')
        s,e=licensing_bounds(etree.fromstring(before)); x,y=body_child_spans(before),body_child_spans(after)
        assert before[:x[s][0]]==after[:y[s][0]] and before[x[e-1][1]:]==after[y[e-1][1]:]
        nodes=list(etree.fromstring(after).find('w:body',NS))[s:e]; text=''.join(text_of(n) for n in nodes)
        assert '14DEC2026' in text and 'Rev. 940_26w38' in text and 'Por confirmar' not in text
        assert 'Contracts Site Number' not in text and 'To be confirmed' not in text
        assert sum(len(n.xpath('.//w:highlight[@w:val="yellow"]',namespaces=NS)) for n in nodes)==0
    with pytest.raises(FileExistsError): revise_licenses(bundle,base,revised)


def test_no_licence_does_not_borrow_products_or_platform_from_template(tmp_path):
    bundle=revision_bundle(tmp_path); model=LicenseData(Resolver(bundle,{}))
    assert not model.groups and model.products({})[0]['value'] is None
    assert 'To be confirmed' in model.summary()['value']
    assert 'Microsoft Windows' not in json.dumps(model.mapping())


def test_targeted_revision_can_add_a_tier_without_changing_following_xml(tmp_path):
    inputs=tmp_path/'input'; original=data(inputs); base=tmp_path/'base.docx'
    generate_report(original,base)
    (inputs/'SAS94_second.txt').write_text(SID.replace('TEST01','OTHER01').replace('12345678','87654321').replace('SAS Metadata Server','Other Licensed Product'))
    # A second supplied file alone does not establish a deployed tier.
    second=inputs/'second'
    second.mkdir()
    (second/'registry.xml').write_text((inputs/'registry.xml').read_text().replace('TEST01','OTHER01'))
    extended=analyze_sources(inputs,client='Example Customer',environment='TEST',
                             source_bindings={'SAS94_test.txt':'node-a','SAS94_second.txt':'node-b'})
    revised=tmp_path/'two-tiers.docx'; revise_licenses(extended,base,revised)
    with ZipFile(base) as before,ZipFile(revised) as after:
        a,b=before.read('word/document.xml'),after.read('word/document.xml')
        x,y=licensing_bounds(etree.fromstring(a)),licensing_bounds(etree.fromstring(b))
        old,new=body_child_spans(a),body_child_spans(b)
        assert a[:old[x[0]][0]]==b[:new[y[0]][0]] and a[old[x[1]-1][1]:]==b[new[y[1]-1][1]:]
        nodes=list(etree.fromstring(b).find('w:body',NS))[y[0]:y[1]]
        tables=[n for n in nodes if n.tag.endswith('}tbl')]
        assert len(tables)==2
        first=next(t for t in tables if '12345678' in text_of(t))
        second=next(t for t in tables if '87654321' in text_of(t))
        assert 'Other Licensed Product' not in text_of(first) and 'Other Licensed Product' in text_of(second)


def test_existing_shell_projection_collects_licence_fields_and_product_names():
    from tests.test_sas94_shell_files import parse,values
    rows,output=parse(SID,'sid')
    licences=values(rows,'sas.supplied_license')
    assert licences and licences[0]['site_number']=='12345678'
    assert licences[0]['expiry_date']=='2026-12-14'
    assert 'SAS Metadata Server' in output


def test_lsf_and_sas_same_site_and_platform_are_separate(tmp_path):
    from app.platforms.sas94.software_order import SoftwareOrderData
    bundle = data(tmp_path)
    inv = bundle['inventories']
    lsf = deepcopy(inv['licenses'][0])
    lsf['source'].update(path='/media/sid_files/LSF94_example.txt', source_id='lsf-copy')
    lsf.update(evidence_class='supplied_license', expiry_date='2021-04-02')
    inv['licenses'].insert(0, lsf)
    resolver = Resolver(bundle,{})
    model = LicenseData(resolver)
    assert len(model.groups) == 2 and len(model.report_groups) == 1
    fields = [item['field'] for item in model.mapping()['fields']]
    assert len(fields) == len(set(fields)) and not any('licenses[LSF/' in key for key in fields)
    assert not model.products(lsf)[0]['value']
    product = deepcopy(inv['licensed_products'][0])
    product.update(source=lsf['source'], name='Independent LSF product', field_sources={})
    inv['licensed_products'].append(product)
    from app.platforms.sas94.cover import CoverData
    assert 'Independent LSF product' not in {row['value'] for row in CoverData(resolver).products}
    assert not model.products(lsf)[0]['value']  # A distribution list is insufficient.
    lsf['license_family'] = 'LSF'
    assert [r['value'] for r in LicenseData(resolver).products(lsf)] == ['LSF']
    assert [r['value'] for r in model.products(inv['licenses'][1])] == ['Base SAS','SAS Metadata Server']
    assert SoftwareOrderData(resolver).resolve('software_order.expiration_date')['value']=='2026-12-14'


def test_shared_product_letters_retain_separate_family_sources_and_unique_cover(tmp_path):
    from app.platforms.sas94.cover import CoverData
    from app.platforms.sas94.licensing import is_lsf_sid

    data(tmp_path)
    (tmp_path/'LSF94_example.txt').write_text(SID.replace("EXPIRE='14DEC2026'", "EXPIRE='01JAN2000'"))
    bundle = analyze_sources(tmp_path, client='Example Customer', environment='TEST', source_bindings={'SAS94_test.txt':'node-a'})
    resolver = Resolver(bundle, {})
    model = LicenseData(resolver)
    assert {is_lsf_sid(g) for g in model.groups} == {True, False}
    assert len(model.groups) == 2 and len(model.report_groups) == 1
    names = ['Base SAS', 'SAS Metadata Server']
    from app.platforms.sas94.commercial_licences import combine_sites
    for group in combine_sites(model, [dict(g, _fields={}) for g in model.groups]):
        filename = 'LSF94_example.txt' if is_lsf_sid(group) else 'SAS94_test.txt'
        source = next(s for s in bundle['sources'] if s['path'].endswith(filename))
        products = model.products(group)
        assert [p['value'] for p in products] == names
        for product in products:
            assert {(s['source_id'], s['sha256']) for s in product['sources']} == {
                (source['id'], source['sha256'])}
    assert sorted(p['value'] for p in CoverData(resolver).products) == names

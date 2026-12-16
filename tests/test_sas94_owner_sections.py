"""Section fragments only, with synthetic alternate installation evidence."""
from hashlib import sha256
from zipfile import ZipFile

import pytest
from lxml import etree

from app.documents.text_ranges import text_of
from app.platforms.sas94.architecture import ArchitectureData, apply_architecture, validate_architecture
from app.platforms.sas94.commercial_sites import media_sites
from app.platforms.sas94.evidence import consolidate
from app.platforms.sas94.installation_distribution import DistributionData, render_host
from app.platforms.sas94.licensing import LicenseData
from app.platforms.sas94.physical_diagram import render_pages
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import Resolver, NS
from app.platforms.sas94.shell_collection import _installation_settings
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_licensing import data
from tests.test_sas94_order_email import input_mail, BODY
from tests.test_sas94_licence_registry_generation import data as registry, adapt, HOST
from tests.test_sas94_multihost_word import installation
from tests.test_sas94_setinit_products import run, HEADER, PRODUCTS


def test_order_mail_overrides_only_its_matching_site_fields(tmp_path):
    sid = data(tmp_path/'sid')
    body = BODY.replace('Site Name: Example Site', 'Site Name: Example Site\nLicensed Product: Suite Alpha\nInternal Reference: SAS 9.4 TS1M9, Rev. 940_26w38')
    bundle = consolidate([sid, input_mail(tmp_path, body)])
    model = LicenseData(Resolver(bundle, {}))
    group, = model.report_groups
    assert model.resolve('site_name', group)['value'] == 'Example Site'
    assert model.resolve('internal_reference', group)['sources'][0]['path'].endswith('.msg')
    assert model.resolve('expiration_date', group)['value'] == '01JAN2027'
    assert model.resolve('operating_system', group)['value'] == 'Linux for x64'
    product, = model.products(group)
    assert product['value'] == 'Suite Alpha' and product['sources'][0]['path'].endswith('.msg')
    assert model.resolve('expiration_date', model.groups[0])['value'] == '14DEC2026'
    assert 'PRIVATE_' not in str(model.mapping())
    other = consolidate([sid, input_mail(tmp_path, body.replace('12345678', '87654321'))])
    model = LicenseData(Resolver(other, {}))
    assert model.resolve('expiration_date', model.report_groups[0])['value'] == '14DEC2026'


@pytest.mark.parametrize('name', ['soi.html', 'ordersummary.html', 'order.xml', 'order_ext.xml'])
def test_commercial_site_block_never_promotes_components_or_keys(name):
    if name.endswith('.xml'):
        root = name.split('.')[0]
        raw = (f'<{root} number="ALT11"><sids><sid setnumid="8888" fmtype="SAS" '
               f'expiration_date="05JAN2032"><prod name="PRIVATE_COMPONENT"/></sid></sids></{root}>')
    else:
        raw = '<table>' + ''.join('<tr><td>'+k+'</td><td>'+v+'</td></tr>' for k,v in [
            ('Order Number','ALT11'), ('Technical Support Site Number','8888'),
            ('Installation Key','PRIVATE_KEY'), ('Expiration Date','05JAN2032')]) + '</table>'
    fields = list(media_sites('/media/ALT11/'+name, raw.encode()))
    assert [f['value'] for f, line in fields if line] == ['2032-01-05']
    assert not list(media_sites('/media/OTHER/'+name, raw.encode()))


def test_local_runtime_links_release_without_replacing_applied_expiry():
    package = registry()
    def fact(key, value, path, kind):
        package['facts'].append(dict(key=key, value=value, host=HOST, status='confirmed',
            evidence_class=kind, source=dict(file=path, sha256='d'*64, line=4, locator=key)))
    fact('sas.home','/synthetic/home','/synthetic/home/deploymntreg/registry.xml','installation_registry')
    fact('configuration.sid.site.num','12345678','/synthetic/home/install.properties','file_configuration')
    fact('sas.license',dict(site_number='12345678',platform='LIN X64',expiry_date='2032-11-02'),
         '/capture/setinit.log','sas_session')
    model = LicenseData(Resolver(adapt(package), {}))
    runtime, = model.runtime
    site, = model.report_groups
    assert not runtime.get('order_number')
    assert model.internal_reference(runtime)['dynamic_fields']['sas.release']['value'] == 'SAS 9.4 TS1M9'
    assert model.resolve('expiration_date', site)['value'] == '02NOV2032'
    assert model.resolve('expiration_date', runtime)['value'] == '02NOV2032'
    package['facts'][-4]['value'].pop('expiry_date')
    model = LicenseData(Resolver(adapt(package), {}))
    assert model.resolve('expiration_date', model.report_groups[0])['value'] == '02NOV2032'
    package['facts'][-2]['value'] = '99999'
    model = LicenseData(Resolver(adapt(package), {}))
    assert len(model.report_groups) == 1 and model.internal_reference(model.runtime[0])['status'] == 'partial'


def test_status_lines_remain_in_raw_runtime_only(tmp_path):
    text = HEADER + PRODUCTS + '---Unused OLAP Slot       27FEB2027 (CPU A)\n---Available for conditional setinit       27FEB2027 (CPU A)\n'
    _, _, model, runtime = run(tmp_path, text)
    assert len(model.runtime_products(runtime)) == 4
    assert [p['value'] for p in model.products(runtime)] == ['Synthetic Runtime Product One', 'Synthetic Runtime Product Two']


@pytest.mark.parametrize('count', [1, 3, 10])
def test_one_controlled_inline_image_includes_combined_roles(tmp_path, count):
    bundle, _ = installation(tmp_path, count)
    mapping = ArchitectureData(Resolver(bundle, {})).mapping()
    with ZipFile(DEFAULT_TEMPLATE) as z:
        parts = {k:z.read(k) for k in ('word/document.xml','word/_rels/document.xml.rels')}
    tree = etree.fromstring(parts['word/document.xml'])
    apply_architecture(parts, tree, mapping)
    parts['word/document.xml'] = etree.tostring(tree)
    assert validate_architecture(parts, mapping)['panel_count'] == 1
    page, = render_pages(mapping)
    assert page['plan']['size'][1] <= 1900
    assert len(page['plan']['cards']) == count
    assert b'#c1e6f3' in page['svg'] and b'#e6f3f6' in page['svg']
    assert b'/opt/sas' not in page['svg'] and b'SASHome:' not in page['svg']
    labels = ''.join(item['text'] for item in page['plan']['labels'])
    for host in mapping['hosts']:
        assert labels.count('Host: '+host['hostname']['value']) == 1
        assert all(role['value'] in labels for role in host['roles'])
    assert not any(term in labels for term in ('[observed]', '[configured]', 'proof', 'not verified', 'certify'))
    if count == 10:
        mapping['hosts'] *= 4
        with pytest.raises(ValueError, match='readable'):
            render_pages(mapping)


def test_scoped_login_keys_retain_distinct_purposes_no_credentials():
    package = registry()
    for component, raw in [
            ('mmapi', b'dbms.mmapi.userid=alternate\ndbms.mmapi.password=PRIVATE_VALUE'),
            ('dcmcommid', b'dbms.dcmcommid.userid=alternate\ndbms.mmapi.userid=unrelated'),
            ('jobmntrsvc', b'jobmntrsvc.dbuser.userid=one\njobmntrsvc.dbuser.userid=two'),
            ('dmrmdtmid', b'dmrmdtmid.user.userid={SAS002}PRIVATE_HASH'),
            ('dmrdmmid', b'dmrdmmid.database.admin.userid=alternate\nuser.token=PRIVATE_TOKEN')]:
        path = '/opt/branch/Lev8/Utilities/'+component+'.configuration.properties'
        for key,value,line,locator in _installation_settings(path,raw):
            package['facts'].append(dict(key=key,value=value,host=HOST,status='confirmed',
                evidence_class='file_configuration',source=dict(file=path,sha256=sha256(raw).hexdigest(),
                                                               line=line,locator=locator)))
        assert not list(_installation_settings(path.replace('Lev8','backup'),raw))
    bundle = adapt(package)
    nodes, mapping = render('identities', RemainingData(Resolver(bundle, {})))
    pairs = [[text_of(c) for c in row.findall('w:tc',NS)] for n in nodes for row in n.findall('w:tr',NS)]
    assert pairs[0] == ['SAS Usage','User_ID']
    assert len(pairs) == 4 and len({u for u,v in pairs[1:] if v=='alternate'}) == 3
    assert 'PRIVATE' not in str(mapping) and 'unrelated' not in str(mapping)


def test_depot_inventory_requires_machine_attribution_for_resources():
    bundle = adapt(registry())
    base = next(f for f in bundle['facts'] if f['key']=='software_order.order_number')
    bundle['facts'].append(dict(base,key='sas.depot',value='/synthetic',evidence_class='manual_user'))
    model = DistributionData(Resolver(bundle, {}))
    def resources():
        return [text_of(node) for node,i,e in render_host(model,HOST,etree.Element('heading')) if i==187]
    assert model.path('sid_file', HOST)['resource_basis'] == 'supplied_entitlements'
    assert resources() == []
    bundle['facts'].append(dict(base,key='sas.sid_file',value='/synthetic/licenses/selected.txt',
                                evidence_class='manual_user'))
    model = DistributionData(Resolver(bundle, {}))
    assert resources() == ['/synthetic/licenses/selected.txt']


def test_html_site_and_mail_precedence_with_platform_guard(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    data(tmp_path)
    root = tmp_path/'install_doc'/'TEST01'
    root.mkdir(parents=True)
    (root/'soi.html').write_text('<table>' + ''.join('<tr><td>'+k+'</td><td>'+v+'</td></tr>' for k,v in [
        ('Order Number','TEST01'), ('Technical Support Site Number','12345678'),
        ('Site Name','Site from media'), ('Operating System','LIN X64'),
        ('Expiration Date','05JAN2032'), ('Licensed Product','Media Suite')]) + '</table>')
    sid = analyze_sources(tmp_path, client='Example Customer', environment='TEST', source_bindings={'SAS94_test.txt':'node-a'})
    for platform, expected in [('LIN X64','01JAN2027'),('WX64','05JAN2032')]:
        body = BODY.replace('Site Name: Example Site','Operating System: '+platform)
        model = LicenseData(Resolver(consolidate([sid,input_mail(tmp_path,body)]), {}))
        site, = model.report_groups
        assert model.resolve('site_name',site)['value'] == 'Site from media'
        assert model.resolve('expiration_date',site)['value'] == expected
        assert [p['value'] for p in model.products(site)] == ['Media Suite']


def test_lsf_commercial_letter_never_supplies_operational_expiration(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    from tests.test_sas94_licensing import SID
    raw = 'License_prod=LSF\n' + SID.replace("EXPIRE='14DEC2026'D;", '') + "EXPIRE='21JAN2030'D;"
    (tmp_path/'SAS94_copy.txt').write_text(raw)
    model = LicenseData(Resolver(analyze_sources(tmp_path,client='Example',environment='TEST'),{}))
    assert not model.report_groups
    from app.platforms.sas94.commercial_licences import combine_sites
    site, = combine_sites(model, [dict(model.groups[0], _fields={})])
    assert [p['value'] for p in model.products(site)] == ['Base SAS', 'SAS Metadata Server']
    assert model.resolve('expiration_date', site)['value'] == '14DEC2026'
    assert not model.resolve('expiration_date', model.groups[0])['value']


def test_explicit_commercial_site_does_not_need_runtime_or_sid(tmp_path):
    sid = data(tmp_path/'sid')
    sid['inventories']['licenses'].clear()
    sid['inventories']['licensed_products'].clear()
    mail = input_mail(tmp_path, BODY.replace('Site Name: Example Site',
        'Site Name: Example Site\nLicense Family: SAS\nOperating System: LIN X64\nLicensed Product: Suite Gamma'))
    assert not LicenseData(Resolver(consolidate([sid, mail]), {})).report_groups
    from app.platforms.sas94.evidence import analyze_sources
    mail = analyze_sources(tmp_path/'order.msg', client=sid['client'], environment=sid['environment'],
                           source_bindings={'order.msg':'node-a'})
    model = LicenseData(Resolver(consolidate([sid, mail]), {}))
    group, = model.report_groups
    assert group['site_number'] == '12345678'
    assert [p['value'] for p in model.products(group)] == ['Suite Gamma']
    assert not model.runtime

"""Portable, private fixture archives. No customer paths or licence material."""
from hashlib import sha256
import json

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.licensing import LicenseData, configured_license_records
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.software_order import SoftwareOrderData
from tests.test_sas94_automatic_resources import collect, put
from tests.test_sas94_shell_entry import package, run, tools_path
from tests.test_sas94_shell_files import parse


def date_record(stamp, *, filename='order.xml', number='BUILD7', explicit=None):
    raw = f'<order number="{number}" time="{stamp}"/>'
    rows, _ = parse(raw, 'xml', source='/alternate/order_data/'+number+'/'+filename)
    if explicit:
        rows.extend(parse(f'<order_ext number="{number}" order_date="{explicit}"/>',
                          'xml', source='/alternate/order_data/'+number+'/order_ext.xml')[0])
    rows.append(dict(key='sas.order', value='BUILD7', status='confirmed', host='other.test',
                     source=dict(file='/custom/registry.xml', sha256='c'*64, line=4),
                     evidence_class='installation_registry'))
    bundle = _adapt_collection(dict(client='Example', environment='TEST', hostname='other.test',
                                    facts=rows, collection_id='media'),
                               dict(path='legacy.json', sha256='b'*64))
    return SoftwareOrderData(Resolver(bundle, {})).resolve('software_order.order_date')


@pytest.mark.parametrize('bad', ['202302291405', '20251301', '20010100', '20231', '20250707x', '2025-01-02'])
def test_order_time_rejects_bad_calendar_or_format(bad):
    assert date_record(bad)['value'] is None


def test_order_time_requires_matching_order_and_only_fills_absent_explicit_date():
    stamp = '20240229163000123'
    record = date_record(stamp)
    assert record['value'] == '29/02/2024'
    assert record['date_basis'] == {'BUILD7': 'order_xml_time_fallback'}
    assert record['sources'][0]['locator'] == '/order[1]/@time'
    assert date_record(stamp, number='OTHER')['value'] is None
    assert date_record(stamp, filename='order_ext.xml')['value'] is None
    assert date_record(stamp, explicit='2023-12-30')['value'] == '2023-12-30'


@pytest.mark.parametrize('with_xml', [False, True])
def test_html_sources_independent_with_split_key_and_unknown_installation(tmp_path, with_xml):
    depot = tmp_path/'media'
    put(tmp_path/'home/install.properties', f'sas.startup.location={depot}\n')
    put(tmp_path/'home/deploymntreg/registry.xml', '<Registry/>')
    (tmp_path/'config/Lev6').mkdir(parents=True)
    label = '<tr><td>Order Number</td><td>WAVE8</td></tr>'
    soi = put(depot/'install_doc/WAVE8/soi.html', label+'\n<tr>\n<td>SAS Installation\n'
              '<strong>Key:</strong></td>\n<td>NEVER_COPY</td>\n</tr>\n<p>Future technical field</p>')
    summary = put(soi.with_name('ordersummary.html'), label+'\n<p>Additional context</p>')
    if with_xml:
        put(depot/'order_data/WAVE8/order.xml', '<unexpected/>')
        put(depot/'order_data/WAVE8/order_ext.xml', '<order_ext number="WAVE8"/>')
    resolver, files = collect(tmp_path,'original')
    assert files[str(soi)]['content_status']=='sanitized'
    assert files[str(summary)]['content_status']=='original'
    if with_xml:
        for name in ('order.xml','order_ext.xml'):
            assert files[str(depot/'order_data/WAVE8'/name)]['content_status']=='original'
    result, = (tmp_path/'chosen results').glob('sas94-*/ficheiros')
    raw=(result/str(soi).lstrip('/')).read_bytes()
    assert b'NEVER_COPY' not in raw and b'Future technical field' in raw and label.encode() in raw
    assert (result/str(summary).lstrip('/')).read_bytes()==summary.read_bytes()
    assert not SoftwareOrderData(resolver).installed


@pytest.mark.parametrize('case', ['flex', 'letter', 'missing', 'excluded', 'link'])
def test_configured_licence_is_scoped_and_protected(tmp_path, case):
    grid=tmp_path/'custom/cluster/config'
    target=tmp_path/'shared licences'/('custom.lic' if case=='flex' else 'active.region')
    if case=='excluded':
        target=target.with_suffix('.key')
    put(grid/'lsf.conf',f'LSF_LICENSE_FILE="{target}"\n')
    put(tmp_path/'scheduler/js.conf',f'JS_LICENSE_FILE={target}\n')
    if case=='flex':
        put(target,'SERVER node PRIVATE_ACTIVATION\nINCREMENT accelerator lsf 2.3 7-jan-2031 5 SIGN=PRIVATE_ONE\n'
            'FEATURE ops lsf 2.3 permanent 7 PRIVATE_TWO\nFEATURE unrelated foreign 2.3 8-jan-2033 8 PRIVATE_THREE\n')
    elif case=='link':
        target.parent.mkdir()
        target.symlink_to(put(tmp_path/'other.lic','License_prod=LSF\n'))
    elif case!='missing':
        put(target,"License_prod=LSF\nSetnumid=90123\nOrder=EXAMPLE\n$_Filename=activation.sas\n"
            "EXPIRE='08APR2032'D; AUTHORIZATION=PRIVATE_EXAMPLE\n$_Filename=tletter.txt\n"
            "Base SAS\t14DEC2030\n")
    result,out=run(tmp_path,'--roles','grid','--grid-config',grid,'--pm-config',tmp_path/'scheduler',
                   '--skip-sas','--file-content','original',tools=tools_path(tmp_path,optional=('sha256sum',)))
    assert result.returncode==0,result.stderr
    folder,_,bundle=package(out)
    host=bundle['collection_packages'][0]['hostname']
    data=LicenseData(Resolver(bundle,{}))
    location=data.lsf_location(host)
    assert location['value']==str(target) and len(location['sources'])==2
    records=location['configured_records']
    assert not data.report_groups
    dest=folder/('ficheiros'+str(target))
    if case in {'excluded','missing','link'}:
        assert not dest.exists() and not records
        assert ('unsafe_or_excluded_configured_source' in (folder/'validation/events.jsonl').read_text()
                if case!='missing' else 'missing_or_unreadable' in (folder/'evidence/files.jsonl').read_text())
        return
    assert b'PRIVATE_' not in dest.read_bytes() and 'PRIVATE_' not in json.dumps(bundle)
    assert records and all(x['sources'][0]['sha256']==sha256(dest.read_bytes()).hexdigest() for x in records)
    assert all(x['sources'][0]['sanitized_from']['sha256']==sha256(target.read_bytes()).hexdigest() for x in records)
    if case=='flex':
        assert [x['value']['product'] for x in records]==['accelerator','ops']
        assert records[0]['value']['expiry_date']=='2031-01-07' and records[1]['value']['permanent']
    else:
        assert [x['value']['kind'] for x in records]==['License_prod','EXPIRE']
        assert records[1]['value']['expiry_date']=='2032-04-08'


def test_product_letter_dates_and_foreign_records_never_supply_lsf_expiry():
    assert list(configured_license_records(b"License_prod=SAS\nEXPIRE='28FEB2031'D;\n"))==[]
    assert list(configured_license_records(b"License_prod=LSF\nBase SAS\t27FEB2031\nEXPIRE='30FEB2031'D;\n"))==[
        ({'family':'LSF','kind':'License_prod','product':'LSF'},1)]


def test_licence_copy_requires_matching_original_bytes_and_capture(tmp_path):
    grid=tmp_path/'node-c/conf'
    depot=tmp_path/'dist'
    sid="""License_prod=LSF
Order=AB42
$_Filename=activation.sas
SITEINFO NAME='Example' SITE=65432 OSNAME='LIN X64';
EXPIRE='03JUL2033'D; AUTHORIZATION=PRIVATE_CODE
$_Filename=tletter.txt
$_Stream=BEGIN
Example product\t01JAN2027
$_Stream=END
"""
    target=put(tmp_path/'external/active.file',sid)
    put(grid/'lsf.conf',f'LSF_LICENSE_FILE={target}\n')
    put(depot/'order_data/AB42/order.xml','<order number="AB42"/>')
    matching=put(depot/'sid_files/renamed.txt',sid)
    put(depot/'sid_files/second.txt',sid.replace('03JUL2033','03JUL2034'))
    put(depot/'sid_files/other.txt',sid.replace('License_prod=LSF','License_prod=SAS'))
    result,out=run(tmp_path,'--roles','grid','--grid-config',grid,'--depot',depot,
                   '--skip-sas','--file-content','original',tools=tools_path(tmp_path,optional=('sha256sum',)))
    assert result.returncode==0,result.stderr
    directory,_,bundle=package(out)
    host=bundle['collection_packages'][0]['hostname']
    data=LicenseData(Resolver(bundle,{}))
    location=data.lsf_location(host)
    assert len(data.groups)==3 and not data.report_groups
    assert [s['path'] for s in location['matching_supplied_sources']]==[str(matching)]
    assert location['configured_records'][-1]['value']['expiry_date']=='2033-07-03'
    assert all(b'PRIVATE_CODE' not in p.read_bytes() for p in (directory/'ficheiros').rglob('*') if p.is_file())


def test_matching_order_email_beats_media_fallback(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources, consolidate
    from tests.test_sas94_order_email import input_mail
    from tests.test_sas94_licensing import data
    installed=data(tmp_path/'sid')
    xml=put(tmp_path/'order.xml','<order number="TEST01" time="203402282313"/>')
    media=analyze_sources(xml,client=installed['client'],environment=installed['environment'])
    def date_for(inputs):
        return SoftwareOrderData(Resolver(consolidate(inputs),{})).resolve('software_order.order_date')
    assert date_for([installed,media])['value']=='28/02/2034'
    result=date_for([installed,media,input_mail(tmp_path)])
    assert result['value']=='2026-10-07' and result['date_basis']=={'TEST01':'explicit_commercial_date'}


def test_unrecognised_child_media_and_second_hint_keep_independent_files(tmp_path):
    parent = tmp_path/'shared'
    other = tmp_path/'separate'
    put(tmp_path/'home/install.properties', f'sas.startup.location={parent}\n')
    put(tmp_path/'home/deploymntreg/registry.xml', '<Registry/>')
    put(tmp_path/'.sasappdata/SASDeploymentWizard/10/preferences.properties', f'LastSSDDir={other}\n')
    (tmp_path/'config/Lev13').mkdir(parents=True)
    paths = [
        put(parent/'a/install_doc/EAST7/soi.html', '<p>new format</p>'),
        put(parent/'b/order_data/WEST8/order_ext.xml', '<future/>'),
        put(other/'install_doc/SOUTH9/ordersummary.html', '<p>other order</p>'),
    ]
    resolver, files = collect(tmp_path, 'original')
    assert all(files[str(p)]['content_status'] == 'original' for p in paths)
    assert not SoftwareOrderData(resolver).installed


def test_html_redaction_preserves_unrelated_cells_and_line_numbers(tmp_path):
    from tests.test_sas94_original_export import invoke_helper, records
    html = (b'<p>Installation Key: PRIVATE_CODE</p><tr><td>Installation Key</td>\n'
            b'<td>PRIVATE_CODE</td><td>Other value</td></tr>\n<tr><td>Future field</td>')
    result, output, _ = invoke_helper(tmp_path, source='/depot/install_doc/ABC/soi.html',
                                      parser='order_summary', content=html)
    assert result.returncode == 0
    row, = records(output/'evidence/original-files.jsonl')
    body = (output/row['path']).read_bytes()
    assert b'PRIVATE_CODE' not in body
    assert b'Other value' in body.splitlines()[1] and b'Future field' in body.splitlines()[2]


def test_declared_family_takes_precedence_over_supplied_file_name(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    from app.platforms.sas94.licensing import is_lsf_sid
    from tests.test_sas94_licensing import SID
    put(tmp_path/'LSF94_copy.txt', 'License_prod=SAS\n' + SID)
    put(tmp_path/'SAS94_copy.txt', 'License_prod=LSF\n' + SID)
    model = LicenseData(Resolver(analyze_sources(tmp_path, client='Example', environment='TEST',
                                  source_bindings={'LSF94_copy.txt':'node-a'}), {}))
    assert {g['license_family']: is_lsf_sid(g) for g in model.groups} == {'LSF': True, 'SAS': False}
    assert len(model.report_groups) == 1


def test_flex_signature_continuations_are_protected_in_supplied_copies(tmp_path):
    from tests.test_sas94_original_export import invoke_helper, records
    content = b'FEATURE jobs lsf 2.0 4-mar-2030 3 \\\n SIGN="PRIVATE_SIGNATURE"\n'
    result, output, _ = invoke_helper(tmp_path, source='/depot/sid_files/active.txt',
                                      parser='sid', content=content)
    assert result.returncode == 0
    row, = records(output/'evidence/original-files.jsonl')
    raw = (output/row['path']).read_bytes()
    assert b'PRIVATE_SIGNATURE' not in raw
    assert list(configured_license_records(raw))[0][0]['expiry_date'] == '2030-03-04'


@pytest.mark.parametrize('row', [True, False])
def test_intro_referencing_separate_installation_key_needs_bounded_row(tmp_path, row):
    from tests.test_sas94_original_export import invoke_helper, records
    html = (b'<p>\nSee the <b>SAS installation key</b> below.\nPRIVATE_TAIL\n</p>\n'
            b'<table><tr><td>Order Number:</td><td>VARIANT7</td></tr>\n')
    if row:
        html += b'<tr><td><b>SAS Installation Key:</b></td><td>PRIVATE_CODE</td></tr>\n'
    html += b'<tr><td>Date:</td><td>May 2, 2031</td></tr></table>\n'
    _, output, _ = invoke_helper(tmp_path, source='/media/install_doc/VARIANT7/soi.html',
                                 parser='order_summary', content=html)
    files = list(records(output/'evidence/original-files.jsonl'))
    assert len(files) == int(row)
    if row:
        assert files[0]['sanitized_from']['sha256'] == sha256(html).hexdigest()
        body = (output/files[0]['path']).read_bytes()
        assert b'PRIVATE' not in body and b'VARIANT7' in body and b'May 2, 2031' in body
        assert body.count(b'\n') == html.count(b'\n')


def test_site_summary_applies_per_field_with_sibling_families(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources, consolidate
    from tests.test_sas94_licensing import data, SID
    from tests.test_sas94_order_email import input_mail, BODY
    data(tmp_path/'home')
    put(tmp_path/'home/LSF94_other.txt', 'License_prod=LSF\n' + SID.replace("EXPIRE='14DEC2026'D;", ''))
    inputs = analyze_sources(tmp_path/'home', client='Example Customer', environment='TEST', source_bindings={'SAS94_test.txt':'node-a'})
    source = put(tmp_path/'different/install_doc/TEST01/soi.html', '''<table>
<tr><td>Order Summary</td></tr>
<tr><td>Order Number:</td><td>TEST01</td></tr>
<tr><td>Date:</td><td>February 29, 2028</td></tr>
<tr><td>License Expiration Date:</td><td>April 6, 2029</td></tr>
<tr><td>Information for Tech Support Site&nbsp;12345678:</td></tr>
<tr><td>Operating System:</td><td>Linux&#174; for X64</td></tr>
<tr><td>License Files:</td><td>LSF94_other.txt, SAS94_test.txt</td></tr>
<tr><td>Release Reference:</td><td>SAS 9.4 64-bits TS1M8, Rev. 940_25w02</td></tr>
<tr><td>Product(s) Ordered:</td></tr>
<tr><td>Commercial Suite, including the products:</td></tr>
<tr><td>&bull; Nested Product</td></tr>
<tr><td>&bull; Nested Product</td></tr></table>''')
    media = analyze_sources(source, client=inputs['client'], environment='TEST')
    r = Resolver(consolidate([inputs, media]), {})
    assert r.resolve('software_order.order_date', {})['value'] == '29/02/2028'
    assert r.resolve('software_order.expiration_date', {})['value'] == '2029-04-06'
    model = LicenseData(r)
    sas, = model.report_groups
    assert len(model.groups) == 2 and sas['_commercial_siblings'][0]['license_family'] == 'LSF'
    assert model.resolve('site_name', sas)['value'] == 'Licensed Site'
    assert model.summary()['value'].count('Linux® for X64') == 1
    assert 'LIN X64' not in model.summary()['value']
    assert model.resolve('expiration_date', sas)['value'] == '14DEC2026'
    assert model.resolve('internal_reference', sas)['value'].endswith('940_25w02')
    assert [p['value'] for p in model.products(sas)] == ['Commercial Suite', 'Nested Product']
    # Disambiguate a site shared by two supplied families.
    body = BODY.replace('Site Name:', 'License Family: SAS\nSite Name:')
    r = Resolver(consolidate([inputs, media, input_mail(tmp_path, body)]), {})
    assert r.resolve('software_order.order_date', {})['value'] == '07/10/2026'
    assert r.resolve('software_order.expiration_date', {})['value'] == '2027-01-01'
    assert 'Example Site' in r.resolve('software_order.site_name', {})['value']


def test_mixed_order_expirations_and_conflicting_product_lists(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    from tests.test_sas94_licensing import data, SID
    data(tmp_path)
    put(tmp_path/'other/registry.xml', (tmp_path/'registry.xml').read_text().replace('TEST01', 'BETA02'))
    put(tmp_path/'other/SAS94_alt.txt', SID.replace('TEST01', 'BETA02').replace('12345678', '55555'))
    html = '''<table><tr><td>Order Summary</td></tr>
    <tr><td>Order Number:</td><td>TEST01</td></tr>
    <tr><td>License Expiration Date:</td><td>May 1, 2029</td></tr>
    <tr><td>Information for Tech Support Site 12345678:</td></tr>
    <tr><td>License Family:</td><td>SAS</td></tr>
    <tr><td>Licensed Product:</td><td>First Product</td></tr></table>'''
    put(tmp_path/'first/TEST01/soi.html', html)
    put(tmp_path/'second/TEST01/soi.html', html.replace('First Product', 'Other Product'))
    r = Resolver(analyze_sources(tmp_path, client='Example Customer', environment='TEST',
                                source_bindings={'SAS94_test.txt':'node-a','other/SAS94_alt.txt':'node-b'}), {})
    expiry = r.resolve('software_order.expiration_date', {})
    assert set(expiry['value'].splitlines()) == {'TEST01: 2029-05-01', 'BETA02 / 55555: 2026-12-14'}
    model = LicenseData(r)
    first, = [g for g in model.report_groups if g['order_number'] == 'TEST01']
    assert model.products(first)[0]['status'] == 'conflict'

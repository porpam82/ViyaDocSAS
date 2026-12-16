"""Commercial, runtime and operating-system evidence stay independently scoped."""
import json
from hashlib import sha256

import pytest

from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.licensing import LicenseData, deployment_orders
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_licence_registry_generation import data, adapt, HOST
from tests.test_sas94_licensing import SID
from tests.test_sas94_shell_entry import package, run, tools_path
from tests.test_sas94_shell_files import parse


def model_for(*letters):
    package_data = data()
    package_data['facts'].pop()  # No depot SID required.
    for key, value, path, kind in [
            ('sas.home', '/synthetic/home', '/synthetic/home/deploymntreg/registry.xml', 'installation_registry'),
            ('configuration.sid.site.num', '12345678', '/synthetic/home/install.properties', 'file_configuration'),
            ('sas.license', dict(site_number='12345678', platform='LIN X64', site_name='Licensed Site',
                                 expiry_date='2026-12-14'), '/capture/setinit.log', 'sas_session')]:
        package_data['facts'].append(dict(key=key, value=value, host=HOST, status='confirmed',
            evidence_class=kind, source=dict(file=path, sha256='d'*64, line=4, locator=key)))
    for i, letter in enumerate(letters):
        rows, _ = parse(letter, 'sid', host=HOST, source=f'/synthetic/home/licenses/region{i}.txt')
        for row in rows:
            row['source']['sha256'] = sha256(letter.encode()).hexdigest()
        package_data['facts'].extend(rows)
    return LicenseData(Resolver(adapt(package_data), {}))


def test_renewal_not_media_order_and_identical_copies():
    model = model_for(SID, SID, SID.replace('14DEC2026', '01JAN2035'))
    site, = model.report_groups
    assert {f['value'] for f in deployment_orders(model.resolver)} == {'SYNTHETIC-ORDER'}
    assert site['order_number'] == 'TEST01' and len(site['_license_rows']) == 2
    assert [p['value'] for p in model.products(site)] == ['Base SAS', 'SAS Metadata Server']
    assert model.resolve('expiration_date', site)['value'] == '14DEC2026'
    assert model.runtime[0]['expiry_date'] == '2026-12-14' and not model.runtime[0].get('order_number')


@pytest.mark.parametrize('letters', [(SID.replace('LIN X64','WX64'),), (SID.replace('Licensed Site','Other Region'),),
                                      (SID, SID.replace('Base SAS','Other Suite')), (SID, SID.replace('TEST01','REG2'))])
def test_unrelated_or_ambiguous_renewals_do_not_replace_session(letters):
    model = model_for(*letters)
    site, = model.report_groups
    assert site['evidence_class'] == 'sas_session' and not site.get('_letter')


@pytest.mark.parametrize('change', [None, ('Licensed Site','Another Site'), ('Base SAS','Additional Bundle'),
                                    ('14DEC2026','14DEC2029'), ('LIN X64','WX64'), ('TEST01','OTHER2')])
def test_combine_only_corroborated_siblings(tmp_path, change):
    (tmp_path/'SAS94_site.txt').write_text(SID)
    other = SID.replace(*change) if change else SID
    (tmp_path/'LSF94_extra.txt').write_text('License_prod=LSF\n' + other)
    model = LicenseData(Resolver(analyze_sources(tmp_path, client='Sample', environment='TEST',
                                    source_bindings={p.name:'node-a' for p in tmp_path.glob('SAS94*.txt')}), {}))
    assert len(model.groups) == 2
    assert len(model.report_groups) == 1
    assert bool(model.report_groups[0].get('_commercial_siblings')) == (change is None)
    if not change:
        group, = model.report_groups
        assert len(model.products(group)) == 2
        assert len(model.products(group)[0]['sources']) == 2


def test_letter_whitespace_calendar_and_confidentiality(tmp_path):
    raw = SID.replace('LIN X64','WX64').replace('$_Filename=', '  $_FILENAME = ').replace(
        '$_Stream=BEGIN',' $_Stream = ----BEGIN----').replace('Base SAS\t14DEC2026',
        ' Suite A/B & C+   02FEB2031\nsuite a/b & c+ 02FEB2031\nCPU 02FEB2031\n'
        'PASSWORD=PRIVATE_VALUE 09JAN2030\nInvalid 31FEB2026').replace('\n','\r\n')
    rows, output = parse(raw, 'sid')
    letter = next(f['value'] for f in rows if f['key'] == 'sas.supplied_license')
    assert len(letter['products']) == 3 and 'PRIVATE_VALUE' not in output
    (tmp_path/'SAS94_other.txt').write_bytes(raw.encode())
    model = LicenseData(Resolver(analyze_sources(tmp_path, client='Sample', environment='TEST',
                                    source_bindings={p.name:'node-a' for p in tmp_path.glob('SAS94*.txt')}), {}))
    group, = model.report_groups
    assert [p['value'] for p in model.products(group)] == ['Suite A/B & C+', 'SAS Metadata Server']
    date = model.resolve('expiration_date', group)['value']
    assert '02FEB2031 — Suite A/B & C+' in date and '14DEC2026 — SAS Metadata Server' in date


@pytest.mark.parametrize('content_mode', ['original','extracts'])
def test_bounded_admin_candidates_require_actual_os_observation(tmp_path, content_mode):
    tools = tools_path(tmp_path, optional=('sha256sum',))
    grid, pm = tmp_path/'grid', tmp_path/'jobs'
    grid.mkdir()
    pm.mkdir()
    (grid/'lsf.conf').write_text('LSF_ADMIN=primary_operator\nLSF_GROUP=roleName\n')
    (grid/'lsf.cluster.demo').write_text('Begin ClusterAdmins\n Administrators = gridOne gridTwo\nEnd ClusterAdmins\n'
                                          'Begin Queue\nUSERS = selector\nEnd Queue\n')
    (grid/'lsf.cluster.OLD.bak').write_text('Begin ClusterAdmins\nAdministrators = retired\nEnd ClusterAdmins\n')
    (pm/'js.conf').write_text('JS_ADMINS="gridOne,jobUser missingUser"\nJS_GROUP=groupOnly\n')
    for command, script in {
        'ps': 'exit 0',
        'id': '''echo "$*" >> "$HOME/observations"
case "$2" in gridOne|gridTwo|jobUser) ;; *) exit 1;; esac
case "$1" in -u) echo 803;; -g) echo 600;; -G) echo '600 900 901';; esac''',
        'getent': '''case "$1:$2" in
group:600) echo 'staffA:x:600:';;
group:900) echo 'staffB:x:900:';;
group:901) echo 'blocked:PRIVATE_HASH:901:';;
*) exit 2;; esac''',
    }.items():
        tool = tools/command
        tool.unlink(missing_ok=True)
        tool.write_text('#!/bin/sh\n'+script+'\n')
        tool.chmod(0o755)
    result, out = run(tmp_path,'--roles','grid','--grid-config',grid,'--pm-config',pm,
                      '--skip-sas','--file-content',content_mode,tools=tools)
    assert result.returncode == 0, result.stderr
    _, _, bundle = package(out)
    calls = (tmp_path/'observations').read_text()
    for name in ('gridOne','gridTwo','jobUser','missingUser','primary_operator'):
        assert calls.count('-u '+name+'\n') == 1, calls
    assert 'roleName' not in calls and 'groupOnly' not in calls
    assert 'selector' not in calls and 'retired' not in calls and 'PRIVATE_HASH' not in json.dumps(bundle)
    groups = RemainingData(Resolver(bundle, {})).groups()
    assert {g['name']['value'] for g in groups} == {'staffA','staffB',None if content_mode == 'original' else 'blocked'}
    for g in groups:
        assert 'missingUser' not in g['purpose']['value']
        assert 'jobUser' in g['purpose']['value'] and 'gridTwo' in g['purpose']['value']
    # Unrelated snapshots of the same host cannot name this candidate's GIDs.
    names = next(f for f in bundle['facts'] if f['key'] == 'system.groups')
    origin = next(s for s in bundle['sources'] if s['id'] == names['source']['source_id'])
    origin['package'] = dict(origin['package'], sha256='9'*64)
    assert not any(g['name']['value'] for g in RemainingData(Resolver(bundle, {})).groups())


def test_preserve_letter_but_omit_activation_stream(tmp_path):
    from tests.test_sas94_original_export import invoke_helper, records
    raw = SID.replace("SITEINFO", "  $_Filename = setinit.sas\n$_Stream = BEGIN\nPRIVATE_PAYLOAD\nSITEINFO")
    raw = raw.replace('$_Filename=tletter.txt','$_Stream=END\n $_Filename = tletter.txt').replace('\n','\r\n')
    result, output, _ = invoke_helper(tmp_path, source='/srv/home/licenses/new.txt', parser='sid',
                                      content=raw.encode())
    assert result.returncode == 0
    row, = records(output/'evidence/original-files.jsonl')
    content = (output/row['path']).read_bytes()
    assert b'PRIVATE_PAYLOAD' not in content
    rows, _ = parse(content, 'sid')
    letter = next(f['value'] for f in rows if f['key'] == 'sas.supplied_license')
    assert [p['name'] for p in letter['products']] == ['Base SAS','SAS Metadata Server']


def test_renewal_mail_site_precedes_letter_without_soi(tmp_path):
    from tests.test_sas94_order_email import BODY, mail_bytes
    from app.platforms.sas94.evidence import consolidate
    original = model_for(SID).resolver.bundle
    body = BODY.replace('SAS Software Order','SAS Software License Renewal Order').replace(
        'Order Summary','Renewal Order Summary').replace('Site Name: Example Site',
        'Site Name: Licensed Site\nLicensed Product: Suite A\nLicensed Product: suite   a')
    (tmp_path/'renewal.eml').write_bytes(mail_bytes(body,'eml'))
    mail = analyze_sources(tmp_path, client=original['client'], environment=original['environment'])
    model = LicenseData(Resolver(consolidate([original, mail]), {}))
    group, = model.report_groups
    assert [p['value'] for p in model.products(group)] == ['Suite A']
    assert model.resolve('expiration_date',group)['value'] == '01JAN2027'


def test_conflicting_letter_dates_unresolved(tmp_path):
    (tmp_path/'SAS94_main.txt').write_text(SID)
    (tmp_path/'SAS94_other.txt').write_text(SID.replace('Base SAS\t14DEC2026','Base SAS\t01JAN2028'))
    model = LicenseData(Resolver(analyze_sources(tmp_path, client='Sample', environment='TEST',
                                    source_bindings={p.name:'node-a' for p in tmp_path.glob('SAS94*.txt')}), {}))
    group, = model.report_groups
    assert model.resolve('expiration_date', group)['status'] == 'conflict'
    assert model.products(group)[0]['status'] == 'conflict'


def test_local_grid_renewal_keeps_independent_companion_validity():
    lsf = 'License_prod=LSF\n' + SID.replace("EXPIRE='14DEC2026'", "EXPIRE='01MAR2031'")
    model = model_for(SID, lsf)
    site, = model.report_groups
    sibling, = site['_commercial_siblings']
    assert sibling['license_family'] == 'LSF' and sibling['expiry_date'] == '2031-03-01'
    assert len(model.products(site)) == 2
    assert model.resolve('expiration_date', site)['value'] == '14DEC2026'
    assert len(model.groups) == 3

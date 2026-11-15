"""SAS94 provenance boundaries and report workflows, with portable sources."""
import copy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.sas94.evidence import analyze_sources, consolidate, load_collection, validate_bundle, write_bundle
from app.platforms.sas94.parsers import properties


def response(root, host='example-host', *, extra=''):
    root.mkdir(parents=True, exist_ok=True)
    path = root / 'SDW_Config.response'
    path.write_text(
        f'os.localhost.host.name={host}\nos.localhost.fqdn.host.name={host}.example.test\n'
        'SAS_HOME=/opt/sas/SASHome\nCONFIGURATION_DIRECTORY=/opt/sas/config\n'
        'CONFIGURATION_LEVEL=Lev1\nmetadata.server.host=metadata.example.test\n'
        'metadata.server.port=8561\nmetadata.password=PRIVATE_PASSWORD_74\n' + extra,
        encoding='utf-8')
    return path


def registry(root, version='9.4'):
    path = root / 'registry.xml'
    path.write_text(f'''<Registry><Key name="Machine">
<Key name="COMMON"><Value name="sashome" data="/opt/sas/SASHome"/></Key>
<Key name="INSTALL"><Key name="lax"><Key name="base"><Key name="{version}">
<Value name="displayname" data="Base SAS"/><Value name="location" data="/opt/sas/SASHome/SASFoundation/9.4"/>
<Key name="maintenance"><Key name="1"><Value name="id" data="TEST001"/><Value name="displayname" data="Hotfix TEST001"/></Key></Key>
</Key></Key></Key></Key></Key></Registry>''')
    return path


def source_hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


def test_parsing_preserves_originals_and_source_classes_without_guessing_registry_host(tmp_path):
    response(tmp_path / 'installation')
    registry(tmp_path / 'installation')
    before = source_hashes(tmp_path)
    bundle = analyze_sources(tmp_path, client='Example', environment='TEST')
    assert validate_bundle(bundle)['passed']
    assert source_hashes(tmp_path) == before
    assert len(bundle['hosts']) == 1
    assert bundle['hosts'][0]['hostname'] == 'example-host'
    assert all(row['scope']['host'] is None for row in bundle['inventories']['products'])
    assert 'PRIVATE_PASSWORD_74' not in json.dumps(bundle)
    assert {f['evidence_class'] for f in bundle['facts']} >= {'recorded_configuration', 'installation_registry'}
    for fact in bundle['facts']:
        assert fact['source']['sha256'] and fact['source']['locator']
        assert fact['source']['path']


def test_conflicting_values_stay_visible_and_exact_merge_is_idempotent(tmp_path):
    response(tmp_path / 'a', extra='CONFIGURATION_LEVEL=Lev2\n')
    first = analyze_sources(tmp_path, client='Example', environment='TEST')
    assert first['validation']['conflicts']
    merged = consolidate([first, first])
    assert len(merged['facts']) == len(first['facts'])
    assert merged['consolidation']['identical_observations_deduplicated'] == len(first['facts'])
    assert merged['validation']['conflicts']
    other = copy.deepcopy(first)
    other['environment'] = 'PROD'
    with pytest.raises(ValueError):
        consolidate([first, other])


def test_inferred_binding_is_not_promoted_to_a_physical_host(tmp_path):
    tmp_path.joinpath('host').mkdir()
    registry(tmp_path / 'host')
    bundle = analyze_sources(tmp_path, client='Example', source_bindings={
        'host': {'host': 'candidate-host', 'status': 'inferred', 'reason': 'folder label only'}})
    assert not bundle['hosts']
    assert all(f['scope']['host'] is None for f in bundle['facts'])
    source, = [s for s in bundle['sources'] if s.get('relative_path') == 'host/registry.xml']
    assert source['candidate_host'] == 'candidate-host'


def test_unsafe_xml_becomes_visible_error_and_does_not_stop_other_sources(tmp_path):
    response(tmp_path)
    (tmp_path / 'registry.xml').write_text('<!DOCTYPE Registry [<!ENTITY x SYSTEM "file:///etc/passwd">]><Registry>&x;</Registry>')
    (tmp_path / 'plan.xml').write_text('<Metadata><Group')
    bundle = analyze_sources(tmp_path, client='Example')
    assert bundle['hosts']
    assert sum(s['status'] == 'parser_error' for s in bundle['sources']) == 2
    assert 'root:x:' not in json.dumps(bundle)


def test_reference_reports_and_instructions_cannot_supply_installation_facts(tmp_path):
    response(tmp_path)
    for folder in ['reports', 'reference', 'diagnostics']:
        response(tmp_path / folder, host='wrong-' + folder)
    (tmp_path / 'Instructions.html').write_text('INSTRUCTIONS_VALUE_NOT_EVIDENCE_74')
    (tmp_path / 'GetTCPConnections.sas').write_text('options metapass="INCOMING_CODE_SECRET_74"; x "do-not-run";')
    bundle = analyze_sources(tmp_path, client='Example')
    assert [h['hostname'] for h in bundle['hosts']] == ['example-host']
    assert 'INSTRUCTIONS_VALUE_NOT_EVIDENCE_74' not in json.dumps(bundle)
    assert 'INCOMING_CODE_SECRET_74' not in json.dumps(bundle)


def test_response_java_escapes_and_literal_windows_paths_are_distinguished():
    data = (b'SAS_HOME=D:\\sasbin\\runtime\n'
            b'component.name=Example\\u0020Component\n'
            b'server.path=/srv/first\\\n /second\n'
            b'secret.token=TOP_SECRET_74\n')
    rows, _, _ = properties(data)
    values = {row['key']: row['value'] for row in rows}
    assert values['SAS_HOME'] == r'D:\sasbin\runtime'
    assert values['component.name'] == 'Example Component'
    assert values['server.path'] == '/srv/first/second'
    assert values['secret.token'] is None


def test_licence_data_is_not_hardware_or_proof_of_applied_licensing(tmp_path):
    (tmp_path / 'licence.txt').write_text('''Order=TESTORDER
Release=9.4
SITEINFO NAME='Example Customer' SITE=12345678 OSNAME='LINUX';
BIRTHDAY='01JAN2026'D EXPIRE='01JAN2027'D;
CPU MODEL='9999' MODNUM='PRIVATE_LICENCE_CODE_74';
PASSWORD ABCD01234567;
$_Filename=tletter.txt
$_Stream=BEGIN
Base SAS\t01JAN2027
$_Stream=END
''')
    bundle = analyze_sources(tmp_path, client='Example')
    assert 'PRIVATE_LICENCE_CODE_74' not in json.dumps(bundle)
    assert 'ABCD01234567' not in json.dumps(bundle)
    assert not any(f['key'].startswith('system.cpu') for f in bundle['facts'])
    licence, = bundle['inventories']['licenses']
    assert licence['expiry_date'] == '2027-01-01'
    assert licence['applied_to_host'] is None
    assert licence['evidence_class'] == 'supplied_license'


def test_normalized_package_roundtrip_and_tampering_are_checked(tmp_path):
    response(tmp_path / 'input')
    bundle = analyze_sources(tmp_path / 'input', client='Example')
    destination = tmp_path / 'output'
    write_bundle(bundle, destination)
    loaded = load_collection(destination)
    assert loaded['facts'] == bundle['facts']
    with pytest.raises((FileExistsError, ValueError)):
        write_bundle(bundle, destination)
    collection = destination / 'collection.json'
    altered = json.loads(collection.read_text())
    altered['client'] = 'Tampered customer'
    collection.write_text(json.dumps(altered))
    with pytest.raises(ValueError):
        load_collection(destination)


def test_bundle_rejects_changed_provenance_hash(tmp_path):
    response(tmp_path)
    bundle = analyze_sources(tmp_path, client='Example')
    bundle['facts'][0]['source']['sha256'] = '0' * 64
    assert not validate_bundle(bundle)['passed']


def test_inventory_cannot_add_values_or_promote_conflicting_facts(tmp_path):
    response(tmp_path)
    registry(tmp_path)
    original = analyze_sources(tmp_path, client='Example')
    changed = copy.deepcopy(original)
    changed['inventories']['products'][0]['arbitrary_value'] = 'Unsupported fact'
    assert not validate_bundle(changed)['passed']
    changed = copy.deepcopy(original)
    row = changed['inventories']['products'][0]
    fact = next(f for f in changed['facts'] if f['id'] == row['fact_id'])
    fact['status'] = 'conflict'
    assert not validate_bundle(changed)['passed']


def test_explicit_client_context_is_traced_and_unknown_environment_remains_missing(tmp_path):
    from app.platforms.sas94.report import Resolver
    response(tmp_path)
    bundle = analyze_sources(tmp_path, client='Declared project', environment='unknown')
    resolver = Resolver(bundle, {})
    record = resolver.resolve('customer.name', {})
    assert record['value'] == 'Declared project'
    assert record['status'] == 'provided'
    source = next(s for s in bundle['sources'] if s['id'] == record['sources'][0]['source_id'])
    assert source['parser'] == 'operator_context'
    assert resolver.resolve('deployment.environment', {})['status'] == 'not_found'
    other = analyze_sources(tmp_path, client='Declared project', environment='PROD')
    test = analyze_sources(tmp_path, client='Declared project', environment='TEST')
    with pytest.raises(ValueError):
        consolidate([other, test])


def test_complete_template_catalogue_and_protected_secret_field():
    from app.platforms.sas94.template import coverage_catalog, load_contract, DEFAULT_TEMPLATE
    rows = coverage_catalog()
    assert len(rows) == 307
    assert len({r['field'] for r in rows}) == len(rows)
    for row in rows:
        assert all(row.get(k) for k in ['section', 'information', 'origin', 'component', 'collection_method', 'validation'])
    key, = [r for r in rows if r['field'] == 'software_order.installation_key']
    assert key['class'] == 'withheld' and not key['required']
    with ZipFile(DEFAULT_TEMPLATE) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
        assert len(root.findall('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}body/{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tbl')) == 63
    assert load_contract()


def test_dynamic_hosts_and_missing_highlights_preserve_template_styles(tmp_path):
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    for number in range(5):
        response(tmp_path / 'sources' / str(number), host=f'grid-host-{number}')
    bundle = analyze_sources(tmp_path / 'sources', client='Example', environment='TEST')
    before = copy.deepcopy(bundle)
    output = tmp_path / 'report.docx'
    result = generate_report(bundle, output)
    assert bundle == before
    with ZipFile(output) as report, ZipFile(DEFAULT_TEMPLATE) as template:
        assert report.read('word/styles.xml') == template.read('word/styles.xml')
        root = etree.fromstring(report.read('word/document.xml'))
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        text = ''.join(root.xpath('//w:t/text()', namespaces=ns))
        for number in range(5):
            assert f'grid-host-{number}' in text
        assert '{{' not in text
        assert 'To be confirmed' in text
        assert 'Por confirmar' not in text
        assert root.xpath('//w:r[w:rPr/w:highlight[@w:val="yellow"]][contains(string(.), "To be confirmed")]', namespaces=ns)
    assert result['validation']
    assert result['provenance']


def test_gap_answer_workbook_rejects_formula_values(tmp_path):
    from app.platforms.sas94.cli import _workbook, read_answers
    from openpyxl import load_workbook
    path = tmp_path / 'answers.xlsx'
    _workbook(path, [('Lacunas', ['Field', 'Section', 'Information', 'Status', 'Method', 'Question', 'Answer', 'Note'],
                       [['document.author', '', '', '', '', '', 'Example author', 'Named response']])])
    assert read_answers(path)['document.author']['value'] == 'Example author'
    book = load_workbook(path)
    book['Lacunas']['G2'] = '=HYPERLINK("https://example.test")'
    book.save(path)
    with pytest.raises(ValueError, match='formulas'):
        read_answers(path)


def test_row_answers_fill_only_selected_endpoint_and_roundtrip_delivery(tmp_path):
    from app.platforms.sas94.cli import publish, read_answers
    from app.platforms.sas94.report import generate_report
    from openpyxl import load_workbook
    source = tmp_path / 'input'
    response(source)
    (source / 'GetTCPConnections.log').write_text(
        'External URI https://web.example.test:8343/application-a\n'
        'External URI https://web.example.test:8343/application-b\n')
    bundle = analyze_sources(source, client='Example')
    delivery = tmp_path / 'delivery'
    publish(bundle, delivery)
    assert load_collection(delivery)['facts'] == bundle['facts']
    coverage = json.loads((delivery / 'Coverage_Report.json').read_text())
    products = [r for r in coverage['fields'] if r['normalized_field'] == 'product_urls[].product']
    assert len(products) == len({r['answer_key'] for r in products}) == 2
    workbook = tmp_path / 'answered.xlsx'
    book = load_workbook(delivery / 'Gap_Analysis.xlsx')
    for row in book['Lacunas'].iter_rows(min_row=2):
        if row[0].value == products[0]['answer_key']:
            row[6].value = 'Confirmed application A'
            row[7].value = 'Confirmed from application inventory by technician'
    book.save(workbook)
    result = generate_report(bundle, tmp_path / 'answered.docx', manual_answers=read_answers(workbook))
    changed = [r for r in result['coverage']['fields'] if r['normalized_field'] == 'product_urls[].product']
    assert sum(r['rendered'] == 'Confirmed application A' for r in changed) == 1
    assert sum(r['status'] == 'not_found' for r in changed) == 1
    assert {r['answer_key'] for r in changed} == {r['answer_key'] for r in products}
    manual = next(r for r in changed if r['status'] == 'provided')
    assert manual['sources'][0]['sha256'] == hashlib.sha256(workbook.read_bytes()).hexdigest()


def test_report_rejects_sensitive_answers_and_retains_manual_override_history(tmp_path):
    from app.platforms.sas94.report import Resolver
    response(tmp_path)
    bundle = analyze_sources(tmp_path, client='Example')
    field = 'servers[example-host].paths.installation_root'
    resolver = Resolver(bundle, {'document.author': 'password=PRIVATE_SENTINEL_74',
                                 field: {'value': '/reviewed/SASHome', 'provided_by': 'Named reviewer'}})
    assert resolver.resolve('document.author', {})['status'] == 'not_found'
    overridden = resolver.resolve(field, {'host': 'example-host'})
    assert overridden['status'] == 'provided'
    assert overridden['resolution']['previous']['sources']
    assert overridden['resolution']['previous']['value'] == '/opt/sas/SASHome'
    assert resolver._row_value({'product': 'Unverified product', 'status': 'inferred',
                                'source': bundle['facts'][0]['source']}, 'product')['status'] == 'not_found'


def test_answer_attribution_cannot_export_secrets(tmp_path):
    from app.platforms.sas94.cli import read_answers
    from app.platforms.sas94.report import Resolver
    response(tmp_path / 'source')
    answer = {'value': 'Allowed author', 'reason': 'password=PRIVATE_SENTINEL_91'}
    path = tmp_path / 'answers.json'
    path.write_text(json.dumps({'document.author': answer}))
    with pytest.raises(ValueError, match='sensitive'):
        read_answers(path)
    result = Resolver(analyze_sources(tmp_path / 'source', client='Example'),
                      {'document.author': answer}).resolve('document.author', {})
    assert 'PRIVATE_SENTINEL_91' not in json.dumps(result)


@pytest.mark.private_fixture
def test_bic_originals_and_independent_inventory_counts(pytestconfig):
    path = pytestconfig.rootpath / 'cases/sas94/bic'
    if not (path / 'planfile/plan.xml').is_file():
        pytest.skip('Private BIC validation sources are not present')
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for directory in ['Meta,CS,MID', 'VaaR', 'license', 'planfile']
              for p in (path / directory).rglob('*') if p.is_file()}
    bundle = analyze_sources(path, client='BIC')
    assert sum(s.get('parser') != 'operator_context' for s in bundle['sources']) == 14
    assert len(bundle['hosts']) == 2
    assert len(bundle['inventories']['products']) == 748
    assert len(bundle['inventories']['licensed_products']) == 23
    assert len(bundle['inventories']['licenses']) == 2
    assert len(bundle['inventories']['endpoints']) == 40
    assert all(row['status'] == 'different' for row in bundle['validation']['inventory_comparisons'])
    assert all(hashlib.sha256(Path(name).read_bytes()).hexdigest() == expected for name, expected in before.items())

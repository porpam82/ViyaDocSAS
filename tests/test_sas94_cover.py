"""Cover-only invariants and evidence semantics; no private customer inputs."""
from copy import deepcopy
import hashlib
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.cover import CoverData, CoverCapacityError, revise_cover, NS, COVER_END
from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.report import Resolver, generate_report
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_pipeline import response, registry


def licence(path, names):
    path.write_text("Order=EXAMPLE\nRelease=9.4\nSITEINFO NAME='Example Site' SITE=12345678 OSNAME='LINUX';\n"
                    "$_Filename=tletter.txt\n$_Stream=BEGIN\n" +
                    ''.join(name + '\t01JAN2027\n' for name in names) + '$_Stream=END\n')


def model(tmp_path, names=('Base SAS', 'SAS Visual Analytics (on SAS 9.x)'), environment='PROD'):
    response(tmp_path)
    licence(tmp_path / 'licence.txt', names)
    b = analyze_sources(tmp_path, client='Actual Project Client', environment=environment,
                        source_bindings={'licence.txt': 'example-host'})
    resolver = Resolver(b, {})
    resolver.now = '2026-11-05T12:00:00+00:00'
    return b, CoverData(resolver)


@pytest.mark.parametrize('source,expected', [('PROD', 'Production Environment'),
    ('Pre-production', 'Pre-production Environment'), ('Preprod', 'Pre-production Environment'),
    ('Production Environment', 'Production Environment'), ('CUSTOM', 'CUSTOM Environment')])
def test_environment_is_project_data_with_original_cover_suffix(tmp_path, source, expected):
    _, cover = model(tmp_path, environment=source)
    record = cover.resolve('deployment.environment', 9)
    assert record['value'] == expected
    assert record['sources'][0]['source_id']


def test_licence_catalogue_names_are_ordered_deduplicated_and_not_claimed_running(tmp_path):
    bundle, cover = model(tmp_path, ('SAS Example Solution', 'Base SAS', 'SAS Example Solution'))
    assert [r['value'] for r in cover.products] == ['SAS Example Solution', 'Base SAS']
    assert all(r['evidence_classes'] == ['supplied_license'] for r in cover.products)
    assert len(cover.products[0]['sources']) == 2
    assert all(s['locator'].startswith('tletter:') for r in cover.products for s in r['sources'])
    assert 'does not prove' in cover.diagnostics()['notes'][0]
    assert cover.resolve('customer.name', 28)['value'] == 'Actual Project Client'
    assert cover.resolve('document.version', 44)['value'] == 'v1.00'
    assert cover.resolve('document.date', 45)['value'] == 'November 2026'


def test_cover_unions_three_tier_licenses_and_preserves_all_duplicate_sources(tmp_path):
    """Collector-shaped SID observations from three hosts, not real SAS execution."""
    from app.platforms.sas94.evidence import _adapt_collection, consolidate, validate_bundle
    packages = []
    for tier, names in [
        ('metadata', ['Base SAS', 'SAS Metadata Server']),
        ('compute', ['base   sas', 'SAS/ACCESS Interface to Oracle']),
        ('middle-tier', ['SAS Visual Analytics (on SAS 9.x)', 'Base SAS']),
    ]:
        site = str(10000000 + len(packages))
        source = {'file': '/sas/licenses/' + tier + '.txt',
                  'sha256': hashlib.sha256(tier.encode()).hexdigest(), 'locator': 'SID selected fields', 'line': 3}
        observation = {'schema': 'sas94-collection-v1', 'client': 'Multi-tier example', 'environment': 'PROD',
            'hostname': tier, 'collected_utc': '2026-11-05T12:00:00Z', 'facts': [{
                'key': 'sas.supplied_license', 'value': {
                    'site_name': 'Example ' + tier, 'site_number': site, 'platform': 'LINUX_X86-64',
                    'products': [{'name': name, 'site_number': site, 'expiry_date': '01JAN2027',
                                  'line': 40 + i, 'field_lines': {'name': 40 + i}}
                                 for i, name in enumerate(names)]},
                'status': 'confirmed', 'source': source, 'host': tier}]}
        observation['facts'].append(dict(key='sas.sid_file', value=source['file'], host=tier,
                                         evidence_class='recorded_configuration', status='confirmed',
                                         source=dict(file='/response', line=1, sha256='d'*64)))
        packages.append(_adapt_collection(observation, {'path': tier + '.tar',
            'sha256': hashlib.sha256((tier + '-package').encode()).hexdigest()}))
    bundle = consolidate(packages)
    assert validate_bundle(bundle)['passed']
    assert len(bundle['inventories']['licenses']) == 3
    assert len(bundle['inventories']['licensed_products']) == 6
    result = generate_report(bundle, tmp_path / 'multi-tier.docx')
    products = next(f['records'] for f in result['page_mapping']['fields'] if f['field'] == 'cover.products[].name')
    expected = ['Base SAS', 'SAS Metadata Server', 'SAS/ACCESS Interface to Oracle', 'SAS Visual Analytics (on SAS 9.x)']
    assert [p['value'] for p in products] == expected
    assert {s['path'] for s in products[0]['sources']} == {
        '/sas/licenses/metadata.txt', '/sas/licenses/compute.txt', '/sas/licenses/middle-tier.txt'}
    assert {s['line'] for s in products[0]['sources']} == {40, 41}
    assert all(s['sha256'] for s in products[0]['sources'])
    with ZipFile(tmp_path / 'multi-tier.docx') as z:
        body = etree.fromstring(z.read('word/document.xml')).find('w:body', NS)
        assert [text_of(p) for p in list(body)[13:17]] == expected
        assert not any(text_of(p) for p in list(body)[17:26])


def test_supplied_host_count_never_proves_complete_deployment(tmp_path):
    _, cover = model(tmp_path)
    assert cover.resolve('deployment.topology', 11)['value'] is None
    response(tmp_path / 'second', host='second-host')
    bundle = analyze_sources(tmp_path, client='Actual Project Client')
    cover = CoverData(Resolver(bundle, {}))
    assert cover.resolve('deployment.topology', 11)['value'] is None


@pytest.mark.parametrize('value', ['Single Machine Deployment', 'Multi-Machine Deployment'])
def test_deployment_uses_only_attributed_environment_declaration(tmp_path, value):
    _, cover = model(tmp_path)
    source = cover.resolver.facts[0]['source']
    fact = {'key': 'deployment.type', 'value': value, 'source': source,
            'status': 'confirmed', 'method': 'manual', 'evidence_class': 'manual_user'}
    cover.resolver.facts.append(fact)
    record = cover.resolve('deployment.topology', 11)
    assert record['value'] == value
    assert record['status'] == 'provided' and record['sources'] == [source]
    assert not any(g['element'] == 'Deployment' for g in cover.gaps())
    cover.resolver.facts.append(dict(fact, value='Single Machine Deployment' if value.startswith('Multi') else 'Multi-Machine Deployment'))
    record = cover.resolve('deployment.topology', 11)
    assert record['status'] == 'conflict' and record['value'] is None


@pytest.mark.parametrize('value', ['1 servidor', 'All-in-One', 'single', '2 servers'])
def test_free_form_deployment_labels_are_not_rendered(tmp_path, value):
    _, cover = model(tmp_path)
    cover.resolver.facts.append({'key': 'deployment.type', 'value': value, 'status': 'confirmed',
                                 'source': cover.resolver.facts[0]['source']})
    assert cover.resolve('deployment.topology', 11)['value'] is None


def test_operating_system_does_not_use_sas_platform_code(tmp_path):
    _, cover = model(tmp_path)
    source = cover.resolver.facts[0]['source']
    cover.resolver.facts.extend([
        {'key': 'sas.platform', 'value': 'lax', 'status': 'confirmed', 'source': source},
        {'key': 'system.os', 'value': 'Fixture Linux 9', 'status': 'confirmed', 'source': source},
    ])
    assert cover.resolve('deployment.operating_systems', 11)['value'] == 'Fixture Linux 9'
    cover.resolver.facts[-1]['value'] = 'Red Hat Enterprise Linux release 9.8 (Plow)'
    record = cover.resolve('deployment.operating_systems', 11)
    assert record['value'] == 'Red Hat Enterprise Linux 9.8'
    assert record['raw_value'] == ['Red Hat Enterprise Linux release 9.8 (Plow)']


def test_registry_fallback_and_missing_detail_are_explicit(tmp_path):
    response(tmp_path)
    registry(tmp_path)
    bundle = analyze_sources(tmp_path, client='Example')
    cover = CoverData(Resolver(bundle, {}))
    assert [r['value'] for r in cover.products] == ['Base SAS']
    assert 'registry' in cover.product_basis
    (tmp_path / 'registry.xml').unlink()
    licence(tmp_path / 'licence.txt', ())
    cover = CoverData(Resolver(analyze_sources(tmp_path, client='Example', environment='TEST', source_bindings={'licence.txt':'example-host'}), {}))
    assert [r['value'] for r in cover.products] == ['SAS 9.4']
    assert cover.product_basis == 'product details missing'
    assert 'PROC PRODUCT_STATUS' in cover.diagnostics()['notes'][-1]


def test_no_evidence_and_conflicting_product_rows_are_not_promoted(tmp_path):
    response(tmp_path)
    bundle = analyze_sources(tmp_path, client='Example')
    cover = CoverData(Resolver(bundle, {}))
    assert cover.products[0]['status'] == 'not_found'
    bundle['inventories']['licensed_products'] = [{'name': 'Conflicting product', 'status': 'conflict'}]
    cover = CoverData(Resolver(bundle, {}))
    assert cover.products[0]['status'] == 'not_found'


def test_original_line_capacity_does_not_truncate_or_block_the_catalogue(tmp_path):
    _, cover = model(tmp_path, tuple('Product ' + str(i) for i in range(14)))
    assert [row['value'] for row in cover.products] == ['Product ' + str(i) for i in range(14)]


def test_full_generation_uses_existing_product_paragraphs_and_original_properties(tmp_path):
    bundle, _ = model(tmp_path / 'inputs')
    original = deepcopy(bundle)
    path = tmp_path / 'generated.docx'
    result = generate_report(bundle, path)
    assert bundle == original
    with ZipFile(path) as z, ZipFile(DEFAULT_TEMPLATE) as template:
        body = etree.fromstring(z.read('word/document.xml')).find('w:body', NS)
        prototype = etree.fromstring(template.read('word/document.xml')).find('w:body', NS)
        assert text_of(body[13]) == 'Base SAS'
        assert text_of(body[14]) == 'SAS Visual Analytics (on SAS 9.x)'
        assert not any(text_of(p) for p in list(body)[15:26])
        for index in range(13, 26):
            if index >= 15:
                assert body[index].find('w:pPr/w:spacing',NS).get('{'+NS['w']+'}line') == '1'
                continue
            assert etree.tostring(body[index].find('w:pPr', NS)) == etree.tostring(prototype[index].find('w:pPr', NS))
            assert body[index].xpath('.//w:rFonts/@w:ascii', namespaces=NS) == prototype[index].xpath('.//w:rFonts/@w:ascii', namespaces=NS)
        assert body[46].tag.endswith('tbl')
        assert body[9].xpath('./w:r[3]/w:t/text()', namespaces=NS) == ['Environment']
        assert body[9].xpath('./w:r[3]/w:rPr/w:b/@w:val', namespaces=NS) == ['0']
        assert body[28].xpath('./w:r[3]/w:t/text()', namespaces=NS) == ['Actual Project Client']
        assert len(body[44].xpath('.//w:tab', namespaces=NS)) == 1
        assert len(body[45].xpath('.//w:tab', namespaces=NS)) == 2
        assert z.read('word/styles.xml') == template.read('word/styles.xml')
        assert z.read('word/media/image1.jpeg') == template.read('word/media/image1.jpeg')
    assert result['cover_diagnostics']['product_count'] == 2
    mapping = result['page_mapping']
    assert mapping['page'] == 1 and mapping['language'] == 'en'
    fields = {f['field']: f for f in mapping['fields']}
    assert fields['cover.products[].name']['records'][0]['sources']
    assert fields['deployment.topology']['records'][0]['display'] == 'To be confirmed'
    assert fields['cover.title']['records'][0]['status'] == 'template_static'
    assert set(fields) >= {'customer.logo', 'document.version', 'document.date', 'deployment.operating_systems'}
    with ZipFile(path) as z:
        assert z.read('word/media/image4.png') == (Path(__file__).resolve().parents[1] /
               'app/platforms/sas94/assets/customer-logo-missing-en.png').read_bytes()
        assert b'Por confirmar' not in z.read('word/document.xml').split(b'<w:tbl>', 1)[0]


def test_cover_revision_keeps_every_non_cover_byte_and_reports_missing_logo(tmp_path):
    bundle, _ = model(tmp_path / 'inputs')
    base = tmp_path / 'base.docx'
    generate_report(bundle, base)
    before_hash = hashlib.sha256(base.read_bytes()).hexdigest()
    result = revise_cover(bundle, base, tmp_path / 'revised.docx', version='2.03')
    assert hashlib.sha256(base.read_bytes()).hexdigest() == before_hash
    with ZipFile(base) as before, ZipFile(result['document']) as after:
        assert before.namelist() == after.namelist()
        for name in before.namelist():
            if name != 'word/document.xml':
                assert before.read(name) == after.read(name), name
        assert before.read('word/document.xml').split(b'<w:tbl>', 1)[1] == after.read('word/document.xml').split(b'<w:tbl>', 1)[1]
        root = etree.fromstring(after.read('word/document.xml'))
        body = root.find('w:body', NS)
        assert text_of(body[44]) == 'Version: v2.03'
        assert text_of(body[9]) == 'Production Environment'
        assert 'Actual Project Client' in text_of(body[28])
    assert any(x['element'] == 'Customer logo' for x in result['diagnostics']['missing'])
    assert result['validation']['non_cover_document_xml_byte_identical']
    with pytest.raises(FileExistsError):
        revise_cover(bundle, base, tmp_path / 'revised.docx')


def test_legacy_missing_logo_translation_changes_only_cover_resource(tmp_path):
    from zipfile import ZIP_DEFLATED
    bundle, _ = model(tmp_path / 'inputs')
    generated = tmp_path / 'generated.docx'
    generate_report(bundle, generated)
    with ZipFile(generated) as z, ZipFile(DEFAULT_TEMPLATE) as template:
        parts = {name: z.read(name) for name in z.namelist()}
        parts['word/media/image4.png'] = template.read('word/media/image4.png')
    base = tmp_path / 'legacy.docx'
    with ZipFile(base, 'w', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    result = revise_cover(bundle, base, tmp_path / 'revised.docx')
    assert result['validation']['cover_media_updated'] == ['word/media/image4.png']
    with ZipFile(result['document']) as z:
        for name, data in parts.items():
            if name not in {'word/document.xml', 'word/media/image4.png'}:
                assert z.read(name) == data
        before = parts['word/document.xml'].split(b'<w:tbl>', 1)[1]
        assert z.read('word/document.xml').split(b'<w:tbl>', 1)[1] == before
        body = etree.fromstring(z.read('word/document.xml')).find('w:body', NS)
        assert any(text_of(r) == 'To be confirmed' and r.find('w:rPr/w:highlight', NS) is not None
                   for r in body[11].findall('w:r', NS))

"""The folder table documents locations, not every installed inventory member."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.product_folders import ProductFolderData, normalized_installation_path
from app.platforms.sas94.report import NS, Resolver, generate_report


def product(name='Example Product', path='/srv/sas/Example/1.0', **extra):
    return {'name': name, 'installation_path': path, 'product_id': 'example',
            'version': '1.0', 'platform': 'linux', 'status': 'confirmed',
            'evidence_class': 'installation_registry', 'fact_id': 'product-1',
            'scope': {'host': 'node-a.example'},
            'source': {'path': '/srv/sas/deploymntreg/registry.xml', 'line': 10,
                       'sha256': 'a' * 64, 'source_id': 'synthetic-registry'}, **extra}


def model(*products):
    return ProductFolderData(Resolver({'inventories': {'products': list(products)},
                                     'hosts': [{'hostname': 'node-a.example'},
                                               {'hostname': 'node-b.example'}]}, {}))


def test_verified_folder_has_source_and_no_review_highlight():
    row = model(product()).rows('node-a.example')[0]
    assert row['installation_folder']['value'] == '/srv/sas/Example/1.0'
    assert row['installation_folder']['status'] == 'confirmed'
    assert not row['installation_folder'].get('highlight')
    assert row['installation_folder']['sources'][0]['line'] == 10


def test_absent_inventory_remains_a_collection_gap_not_an_optional_omission():
    data = model()
    rows = data.rows('node-a.example')
    assert len(rows) == 1
    assert rows[0]['installation_folder']['value'] is None
    assert rows[0]['installation_folder']['requirement'] == 'mandatory_product_inventory'
    assert data.mapping()['hosts'][0]['inventory_status'] == 'missing_required_inventory'


@pytest.mark.parametrize('overrides,reason', [
    ({'installation_path': None}, 'no_reliable_installation_location'),
    ({'independent_installation_directory': False}, 'no_independent_installation_directory'),
    ({'installation_path': '/srv/${unresolved}/Example'}, 'no_reliable_installation_location'),
    ({'status': 'inferred'}, 'unresolved_product_identity'),
    ({'source': {}}, 'unresolved_product_identity'),
])
def test_optional_unresolved_location_is_omitted_without_removing_inventory(overrides, reason):
    observed = product(**overrides)
    before = deepcopy(observed)
    data = model(observed)
    assert data.rows('node-a.example') == []
    omitted = data.mapping()['hosts'][0]['omitted_optional']
    assert len(omitted) == 1 and omitted[0]['reason'] == reason
    assert omitted[0]['source_record'] == before
    assert data.r.inventory['products'] == [before]


def test_missing_mandatory_location_is_retained_as_explicit_gap():
    data = model(product(path=None, installation_location_required=True))
    rows = data.rows('node-a.example')
    assert len(rows) == 1
    assert rows[0]['product_bundle']['value'] == 'Example Product'
    assert rows[0]['installation_folder']['value'] is None
    assert rows[0]['installation_folder']['highlight'] is True
    assert data.mapping()['hosts'][0]['mandatory_gaps'][0]['required'] is True
    assert data.mapping()['hosts'][0]['omitted_optional'] == []


def test_duplicate_platform_targets_share_one_folder_with_both_sources():
    first = product(path='/srv//sas/./Formats/', product_id='formats', platform='target-a')
    second = product(path='/srv/sas/Formats', product_id='formats', platform='target-b',
                     fact_id='product-2', source={**first['source'], 'line': 20})
    data = model(first, second)
    rows = data.rows('node-a.example')
    assert len(rows) == 1
    assert rows[0]['installation_folder']['value'] == '/srv/sas/Formats'
    assert {source['line'] for source in rows[0]['installation_folder']['sources']} == {10, 20}
    assert rows[0]['installation_folder']['fact_ids'] == ['product-1', 'product-2']
    assert {row['platform'] for row in rows[0]['installation_folder']['supporting_product_records']} == {'target-a', 'target-b'}


def test_same_product_in_different_folders_is_not_deduplicated():
    data = model(product(path='/srv/sas/Formats/TargetA'),
                 product(path='/srv/sas/Formats/TargetB', fact_id='product-2'))
    assert {row['installation_folder']['value'] for row in data.rows('node-a.example')} == {
        '/srv/sas/Formats/TargetA', '/srv/sas/Formats/TargetB'}


def test_same_path_on_different_hosts_stays_in_each_hosts_table():
    data = model(product(), product(scope={'host': 'node-b.example'}, fact_id='product-2'))
    assert len(data.rows('node-a.example')) == len(data.rows('node-b.example')) == 1
    assert data.rows('node-a.example')[0]['installation_folder']['fact_ids'] == ['product-1']
    assert data.rows('node-b.example')[0]['installation_folder']['fact_ids'] == ['product-2']


@pytest.mark.parametrize('different', [{'version': '2.0'}, {'installation_variant': 'specialized'}])
def test_meaningfully_different_installed_variants_are_retained(different):
    assert len(model(product(), product(fact_id='product-2', **different)).rows('node-a.example')) == 2


@pytest.mark.parametrize('value', ['To be confirmed', 'Por confirmar', 'http://host/location',
                                 '/srv/@root@/Product', '/srv/${root}/Product',
                                 '/srv/%SASHOME%/Product', '/srv/<withheld>/Product',
                                 '/srv/product\ninternal diagnostic'])
def test_non_paths_and_unresolved_directory_tokens_are_rejected(value):
    assert normalized_installation_path(value) is None


def test_normalization_preserves_case_parent_components_and_recorded_partial_paths():
    assert normalized_installation_path('/srv/Link/../Product') == '/srv/Link/../Product'
    assert normalized_installation_path('Products/Tool/1.0') == 'Products/Tool/1.0'
    assert normalized_installation_path('/srv/Product') != normalized_installation_path('/srv/product')


def registry_bundle(path, host='node-a', entries=None):
    path.mkdir()
    (path / (host + '.response')).write_text('os.localhost.host.name=' + host + '\n')
    root = etree.Element('Registry')
    install = etree.SubElement(etree.SubElement(root, 'Key', name='Machine'), 'Key', name='INSTALL')
    entries = entries if entries is not None else [
        ('target-a', 'Shared Formats', '/srv/sas/Formats/TargetA'),
        ('target-b', 'Shared Formats', '/srv/sas/Formats/TargetA'),
        ('target-c', 'Shared Formats', '/srv/sas/Formats/TargetB'),
        ('linux', 'Installed Update', None),
    ]
    for platform, name, location in entries:
        product_node = etree.SubElement(etree.SubElement(install, 'Key', name=platform),
                                       'Key', name='formats' if location else 'update')
        version = etree.SubElement(product_node, 'Key', name='1.0')
        etree.SubElement(version, 'Value', name='displayname', data=name)
        if location:
            etree.SubElement(version, 'Value', name='location', data=location)
    filename = host + '.xml'
    (path / filename).write_bytes(etree.tostring(root))
    return analyze_sources(path, client='Synthetic Example', environment='TEST', source_bindings={filename: host})


@pytest.mark.parametrize('host_count', [1, 2])
def test_actual_docx_omits_optional_rows_deduplicates_paths_and_preserves_hosts(tmp_path, host_count):
    bundles = [registry_bundle(tmp_path / str(index), 'node-' + str(index)) for index in range(host_count)]
    bundle = consolidate(bundles) if host_count > 1 else bundles[0]
    output = tmp_path / 'report.docx'
    generated = generate_report(bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    tables = [table for table in document.findall('.//w:tbl', NS)
              if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)]
              == ['SAS Product Bundle', 'Installation Folder']]
    assert len(tables) == host_count
    for table in tables:
        assert [[text_of(cell) for cell in row.findall('w:tc', NS)]
                for row in table.findall('w:tr', NS)[1:]] == [
            ['Shared Formats', '/srv/sas/Formats/TargetA'],
            ['Shared Formats', '/srv/sas/Formats/TargetB']]
        assert not table.findall('.//w:highlight', NS)
    assert len(bundle['inventories']['products']) == 4 * host_count
    mapping = generated['product_folders_mapping']
    assert all(host['product_folder_rows'] == 2 and len(host['omitted_optional']) == 1 for host in mapping['hosts'])


def test_actual_docx_with_only_optional_unresolved_products_has_no_placeholder_row(tmp_path):
    bundle = registry_bundle(tmp_path / 'input', entries=[('linux', 'Installed Update', None)])
    output = tmp_path / 'only-optional.docx'
    generate_report(bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    tables = [table for table in document.findall('.//w:tbl', NS)
              if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)]
              == ['SAS Product Bundle', 'Installation Folder']]
    from app.platforms.sas94.product_folders import EMPTY_FOLDERS
    assert not tables
    assert text_of(document).count(EMPTY_FOLDERS)==1

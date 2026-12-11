"""Only evidenced local naming rules are applied; unknowns/licences stay literal."""
from copy import deepcopy

import pytest

from app.platforms.sas94.product_names import (
    application_entry, canonical_name, catalogue_source, normalize_product_record,
    normalize_product_row,
)
from app.platforms.sas94.log_locations import LogData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_log_path_inventory import inventory


APPLICATIONS = [
    ('sas.dm.lineage.war', 'SAS Dm Lineage', 'SAS Lineage'),
    ('sas.enterpriseminer.download.war', 'SAS Enterpriseminer Download',
     'SAS Enterprise Miner Mid-Tier Client Download'),
    ('sas.enterpriseminer.svcs.war', 'SAS Enterpriseminer Svcs',
     'SAS Enterprise Miner Mid-Tier Services'),
    ('sas.eventsgenerationframework.war', 'SAS Eventsgenerationframework',
     'SAS BI Dashboard - Event Generator'),
    ('sas.factoryminer.client.war', 'SAS Factoryminer Client', 'SAS Factory Miner'),
    ('sas.factoryminer.svcs.war', 'SAS Factoryminer Svcs', 'SAS Factory Miner Services API'),
    ('sas.forecasting.soap.war', 'SAS Forecasting Soap', 'SAS Forecast Server: SOAP Service'),
]


@pytest.mark.parametrize('application,bad_label,expected', APPLICATIONS)
def test_reported_aliases_and_wars_use_verified_component_names(application, bad_label, expected):
    assert canonical_name(bad_label) == expected
    assert canonical_name(application) == expected
    assert canonical_name(None, identifier=application) == expected
    assert canonical_name(expected) == expected


@pytest.mark.parametrize('application,bad_label,expected', APPLICATIONS)
def test_log_inventory_uses_shared_catalogue_and_retains_evidence(application, bad_label, expected):
    bundle = inventory('/site/Web/WebAppServer/Custom/sas_webapps/' + application + '\n')
    row, = LogData(Resolver(bundle, {})).web_application_rows('node-a')
    assert row['product'] == expected
    assert row['application'] == application
    assert row['application_name']['original_identifier'] == application
    assert row['application_name']['status'] == 'inferred'
    assert row['path'].get('value') is None
    assert any(s.get('sha256') == catalogue_source()['sha256']
               for s in row['application_name']['sources'])


@pytest.mark.parametrize('value,expected', [
    ('BI Dashboard 4.4 - Event Generator', 'SAS BI Dashboard - Event Generator'),
    ('SAS BI Dashboard Event Generator 4.4', 'SAS BI Dashboard - Event Generator'),
    ('Enterprise Miner Mid-Tier Client Download 15.4', 'SAS Enterprise Miner Mid-Tier Client Download'),
    ('Enterprise Miner Mid-Tier Services 14.3', 'SAS Enterprise Miner Mid-Tier Services'),
    ('SAS Web Infrastructure Platform Soap Services', 'SAS Web Infrastructure Platform SOAP Services'),
])
def test_known_alias_versions_and_acronyms(value, expected):
    assert canonical_name(value) == expected


@pytest.mark.parametrize('value', [
    'customer.invoicePortal.war', 'Customer iInvoice API', 'SAS/STAT',
    'SAS Lineage Mid-Tier', 'SAS BI Lineage Scheduling Server', 'Lineage',
    'SAS Enterprise Miner Mid-Tier', 'Enterprise Miner Mid-Tier 15.4',
    'SASEnterpriseMiner15.4 Local Services', 'SAS Factory Miner Mid-Tier',
    'SAS Factory Miner Data', 'SAS Factory Miner Server Configuration',
    'SAS Factory Miner Logical Types', 'SAS Forecast Server',
    'SAS Web Application Server SASServer2_1', 'SAS Cache Locator Custom_2',
    'BI Dashboard 4.4 - Event Generator Custom',
])
def test_unknown_names_and_distinct_components_are_never_collapsed(value):
    assert canonical_name(value) == value


def test_known_identifier_does_not_replace_custom_legal_name():
    assert canonical_name('Recorded Custom Label', identifier='sas.enterpriseminer.svcs.war') == 'Recorded Custom Label'
    assert canonical_name('Lineage', identifier='sas.dm.lineage.war') == 'SAS Lineage'
    assert canonical_name('SASForecastServerSoap', identifier='SASForecastServerSoap') == 'SAS Forecast Server: SOAP Service'


def test_record_normalization_is_a_copy_and_never_upgrades_evidence():
    record = {'value': 'BI Dashboard 4.4 - Event Generator', 'status': 'confirmed',
              'method': 'observed', 'highlight': False, 'fact_ids': ['synthetic-fact'],
              'sources': [{'path': 'synthetic.xml', 'sha256': '0' * 64}],
              'scope': {'host': 'node-a', 'application_context': 'Custom'}}
    before = deepcopy(record)
    normalized = normalize_product_record(record)
    assert record == before
    assert normalized['value'] == 'SAS BI Dashboard - Event Generator'
    assert {key: value for key, value in normalized.items() if key not in {'value', 'naming_audit'}} == {
        key: value for key, value in record.items() if key != 'value'}
    assert normalized['naming_audit'][0]['original_value'] == record['value']
    assert normalized['naming_audit'][0]['catalogue']['sha256'] == catalogue_source()['sha256']
    assert normalize_product_record(normalized) == normalized
    normalized['sources'][0]['path'] = 'modified'
    assert record == before


@pytest.mark.parametrize('record', [
    {'value': None, 'status': 'missing'},
    {'value': 'SAS Forecasting Soap', 'status': 'confirmed', 'evidence_class': 'supplied_license'},
    {'value': 'SAS Forecasting Soap', 'status': 'confirmed', 'evidence_classes': ['supplied_license']},
])
def test_missing_fields_and_supplied_licence_names_remain_unchanged(record):
    assert normalize_product_record(record, identifier='sas.forecasting.soap.war') == record


def test_catalogue_entry_is_not_mutable_by_callers():
    entry = application_entry('sas.forecasting.soap.war')
    entry['name'] = 'Wrong'
    assert canonical_name('SAS Forecasting Soap') == 'SAS Forecast Server: SOAP Service'


@pytest.mark.parametrize('alias,canonical', [
    ('BI Dashboard 4.4 - Event Generator', 'SAS BI Dashboard - Event Generator'),
    ('Enterprise Miner Mid-Tier Client Download 15.4', 'SAS Enterprise Miner Mid-Tier Client Download'),
    ('Enterprise Miner Mid-Tier Services 15.4', 'SAS Enterprise Miner Mid-Tier Services'),
])
def test_url_aliases_deduplicate_only_the_same_endpoint_and_keep_sources(alias, canonical):
    from app.platforms.sas94.remaining_data import RemainingData
    from tests.test_sas94_key_configuration import sample

    bundle = sample()
    source = {'path': 'synthetic-endpoints.xml', 'sha256': 'b' * 64}
    def endpoint(name, host='node-a', path='/Application', line=1):
        return {'product': name, 'url': 'http://' + host + ':7980' + path,
                'status': 'confirmed', 'source': dict(source, line=line),
                'fact_id': 'endpoint-' + str(line)}
    bundle['inventories']['endpoints'] = [
        endpoint(alias, line=1), endpoint(canonical, line=2),
        endpoint(alias, host='node-b', line=3),
        endpoint(alias, path='/Application/entry.do', line=4),
        endpoint('Different Component', line=5),
    ]
    before = deepcopy(bundle)
    rows = RemainingData(Resolver(bundle, {})).urls()
    assert len(rows) == 4
    assert bundle == before
    primary, = [row for row in rows if row['product']['value'] == canonical
                and row['url']['value'] == 'http://node-a:7980/Application']
    assert {s['line'] for s in primary['product']['sources']} == {1, 2}
    assert {s['line'] for s in primary['url']['sources']} == {1, 2}
    assert set(primary['product']['fact_ids']) == {'endpoint-1', 'endpoint-2'}
    assert primary['product']['naming_audit'][0]['original_value'] == alias
    assert primary['product']['status'] == primary['url']['status'] == 'confirmed'
    assert not primary['url'].get('highlight')


def test_installation_folder_aliases_keep_raw_inventory_and_persisted_keys():
    from tests.test_sas94_product_folder_contract import model, product

    first = product(name='SAS Factoryminer Svcs', product_id='fcmrapi')
    second = product(name='SAS Factory Miner Services API', product_id='fcmrapi',
                     fact_id='product-2', source={**first['source'], 'line': 20})
    data = model(first, second)
    before = deepcopy(data.r.bundle)
    original_keys = {entry['product']['answer_key'] for entry in data.entries('node-a.example')}
    row, = data.rows('node-a.example')
    assert row['product_bundle']['value'] == 'SAS Factory Miner Services API'
    assert row['product_bundle']['answer_key'] in original_keys
    assert row['product_bundle']['naming_audit'][0]['original_value'] == 'SAS Factoryminer Svcs'
    assert {s['line'] for s in row['product_bundle']['sources']} == {10, 20}
    assert data.r.bundle == before


def test_string_label_projection_preserves_keys_and_path_evidence():
    row = {'product': 'SAS Forecasting Soap', 'answer_key': 'stable-key',
           'path': {'value': '/site/logs', 'status': 'confirmed', 'highlight': False}}
    before = deepcopy(row)
    result = normalize_product_row(row)
    assert result['product'] == 'SAS Forecast Server: SOAP Service'
    assert result['answer_key'] == 'stable-key'
    assert result['path'] == row['path']
    assert row == before


def test_metadata_product_projection_uses_shared_catalogue(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    from app.platforms.sas94.remaining_data import RemainingData

    file = tmp_path / 'DocB.xml'
    file.write_text('''<GetMetadataObjects><Objects>
      <SoftwareComponent Id="APP" Name="Enterprise Miner Mid-Tier Services 15.4"/>
      <DeployedComponent Id="DEPLOYED"><DescriptiveComponent>
        <SoftwareComponent Id="APP"/></DescriptiveComponent></DeployedComponent>
    </Objects></GetMetadataObjects>''')
    model = RemainingData(Resolver(analyze_sources(file, client='Example', environment='TEST'), {}))
    for oid in ('APP', 'DEPLOYED'):
        label = model.product(oid)
        assert label['value'] == 'SAS Enterprise Miner Mid-Tier Services'
        assert label['naming_audit'][0]['original_value'] == 'Enterprise Miner Mid-Tier Services 15.4'


def test_actual_docx_log_table_contains_canonical_names_and_unchanged_destinations(tmp_path):
    from zipfile import ZipFile
    from lxml import etree
    from app.documents.text_ranges import text_of
    from app.platforms.sas94.evidence import consolidate
    from app.platforms.sas94.report import NS, generate_report
    from tests.test_sas94_log_destination_contract import model, setting

    base = '/site/Web/WebAppServer/Custom'
    logs = '/site/Web/Logs/Custom'
    settings = model([
        setting('CATALINA_BASE', base, base + '/bin/setenv.sh'),
        setting('config.lev.web.appserver.logs.dir', logs, base + '/bin/setenv.sh'),
    ], kind='web_app_server', root=base, contexts=False)
    bundle = consolidate([settings.r.bundle, inventory('\n'.join(
        base + '/sas_webapps/' + app for app, _, _ in APPLICATIONS))])
    output = tmp_path / 'names.docx'
    generate_report(bundle, output)
    with ZipFile(output) as package:
        document = etree.fromstring(package.read('word/document.xml'))
    tables = [table for table in document.findall('.//w:tbl', NS)
              if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)]
              == ['SAS Product', 'Log File Location']]
    assert len(tables) == 1
    rows = {text_of(row.findall('w:tc', NS)[0]): row.findall('w:tc', NS)
            for row in tables[0].findall('w:tr', NS)[1:]}
    for _, bad, canonical in APPLICATIONS:
        assert canonical in rows and bad not in rows
        assert text_of(rows[canonical][1]) == logs
        assert not rows[canonical][1].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)

"""A copied SID describes an entitlement; it cannot establish installation."""
from app.platforms.sas94.evidence import _adapt_collection, validate_bundle


def test_supplied_license_preserves_selected_fields_without_physical_host_binding():
    source = {'file': '/incoming/SAS94_order_site_LINUX_X86-64.txt', 'sha256': 'a' * 64,
              'locator': 'selected SID fields', 'line': 20}
    product = {'name': 'Base SAS', 'site_number': '12345678', 'platform': 'LINUX X86-64',
               'expiry_date': '27FEB2027', 'line': 40, 'field_lines': {'name': 40, 'expiry_date': 40}}
    remote = {'schema': 'sas94-collection-v1', 'client': 'Synthetic', 'environment': 'TEST',
              'hostname': 'collector-host', 'mode': 'live_read_only', 'collected_utc': '2026-10-28T12:00:00Z',
              'facts': [
                  {'key': 'sas.supplied_license', 'host': 'collector-host', 'status': 'confirmed',
                   'source': source, 'value': {
                       'site_name': 'Synthetic Bank', 'site_number': '12345678', 'platform': 'LINUX X86-64',
                       'order_number': 'A12345', 'expiry_date': '27FEB2027', 'birthday': '01JAN2026',
                       'products': [product], 'applied_to_host': 'must-not-be-trusted',
                       'field_lines': {'site_name': 20, 'site_number': 20, 'expiry_date': 22, 'order_number': 4}}},
              ]}
    bundle = _adapt_collection(remote, {'path': 'synthetic.zip', 'sha256': 'b' * 64})
    license_row = bundle['inventories']['licenses'][0]
    product_row = bundle['inventories']['licensed_products'][0]
    assert license_row['scope']['host'] is None
    assert product_row['scope']['host'] is None
    assert license_row['applied_to_host'] is None
    assert 'reported_session_host' not in license_row
    assert license_row['expiry_date'] == product_row['expiry_date'] == '2027-02-27'
    assert license_row['birthday'] == '2026-01-01'
    assert license_row['evidence_class'] == product_row['evidence_class'] == 'supplied_license'
    assert license_row['source']['source_id'] == product_row['source']['source_id']
    assert product_row['field_sources']['name']['line'] == 40
    assert license_row['field_sources']['expiry_date']['line'] == 22
    assert license_row['field_sources']['expiry_date']['sha256'] == source['sha256']
    customer = next(fact for fact in bundle['facts'] if fact['key'] == 'identity.customer_name')
    assert customer['value'] == 'Synthetic Bank'
    assert customer['source']['line'] == 20
    assert customer['scope']['host'] is None
    assert not any(fact['key'].startswith('system.') for fact in bundle['facts'])
    assert validate_bundle(bundle)['passed']


def test_collector_plan_objects_remain_planned_and_keep_xml_attribute_sources():
    source = {'file': '/incoming/plan.xml', 'sha256': 'a' * 64, 'locator': '/Plan/Group/Members'}
    remote = {'schema': 'sas94-collection-v1', 'client': 'Synthetic', 'environment': 'TEST',
              'hostname': 'collector-host', 'mode': 'live_read_only', 'collected_utc': '2026-10-28T12:00:00Z',
              'facts': [
                  {'key': 'sas.planned_machines', 'host': 'collector-host', 'status': 'confirmed',
                   'source': source, 'value': {'id': 'machine-1', 'name': 'Logical Metadata Machine',
                                              'platform': ['lax'], 'purposes': ['metadata']}},
                  {'key': 'sas.planned_components', 'host': 'collector-host', 'status': 'confirmed',
                   'source': source, 'value': {'id': 'software-1', 'name': 'Metadata', 'product_id': 'meta',
                                              'field_locators': {'name': '/Plan/Group/Members/SoftwareComponent[@Id="software-1"]/@Name'}}},
                  {'key': 'sas.planned_deployments', 'host': 'collector-host', 'status': 'confirmed',
                   'source': source, 'value': {'id': 'deployment-1', 'machine_id': 'machine-1', 'name': 'Metadata'}},
                  {'key': 'sas.plan', 'host': None, 'status': 'confirmed', 'source': source,
                   'value': {'key': 'plan_name', 'value': 'Synthetic Plan'}},
              ]}
    bundle = _adapt_collection(remote, {'path': 'synthetic.zip', 'sha256': 'b' * 64})
    for category in ['planned_machines', 'planned_components', 'planned_deployments']:
        row = bundle['inventories'][category][0]
        assert row['scope']['host'] is None
        assert row['evidence_class'] == 'planned_configuration'
    name_source = bundle['inventories']['planned_components'][0]['field_sources']['name']
    assert name_source['locator'].endswith('/@Name')
    assert name_source['sha256'] == source['sha256']
    assert next(fact for fact in bundle['facts'] if fact['key'] == 'sas.plan_name')['value'] == 'Synthetic Plan'
    assert validate_bundle(bundle)['passed']

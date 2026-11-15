"""Logical display names do not alter installation or logging evidence."""
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.log_locations import LogData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_log_path_inventory import inventory


def test_studio_uses_logical_label_keeps_war_and_instance_in_mapping():
    b = inventory('/site/Web/WebAppServer/SASServer2_1/sas_webapps/sas.sasstudio.war\n')
    row, = LogData(Resolver(b, {})).web_application_rows('node-a')
    assert row['product'] == 'SAS Studio'
    assert row['application'] == 'sas.sasstudio.war' and row['instance'] == 'SASServer2_1'
    assert row['application_name']['status'] == 'inferred'
    assert row['path'].get('value') is None


def test_recorded_legal_name_overrides_catalogue_only_for_owning_host(tmp_path):
    p = tmp_path / 'DocB.xml'
    p.write_text('''<GetMetadataObjects><Objects>
      <SoftwareComponent Id="A" ClassIdentifier="webinfpltfm">
        <AssociatedMachine><Machine Id="M" DNSName="node-a"/></AssociatedMachine>
        <Notes><TextStore Id="N" StoredText="webapp.biws.legal.name=Recorded Services Label"/></Notes>
      </SoftwareComponent></Objects></GetMetadataObjects>''')
    b = consolidate([inventory('/site/Web/WebAppServer/Custom/sas_webapps/sas.biws.war\n'),
                     analyze_sources(p, client='Example', environment='TEST')])
    m = LogData(Resolver(b, {})); row, = m.web_application_rows('node-a')
    assert row['product'] == 'Recorded Services Label'
    assert row['application_name']['basis'] == 'recorded_legal_name_with_catalogue_association'
    assert row['application_name']['association_verified'] is False
    assert any(s['path'] == str(p) for s in row['application_name']['sources'])
    other = m.web_application_name('sas.biws.war', 'node-b', [])
    assert other['value'] == 'SAS BI Web Services for Java'
    assert other['recorded_legal_name'] is None


def test_unknown_name_is_readable_without_inventing_a_known_sas_product():
    b = inventory('/site/Web/WebAppServer/Custom/sas_webapps/customer.invoicePortal.war\n')
    row, = LogData(Resolver(b, {})).web_application_rows('node-a')
    assert row['product'] == 'Customer Invoice Portal'
    assert row['application_name']['basis'] == 'readable_identifier_inference'
    assert row['application_name']['recorded_legal_name'] is None


def test_same_name_on_multiple_instances_is_not_collapsed():
    b = inventory('/site/Web/WebAppServer/A/sas_webapps/sas.sasstudio.war\n'
                  '/site/Web/WebAppServer/B/sas_webapps/sas.sasstudio.war\n')
    rows = LogData(Resolver(b, {})).web_application_rows('node-a')
    assert len(rows) == 2 and {r['product'] for r in rows} == {'SAS Studio'}
    assert {r['instance'] for r in rows} == {'A', 'B'}

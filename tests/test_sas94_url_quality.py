"""Configured endpoints retain field evidence independently of audience review."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import generate_report, NS
from app.platforms.sas94.url_audience import select_web_interfaces
from tests.test_sas94_product_urls import model, properties
from tests.test_sas94_url_audience import row


@pytest.mark.parametrize('context', [
    'SASBIDashboardEventGen', 'SASDecisionManager', 'SASEnterpriseMinerClientDownload',
    'SASEnterpriseMinerServices', 'SASModelManagerJavaClientAccess', 'SASModelManagerJavaServices',
])
def test_configured_url_does_not_require_audience_or_http_confirmation(context):
    original = row('/' + context, 'Configured application component')
    before = deepcopy(original)
    selected, audit = select_web_interfaces([original])
    assert len(selected) == 1
    assert selected[0]['url']['status'] == 'confirmed'
    assert not selected[0]['url'].get('highlight')
    assert not audit['rows'][0]['http_test_performed']
    assert not audit['rows'][0]['user_authorization_checked']
    assert original == before


def test_genuinely_uncertain_fields_keep_their_own_highlight():
    inputs = [row('/CustomerPortal'), row('/OtherPortal', 'Proposed component')]
    inputs[1]['url'].update(status='inferred', highlight=True)
    inputs[1]['product'].update(status='inferred', highlight=True)
    selected, _ = select_web_interfaces(inputs)
    known = next(item for item in selected if item['url']['value'].endswith('/CustomerPortal'))
    uncertain = next(item for item in selected if item['url']['value'].endswith('/OtherPortal'))
    assert known['product']['value'] is None
    assert not known['url'].get('highlight')
    assert uncertain['product']['highlight'] and uncertain['url']['highlight']


def test_root_property_is_retained_as_origin_without_publishing_a_product_endpoint(tmp_path):
    props = properties()
    props['webapp.custom.url'] = 'https://node-a:8443/'
    subject = model(tmp_path, props)
    before = deepcopy(subject.r.bundle)
    inventory = subject.urls()
    selected, audit = select_web_interfaces(inventory)
    assert len(inventory) == 2
    assert [item['url']['value'] for item in selected] == ['https://node-a:8443/CustomRoot']
    omitted = next(item for item in audit['rows'] if not item['included'])
    assert omitted['category'] == 'origin_without_product_endpoint'
    assert omitted['url']['sources']
    assert subject.r.bundle == before


def test_explicit_root_context_and_typed_management_endpoint_remain_valid(tmp_path):
    props = properties()
    props['webapp.custom.contextroot'] = '/'
    props['webapp.custom.url'] = 'https://node-a:8443/'
    selected, _ = select_web_interfaces(model(tmp_path, props).urls())
    assert len(selected) == 1
    assert selected[0]['url']['value'] == 'https://node-a:8443/'
    assert not selected[0]['url'].get('highlight')
    selected, _ = select_web_interfaces(model(tmp_path,
        {'vfabrchyperc.server.url': 'https://node-a:7444/'}, cls='vfabrchyperc').urls())
    assert len(selected) == 1 and selected[0]['url']['value'] == 'https://node-a:7444/'


def test_origin_corroboration_cannot_be_borrowed_from_another_application(tmp_path):
    props = properties()
    props['webapp.custom.url'] = 'https://node-a:8443/'
    props.update({'webapp.other.contextroot': '/', 'webapp.other.legal.name': 'Another Application',
                  'webapp.other.host': 'node-a', 'webapp.other.port': '8443', 'webapp.other.protocol': 'https'})
    selected, _ = select_web_interfaces(model(tmp_path, props).urls())
    assert not any(item['product']['value'] == 'Custom Application' and item['url']['value'].endswith('/')
                   for item in selected)
    assert any(item['product']['value'] == 'Another Application' and item['url']['value'].endswith('/')
               for item in selected)


def test_actual_word_url_cells_preserve_configured_value_without_audience_yellow(tmp_path, monkeypatch):
    import socket
    def no_network(*args, **kwargs):
        raise AssertionError('Report generation must not contact an endpoint')
    monkeypatch.setattr(socket, 'create_connection', no_network)
    props = properties()
    props['webapp.custom.url'] = 'https://node-a:8443/'
    subject = model(tmp_path, props)
    document = tmp_path / 'configured-endpoints.docx'
    generated = generate_report(subject.r.bundle, document)
    assert generated['validation']['document_validation']['download_allowed']
    with ZipFile(document) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    table = next(table for table in root.findall('.//w:tbl', NS)
        if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)] == ['SAS Product', 'URL'])
    rows = table.findall('w:tr', NS)[1:]
    assert len(rows) == 1
    cells = rows[0].findall('w:tc', NS)
    assert [text_of(cell) for cell in cells] == ['Custom Application', 'https://node-a:8443/CustomRoot']
    assert not any(cell.findall('.//w:highlight', NS) for cell in cells)


@pytest.mark.parametrize('alias,expected', [
    ('Model Manager JClntAccss 14.3', 'SAS Model Manager Java Client Access'),
    ('SAS Model Manager Mid-Tier Java ClientAccess', 'SAS Model Manager Java Client Access'),
    ('Model Manager JavaSvcs 15.1', 'SAS Model Manager Mid-Tier Java Services'),
])
def test_model_manager_component_aliases_have_verified_display_names(alias, expected):
    from app.platforms.sas94.product_names import canonical_name
    assert canonical_name(alias) == expected
    assert canonical_name('SAS Model Manager Mid-Tier') == 'SAS Model Manager Mid-Tier'
    assert canonical_name('Model Manager custom component') == 'Model Manager custom component'


def test_alias_deduplication_keeps_distinct_model_manager_components_and_endpoints(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    from app.platforms.sas94.report import Resolver
    from app.platforms.sas94.remaining_data import RemainingData
    source = tmp_path / 'synthetic-model-manager.xml'
    source.write_text('''<GetMetadataObjects><Objects>
      <SoftwareComponent Id="SHORT" Name="Model Manager JClntAccss 15.1"><DeployedComponents><DeployedComponent Id="D"/></DeployedComponents></SoftwareComponent>
      <DeployedComponent Id="D"><DescriptiveComponent><SoftwareComponent Id="SHORT"/></DescriptiveComponent>
        <SourceConnections><TCPIPConnection Id="C" HostName="portal.example" Port="8123" CommunicationProtocol="http" Service="/SASModelManagerJavaClientAccess"/></SourceConnections>
      </DeployedComponent>
      <SoftwareComponent Id="LEGAL" Name="Parent" ClassIdentifier="mmapi"><Notes><TextStore StoredText="webapp.mmapi.jca.legal.name=SAS Model Manager Mid-Tier Java ClientAccess&#10;webapp.mmapi.jca.url=http://portal.example:8123/SASModelManagerJavaClientAccess&#10;webapp.mmapi.jsvcs.legal.name=SAS Model Manager Mid-Tier Java Services&#10;webapp.mmapi.jsvcs.url=http://portal.example:8123/SASModelManagerJavaServices"/></Notes></SoftwareComponent>
    </Objects></GetMetadataObjects>''')
    subject = RemainingData(Resolver(analyze_sources(source, client='Synthetic', environment='TEST'), {}))
    rows = subject.urls()
    assert len(rows) == 2
    assert {item['product']['value'] for item in rows} == {
        'SAS Model Manager Java Client Access', 'SAS Model Manager Mid-Tier Java Services'}
    assert len(next(item['url']['sources'] for item in rows if 'Client Access' in item['product']['value'])) > 1
    assert {item['url']['value'] for item in rows} == {
        'http://portal.example:8123/SASModelManagerJavaClientAccess',
        'http://portal.example:8123/SASModelManagerJavaServices'}
    output = tmp_path / 'component-urls.docx'
    generate_report(subject.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    table = next(item for item in document.findall('.//w:tbl', NS)
        if [text_of(cell) for cell in item.findall('w:tr', NS)[0].findall('w:tc', NS)] == ['SAS Product', 'URL'])
    rendered = table.findall('w:tr', NS)[1:]
    assert len(rendered) == 2
    assert {text_of(item.find('w:tc', NS)) for item in rendered} == {
        'SAS Model Manager Java Client Access', 'SAS Model Manager Mid-Tier Java Services'}
    assert not table.findall('.//w:highlight', NS)

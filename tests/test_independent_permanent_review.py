"""Independent negative controls for the permanent documentation corrections.

Fixtures are synthetic; no customer collection or operational log is opened.
"""
import gzip
import json
from copy import deepcopy

import pytest

from app import config, json_storage as storage


@pytest.mark.parametrize('mutation', [
    'null_size', 'missing_size', 'boolean_size', 'fractional_size',
    'null_hash', 'missing_hash', 'short_hash', 'nonhex_hash',
    'additional_member',
])
def test_reserved_storage_envelope_cannot_bypass_integrity(monkeypatch, mutation):
    monkeypatch.setattr(storage, 'COMPRESSION_THRESHOLD_BYTES', 64)
    envelope = json.loads(storage.encode_database_json({'synthetic': 'x' * 300}))
    assert envelope[storage.ENCODING_KEY] == storage.ENCODING
    if mutation == 'null_size':
        envelope['bytes'] = None
    elif mutation == 'missing_size':
        del envelope['bytes']
    elif mutation == 'boolean_size':
        envelope['bytes'] = True
    elif mutation == 'fractional_size':
        envelope['bytes'] = float(envelope['bytes'])
    elif mutation == 'null_hash':
        envelope['sha256'] = None
    elif mutation == 'missing_hash':
        del envelope['sha256']
    elif mutation == 'short_hash':
        envelope['sha256'] = 'a' * 63
    elif mutation == 'nonhex_hash':
        envelope['sha256'] = 'z' * 64
    else:
        envelope['unexpected'] = True
    with pytest.raises(ValueError):
        storage.decode_database_json(json.dumps(envelope))


def test_gzip_expansion_bound_is_enforced_when_compressed_size_is_small(tmp_path, monkeypatch):
    path = tmp_path / 'synthetic.json.gz'
    path.write_bytes(gzip.compress(json.dumps({'value': 'x' * 10_000}).encode()))
    monkeypatch.setattr(config, 'MAX_EXPANDED_BYTES', 2048)
    assert path.stat().st_size < config.MAX_EXPANDED_BYTES
    with pytest.raises(ValueError, match='expansion size'):
        storage.read_json_artifact(path)


@pytest.mark.parametrize('compressed', [False, True])
def test_stored_evidence_does_not_follow_artifact_symlinks(tmp_path, compressed):
    target = tmp_path / 'synthetic-target'
    raw = b'{"synthetic":true}'
    target.write_bytes(gzip.compress(raw) if compressed else raw)
    path = tmp_path / ('evidence.json.gz' if compressed else 'evidence.json')
    path.symlink_to(target)
    with pytest.raises(ValueError, match='links'):
        storage.read_json_artifact(tmp_path / 'evidence.json')


def log_captures(*captures):
    """Reused caller IDs cannot override distinct original package identities."""
    from app.platforms.sas94.evidence import _adapt_collection, consolidate
    from app.platforms.sas94.log_locations import LogData
    from app.platforms.sas94.report import Resolver
    from tests.test_sas94_key_configuration import sample
    from tests.test_sas94_log_destination_contract import ROOT, HOST, fact

    marker = ROOT + '/sasv9.cfg'
    component = fact('sas.components', {
        'type': 'workspace_server', 'locality': 'local',
        'identification_status': 'identified', 'paths': {'root': ROOT},
        'files': [{'path': marker, 'kind': 'file', 'lifecycle': 'runtime', 'sha256': 'c' * 64}],
    }, marker)
    component['evidence_class'] = 'component_discovery'
    bundles = [sample(all_in_one=False)]
    for index, facts in enumerate(captures, 1):
        original = deepcopy([component, *facts])
        for item in original:
            item['source']['collected_utc'] = f'2026-01-{index:02}T00:00:00Z'
        bundles.append(_adapt_collection({
            'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
            'hostname': HOST, 'collection_id': 'reused-caller-id', 'facts': original,
        }, {'path': f'capture-{index}.json', 'sha256': str(index) * 64}))
    return LogData(Resolver(consolidate(bundles), {}))


def test_log_directory_variable_cannot_come_from_a_different_capture():
    from tests.test_sas94_log_destination_contract import HOST, destination, setting
    data = log_captures([destination('${LOGROOT}/session.log')],
                        [setting('LOGROOT', '/unrelated-capture/logs')])
    assert data.report_rows(HOST) == []


def test_log_selector_cannot_activate_an_alternative_in_a_different_capture():
    from tests.test_sas94_log_destination_contract import ROOT, HOST, destination, setting
    alternative = ROOT + '/logconfig.trace.xml'
    data = log_captures([destination('/site/trace.log', alternative)],
                        [setting('logconfigloc', alternative)])
    assert data.report_rows(HOST) == []


def test_log_variable_resolution_cache_preserves_conflicting_capture_values():
    from tests.test_sas94_log_destination_contract import HOST, destination, setting
    data = log_captures(
        [destination('${LOGROOT}/session.log'), setting('LOGROOT', '/first/logs')],
        [destination('${LOGROOT}/session.log'), setting('LOGROOT', '/second/logs')],
    )
    # Neither captured path is a uniquely established consolidated destination.
    assert data.report_rows(HOST) == []


def test_legacy_group_resolution_preserves_a_single_capture():
    from tests.test_sas94_log_destination_contract import HOST, destination, setting
    data = log_captures([destination('${LOGROOT}/session.log'), setting('LOGROOT', '/legacy/logs')])
    for source in data.r.bundle['sources']:
        source.pop('package', None)
        source['relative_path'] = source['path'].lstrip('/')
    assert [row['path']['value'] for row in data.report_rows(HOST)] == ['/legacy/logs/session.log']


def test_legacy_group_resolution_rejects_conflicting_capture_times():
    from tests.test_sas94_log_destination_contract import HOST, destination, setting
    data = log_captures([destination('${LOGROOT}/session.log')],
                        [setting('LOGROOT', '/unrelated-capture/logs')])
    for source in data.r.bundle['sources']:
        source.pop('package', None)
        source['relative_path'] = source['path'].lstrip('/')
    assert data.report_rows(HOST) == []


def metadata_repository_captures(*captures, package_prefix='', collection_id='reused-caller-id'):
    from app.platforms.sas94.evidence import _adapt_collection, consolidate
    from app.platforms.sas94.product_repositories import RepositoryData
    from app.platforms.sas94.report import Resolver
    from tests.test_sas94_key_configuration import sample

    bundles = [sample(topology='Multi-Machine Deployment'),
               sample('node-b', topology='Multi-Machine Deployment')]
    for index, rows in enumerate(captures, 1):
        timestamp = f'2026-01-{index:02}T00:00:00Z'
        facts = [{
            'key': 'sas.metadata', 'host': 'node-a', 'status': 'confirmed',
            'evidence_class': 'sas_metadata',
            'value': {'timestamp': timestamp, 'host': 'node-a', 'record_status': 'ok',
                      'return_code': '0', **row},
            'source': {'file': '/synthetic/metadata.csv', 'sha256': str(index) * 64,
                       'line': number, 'collected_utc': timestamp},
        } for number, row in enumerate(rows, 1)]
        bundles.append(_adapt_collection({
            'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
            'hostname': 'node-a', 'collection_id': collection_id, 'facts': facts,
        }, {'path': (package_prefix.rstrip('/') + '/' if package_prefix else '') + f'capture-{index}.json',
            'sha256': str(index) * 64}))
    return RepositoryData(Resolver(consolidate(bundles), {}))


@pytest.mark.parametrize('same_capture', [True, False])
def test_metadata_repository_machine_association_requires_the_same_capture(same_capture):
    locations = [
        {'query_type': 'SoftwareComponent', 'uri': 'VA', 'attribute': 'ClassIdentifier', 'value': 'bihpgrdc'},
        {'query_type': 'SoftwareComponent', 'uri': 'VA', 'attribute': 'RepositoryPath:bihpgrdc.autoload.dir',
         'value': '/snapshot-one/autoload'},
    ]
    ownership = [
        {'query_type': 'SoftwareComponent', 'uri': 'VA', 'association': 'AssociatedMachine', 'target_uri': 'M'},
        {'query_type': 'Machine', 'uri': 'M', 'attribute': 'DNSName', 'value': 'node-b'},
    ]
    captures = [locations + ownership] if same_capture else [locations, ownership]
    data = metadata_repository_captures(*captures)
    assert [row['path']['value'] for row in data.report_rows('node-b')] == (
        ['/snapshot-one/autoload'] if same_capture else [])


@pytest.mark.parametrize('same_capture', [True, False])
@pytest.mark.parametrize('ownership', ['machine_edge', 'host_property'])
def test_metadata_graph_cannot_assign_a_port_using_another_capture(tmp_path, same_capture, ownership):
    from zipfile import ZipFile
    from lxml import etree
    from app.documents.text_ranges import text_of
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.report import generate_report, NS

    cls, port = ('vfabrchyperc', 'vfabrchyperc.server.webapp.port') if ownership == 'machine_edge' else (
        'jps', 'services.rmi.port')
    configured = [
        {'query_type': 'SoftwareComponent', 'uri': 'SERVER', 'attribute': 'ClassIdentifier', 'value': cls},
        {'query_type': 'SoftwareComponent', 'uri': 'SERVER', 'attribute': 'ReportProperty:' + port, 'value': '12345'},
    ]
    owners = ([
        {'query_type': 'SoftwareComponent', 'uri': 'SERVER', 'association': 'AssociatedMachine', 'target_uri': 'M'},
        {'query_type': 'Machine', 'uri': 'M', 'attribute': 'DNSName', 'value': 'node-b'},
    ] if ownership == 'machine_edge' else [
        {'query_type': 'SoftwareComponent', 'uri': 'SERVER', 'attribute': 'ClassIdentifier', 'value': cls},
        {'query_type': 'SoftwareComponent', 'uri': 'SERVER', 'attribute': 'ReportProperty:services.rmi.host', 'value': 'node-b'},
    ])
    data = metadata_repository_captures(*([configured + owners] if same_capture else [configured, owners]))
    model = RemainingData(data.r)
    assert [row['port']['value'] for row in model.ports('node-b')] == (['12345'] if same_capture else [])
    output = tmp_path / 'synthetic-graph.docx'
    generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        tree = etree.fromstring(archive.read('word/document.xml'))
    cells = [text_of(row.findall('w:tc', NS)[1])
             for table in tree.findall('.//w:tbl', NS)
             if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)] == ['SAS Product', 'Port Number']
             for row in table.findall('w:tr', NS)[1:]]
    assert ('12345' in cells) is same_capture


@pytest.mark.parametrize('same_capture', [True, False])
def test_original_xml_graph_does_not_merge_equal_ids_from_different_source_roots(tmp_path, same_capture):
    from app.platforms.sas94.evidence import analyze_sources, consolidate
    from app.platforms.sas94.report import Resolver
    from app.platforms.sas94.remaining_data import RemainingData
    from tests.test_sas94_key_configuration import sample

    first = tmp_path / 'first'
    second = first if same_capture else tmp_path / 'second'
    first.mkdir()
    second.mkdir(exist_ok=True)
    (first / 'server.xml').write_text('<GetMetadataObjects><Objects>'
        '<SoftwareComponent Id="SERVER" ClassIdentifier="vfabrchyperc">'
        '<AssociatedMachine><Machine Id="M"/></AssociatedMachine>'
        '<Notes><TextStore Id="N" StoredText="vfabrchyperc.server.webapp.port=12345"/></Notes>'
        '</SoftwareComponent></Objects></GetMetadataObjects>')
    (second / 'machine.xml').write_text('<GetMetadataObjects><Objects>'
        '<Machine Id="M" DNSName="node-b"/></Objects></GetMetadataObjects>')
    bundles = [sample(topology='Multi-Machine Deployment'), sample('node-b', topology='Multi-Machine Deployment')]
    bundles.extend(analyze_sources(path, client='Example', environment='TEST') for path in dict.fromkeys([first, second]))
    model = RemainingData(Resolver(consolidate(bundles), {}))
    assert [row['port']['value'] for row in model.ports('node-b')] == (['12345'] if same_capture else [])


@pytest.mark.parametrize('same_object', [True, False])
def test_capture_scoping_preserves_scalar_conflicts_and_distinct_objects(tmp_path, same_object):
    from zipfile import ZipFile
    from lxml import etree
    from app.documents.text_ranges import text_of
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.report import generate_report, NS

    def configured(oid, port):
        return [
            {'query_type': 'SoftwareComponent', 'uri': oid, 'attribute': 'ClassIdentifier', 'value': 'jps'},
            {'query_type': 'SoftwareComponent', 'uri': oid, 'attribute': 'ReportProperty:services.rmi.port', 'value': port},
            {'query_type': 'SoftwareComponent', 'uri': oid, 'attribute': 'ReportProperty:services.rmi.host', 'value': 'node-b'},
        ]
    data = metadata_repository_captures(configured('SERVER', '12345'),
                                       configured('SERVER' if same_object else 'OTHER', '12346'))
    model = RemainingData(data.r)
    assert [row['port']['value'] for row in model.ports('node-b')] == ([] if same_object else ['12345', '12346'])
    if same_object:
        for oid in model.m.class_ids('jps'):
            record = model.m.prop(oid, 'services.rmi.port')
            assert record['status'] == 'conflict' and record['value'] is None
            assert record['candidates'] == ['12345', '12346']
            assert len({source['collected_at'] for source in record['sources']}) == 2
        assert any('Conflicting configured port' in issue['reason'] for issue in model.issues)
    output = tmp_path / 'synthetic-conflicts.docx'
    generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        tree = etree.fromstring(archive.read('word/document.xml'))
    cells = [text_of(row.findall('w:tc', NS)[1])
             for table in tree.findall('.//w:tbl', NS)
             if [text_of(cell) for cell in table.findall('w:tr', NS)[0].findall('w:tc', NS)] == ['SAS Product', 'Port Number']
             for row in table.findall('w:tr', NS)[1:]]
    assert ('12345' in cells) is not same_object
    assert ('12346' in cells) is not same_object


def test_archive_transport_path_does_not_change_technical_docx_order_or_highlights(tmp_path):
    from zipfile import ZipFile
    from lxml import etree
    from app.documents.text_ranges import text_of
    from app.platforms.sas94.document_validation import _yellow_mask
    from app.platforms.sas94.report import generate_report, NS

    incomplete = [{'query_type': 'ServerComponent', 'uri': 'SERVER', 'attribute': 'ClassIdentifier',
                   'value': '440196d4-90f0-11d0-9f41-00a024bb830c'}]
    complete = [*incomplete, {'query_type': 'ServerComponent', 'uri': 'SERVER', 'attribute': 'Name',
                            'value': 'Synthetic Workspace'}]
    documents = []
    for index, prefix in enumerate(('/cli/input', '/web/input')):
        data = metadata_repository_captures(complete, incomplete, package_prefix=prefix, collection_id='reused-id')
        output = tmp_path / str(index) / 'report.docx'
        generate_report(data.r.bundle, output)
        with ZipFile(output) as archive:
            tree = etree.fromstring(archive.read('word/document.xml'))
        documents.append([[[(text_of(cell), _yellow_mask(cell)) for cell in row.findall('w:tc', NS)]
                           for row in table.findall('w:tr', NS)] for table in tree.findall('.//w:tbl', NS)])
    assert documents[0] == documents[1]

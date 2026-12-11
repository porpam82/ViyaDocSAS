"""URL display aliases require the same explicitly captured Metadata owner."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver


WHEN = '2026-11-12T10:00:00Z'
STANDARD = 'SAS Environment Manager Configuration'
URL = 'https://endpoint.example:7444/'


def collection(suffix='ONE', name='Recorded deployment name'):
    owner, deployed, connection = ('OWNER_' + suffix, 'DEPLOYED_' + suffix, 'CONNECTION_' + suffix)
    rows = [
        {'query_type': 'SoftwareComponent', 'uri': owner, 'attribute': 'ClassIdentifier', 'value': 'vfabrchyperc'},
        {'query_type': 'SoftwareComponent', 'uri': owner, 'attribute': 'Name', 'value': name},
        {'query_type': 'SoftwareComponent', 'uri': owner, 'attribute': 'ReportProperty:vfabrchyperc.server.url', 'value': URL},
        {'query_type': 'DeployedComponent', 'uri': deployed, 'attribute': 'Name', 'value': 'Registered application'},
        {'query_type': 'DeployedComponent', 'uri': deployed, 'association': 'DescriptiveComponent', 'target_uri': owner},
        {'query_type': 'DeployedComponent', 'uri': deployed, 'association': 'SourceConnections', 'target_uri': connection},
        {'query_type': 'TCPIPConnection', 'uri': connection, 'attribute': 'Id', 'value': connection},
        {'query_type': 'TCPIPConnection', 'uri': connection, 'attribute': 'HostName', 'value': 'endpoint.example'},
        {'query_type': 'TCPIPConnection', 'uri': connection, 'attribute': 'Port', 'value': '7444'},
        {'query_type': 'TCPIPConnection', 'uri': connection, 'attribute': 'CommunicationProtocol', 'value': 'https'},
        {'query_type': 'TCPIPConnection', 'uri': connection, 'attribute': 'Service', 'value': '/'},
    ]
    facts = []
    for number, row in enumerate(rows, 1):
        association = 'association' in row
        facts.append({'key': 'sas.metadata', 'host': None, 'status': 'confirmed',
                      'evidence_class': 'configured_metadata',
                      'value': {**row, 'host': 'query.example', 'timestamp': WHEN,
                                'return_code': '0', 'status': 'ok'},
                      'source': {'file': '/capture/metadata-' + ('associations' if association else 'attributes') + '.csv',
                                 'sha256': ('b' if association else 'a') * 64, 'line': number,
                                 'locator': 'row ' + str(number), 'collected_utc': WHEN}})
    return {'schema': 'sas94-collection-v1', 'collection_id': 'url-owner-fixture',
            'client': 'Synthetic Example', 'environment': 'TEST', 'hostname': 'query.example',
            'collected_utc': WHEN, 'facts': facts}


def model(data):
    return RemainingData(Resolver(_adapt_collection(data, {'path': 'synthetic.json', 'sha256': 'f' * 64}), {}))


def bound(rows):
    return [row for row in rows if row['product'].get('metadata_owner_binding')]


def test_same_owner_names_reconcile_with_all_aliases_sources_and_query_boundary():
    data = collection()
    subject = model(data)
    before = deepcopy(subject.r.bundle)
    rows = subject.urls()
    assert len(rows) == 1
    product = rows[0]['product']
    assert product['value'] == STANDARD and product['status'] == 'confirmed'
    assert {alias['value'] for alias in product['product_aliases']} == {STANDARD, 'Recorded deployment name'}
    assert {source['line'] for source in product['sources']} == {1, 2, 3, 5, 6, 8, 9, 10, 11}
    assert {source['line'] for source in rows[0]['url']['sources']} >= {3, 5, 6, 7, 8, 9, 10, 11}
    assert all(source.get('source_id') and source.get('sha256') and source.get('collected_at')
               for source in product['sources'])
    owner = product['metadata_owner_binding']
    assert owner['software_component'] == 'OWNER_ONE'
    assert owner['deployed_component'] == 'DEPLOYED_ONE'
    assert owner['connection'] == 'CONNECTION_ONE'
    assert owner['query_session_host'] == 'query.example'
    assert owner['collected_at'] == WHEN and owner['source_group']
    assert rows[0]['url']['value'] == URL
    assert subject.r.bundle == before


@pytest.mark.parametrize('number', [0, 1, 2, 4, 5, 7, 8, 9, 10])
@pytest.mark.parametrize('dimension', ['query_host', 'directory', 'capture'])
def test_cross_capture_or_query_host_part_cannot_supply_the_join(number, dimension):
    data = collection(); fact = data['facts'][number]
    if dimension == 'query_host':
        fact['value']['host'] = 'other-query.example'
    elif dimension == 'directory':
        fact['source']['file'] = fact['source']['file'].replace('/capture/', '/other-capture/')
    else:
        fact['source']['collected_utc'] = '2026-11-12T11:00:00Z'
    assert not bound(model(data).urls())


@pytest.mark.parametrize('dimension', ['other_owner', 'other_connection', 'other_type', 'unconfirmed_edge',
                                      'name_conflict', 'class_conflict', 'url_conflict', 'extra_descriptive_owner',
                                      'extra_connection', 'endpoint_host', 'endpoint_service'])
def test_missing_ambiguous_or_contradictory_ownership_does_not_reconcile(dimension):
    data = collection(); facts = data['facts']
    if dimension == 'other_owner':
        facts[4]['value']['target_uri'] = 'OWNER_OTHER'
    elif dimension == 'other_connection':
        facts[5]['value']['target_uri'] = 'CONNECTION_OTHER'
    elif dimension == 'other_type':
        for fact in facts[3:6]:
            fact['value']['query_type'] = 'ServiceComponent'
    elif dimension == 'unconfirmed_edge':
        facts[4]['status'] = 'inferred'
    elif dimension in {'name_conflict', 'class_conflict', 'url_conflict'}:
        index = {'name_conflict': 1, 'class_conflict': 0, 'url_conflict': 2}[dimension]
        extra = deepcopy(facts[index]); extra['value']['value'] = 'different' if index != 2 else 'https://endpoint.example:7444/other'
        extra['source'].update(line=20, locator='row 20'); facts.append(extra)
    elif dimension in {'extra_descriptive_owner', 'extra_connection'}:
        extra = deepcopy(facts[4 if dimension == 'extra_descriptive_owner' else 5])
        extra['value']['target_uri'] = 'UNRESOLVED_OTHER'
        extra['source'].update(line=20, locator='row 20'); facts.append(extra)
    elif dimension == 'endpoint_host':
        facts[7]['value']['value'] = 'other-endpoint.example'
    else:
        facts[10]['value']['value'] = '/other'
    assert not bound(model(data).urls())


def test_two_distinct_owners_of_same_url_keep_registered_names_unreconciled():
    data = collection()
    other = collection('TWO', 'Second registered owner')
    for fact in other['facts']:
        fact['source']['line'] += 30
        fact['source']['locator'] = 'row ' + str(fact['source']['line'])
    data['facts'].extend(other['facts'])
    rows = model(data).urls()
    assert not bound(rows)
    names = {row['product']['value'] for row in rows}
    assert {'Recorded deployment name', 'Second registered owner'} <= names


def test_same_uri_and_url_in_two_packages_do_not_establish_one_owner():
    from app.platforms.sas94.evidence import consolidate
    data = collection()
    first = _adapt_collection(data, {'path': 'first.json', 'sha256': 'e' * 64})
    other = deepcopy(data); other['collection_id'] = 'second-url-owner-fixture'
    second = _adapt_collection(other, {'path': 'second.json', 'sha256': 'f' * 64})
    subject = RemainingData(Resolver(consolidate([first, second]), {}))
    assert not bound(subject.urls())


def test_equal_duplicate_attribute_keeps_both_source_lines():
    data = collection()
    extra = deepcopy(data['facts'][1]); extra['source'].update(line=20, locator='row 20')
    data['facts'].append(extra)
    rows = model(data).urls()
    assert len(bound(rows)) == 1
    alias = next(alias for alias in rows[0]['product']['product_aliases'] if alias['value'] == 'Recorded deployment name')
    assert {source['line'] for source in alias['sources']} == {2, 20}


@pytest.mark.parametrize('dimension', ['unnamed', 'conflicting_name'])
def test_unlabelled_second_metadata_owner_blocks_reconciliation(dimension):
    data = collection()
    extra = deepcopy(data['facts'][5])
    extra['value']['uri'] = 'DEPLOYED_UNNAMED'
    extra['source'].update(line=40, locator='row 40')
    data['facts'].append(extra)
    if dimension == 'conflicting_name':
        for line, value in ((41, 'First name'), (42, 'Contradictory name')):
            name = deepcopy(data['facts'][3])
            name['value'].update(uri='DEPLOYED_UNNAMED', value=value)
            name['source'].update(line=line, locator='row ' + str(line))
            data['facts'].append(name)
    rows = model(data).urls()
    assert not bound(rows)
    assert {'Recorded deployment name', STANDARD} <= {row['product']['value'] for row in rows}


@pytest.mark.parametrize('dimension', ['foreign_capture', 'foreign_query_host'])
@pytest.mark.parametrize('complete', [False, True])
def test_foreign_owner_requires_its_own_url_evidence_to_block_reconciliation(dimension, complete):
    """An isolated edge cannot borrow an endpoint; a complete other owner blocks.

    The original global graph created a URL for the foreign edge using another
    capture's attributes. Keeping that false association as an ambiguity guard
    would contradict capture isolation. Complete foreign URL evidence must still
    prevent the two labels being certified as one unique owner.
    """
    data = collection()
    extra = deepcopy(data['facts'][5])
    extra['value']['uri'] = 'DEPLOYED_UNNAMED'
    additions = [extra, *([deepcopy(fact) for fact in data['facts'][6:]] if complete else [])]
    for number, item in enumerate(additions, 40):
        item['source'].update(line=number, locator='row ' + str(number))
        if dimension == 'foreign_capture':
            item['source']['collected_utc'] = '2026-11-12T11:00:00Z'
        else:
            item['value']['host'] = 'other-query.example'
    data['facts'].extend(additions)
    subject = model(data)
    rows = subject.urls()
    assert any(row.get('uri') == 'DEPLOYED_UNNAMED' for row in subject.r.inventory['metadata_rows'])
    if complete:
        assert not bound(rows)
        assert {'Recorded deployment name', STANDARD} <= {row['product']['value'] for row in rows}
    else:
        assert len(rows) == len(bound(rows)) == 1
        assert {alias['value'] for alias in rows[0]['product']['product_aliases']} == {STANDARD, 'Recorded deployment name'}
        assert all(source.get('line') != 40 for record in rows[0].values() for source in record.get('sources', []))

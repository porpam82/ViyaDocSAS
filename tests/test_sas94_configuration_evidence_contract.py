"""File existence must not inherit content-parser or container uncertainty."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_key_configuration import sample


def observed_contexts(*, size=0, state='partial', digest=True, host='node-a', lifecycle='runtime'):
    bundle = sample(all_in_one=False)
    marker = deepcopy(bundle['inventories']['discovered_components'][0])
    for name in ('Finance', 'Risk'):
        root = '/custom/node-a/' + name
        path = root + '/sasv9_usermods.cfg'
        row = deepcopy(marker)
        row.update(type='application_context', name=name, status='inferred',
                   identification_status='candidate', paths={'root': root})
        row['scope']['host'] = host
        source = {'path': path, 'sha256': 'c' * 64 if digest else None,
                  'locator': 'filesystem entry; bounded collector inventory', 'line': 1}
        row['files'] = [{'path': path, 'kind': 'file', 'lifecycle': lifecycle,
                         'bytes': size, 'status': state, 'sha256': source['sha256'], 'source': source}]
        bundle['inventories']['discovered_components'].append(row)
        bundle['inventories'].setdefault('metadata_configuration_components', []).append({
            'kind': 'application_context', 'component_name': name,
            'registered_host': 'node-a', 'configuration_root': root,
            'status': 'confirmed', 'evidence_class': 'recorded_configuration',
            'source': deepcopy(marker['source']), 'scope': {'host': 'node-a'},
        })
    return bundle


def usermods(bundle):
    model = ConfigurationData(Resolver(bundle, {}))
    return [row for _, rows in model.groups('node-a') for row in rows
            if row.get('component', {}).get('kind') == 'application_context'
            and row['required_file'] == 'sasv9_usermods.cfg']


@pytest.mark.parametrize(('size', 'state'), [(0, 'completed'), (295, 'partial'), (17, 'unparsed')])
def test_observed_file_is_confirmed_despite_empty_excluded_or_unparsed_content(size, state):
    rows = usermods(observed_contexts(size=size, state=state))
    assert len(rows) == 2
    for row in rows:
        record = row['path']
        assert record['status'] == 'confirmed' and not record.get('highlight')
        assert record['existence_verified'] and not record['content_verified']
        assert record['existence_status'] == 'observed_existing'
        assert record['file_inventory_evidence'][0]['content_parse_status'] == state
        assert record['file_inventory_evidence'][0]['component_identification_status'] == 'candidate'


@pytest.mark.parametrize('changes', [
    {'digest': False}, {'host': 'another-host'}, {'lifecycle': 'reference'},
    {'state': 'missing'}, {'state': 'inaccessible'}, {'state': 'failed'},
])
def test_unverified_missing_remote_or_reference_observation_does_not_clear_highlight(changes):
    rows = usermods(observed_contexts(**changes))
    assert len(rows) == 2
    assert all(r['path']['status'] == 'inferred' and r['path']['highlight'] for r in rows)
    if changes.get('state') in {'missing', 'inaccessible'}:
        assert all(r['path']['existence_status'] == changes['state'] for r in rows)
        assert all(r['path']['file_status_observations'] for r in rows)


def test_configured_path_and_observed_existence_remain_distinct():
    bundle = observed_contexts(digest=False)
    row = bundle['inventories']['metadata_configuration_components'][0]
    path = row['configuration_root'] + '/sasv9_usermods.cfg'
    bundle['inventories'].setdefault('configuration_file_references', []).append({
        'path': path, 'existence_verified': False, 'scope': {'host': 'node-a'},
        'status': 'confirmed', 'evidence_class': 'file_configuration', 'source': row['source'],
    })
    record = next(r['path'] for r in usermods(bundle) if r['path']['value'] == path)
    assert record['status'] == 'confirmed' and not record.get('highlight')
    assert record['path_basis'] == 'explicit_source_reference'
    assert not record.get('existence_verified', False)
    assert record['existence_status'] == 'configured_location_unverified'


def test_generated_docx_clears_only_the_two_observed_file_highlights(tmp_path):
    bundle = observed_contexts()
    output = tmp_path / 'report.docx'
    generate_report(bundle, output)
    with ZipFile(output) as archive:
        tree = etree.fromstring(archive.read('word/document.xml'))
    for name in ('Finance', 'Risk'):
        value = '/custom/node-a/' + name + '/sasv9_usermods.cfg'
        cells = [cell for cell in tree.findall('.//w:tc', NS) if text_of(cell) == value]
        assert len(cells) == 1
        assert not cells[0].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)
    # Other conventional paths remain inferred: the fix is not global unhighlighting.
    unknown = '/custom/node-a/Finance/appserver_autoexec.sas'
    cell = next(cell for cell in tree.findall('.//w:tc', NS) if text_of(cell) == unknown)
    assert cell.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)

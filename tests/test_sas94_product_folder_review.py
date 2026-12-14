"""Optional presentation must preserve existing explicit review decisions."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.product_folders import ProductFolderData
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_product_folder_contract import product, registry_bundle


def folder_cells(document):
    with ZipFile(document) as archive:
        tree = etree.fromstring(archive.read('word/document.xml'))
    table = next((table for table in tree.findall('.//w:tbl', NS)
                 if [text_of(c) for c in table.findall('w:tr', NS)[0].findall('w:tc', NS)]
                 == ['SAS Product Bundle', 'Installation Folder']),None)
    if table is None:
        from app.platforms.sas94.product_folders import EMPTY_FOLDERS
        assert EMPTY_FOLDERS in text_of(tree)
        return []
    return [[text_of(c) for c in row.findall('w:tc', NS)] for row in table.findall('w:tr', NS)[1:]]


@pytest.mark.parametrize('historical', [False, True])
def test_optional_location_answer_reappears_in_actual_docx_with_prior_evidence(tmp_path, historical):
    bundle = registry_bundle(tmp_path/'input', entries=[('linux', 'Installed Update', None)])
    before = generate_report(bundle, tmp_path/'before.docx')
    omitted, = before['product_folders_mapping']['hosts'][0]['omitted_optional']
    record = omitted['location']
    key = record['answer_key_aliases'][0] if historical else record['answer_key']
    assert folder_cells(tmp_path/'before.docx') == []
    answer = {'value': '/synthetic/operator-verified/update', 'decision': 'manual',
              'note': 'Synthetic technician supplied the missing product location.'}
    after = generate_report(bundle, tmp_path/'after.docx', manual_answers={key: answer})
    assert folder_cells(tmp_path/'after.docx') == [['Installed Update', answer['value']]]
    actual = next(row for row in after['coverage']['fields']
                  if row['normalized_field'] == 'servers[].installation_folders.item.installation_folder')
    assert actual['answer_key'] == record['answer_key']
    assert key in [actual['answer_key'], *actual['answer_key_aliases']]
    assert actual['status'] == 'provided' and actual['resolution']['previous']['value'] is None
    assert actual['supporting_product_records'][0]['installation_path'] is None
    assert after['validation']['document_validation']['publication_status'] == 'valid_draft'


def duplicate_model(answers=None):
    first = product(path='/srv/sas/Formats', product_id='formats', platform='target-a')
    first['source']['locator'] = '/Registry/target-a'
    second = product(path='/srv/sas/Formats', product_id='formats', platform='target-b',
                     fact_id='product-2', source={**first['source'], 'locator': '/Registry/target-b', 'line':20})
    bundle = {'inventories': {'products': [first, second]}, 'hosts': [{'hostname': 'node-a.example'}]}
    return ProductFolderData(Resolver(bundle, answers or {}))


def historical_keys(model):
    field = 'servers[node-a.example].installation_folders.item.installation_folder'
    keys = []
    for source in model.r.rows('products', 'node-a.example'):
        keys.append(field + '@row:' + model._legacy_keys('node-a.example',
                    model.r._row_value(source, 'name'), model.r._row_value(source, 'installation_path'))[0])
    assert len(set(keys)) == 2
    return keys


def test_deduplication_preserves_both_old_answer_aliases_and_equal_decisions():
    old = historical_keys(duplicate_model())
    answers = {key: {'value': '/synthetic/reviewed/formats', 'decision':'manual',
                     'note':'Equivalent explicit correction'} for key in old}
    rows = duplicate_model(answers).rows('node-a.example')
    assert len(rows) == 1
    record = rows[0]['installation_folder']
    assert record['value'] == '/synthetic/reviewed/formats'
    assert set(old).issubset(record['answer_key_aliases'])
    assert len(record['supporting_product_records']) == 2
    assert {item['fact_id'] for item in record['supporting_product_records']} == {'product-1','product-2'}
    assert len(record['historical_answer_resolutions']) == 2


def test_conflicting_historical_row_edits_are_not_arbitrarily_selected():
    old = historical_keys(duplicate_model())
    answers = {key: {'value':'/synthetic/reviewed/' + str(i), 'decision':'manual',
                     'note':'Different old row decisions'} for i,key in enumerate(old)}
    data = duplicate_model(answers)
    assert data.rows('node-a.example') == []
    omitted = data.mapping()['hosts'][0]['omitted_optional']
    assert all(row['location']['status'] == 'conflict' for row in omitted)
    assert all(len(row['location']['resolution']['answers']) == 2 for row in omitted)
    stable = omitted[0]['location']['answer_key']
    answers[stable] = {'value':'/synthetic/resolved/formats', 'decision':'manual',
                       'note':'Explicit resolution of both historical row edits'}
    record, = duplicate_model(answers).rows('node-a.example')
    assert record['installation_folder']['value'] == '/synthetic/resolved/formats'
    assert len(record['installation_folder']['superseded_alias_resolutions']) == 2


def test_observed_or_unresolved_decision_does_not_turn_optional_missing_path_into_fact(tmp_path):
    bundle = registry_bundle(tmp_path/'input', entries=[('linux','Installed Update',None)])
    data = ProductFolderData(Resolver(bundle, {}))
    key = data.entries('node-a')[0]['location']['answer_key']
    for decision in ('observed', 'unresolved'):
        selected = ProductFolderData(Resolver(bundle, {key:{'value':'/synthetic/candidate',
            'decision':decision,'note':'No automatic confirmation'}}))
        assert selected.rows('node-a') == []
        assert selected.entries('node-a')[0]['location']['value'] is None


def test_optional_product_location_is_editable_through_shared_web_report_path(tmp_path):
    from app.platform_service import fields_and_records, render_installation
    bundle = registry_bundle(tmp_path/'input', entries=[('linux', 'Installed Update', None)])
    job = {'platform':'sas94', 'answers':{}, 'versions':[]}
    first = render_installation(job, bundle, tmp_path/'first.docx', 1)
    _, records = fields_and_records({**job, 'extracted':first['extracted']})
    optional = [record for record in first['extracted']['_web_review_fields']
                if 'installation_folders.item.installation_folder' in record['field']]
    record, = optional
    key = record['answer_key']
    assert key in records and records[key]['omission_reason']
    assert not record['rendered_in_document']
    edited = {**job, 'answers':{key:{'value':'/synthetic/reviewed/update', 'decision':'manual',
                                  'note':'Synthetic web review supplied the location.'}}}
    final = render_installation(edited, bundle, tmp_path/'reviewed.docx', 2)
    assert folder_cells(tmp_path/'reviewed.docx') == [['Installed Update', '/synthetic/reviewed/update']]
    covered = next(row for row in final['extracted']['_web_coverage']['fields'] if row.get('answer_key')==key)
    assert covered['status']=='provided'
    assert covered['resolution']['previous']['value'] is None


def test_revision_preserves_optional_absence_notice(tmp_path):
    from app.platforms.sas94.product_folders import revise_product_folders
    bundle = registry_bundle(tmp_path/'input', entries=[('linux', 'Installed Update', None)])
    generate_report(bundle, tmp_path/'base.docx')
    result = revise_product_folders(bundle, tmp_path/'base.docx', tmp_path/'copy.docx')
    assert result['validation']['changed_original_body_indices'] == []
    assert folder_cells(tmp_path/'copy.docx') == []

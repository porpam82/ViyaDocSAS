from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.viya4.collector import extract
from app.config import TEMPLATE_PATH
from app.platforms.viya4.product_table import template_tables
from app.provenance import TECHNICIAN
from app.platforms.viya4.report import W, generate, text_of
from app.platforms.viya4.validation import validate_report


def document(path):
    with ZipFile(path) as archive:
        return etree.fromstring(archive.read('word/document.xml'))


def heading(root, label):
    return next(e for e in root.find(W+'body') if text_of(e) == label)


def test_dates_replace_template_range_with_attributed_dates_and_keep_notes(package, tmp_path):
    data = extract(package())
    path = tmp_path/'dates.docx'
    generate(data, {'engagement.start_date': {'value': '2027-02-03', 'note': 'Remote start.'},
                    'engagement.end_date': '2027-03-12'}, path)
    before, after = document(TEMPLATE_PATH), document(path)
    original = heading(before, 'Dates of Engagement')
    actual = heading(after, 'Dates of Engagement')
    assert etree.tostring(actual) == etree.tostring(original)
    assert actual.getnext().attrib == original.getnext().attrib
    assert actual.getnext().find(W+'pPr') is None
    assert text_of(actual.getnext()) == '2027-02-03 - 2027-03-12'
    assert text_of(actual.getnext().getnext()) == 'Technician note: Remote start.'
    assert '2025' not in text_of(actual.getnext())
    entries = data['content_provenance']['entries']
    for value in ('2027-02-03', '2027-03-12', ' - ', 'Technician note: Remote start.'):
        assert any(e['text'] == value and e['origin'] == TECHNICIAN for e in entries)
    assert not actual.getnext().findall('.//'+W+'highlight')
    assert next(e for e in data['report_trace'] if e['key'] == 'engagement.start_date')['value'] == '2027-02-03'


@pytest.mark.parametrize('end', ['', 'NÃO SEI'])
def test_unresolved_dates_keep_explicit_values_and_review_notes(package, tmp_path, end):
    data = extract(package())
    path = tmp_path/'unresolved.docx'
    generate(data, {'engagement.start_date': '2027-02-03', 'engagement.end_date': end}, path)
    root = document(path)
    nodes = []
    node = heading(root, 'Dates of Engagement').getnext()
    while text_of(node) != 'Key Personnel':
        nodes.append(text_of(node))
        node = node.getnext()
    text = '\n'.join(nodes)
    assert '2027-02-03' in text and '2025' not in text
    assert end in text
    assert 'Needs validation' in text


def test_empty_incidents_immediately_follow_unchanged_headings(package, tmp_path):
    data = extract(package())
    path = tmp_path/'incidents.docx'
    generate(data, {}, path)
    before, after = document(TEMPLATE_PATH), document(path)
    for label in ('Issues Encountered', 'Resolved Issues', 'Outstanding Issues'):
        original, actual = heading(before, label), heading(after, label)
        assert etree.tostring(actual) == etree.tostring(original)
        assert text_of(actual.getnext()) == 'No incidents were reported.'
        assert not actual.getnext().findall('.//'+W+'highlight')


def test_literal_technician_incident_sentence_and_notes_remain_valid(package, tmp_path):
    data = extract(package())
    path = tmp_path/'supplied-incidents.docx'
    generate(data, {'engagement.issues_encountered': {
        'value': 'No incidents were reported.', 'note': 'Confirmed by technician.'}}, path)
    root = document(path)
    assert 'Technician note: Confirmed by technician.' in text_of(root)
    assert data['report_validation']['passed']


@pytest.mark.parametrize('conflict', [False, True])
def test_cluster_values_have_no_leading_blank_and_keep_content_and_table_layout(package, tmp_path, conflict):
    data = extract(package())
    answers = {}
    if conflict:
        data['facts']['cluster.tenancy'] = {'value': 'Shared', 'source': 'cluster-config.txt', 'status': 'observed'}
        answers['cluster.tenancy'] = {'value': 'Dedicated', 'note': 'Confirm tenancy with customer.'}
    path = tmp_path/'cluster.docx'
    generate(data, answers, path)
    before, after = template_tables(document(TEMPLATE_PATH))[6], template_tables(document(path))[6]
    for tag in ('tblPr', 'tblGrid', 'tr'):
        assert etree.tostring(before.find(W+tag)) == etree.tostring(after.find(W+tag))
    for original, actual in zip(before.findall(W+'tr')[1:], after.findall(W+'tr')[1:]):
        left, value = actual.findall(W+'tc')
        assert etree.tostring(left) == etree.tostring(original.find(W+'tc'))
        assert etree.tostring(value.find(W+'tcPr')) == etree.tostring(original.findall(W+'tc')[1].find(W+'tcPr'))
        assert value[-1].tag == W+'p'
        if text_of(value):
            assert text_of(value.find(W+'p'))
    text = text_of(after)
    if conflict:
        assert all(value in text for value in ('Shared', 'Dedicated', 'Confirm tenancy with customer.', 'Needs validation'))
    else:
        assert 'INFORMATION NOT PROVIDED' in text
    assert data['report_validation']['passed']


@pytest.mark.parametrize('populated', [False, True])
def test_ldap_url_and_deployment_cells_keep_content_without_leading_blanks(package, tmp_path, populated):
    data = extract(package())
    data['additional_urls'] = [{'component': 'sas-drive', 'url': 'https://example.test/SASDrive',
                               'source': 'routes.json', 'status': 'observed', 'note': ''}]
    answers = {}
    values = {'identity.ldap.host': 'ldap.example.test',
              'urls.visual_analytics': 'https://example.test/SASVisualAnalytics',
              'deployment.server': 'deploy.example.test',
              'deployment.directory': '/srv/deployment'}
    if populated:
        for key, value in values.items():
            data['facts'][key] = {'value': value, 'source': 'installation.txt', 'status': 'observed'}
        answers['identity.ldap.host'] = {'value': 'other-ldap.example.test', 'note': 'Confirm LDAP host.'}
        answers['deployment.server'] = {'value': 'other-deploy.example.test', 'note': 'Confirm server.'}
    path = tmp_path/'tables.docx'
    generate(data, answers, path)
    original, actual = template_tables(document(TEMPLATE_PATH)), template_tables(document(path))
    extra = actual[8].findall(W+'tr')[-1].findall(W+'tc')[1]
    prototype = original[8].findall(W+'tr')[1].findall(W+'tc')[1]
    assert text_of(extra.find(W+'p')) == 'https://example.test/SASDrive'
    assert extra.find(W+'p').attrib == prototype.find(W+'p').attrib
    assert [etree.tostring(p) for p in extra.find(W+'p').findall(W+'pPr')] == [
        etree.tostring(p) for p in prototype.find(W+'p').findall(W+'pPr')]
    for index, columns in ((7, (1,)), (8, (1,)), (11, (0, 1))):
        for tag in ('tblPr', 'tblGrid', 'tr'):
            assert etree.tostring(original[index].find(W+tag)) == etree.tostring(actual[index].find(W+tag))
        for before, after in zip(original[index].findall(W+'tr')[1:], actual[index].findall(W+'tr')[1:]):
            for column in columns:
                cell = after.findall(W+'tc')[column]
                assert cell[-1].tag == W+'p'
                assert text_of(cell.find(W+'p'))
                assert etree.tostring(cell.find(W+'tcPr')) == etree.tostring(before.findall(W+'tc')[column].find(W+'tcPr'))
            if index != 11:
                assert etree.tostring(before.find(W+'tc')) == etree.tostring(after.find(W+'tc'))
    if populated:
        text = ''.join(text_of(actual[index]) for index in (7, 8, 11))
        assert all(value in text for value in values.values())
        assert all(value in text for value in ('other-ldap.example.test', 'other-deploy.example.test',
                                              'Confirm LDAP host.', 'Confirm server.', 'Needs validation'))


@pytest.mark.parametrize('location', ['incidents', 'cluster', 'ldap', 'url', 'server', 'path'])
def test_validation_rejects_reintroduced_blank_lines(package, tmp_path, location):
    data = extract(package())
    path = tmp_path/'valid.docx'
    generate(data, {}, path)
    root = document(path)
    blank = etree.Element(W+'p')
    if location == 'incidents':
        heading(root, 'Issues Encountered').addnext(blank)
    else:
        index, column = {'cluster': (6, 1), 'ldap': (7, 1), 'url': (8, 1),
                         'server': (11, 0), 'path': (11, 1)}[location]
        cell = template_tables(root)[index].findall(W+'tr')[1].findall(W+'tc')[column]
        cell.find(W+'p').addprevious(blank)
    changed = tmp_path/'invalid.docx'
    with ZipFile(path) as source, ZipFile(changed, 'w') as target:
        for name in source.namelist():
            target.writestr(name, etree.tostring(root) if name == 'word/document.xml' else source.read(name))
    with pytest.raises(AssertionError, match='Blank line before'):
        validate_report(changed, data)

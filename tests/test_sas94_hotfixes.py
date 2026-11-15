"""Registry lineage, cross-tier isolation and hotfix-only Word revisions."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.documents.word import body_child_spans
from app.platforms.sas94.evidence import analyze_sources, _adapt_collection, consolidate
from app.platforms.sas94.hotfixes import HotfixData, revise_hotfixes, catalog, MISSING
from app.platforms.sas94.report import Resolver, generate_report, NS


def registry():
    return '''<Registry><Key name="Machine"><Key name="INSTALL"><Key name="lax">
<Key name="zeta"><Key name="9.4"><Value name="displayname" data="Zeta SAS Product"/>
<Key name="maintenance"><Key name="1"><Value name="id" data="Z10001"/>
<Value name="displayname" data="Hotfix Z10001"/></Key></Key></Key></Key>
<Key name="base"><Key name="9.4"><Value name="displayname" data="Base SAS"/>
<Key name="maintenance"><Key name="0"><Value name="id" data="M9"/>
<Value name="displayname" data="9.4_M9"/></Key>
<Key name="2"><Value name="id" data="A10002"/><Value name="displayname" data="Hotfix A10002"/></Key>
<Key name="1"><Value name="id" data="A10001"/><Value name="displayname" data="Hotfix A10001"/></Key>
</Key></Key></Key></Key></Key></Key></Registry>'''


def raw_bundle(tmp_path, host='node-a'):
    path = tmp_path / (host + '-registry.xml'); path.write_text(registry())
    (tmp_path / (host + '.response')).write_text('os.localhost.host.name=' + host + '\n')
    return analyze_sources(tmp_path, client='Example', environment='TEST',
                           source_bindings={path.name: host})


def test_grouped_sorted_individual_hotfixes_and_precise_xml_provenance(tmp_path):
    bundle = raw_bundle(tmp_path); model = HotfixData(Resolver(bundle, {})); rows = model.rows('node-a')
    assert [r['product']['value'] for r in rows] == ['Base SAS', 'Zeta SAS Product']
    assert rows[0]['hotfix_numbers']['value'] == 'A10001, A10002'
    assert len(model.entries('node-a')) == 3  # Maintenance release M9 is not a hotfix.
    source = rows[0]['product']['sources'][0]
    root = etree.fromstring(registry().encode())
    assert root.xpath(source['locator']) == ['Base SAS']
    assert source['line'] == 5 and source['sha256']
    assert rows[0]['product']['fact_ids'] and rows[0]['hotfix_numbers']['fact_ids']
    assert {root.xpath(s['locator'])[0] for s in rows[0]['hotfix_numbers']['sources']} == {'A10001', 'A10002'}
    hf = bundle['inventories']['hotfixes'][0]
    assert root.xpath(hf['field_sources']['product']['locator']) == ['Zeta SAS Product']


def test_host_scope_status_and_uninstalled_sources_are_not_assumed(tmp_path):
    bundle = raw_bundle(tmp_path)
    assert HotfixData(Resolver(bundle, {})).rows('node-b')[0]['product']['value'] is None
    foreign = deepcopy(bundle['inventories']['hotfixes'][0])
    foreign.update(id='CONTAINER', evidence_class='downloaded_package')
    bundle['inventories']['hotfixes'].append(foreign)
    assert len(HotfixData(Resolver(bundle, {})).entries('node-a')) == 3
    bundle['inventories']['hotfixes'][0]['status'] = 'conflict'
    model = HotfixData(Resolver(bundle, {}))
    assert model.mapping()['hosts'][0]['status'] == 'partial'
    assert any(r['hotfix_numbers']['status'] == 'conflict' for r in model.rows('node-a'))


def test_duplicate_observations_retain_sources_and_missing_id_is_visible(tmp_path):
    bundle = raw_bundle(tmp_path)
    duplicate = deepcopy(bundle['inventories']['hotfixes'][0])
    duplicate['source']['locator'] += '/duplicate-observation'
    duplicate['field_sources']['id']['locator'] += '/duplicate-observation'
    bundle['inventories']['hotfixes'].append(duplicate)
    model = HotfixData(Resolver(bundle, {}))
    assert model.rows('node-a')[1]['hotfix_numbers']['value'] == 'Z10001'
    assert len(model.rows('node-a')[1]['hotfix_numbers']['sources']) == 2
    bundle['inventories']['hotfixes'][0]['id'] = None
    assert HotfixData(Resolver(bundle, {})).mapping()['hosts'][0]['status'] == 'partial'


def test_existing_posix_collector_projection_joins_its_own_product(tmp_path):
    from tests.test_sas94_shell_files import parse
    rows, _ = parse(registry(), 'xml', host='node-a', source='/sas/deploymntreg/registry.xml')
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                                'hostname': 'node-a', 'collected_utc': '2026-11-11T00:00:00Z', 'facts': rows},
                               {'path': 'collected.json', 'sha256': 'b' * 64})
    model = HotfixData(Resolver(bundle, {}))
    assert model.rows('node-a')[0]['product']['value'] == 'Base SAS'
    assert model.rows('node-a')[0]['hotfix_numbers']['value'] == 'A10001, A10002'
    # The old Shell rows only carry product ID/version; a foreign source is no fallback.
    for product in bundle['inventories']['products']:
        product['source']['path'] = '/different/registry.xml'
    assert all(r['product']['value'] is None for r in HotfixData(Resolver(bundle, {})).rows('node-a'))


def test_conflicting_product_name_is_not_confirmed(tmp_path):
    bundle = raw_bundle(tmp_path)
    bundle['inventories']['products'][0]['name'] = 'Disagrees with maintenance parent'
    assert HotfixData(Resolver(bundle, {})).mapping()['hosts'][0]['status'] == 'partial'


@pytest.mark.parametrize('hosts', [1, 2])
def test_generation_and_targeted_revision_preserve_other_xml_and_formatting(tmp_path, hosts):
    first = tmp_path / 'a'; first.mkdir(); bundle = raw_bundle(first)
    if hosts == 2:
        second = tmp_path / 'b'; second.mkdir(); bundle = consolidate([bundle, raw_bundle(second, 'node-b')])
    original = tmp_path / 'original.docx'; generate_report(bundle, original)
    result = revise_hotfixes(bundle, original, tmp_path / 'revised.docx')
    assert result['validation']['status'] == 'passed'
    changes = result['validation']['changed_body_indices']; assert len(changes) == 3 * hosts
    with ZipFile(original) as a, ZipFile(tmp_path / 'revised.docx') as b:
        assert a.namelist() == b.namelist()
        assert all(a.read(n) == b.read(n) for n in a.namelist() if n != 'word/document.xml')
        before, after = a.read('word/document.xml'), b.read('word/document.xml')
        old, new = body_child_spans(before), body_child_spans(after)
        assert len(old) == len(new)
        assert all(before[x:y] == after[v:w] for i, ((x,y),(v,w)) in enumerate(zip(old,new)) if i not in changes)
        for xml in (before, after):
            tree = etree.fromstring(xml); nodes = list(tree.find('w:body', NS))
            indexes = [i for i,n in enumerate(nodes) if text_of(n).startswith('SAS Product Hot Fixes installed (') and text_of(n).endswith('):')]
            assert len(indexes) == hosts
            for index in indexes:
                assert text_of(nodes[index+1]) == text_of(etree.fromstring(catalog()['paragraphs']['345'].encode()))
                assert text_of(nodes[index+2]) == text_of(etree.fromstring(catalog()['paragraphs']['346'].encode()))
                rows = nodes[index+4].findall('w:tr', NS)
                assert [text_of(r.find('w:tc', NS)) for r in rows] == ['SAS Product', 'Base SAS', 'Zeta SAS Product']
    with pytest.raises(FileExistsError):
        revise_hotfixes(bundle, original, tmp_path / 'revised.docx')


def test_missing_registry_stays_yellow_in_english(tmp_path):
    bundle = raw_bundle(tmp_path); bundle['inventories']['hotfixes'] = []
    doc = tmp_path / 'missing.docx'; generate_report(bundle, doc)
    with ZipFile(doc) as z:
        nodes = list(etree.fromstring(z.read('word/document.xml')).find('w:body', NS))
    index = next(i for i,n in enumerate(nodes) if text_of(n).startswith('SAS Product Hot Fixes installed (') and text_of(n).endswith('):'))
    table = nodes[index+4]
    assert text_of(table).count(MISSING) == 2 and 'Por confirmar' not in text_of(table)
    assert len(table.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) == 2

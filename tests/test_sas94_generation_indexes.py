"""Generation indexes retain evidence semantics and bound repeated lookups."""
from copy import copy, deepcopy

import pytest

from app.platforms.sas94.report import Resolver
from app.platforms.sas94.report_metadata import Metadata


class CountedList(list):
    scans = 0

    def __iter__(self):
        self.scans += 1
        return super().__iter__()


class CountedDict(dict):
    scans = 0

    def __iter__(self):
        self.scans += 1
        return super().__iter__()

    def items(self):
        self.scans += 1
        return super().items()


def fact(ident, key, value='same', host='node'):
    return {'id': ident, 'key': key, 'value': value, 'scope': {'host': host},
            'status': 'confirmed', 'evidence_class': 'file_configuration',
            'source': {'source_id': str(ident), 'path': '/synthetic/settings',
                       'sha256': 'a' * 64, 'line': 1}}


def resolver(facts, *, indexed):
    return Resolver({'facts': facts, 'hosts': [{'hostname': 'node', 'fqdn': 'node.example'}]},
                    {'initial': 'present'}, index_facts=indexed)


@pytest.mark.parametrize('indexed', [False, True])
def test_fact_selection_preserves_order_multiplicity_unknown_ids_and_host(indexed):
    rows = [fact('x', 'b'), fact('repeat', 'a'), fact('noise', 'noise'),
            fact('repeat', 'b'), fact(None, 'a'), fact('foreign', 'a', host='elsewhere')]
    r = resolver(rows, indexed=indexed)
    selected = r.pick(['a', 'b'], 'node.example')
    assert selected['value'] == 'same'
    assert selected['fact_ids'] == ['x', 'repeat']
    assert [s['source_id'] for s in selected['sources']] == ['x', 'repeat', 'None']
    assert r.facts_for({'fact_ids': ['repeat', 'absent', 'repeat']}) == [rows[1], rows[3]]
    assert r.facts_for({'fact_ids': [None]}) == [rows[4]]
    assert r.facts_for({}) == []
    assert r.pick('absent')['status'] == 'not_found'
    # Both callers receive row references, not a lossy deduplication by ID.
    assert r.facts_for({'fact_ids': ['repeat']})[1] is rows[3]


@pytest.mark.parametrize('indexed', [False, True])
def test_status_value_scope_and_manual_decisions_are_not_cached(indexed):
    first, second = fact('first', 'setting'), fact('second', 'setting')
    r = resolver([first, second], indexed=indexed)
    assert r.pick('setting', 'node')['value'] == 'same'
    second['value'] = 'changed'
    assert r.pick('setting', 'node')['status'] == 'conflict'
    second['status'] = 'inferred'
    assert r.pick('setting', 'node')['value'] == 'same'
    second.update(status='confirmed', scope={'host': 'elsewhere'})
    assert r.pick('setting', 'node')['fact_ids'] == ['first']
    key = 'servers[node].logs.item.path@row:synthetic'
    observed = r.pick('setting', 'node')
    r.manual[key] = {'value': '/manual/one', 'decision': 'manual'}
    assert r.manual_record(key, observed)['value'] == '/manual/one'
    r.manual[key]['value'] = '/manual/two'
    assert r.manual_record(key, observed)['value'] == '/manual/two'
    r.manual[key]['decision'] = 'observed'
    assert r.manual_record(key, observed)['value'] == 'same'


def test_default_review_resolver_observes_structural_fact_edits():
    rows = [fact('first', 'setting')]
    r = resolver(rows, indexed=False)
    assert r.pick('setting')['value'] == 'same'
    rows.append(fact('second', 'setting', 'different'))
    assert r.pick('setting')['status'] == 'conflict'
    rows.pop(0)
    assert r.pick('setting')['value'] == 'different'
    rows[0]['key'] = 'renamed'
    rows[0]['id'] = 'new-id'
    assert r.pick('setting')['status'] == 'not_found'
    assert r.facts_for({'fact_ids': ['new-id']}) == rows
    r.facts = [fact('replacement', 'replacement')]
    assert r.pick('replacement')['value'] == 'same'


def test_indexed_resolver_copy_with_replaced_fact_list_does_not_reuse_foreign_positions():
    r = resolver([fact('first', 'setting', 'one'), fact('second', 'setting', 'two')], indexed=True)
    scoped = copy(r)
    scoped.facts = [r.facts[1]]
    assert scoped.pick('setting')['value'] == 'two'
    assert scoped.facts_for({'fact_ids': ['first', 'second']}) == [r.facts[1]]
    assert r.pick('setting')['status'] == 'conflict'


def test_indexed_fact_queries_do_not_rescan_unrelated_observations():
    rows = CountedList([fact(str(i), 'noise-' + str(i)) for i in range(3000)]
                       + [fact('target', 'setting')])
    r = resolver(rows, indexed=True)
    scans_after_build = rows.scans
    for _ in range(100):
        assert r.pick('setting')['fact_ids'] == ['target']
        assert r.facts_for({'fact_ids': ['target']}) == [rows[-1]]
    assert rows.scans == scans_after_build


def graph(*, noise=0):
    source = {'source_id': 'metadata', 'path': '/synthetic/metadata.xml', 'sha256': 'a' * 64}
    def node(oid, typ='SoftwareComponent', **attrs):
        return {'object_id': oid, 'type': typ, 'attributes': attrs, 'status': 'confirmed', 'source': source}
    def edge(ident, owner, target, association='SourceConnections'):
        return {'id': ident, 'object_id': owner, 'target_id': target, 'association': association,
                'status': 'confirmed', 'source': source}
    nodes = [node('S', ClassIdentifier='jps', Name='service'), node('C', 'TCPIPConnection', Port='12345')]
    nodes += [node('N' + str(i), 'Directory', DirectoryName='/synthetic/' + str(i)) for i in range(noise)]
    edges = [edge('first', 'S', 'C'), edge('noise', 'C', 'S', 'Other'),
             edge('duplicate', 'S', 'C'), edge('self', 'S', 'S')]
    edges += [edge('n' + str(i), 'N' + str(i), 'C', 'Other') for i in range(noise)]
    return Metadata(Resolver({'inventories': {'report_metadata_nodes': nodes,
                                             'report_metadata_edges': edges}}, {}))


def test_graph_lookup_keeps_duplicate_edge_evidence_and_self_references():
    m = graph()
    assert m.ids('SoftwareComponent') == ['S']
    assert m.class_ids('JPS') == ['S']
    assert m.targets('S', 'SourceConnections') == ['C', 'S']
    assert m.owners('C', 'SourceConnections') == ['S']
    assert [r['id'] for r in m.refs('S', 'SourceConnections')] == ['first', 'duplicate', 'self']
    assert [r['id'] for r in m.refs('S', 'SourceConnections', 'C')] == ['first', 'duplicate']
    assert m.targets('unknown', 'SourceConnections') == []
    assert m.owners('unknown', 'SourceConnections') == []
    assert m.refs('S', 'SourceConnections', 'unknown') == []
    assert m.attr('unknown', 'Name')['value'] is None
    # A returned list may be changed by its consumer without damaging an index.
    m.ids('SoftwareComponent').clear()
    assert m.ids('SoftwareComponent') == ['S']


def test_graph_queries_do_not_repeat_global_node_or_edge_scans():
    m = graph(noise=3000)
    m.nodes, m.edges = CountedDict(m.nodes), CountedList(m.edges)
    for _ in range(100):
        assert m.ids('SoftwareComponent') == ['S']
        assert m.class_ids('jps') == ['S']
        assert m.targets('S', 'SourceConnections') == ['C', 'S']
        assert m.owners('C', 'SourceConnections') == ['S']
        assert len(m.refs('S', 'SourceConnections')) == 3
    assert m.nodes.scans == m.edges.scans == 0


def test_equal_presentation_keys_keep_node_order_and_raw_refs_keep_interleaved_evidence():
    sources = [{'id': capture, 'package': {'path': capture + '.zip', 'sha256': 'c' * 64}}
               for capture in ['second-transport', 'first-transport']]
    def row(capture, **values):
        return {'status': 'confirmed', 'scope': {'source_group': 'metadata'}, 'host': 'query-host',
                'source': {'source_id': capture, 'path': '/synthetic/metadata.xml',
                           'sha256': 'a' * 64, 'collected_at': '2026-01-01T00:00:00Z'}, **values}
    nodes = [row(s['id'], object_id=oid, type='SoftwareComponent',
                 attributes={'ClassIdentifier': 'jps', 'Name': oid})
             for s in sources for oid in ['S', 'T']]
    edges = [row(sources[capture]['id'], id=label, object_id='S', target_id=target,
                 association='DependsOnComponents') for capture, label, target in
             [(0, 'a1', 'T'), (1, 'b1', 'T'), (0, 'a2', 'T'), (1, 'b2', 'S')]]
    m = Metadata(Resolver({'sources': sources, 'inventories': {'report_metadata_nodes': nodes,
                                                             'report_metadata_edges': edges}}, {}))
    expected = sorted(m.nodes, key=m.presentation_key)
    assert m.ids('SoftwareComponent') == m.class_ids('jps') == expected
    assert [r['id'] for r in m.refs('S', 'DependsOnComponents')] == ['a1', 'b1', 'a2', 'b2']
    assert [r['id'] for r in m.refs('S', 'DependsOnComponents', 'T')] == ['a1', 'b1', 'a2']
    first_s = next(oid for oid in m.ids('SoftwareComponent')
                   if m.sources(oid)[0]['source']['source_id'] == sources[0]['id']
                   and m.attr(oid, 'Name')['value'] == 'S')
    assert [r['id'] for r in m.refs(first_s, 'DependsOnComponents')] == ['a1', 'a2']
    assert len(m.targets(first_s, 'DependsOnComponents')) == 1


def test_empty_class_query_preserves_missing_and_conflicting_classification():
    m = graph()
    assert m.class_ids('') == ['C']
    original = deepcopy(m.r.bundle)
    original['inventories']['report_metadata_nodes'].append({
        **original['inventories']['report_metadata_nodes'][0], 'attributes': {'ClassIdentifier': 'other'}})
    changed = Metadata(Resolver(original, {}))
    assert changed.class_ids('jps') == changed.class_ids('other') == []
    assert changed.class_ids('') == ['C', 'S']


def test_three_capture_scalars_keep_conflicts_without_filling_a_missing_local_value():
    from tests.test_independent_permanent_review import metadata_repository_captures
    def captured(value=None):
        rows = [{'query_type': 'SoftwareComponent', 'uri': 'S',
                 'attribute': 'ClassIdentifier', 'value': 'jps'}]
        if value:
            rows += [{'query_type': 'SoftwareComponent', 'uri': 'S',
                      'attribute': 'ReportProperty:services.rmi.port', 'value': value}]
        return rows
    r = metadata_repository_captures(captured('12345'), captured('12346'), captured()).r
    m = Metadata(r)
    observations = [m.prop(oid, 'services.rmi.port') for oid in m.class_ids('jps')]
    assert [row['status'] for row in observations] == ['conflict', 'conflict', 'not_found']
    assert all(row['value'] is None for row in observations)
    assert [row.get('candidates') for row in observations] == [['12345', '12346'], ['12345', '12346'], None]
    # A separate operation sees revised original evidence; no process/global cache.
    revised = deepcopy(r.bundle)
    revised['inventories']['metadata_rows'][0]['value'] = 'different-class'
    assert len(Metadata(Resolver(revised, {})).class_ids('jps')) == 0


def test_generation_reuses_section_models_without_changing_complete_mappings(tmp_path, monkeypatch):
    from app.platforms.sas94 import key_configuration, log_locations, product_repositories
    from app.platforms.sas94.evidence import consolidate
    from app.platforms.sas94.report import generate_report
    from tests.test_sas94_key_configuration import sample

    bundle = consolidate([sample(topology='Multi-Machine Deployment'),
                          sample('node-b', 'metadata_server', 'Multi-Machine Deployment')])
    selected = [
        (key_configuration, key_configuration.ConfigurationData, 'key_configuration_mapping'),
        (log_locations, log_locations.LogData, 'log_locations_mapping'),
        (product_repositories, product_repositories.RepositoryData, 'product_repositories_mapping'),
    ]
    used = {}
    for module, model_type, key in selected:
        used[key] = {'render': [], 'mapping': []}
        def render(model, host, *, original=module.render, selected_key=key):
            used[selected_key]['render'].append(model)
            return original(model, host)
        def mapping(model, *, original=model_type.mapping, selected_key=key):
            used[selected_key]['mapping'].append(model)
            return original(model)
        monkeypatch.setattr(module, 'render', render)
        monkeypatch.setattr(model_type, 'mapping', mapping)
    output = tmp_path / 'generation-index-synthetic.docx'
    generated = generate_report(bundle, output)
    assert output.is_file()
    assert generated['validation']['document_validation']['status'] == 'passed'
    for _, model_type, key in selected:
        renderings, mappings = used[key]['render'], used[key]['mapping']
        assert len(renderings) == 2 and len(mappings) == 1
        assert renderings[0] is renderings[1] is mappings[0]
        assert generated[key] == model_type(Resolver(bundle, {})).mapping()


def test_cross_host_checks_use_index_and_recheck_alias_status():
    from app.platforms.sas94.key_configuration import ConfigurationData
    alias = dict(fact('alias', 'system.host_aliases', ['other']), evidence_class='operator_assertion')
    rows = CountedList([alias, fact('noise', 'noise')])
    model = ConfigurationData(resolver(rows, indexed=True))
    scans = rows.scans
    for _ in range(50):
        assert model.belongs('other', 'node')
        assert not model.belongs('remote', 'node')
    alias['status'] = 'conflict'
    assert not model.belongs('other', 'node')
    assert rows.scans == scans

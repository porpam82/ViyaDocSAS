"""Literal startup references require exact captured sources, never execution."""
from copy import deepcopy

from lxml import etree
import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import fill_cell
from app.platforms.sas94.report import NS, Resolver
from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_shell_files import parse


ROOT = '/synthetic/Lev9'
MAIN = ROOT + '/sas.servers'
WEB = ROOT + '/Web/WebServer/bin/httpdctl'
SPAWNER = ROOT + '/ObjectSpawner/ObjectSpawner.sh'
WHEN = '2026-11-02T00:00:00Z'
DISPATCH = 'case "$1" in\nstart)\nstart_servers;\n;;\nesac\n'
RAW = '''LEVELDIR=/synthetic/Lev9
start_web()
{
if [ -x "$WEB_DIR/bin/httpdctl" ]; then
"$WEB_DIR/bin/httpdctl" $STARTCMD
fi
}
dormant()
{
/synthetic/Lev9/ObjectSpawner/ObjectSpawner.sh start
}
start_servers()
{
WEB_DIR="$LEVELDIR/Web/WebServer"
STARTCMD=start
start_web;
return 0;
}
'''


def model(scripts=None, files=None, *, package_id='capture-one', extra_facts=()):
    scripts = scripts if scripts is not None else {MAIN: RAW + DISPATCH}
    files = files if files is not None else {WEB: 'b' * 64, SPAWNER: 'c' * 64}
    facts = []
    for path, text in scripts.items():
        facts.extend(parse(text, 'startup', source=path, host='node-a')[0])
    facts.extend(extra_facts)
    observed = {**{path: 'a' * 64 for path in scripts}, **files}
    for line, (path, digest) in enumerate(observed.items(), 1):
        facts.append({'key': 'inventory.collection_files',
                      'value': {'path': path, 'bytes': 500, 'sha256': digest,
                                'status': 'partial', 'rule': 'service_startup',
                                'host': 'node-a', 'collected_utc': WHEN},
                      'host': 'node-a', 'status': 'inferred', 'evidence_class': 'collection_inventory',
                      'source': {'file': 'evidence/files.jsonl', 'sha256': 'd' * 64,
                                 'collected_utc': WHEN, 'line': line}})
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'hostname': 'node-a',
                               'client': 'Synthetic', 'environment': 'TEST', 'collected_utc': WHEN,
                               'collection_id': package_id, 'facts': facts},
                              {'path': 'synthetic-package.json', 'sha256': 'e' * 64})
    return RemainingData(Resolver(bundle, {}))


def scripts(rows):
    return {row['script']['value'] for row in rows}


def test_reached_helper_uses_ancestor_literals_and_inventoried_file_only():
    data = model()
    before = deepcopy(data.r.bundle)
    rows = declared_startup_rows(data, 'node-a')
    assert scripts(rows) == {WEB}
    row, = rows
    assert row['type']['value'] == 'SAS Web Server Configuration'
    assert row['operands']['value'] == 'start'
    assert row['run_as']['value'] is None and row['depends_on']['value'] is None
    for field in ('type', 'script', 'operands'):
        assert row[field]['status'] == 'inferred' and row[field]['highlight']
        assert row[field]['mapping_basis'] == 'static_declared_reference'
        assert row[field]['condition_evaluated'] is False
        assert row[field]['membership_established'] is False
        assert row[field]['effective_value_verified'] is False
    assert row['script']['declared_conditions'][0]['kind'] == 'file_guard'
    assert row['script']['observed_script_sha256'] == 'b' * 64
    assert row['script']['declaration_capture'] == ['capture-one', 'synthetic-package.json', 'e' * 64, WHEN, 'node-a']
    assert {4, 5, 14, 15, 16}.issubset({source['line'] for source in row['script']['sources']})
    assert 'conditions not evaluated' in row['type']['display_value']
    assert data.r.bundle == before


def test_external_source_remains_visible_in_word_without_claiming_membership():
    data = model({MAIN: RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH})
    row, = declared_startup_rows(data, 'node-a')
    label = row['type']
    assert 'declared conditional reference; flow unresolved' in label['display_value']
    assert '$LEVELDIR/level_env.sh' in label['display_value']
    assert label['external_source_evidence']
    cell = etree.fromstring(('<w:tc xmlns:w="' + NS['w'] + '"><w:p><w:r><w:t>old</w:t></w:r></w:p></w:tc>').encode())
    fill_cell(cell, label)
    visible = ''.join(cell.itertext())
    assert 'flow unresolved' in visible and 'level_env.sh' in visible
    assert cell.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)


def test_eval_is_only_an_unresolved_external_declaration():
    row, = declared_startup_rows(model({MAIN: RAW + 'eval "$UNKNOWN"\n' + DISPATCH}), 'node-a')
    assert 'flow unresolved' in row['type']['display_value']
    assert 'external source or eval' in row['type']['display_value']
    assert not row['script']['flow_resolved']


@pytest.mark.parametrize('change', ['missing_controller', 'missing_child', 'wrong_controller_hash',
                                  'conflicting_child_hash', 'foreign_host', 'different_time',
                                  'historical_child', 'foreign_package', 'missing_catalog',
                                  'mismatched_catalog_hash', 'conflicted_statement'])
def test_capture_hash_host_and_exact_inventory_are_required(change):
    data = model()
    inventory = [fact for fact in data.r.facts if fact['key'] == 'inventory.collection_files']
    main = next(fact for fact in inventory if fact['value']['path'] == MAIN)
    child = next(fact for fact in inventory if fact['value']['path'] == WEB)
    statement = next(row for row in data.r.inventory['startup_statements'] if row['kind'] == 'command_reference' and row['function'] == 'start_web')
    if change == 'missing_controller': data.r.facts.remove(main)
    elif change == 'missing_child': data.r.facts.remove(child)
    elif change == 'wrong_controller_hash': main['value']['sha256'] = 'f' * 64
    elif change == 'conflicting_child_hash':
        other = deepcopy(child);other['value']['sha256'] = 'f' * 64;data.r.facts.append(other)
    elif change == 'foreign_host': child['scope']['host'] = 'node-b'
    elif change == 'different_time': child['value']['collected_utc'] = '2026-11-03T00:00:00Z'
    elif change == 'historical_child': child['value']['lifecycle'] = 'historical_candidate'
    elif change == 'foreign_package':
        source = next(s for s in data.r.bundle['sources'] if s['id'] == child['source']['source_id'])
        source['package'] = {'path': 'other-package.json', 'sha256': 'f' * 64}
    elif change == 'missing_catalog': data.r.bundle['sources'] = []
    elif change == 'mismatched_catalog_hash':
        next(s for s in data.r.bundle['sources'] if s['id'] == statement['source']['source_id'])['sha256'] = 'f' * 64
    elif change == 'conflicted_statement': statement['status'] = 'conflict'
    assert declared_startup_rows(data, 'node-a') == []


@pytest.mark.parametrize('replacement', [
    'WEB_DIR="$LEVELDIR/Web/WebServer"\nWEB_DIR=/elsewhere',
    'WEB_DIR="$(printf /synthetic/Lev9/Web/WebServer)"',
    "WEB_DIR='$LEVELDIR/Web/WebServer'",
    'if [ "$?" -eq 0 ]; then\nWEB_DIR="$LEVELDIR/Web/WebServer"\nfi',
    'WEB_DIR="$UNKNOWN/Web/WebServer"',
    'WEB_DIR="$WEB_DIR/Web/WebServer"',
    'WEB_DIR="$LEVELDIR/Web/WebServer"\nWEB_DIR=PRIVATE_SECRET_SENTINEL',
])
def test_unresolved_conditional_conflicting_and_literal_dollar_assignments_block_paths(replacement):
    raw = RAW.replace('WEB_DIR="$LEVELDIR/Web/WebServer"', replacement)
    assert declared_startup_rows(model({MAIN: raw + DISPATCH}), 'node-a') == []


def test_assignment_after_helper_call_is_not_used_to_expand_earlier_declaration():
    raw = RAW.replace('WEB_DIR="$LEVELDIR/Web/WebServer"\nSTARTCMD=start\nstart_web;',
                      'STARTCMD=start\nstart_web;\nWEB_DIR="$LEVELDIR/Web/WebServer"')
    assert declared_startup_rows(model({MAIN: raw + DISPATCH}), 'node-a') == []


@pytest.mark.parametrize('change', ['no_dispatch', 'stop_only', 'duplicate_helper', 'malformed', 'relevant_gap', 'template'])
def test_only_unique_structurally_valid_start_declarations_are_used(change):
    raw, dispatch, path = RAW, DISPATCH, MAIN
    if change == 'no_dispatch': dispatch = ''
    elif change == 'stop_only': dispatch = DISPATCH.replace('start)', 'stop)')
    elif change == 'duplicate_helper': raw += 'start_web()\n{\nreturn 0;\n}\n'
    elif change == 'malformed': raw = raw.replace('fi\n}', '}')
    elif change == 'template': path = ROOT + '/templates/sas.servers'
    data = model({path: raw + dispatch})
    if change == 'relevant_gap':
        row = deepcopy(next(r for r in data.r.inventory['startup_statements'] if r['function'] == 'start_web'))
        row.update(kind='projection_gap', text='', reason='unsupported_function_flow')
        data.r.inventory['startup_statements'].append(row)
    assert declared_startup_rows(data, 'node-a') == []


def test_dormant_projection_gap_does_not_promote_or_disable_another_declaration():
    data = model()
    row = deepcopy(next(r for r in data.r.inventory['startup_statements'] if r['function'] == 'dormant'))
    row.update(kind='projection_gap', text='', reason='unsupported_function_flow')
    data.r.inventory['startup_statements'].append(row)
    assert scripts(declared_startup_rows(data, 'node-a')) == {WEB}


def test_loop_body_is_not_expanded_even_when_its_command_path_is_literal():
    raw = RAW.replace('if [ -x "$WEB_DIR/bin/httpdctl" ]; then', 'for ITEM in one two; do').replace('fi\n}', 'done\n}')
    assert declared_startup_rows(model({MAIN: raw + DISPATCH}), 'node-a') == []


def test_companion_requires_exact_main_start_call_and_its_own_dispatch_and_inventory():
    main = 'LEVELDIR=/synthetic/Lev9\nstart_servers()\n{\n$LEVELDIR/sas.servers.pre start\n}\n' + DISPATCH
    companion = RAW + DISPATCH
    data = model({MAIN: main, ROOT + '/sas.servers.pre': companion})
    rows = declared_startup_rows(data, 'node-a')
    assert scripts(rows) == {WEB}
    assert {MAIN, ROOT + '/sas.servers.pre'}.issubset({source['path'] for source in rows[0]['script']['sources']})
    for invalid in (main.replace('sas.servers.pre start', 'sas.servers.pre stop'),
                    main.replace('$LEVELDIR/sas.servers.pre start', 'return 0;')):
        assert not declared_startup_rows(model({MAIN: invalid, ROOT + '/sas.servers.pre': companion}), 'node-a')
    assert not declared_startup_rows(model({ROOT + '/sas.servers.pre': companion}), 'node-a')
    assert not declared_startup_rows(model({MAIN: main, ROOT + '/sas.servers.pre': RAW}), 'node-a')


def test_companion_does_not_inherit_main_function_variables_as_effective_environment():
    main = ('LEVELDIR=/synthetic/Lev9\nstart_servers()\n{\nWEB_DIR="$LEVELDIR/Web/WebServer"\n'
            '$LEVELDIR/sas.servers.pre start\n}\n' + DISPATCH)
    child = RAW.replace('WEB_DIR="$LEVELDIR/Web/WebServer"\n', '') + DISPATCH
    assert not declared_startup_rows(model({MAIN: main, ROOT + '/sas.servers.pre': child}), 'node-a')


def test_same_script_from_another_capture_cannot_complete_a_controller_graph():
    first = model(files={})
    second = model(scripts={}, package_id='capture-two')
    first.r.bundle['sources'].extend(second.r.bundle['sources'])
    first.r.bundle['collection_packages'].extend(second.r.bundle['collection_packages'])
    first.r.facts.extend(second.r.facts)
    assert not declared_startup_rows(first, 'node-a')


def test_multiple_captures_of_one_controller_are_not_arbitrarily_selected_or_merged():
    first = model()
    second = model({MAIN: RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH}, package_id='capture-two')
    for key in ('sources', 'facts', 'collection_packages'):
        first.r.bundle[key].extend(second.r.bundle[key])
    first.r.inventory['startup_statements'].extend(second.r.inventory['startup_statements'])
    assert not declared_startup_rows(first, 'node-a')


def test_duplicate_declared_child_in_one_capture_unions_external_caveats():
    raw = RAW.replace('start_web;\nreturn 0;', 'start_web;\nstart_sourced;\nreturn 0;')
    raw += 'start_sourced()\n{\n. $LEVELDIR/level_env.sh\n"$WEB_DIR/bin/httpdctl" $STARTCMD\n}\n'
    row, = declared_startup_rows(model({MAIN: raw + DISPATCH}), 'node-a')
    assert 'flow unresolved' in row['type']['display_value']
    assert 'level_env.sh' in row['type']['display_value']
    assert row['script']['external_source_evidence']
    assert {5, 23}.issubset({source['line'] for source in row['script']['sources']})


def test_services_integration_retains_placeholder_and_visible_conditions():
    data = model({MAIN: RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH})
    rows = data.services('node-a')
    declared = next(row for row in rows if row['script']['value'] == WEB)
    assert 'declared conditional reference; flow unresolved' in declared['type']['display_value']
    assert declared['type']['status'] == 'inferred' and declared['type']['highlight']
    assert declared['script']['mapping_basis'] == 'static_declared_reference'
    assert any(all(cell.get('value') is None for cell in row.values()) for row in rows)
    assert declared['run_as']['value'] is None and declared['depends_on']['value'] is None


@pytest.mark.parametrize('digest,expected', [('b' * 64, 'start, stop, status'), ('f' * 64, 'start')])
def test_service_details_accepts_only_exact_child_capture_for_supported_actions(digest, expected):
    actions = {'key':'sas.service.actions',
               'value':{'actions':['start','stop','status'],'scope':'declared_argument_case_labels'},
               'host':'node-a','status':'confirmed','evidence_class':'literal_source_not_executed',
               'source':{'file':WEB,'sha256':digest,'collected_utc':WHEN,'line':3}}
    data = model({MAIN: RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH}, extra_facts=[actions])
    row = next(row for row in data.services('node-a') if row['script']['value'] == WEB)
    assert row['operands']['value'] == expected
    assert row['type']['status'] == 'inferred' and 'flow unresolved' in row['type']['display_value']
    assert row['script']['effective_value_verified'] is False


@pytest.mark.parametrize('when,expected', [(WHEN, 'service-account'), ('2026-11-03T00:00:00Z', None)])
def test_unit_enrichment_requires_matching_capture_and_exact_child(when, expected):
    unit = {'key':'sas.services',
            'value':{'name':'synthetic-child.service','executable':WEB,
                     'User':'service-account','Requires':'synthetic-prerequisite.service'},
            'host':'node-a','status':'confirmed','evidence_class':'live_system',
            'source':{'command':['systemctl','show','synthetic-child.service'],
                      'sha256':'f' * 64,'collected_utc':when,'line':1}}
    data = model({MAIN: RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH}, extra_facts=[unit])
    row = next(row for row in data.services('node-a') if row['script']['value'] == WEB)
    assert row['run_as']['value'] == expected
    assert row['depends_on']['value'] == ('Requires: synthetic-prerequisite.service' if expected else None)
    assert row['type']['status'] == 'inferred' and 'flow unresolved' in row['type']['display_value']


def test_arbitrary_source_programs_are_never_executed(tmp_path):
    marker = tmp_path / 'must-not-execute'
    raw = RAW.replace('WEB_DIR="$LEVELDIR/Web/WebServer"', f'WEB_DIR="$(touch {marker})"')
    assert not declared_startup_rows(model({MAIN: raw + DISPATCH}), 'node-a')
    assert not marker.exists()

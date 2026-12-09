"""v5.2.58: execute the portable collector and import its real output packages.

SAS/LSF/PM services are not installed in this test environment. Terminal,
POSIX shell, archives, manifests, import/consolidation and Word generation run.
"""
import json
from itertools import combinations
from pathlib import Path
import shutil
import subprocess

import pytest

from app.platforms.sas94.evidence import consolidate, load_collection, validate_bundle
from app.platforms.sas94.report import Resolver, generate_report
from tests import test_sas94_shell_entry as entry

CASES = [('1', 'Metadata', True, True), ('2', 'Compute', False, True),
         ('3', 'MiddleTier', False, False), ('4', 'GridControl', False, False),
         ('5', 'GridNode', False, True), ('6', 'VAAR', False, True),
         ('7', 'SingleMachine', True, True), ('1,2', 'Metadata_Compute', True, True),
         ('2,5', 'Compute_GridNode', False, True), ('3,4,6', 'MiddleTier_GridControl_VAAR', False, True),
         ('1,3,4,5,6', 'Metadata_MiddleTier_GridControl_GridNode_VAAR', True, True)]

@pytest.mark.parametrize('tiers,suffix,identity,sas', CASES)
def test_question_matrix_real_terminal_and_package(tmp_path, monkeypatch, tiers, suffix, identity, sas):
    copied = tmp_path / 'SAS94_Collector_v5.2.58'
    shutil.copytree(entry.SCRIPT.parent, copied)
    monkeypatch.setattr(entry, 'SCRIPT', copied / 'collect_sas94.sh')
    output = copied / ('SAS94-RESULTADOS_' + suffix)
    code, text, _, _ = entry.interactive(tmp_path, roles=tiers, output=output, output_answer='')
    assert code == 0, text
    setup = text.split('--- A preparar a recolha ---')[0]
    prompts = ['Servidor detetado automaticamente:', 'Tiers deste servidor (', 'Ambiente (']
    if identity:
        prompts += ['Cliente: ', 'Website oficial do cliente (', 'Autor do documento (']
    prompts += ['Diretoria de resultados [', 'SASHome ', 'SASConfig/SASCFG (']
    if sas:
        prompts += ['Executável SAS (']
    if identity:
        prompts += ['SAS Software Depot ', 'Deployment Plan (pasta ou plan.xml)']
    assert [setup.index(x) for x in prompts] == sorted(setup.index(x) for x in prompts)
    for question in ['Cliente: ', 'Website oficial do cliente (', 'Autor do documento (',
                     'SAS Software Depot ', 'Deployment Plan (pasta ou plan.xml)']:
        assert setup.count(question) == int(identity), question
    assert setup.count('Executável SAS (') == int(sas)
    grid = bool(set(tiers.split(',')) & {'4', '5'})
    assert setup.count('Configuração Grid/LSF (') == int(grid)
    assert ('--- Caminhos opcionais ---' in setup) == identity
    assert f'Diretoria de resultados [{output}]' in setup
    directory, archives, bundle = entry.package(output)
    assert '-' + suffix + '-' in directory.name and archives[0].name.startswith(directory.name)
    envelope = json.loads((directory / 'collection.json').read_text())
    assert envelope['report_identity_applicable'] == identity
    assert (envelope['client'] is not None) == identity
    sas_event = next(e for e in entry.events(directory) if e['probe'] == 'sas_session')
    assert sas_event['outcome'] == ('SKIPPED' if sas else 'NOT_APPLICABLE')
    events = entry.events(directory)
    files = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    summary = json.loads((directory / 'validation/report.json').read_text())
    assert summary['effective_failures'] == sum(r['outcome'] == 'FAILED' for r in events + files)
    assert summary['operations'] == len(events + files) == sum(summary['outcomes'].values())
    assert not any(r.get('rule', '').startswith('depot_') and r['status'] == 'not_available' for r in files)
    assert validate_bundle(bundle)['passed']


def test_all_127_menu_combinations_have_canonical_unique_names(tmp_path):
    source = entry.SCRIPT.read_text().split('kill_descendants() {', 1)[0]
    lines = [source]
    names = ['Metadata', 'Compute', 'MiddleTier', 'GridControl', 'GridNode', 'VAAR', 'SingleMachine']
    expected = []
    for size in range(1, 8):
        for selected in combinations(range(1, 8), size):
            forward = ','.join(map(str, selected)); reverse = ','.join(map(str, reversed(selected)))
            for choice in (forward, reverse):
                lines.append(f'parse_menu_roles {choice}; selection_policy; printf "%s\\n" "$TIER_ID"')
                expected.append('SingleMachine' if 7 in selected else '_'.join(names[i - 1] for i in selected))
    run = subprocess.run(['/bin/sh', '-c', '\n'.join(lines), str(entry.SCRIPT)],
                         capture_output=True, text=True, timeout=20)
    assert run.returncode == 0 and run.stdout.splitlines() == expected


def test_top_level_operation_counters_do_not_count_nested_projections(tmp_path):
    events = tmp_path / 'validation/events.jsonl'; files = tmp_path / 'evidence/files.jsonl'
    events.parent.mkdir(); files.parent.mkdir()
    rows = [{'probe': 'ok', 'status': 'completed', 'detail': 'command_returned_zero',
             'source': {'status': 'failed'}},
            {'probe': 'no', 'status': 'not_applicable', 'detail': 'outside_selected_roles'},
            {'probe': 'skip', 'status': 'not_applicable', 'detail': 'explicitly_skipped'},
            {'probe': 'warn', 'status': 'partial', 'detail': 'timeout_or_output_limit'},
            {'probe': 'bad', 'status': 'failed', 'detail': 'command_exit_1'},
            {'probe': 'bad_log', 'status': 'failed', 'detail': 'sas_batch_log_contains_errors'}]
    events.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    files.write_text(json.dumps({'path': '/fixture.cfg', 'status': 'partial',
                                'reason': 'operator_excluded_additional_component',
                                'collected_content': {'status': 'failed'}}) + '\n')
    command = ['awk', '-v', 'mode=status_summary', '-f', str(entry.SCRIPT.parent / 'render_sas94_report.awk')]
    result = subprocess.run(command + [str(events), str(files)], capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert report['outcomes'] == dict(SUCCESS=1, NOT_APPLICABLE=1, SKIPPED=2, WARNING=1, FAILED=2)
    assert report['effective_failures'] == 2 and report['operations'] == 7
    assert report['status'] == 'partial' and report['outcome'] == 'FAILED'
    events.write_text('\n'.join(json.dumps(r) for r in rows[:3]))
    report = json.loads(subprocess.run(command + [str(events), str(files)], capture_output=True, text=True, check=True).stdout)
    assert report['status'] == 'completed' and report['effective_failures'] == 0


def test_consolidates_distinct_hosts_without_identity_overwrite_in_either_order(tmp_path):
    bundles = []
    for host, roles in [('fixture-meta', 'metadata'), ('fixture-compute', 'compute,grid-node'),
                        ('fixture-mid', 'middle-tier')]:
        root = tmp_path / host; root.mkdir()
        tools = entry.tools_path(root, optional=('sha256sum', 'gzip'))
        (tools / 'uname').unlink()
        (tools / 'uname').write_text('#!/bin/sh\nif [ "$1" = -n ]; then echo ' + host + '; else exec /bin/uname "$@"; fi\n')
        (tools / 'uname').chmod(0o700)
        output = root / 'results'
        args = ['/bin/sh', str(entry.SCRIPT), '--non-interactive', '--yes', '--environment', 'TEST',
                '--roles', roles, '--output-root', str(output), '--skip-sas', '--command-timeout', '1',
                '--include-additional', 'no']
        if roles == 'metadata':
            args += ['--client', 'Consolidation Client', '--customer-website', 'https://www.example.com/',
                     '--document-author', 'Report Author']
        run = subprocess.run(args, env=entry.environment(tools, root), capture_output=True, text=True, timeout=60)
        assert run.returncode == 0, run.stderr
        _, _, bundle = entry.package(output); bundles.append(bundle)
    for ordered in [bundles, list(reversed(bundles))]:
        consolidated = consolidate(ordered)
        assert validate_bundle(consolidated)['passed']
        assert consolidated['client'] == 'Consolidation Client'
        assert len(consolidated['hosts']) == 3
        assert {h['hostname'] for h in consolidated['hosts']} == {'fixture-meta', 'fixture-compute', 'fixture-mid'}
        resolver = Resolver(consolidated, {})
        assert resolver.pick('identity.client')['value'] == 'Consolidation Client'
        assert resolver.pick('identity.customer_website')['value'] == 'https://www.example.com/'
        assert resolver.pick('document.author')['value'] == 'Report Author'
        assert not consolidated.get('report_identity_pending')
    report = tmp_path / 'consolidated.docx'
    generate_report(consolidated, report)
    assert report.is_file() and report.stat().st_size > 10000
    with pytest.raises(ValueError, match='identities'):
        consolidate([bundles[0], dict(bundles[1], client='Different Client')])
    with pytest.raises(ValueError, match='identities'):
        consolidate([bundles[0], dict(bundles[1], environment='Production')])
    partial = consolidate(bundles[1:])
    assert partial['client'] is None and partial['report_identity_pending']
    assert consolidate([partial, bundles[0]])['client'] == 'Consolidation Client'

@pytest.mark.parametrize('scope,selected,client,accepted', [
    (False, ['middle-tier'], None, True), (False, ['compute', 'grid-execution', 'grid'], None, True),
    (True, ['metadata'], 'Fixture Client', True), (True, ['metadata'], None, False),
    (False, ['metadata'], None, False), ('false', ['middle-tier'], None, False),
    (False, [], None, False), (False, ['unknown'], None, False),
])
def test_missing_client_contract_is_explicit_and_tier_validated(tmp_path, scope, selected, client, accepted):
    from tests.test_sas94_shell_package import payloads, seal, json_bytes, archive
    data = payloads(); envelope = json.loads(data['collection.json'])
    envelope.update(report_identity_applicable=scope, selected_roles=selected, client=client)
    data['collection.json'] = json_bytes(envelope)
    path = archive(tmp_path / 'package.tar.gz', seal(data), compressed=True)
    if not accepted:
        with pytest.raises(ValueError):
            load_collection(path)
    else:
        bundle = load_collection(path)
        assert validate_bundle(bundle)['passed'] and bundle['client'] == client
        assert bool(bundle.get('report_identity_pending')) == (client is None)

@pytest.mark.parametrize('kind', ['event', 'file'])
def test_skip_outcome_cannot_hide_failed_technical_status(tmp_path, kind):
    from tests.test_sas94_shell_package import payloads, seal, jsonl, archive
    data = payloads()
    if kind == 'event':
        data['validation/events.jsonl'] = jsonl([{'probe': 'bad', 'status': 'failed',
            'detail': 'explicitly_skipped', 'outcome': 'SKIPPED'}])
    else:
        rows = [json.loads(line) for line in data['evidence/files.jsonl'].splitlines()]
        rows[0].update(status='failed', reason='operator_excluded_additional_component', outcome='SKIPPED')
        data['evidence/files.jsonl'] = jsonl(rows)
    with pytest.raises(ValueError, match='outcome'):
        load_collection(archive(tmp_path / 'package.tar', seal(data)))


def test_detected_lsf_prompts_on_middle_tier_without_report_or_sas_questions(tmp_path):
    config = tmp_path / 'lsf/conf'; config.mkdir(parents=True)
    (config / 'lsf.conf').write_text('LSF_CLUSTER_NAME=fixture_cluster\n')
    code, text, output, _ = entry.interactive(tmp_path, roles='3',
                                             env_overrides={'LSF_ENVDIR': str(config)})
    assert code == 0, text
    setup = text.split('--- A preparar a recolha ---')[0]
    assert setup.count('Configuração Grid/LSF [') == 1
    assert 'Cliente: ' not in setup and 'SAS Software Depot' not in setup
    assert 'Executável SAS (' not in setup
    directory, _, bundle = entry.package(output)
    assert any(e['probe'] == 'sas_session' and e['outcome'] == 'NOT_APPLICABLE' for e in entry.events(directory))
    assert validate_bundle(bundle)['passed']

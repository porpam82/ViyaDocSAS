"""Readable collector evidence with real AWK, including failure and size cases."""
import json
import os
from pathlib import Path
import shlex
import subprocess

import pytest

from tests.test_sas94_shell_entry import assert_no_secret, events, interactive, make_fake_sas, package

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'collectors/sas94'


def save(root, name, rows):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    return path


def test_human_report_preserves_source_paths_values_and_missing_sas_results(tmp_path):
    reports = tmp_path / 'reports'
    reports.mkdir()
    files = [
        save(tmp_path, 'collection.json', [dict(client='Cliente João', environment='QA',
             hostname='observed.example', collected_utc='2026-11-16', collector_version='test')]),
        save(tmp_path, 'validation/report.json', [dict(status='partial')]),
        save(tmp_path, 'validation/events.jsonl', [
            dict(probe='sas_metadata', status='failed', detail='command_exit_17'),
            dict(probe='sas_metadata', status='not_available', detail='no_query_output_directory'),
            dict(probe='sas_runtime', status='completed', detail='command_returned_zero'),
            dict(probe='sas_runtime_validation', status='partial', detail='query_errors_missing_status_or_unrecognized_logs'),
        ]),
    ]
    paths = ['/sas/Lev1/Context "A"/sasv9.cfg', '/sas/Lev2/Context B/sasv9.cfg']
    projections = ['evidence/configuration/000001-sasv9.cfg.jsonl',
                   'evidence/configuration/000002-sasv9.cfg.jsonl']
    files.append(save(tmp_path, 'evidence/files.jsonl', [
        dict(path=path, status='partial', reason='parser_reports_incomplete_or_unavailable_fields',
             collected_content=dict(path=projection))
        for path, projection in zip(paths, projections)
    ] + [dict(path='/sas/unreadable.cfg', status='not_available',
              reason='missing_or_unreadable', collected_content=None)]))
    files.append(save(tmp_path, 'collection/hardware/facts.jsonl', [
        dict(key='hardware.cpu.count', value=8, status='confirmed', source=dict(locator='nproc'))]))
    for number, (path, projection) in enumerate(zip(paths, projections), 1):
        files.append(save(tmp_path, projection, [dict(
            key='configuration.example', value={'memory': f'{number}G',
                'quoted': 'Text "x" and \\ paths', 'names': ['João', '🙂']},
            status='inferred', source=dict(file=path, locator='parser:cfg', line=4))]))
    run = subprocess.run(['awk', '-f', str(SOURCE / 'render_sas94_report.awk'), *map(str, files)],
        env={**os.environ, 'LC_ALL': 'C', 'S94_REPORT_DIR': str(reports)},
        text=True, capture_output=True, check=True, timeout=10)
    assert 'Cliente João' in run.stdout
    assert 'Metadata — servidores, bibliotecas e ligações: falhou.' in run.stdout
    assert 'Comando terminou com código 17.' in run.stdout
    assert 'Sem resultados da consulta.' in run.stdout
    assert 'Validação dos resultados: parcial; requer revisão.' in run.stdout
    assert 'Entradas com caminho de origem: 3' in run.stdout
    assert 'Com extrato técnico legível: 2' in run.stdout
    assert 'HARDWARE.txt: 1 observações' in run.stdout
    assert 'hardware.cpu.count' in (reports / 'HARDWARE.txt').read_text()
    for number, path in enumerate(paths, 1):
        text = (tmp_path / ('ficheiros' + path + '.extrato.txt')).read_text()
        assert path in text and f'Valor / memory: {number}G' in text
        assert 'João' in text and '🙂' in text and 'Text "x" and \\ paths' in text
        assert 'linha: 4' in text and '[parcial; requer revisão]' in text
        assert '"key":' not in text


def test_final_discovery_policy_cannot_overflow_full_configuration_stream(tmp_path):
    """Reproduce the old final append when only 250 bytes remain below 16 MiB."""
    output = tmp_path / 'result'
    private = tmp_path / 'private'
    domain = output / 'collection/sas_configuration'
    domain.mkdir(parents=True)
    private.mkdir()
    facts = domain / 'facts.jsonl'
    original = b' ' * (16 * 1024 * 1024 - 250)
    facts.write_bytes(original)
    (private / 'discovery-observations').write_text('')
    main = (SOURCE / 'collect_sas94.sh').read_text()
    append = main[main.index('append_facts() {'):main.index('run_bounded() {')]
    script = '\n'.join([
        'OUT=' + shlex.quote(str(output)), 'S94_PRIVATE=' + shlex.quote(str(private)),
        'JSON_AWK=' + shlex.quote(str(SOURCE / 'sas94_json.awk')),
        'FACT_HOST=fixture STARTED=2026-11-16 SELECTED_ROLES=metadata ROLES=metadata INCLUDE_ADDITIONAL=yes',
        "bytes() { wc -c < \"$1\"; }", 'event() { exit 19; }', append,
        '. ' + shlex.quote(str(SOURCE / 'discovery_sas94.sh')),
        'discovery_classify() { :; }', 'export_discovered_components',
    ])
    subprocess.run(['sh'], input=script, text=True, check=True, timeout=10,
                   env={**os.environ, 'LC_ALL': 'C'})
    assert facts.read_bytes() == original
    generated = list(domain.glob('*.jsonl'))
    assert all(path.stat().st_size <= 16 * 1024 * 1024 for path in generated)
    policy = [json.loads(line) for path in generated if path != facts
              for line in path.read_text().splitlines()]
    assert any(row['key'] == 'collection.discovery.policy' and
               row['value']['selected_roles'] == 'metadata' for row in policy)


@pytest.mark.parametrize('mode,detail', [
    ('startup_option', 'sas_diagnostic_option'),
    ('startup_license', 'sas_diagnostic_license'),
    ('startup_unknown', 'sas_diagnostic_unidentified'),
])
def test_sas_startup_failure_has_readable_diagnosis_without_raw_secrets(tmp_path, mode, detail):
    executable, _ = make_fake_sas(tmp_path, mode=mode)
    code, transcript, output, hidden = interactive(tmp_path, fake=executable)
    assert code == 0 and hidden is True, transcript
    directory, _, bundle = package(output)
    assert bundle['package_verification']['verified']
    observations = events(directory)
    for phase in ('metadata', 'runtime'):
        assert any(e['probe'] == f'sas_{phase}' and e['detail'] == 'command_exit_17'
                   for e in observations)
        assert any(e['probe'] == f'sas_{phase}_diagnostic' and e['detail'] == detail
                   for e in observations)
    report = (directory / 'reports/RELATORIO_RECOLHA.txt').read_text()
    assert 'Comando terminou com código 17.' in report
    assert report.count('Sem resultados da consulta.') == 2
    assert_no_secret(directory, transcript)

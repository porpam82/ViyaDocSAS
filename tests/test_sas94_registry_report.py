"""ViewRegistry generated output remains separate from original and historical files."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from app.platforms.sas94.shell_collection import read_shell_collection
from tests.test_sas94_shell_package import directory, digest, jsonl, observation, payloads
from tests.test_sas94_source_tree import reseal

ROOT = Path(__file__).resolve().parents[1]
RENDERER = ROOT / 'collectors/sas94/render_sas94_report.awk'
CURRENT = 'reports/DEPLOYMENT_REGISTRY_GERADO.txt'
HISTORY = 'reports/DEPLOYMENT_REGISTRY_HISTORICO.txt'


def invocation(home, scope):
    return [home + '/jre/bin/java', '-jar', home + '/deploymntreg/sas.tools.viewregistry.jar',
            *(['-all'] if scope == 'all' else []), '-out', '/private/generated-' + scope]


def fact(key, value, command):
    row = observation(key, value)
    row['source'] = {'command': command, 'sha256': digest(b'generated ViewRegistry output'),
                     'line': 1, 'locator': 'generated DeploymentRegistry.txt record',
                     'collected_utc': '2026-11-16T12:00:00Z'}
    return row


def generation(home, scope, status='completed'):
    command = invocation(home, scope)
    row = fact('sas.registry_generation', dict(sas_home=home, scope=scope, status=status,
        detail='generated' if status == 'completed' else 'utility_failed_or_unavailable',
        java=command[0], jar=command[2], jar_sha256=digest(b'JAR'),
        registry=home + '/deploymntreg/registry.xml', registry_sha256=digest(b'XML'),
        generated_at='2026-11-16T12:00:00Z', output_sha256=digest(b'generated ViewRegistry output'),
        output_bytes=29, exit_code=0 if status == 'completed' else 17), command)
    if status != 'completed':
        row['value']['output_sha256'] = None
        row['value']['output_bytes'] = None
        row['status'] = 'failed' if status == 'failed' else 'not_available'
    return row


def package(tmp_path, rows, *, shard=None):
    data = payloads(facts=rows, inventory=[])
    data['collection/sas_installation/facts.jsonl'] = data.pop('collection/hardware/facts.jsonl')
    path = directory(tmp_path / 'package', data)
    if shard is not None:
        (path / 'collection/sas_installation/facts-0002.jsonl').write_bytes(jsonl(shard))
    return path


def render(path, command=None):
    inputs = [path / name for name in ['collection.json', 'validation/report.json',
              'validation/events.jsonl', 'evidence/files.jsonl']]
    inputs.extend(sorted(path.glob('collection/*/facts*.jsonl')))
    result = subprocess.run([*(command or ['awk']), '-f', str(RENDERER), *map(str, inputs)],
        check=True, capture_output=True, text=True, timeout=10,
        env={**os.environ, 'LC_ALL': 'C', 'S94_COLLECTION_DIR': str(path),
             'S94_REPORT_DIR': str(path / 'reports')})
    (path / 'reports/RELATORIO_RECOLHA.txt').write_text(result.stdout)
    return result.stdout


@pytest.mark.parametrize('program', ['awk', 'mawk', 'busybox'])
def test_registry_extracts_preserve_commands_and_separate_current_and_history(tmp_path, program):
    if not shutil.which(program):
        pytest.skip(program + ' unavailable')
    home = "/opt/João's SASHome"
    current, history = invocation(home, 'current'), invocation(home, 'all')
    rows = [generation(home, 'current'),
        fact('sas.paths.home', home, current),
        fact('sas.products', {'product_id': 'CURRENT-PRODUCT', 'version': '9.4M8'}, current),
        fact('sas.hotfixes', {'displayname': 'CURRENT-HOTFIX'}, current),
        fact('collection.file_parse', {'mode': 'registry_text', 'status': 'completed'}, current),
        generation(home, 'all'),
        fact('sas.registry_history.paths.home', home, history),
        fact('sas.registry_history.products', {'product_id': 'HISTORICAL-PRODUCT', 'version': '9.4M3'}, history),
        fact('sas.registry_history.hotfixes', {'displayname': 'HISTORICAL-HOTFIX'}, history),
        fact('collection.file_parse', {'mode': 'registry_history', 'status': 'completed'}, history)]
    path = package(tmp_path, rows)
    text = render(path, command=[program, 'awk'] if program == 'busybox' else [program])
    current_text, history_text = (path / CURRENT).read_text(), (path / HISTORY).read_text()
    assert 'CURRENT-PRODUCT' in current_text and 'CURRENT-HOTFIX' in current_text
    assert 'HISTORICAL-PRODUCT' not in current_text and 'HISTORICAL-HOTFIX' not in current_text
    assert 'HISTORICAL-PRODUCT' in history_text and 'HISTORICAL-HOTFIX' in history_text
    assert 'CURRENT-PRODUCT' not in history_text and 'CURRENT-HOTFIX' not in history_text
    assert 'não representa apenas os produtos atuais' in history_text
    assert 'Não é uma cópia de DeploymentRegistry.txt existente na instalação.' in current_text
    assert 'Comando: ' in current_text and '-out /private/generated-current' in current_text
    assert '-all -out /private/generated-all' in history_text
    assert 'collection.file_parse' in current_text and 'collection.file_parse' in history_text
    assert 'SASHome: ' + home in text
    assert 'Atual: recolhido | Histórico (-all): recolhido' in text
    assert CURRENT in text and HISTORY in text
    assert not (path / 'ficheiros').exists()
    reseal(path)
    imported, provenance = read_shell_collection(path)
    assert provenance['verification']['verified']
    assert sum(row['key'] == 'sas.products' for row in imported['facts']) == 1


def test_old_registry_files_and_other_commands_are_not_labelled_generated(tmp_path):
    old = observation('sas.registry_history.products', {'product_id': 'OLD-EXISTING'},
                      source='/sas/deploymntreg/DeploymentRegistry.txt')
    unrelated = fact('sas.products', {'product_id': 'RUNTIME-PRODUCT'}, ['sas', '-sysin', 'runtime.sas'])
    path = package(tmp_path, [old, unrelated])
    text = render(path)
    assert not (path / CURRENT).exists() and not (path / HISTORY).exists()
    general = (path / 'reports/PRODUTOS_E_CAMINHOS_SAS.txt').read_text()
    assert 'OLD-EXISTING' in general and 'RUNTIME-PRODUCT' in general
    assert 'Origem: /sas/deploymntreg/DeploymentRegistry.txt' in general
    assert 'Comando: sas -sysin runtime.sas' in general
    assert 'DEPLOYMENT REGISTRY\n' not in text


def test_failures_and_multiple_sashomes_keep_separate_generation_statuses(tmp_path):
    path = package(tmp_path, [generation('/opt/first', 'current'), generation('/opt/first', 'all', 'failed'),
                             generation('/opt/second', 'current', 'not_available')])
    text = render(path)
    assert 'SASHome: /opt/first\n  Atual: recolhido | Histórico (-all): falhou' in text
    assert 'SASHome: /opt/second\n  Atual: não disponível | Histórico (-all): não executado' in text
    assert 'utility_failed_or_unavailable' in (path / HISTORY).read_text()
    assert 'sas.products' not in (path / CURRENT).read_text()
    assert 'sas.registry_history.products' not in (path / HISTORY).read_text()
    reseal(path)
    read_shell_collection(path)


def test_generated_views_are_idempotent_and_accept_fact_shards(tmp_path):
    home = '/opt/multi'
    current, history = invocation(home, 'current'), invocation(home, 'all')
    path = package(tmp_path, [generation(home, 'current'), fact('sas.products', {'product_id': 'ONE'}, current)],
        shard=[generation(home, 'all'), fact('sas.registry_history.products', {'product_id': 'OLDER'}, history)])
    first = render(path)
    before = {name: (path / name).read_bytes() for name in [CURRENT, HISTORY]}
    assert render(path) == first
    assert before == {name: (path / name).read_bytes() for name in [CURRENT, HISTORY]}
    assert (path / CURRENT).read_text().count('DEPLOYMENT REGISTRY — EXTRATO GERADO') == 1
    reseal(path)
    read_shell_collection(path)


def test_legacy_command_strings_remain_visible_and_missing_origin_is_not_invented(tmp_path):
    command = '/opt/jre/bin/java -jar /opt/deploymntreg/sas.tools.viewregistry.jar -out /private/current'
    generated = fact('sas.products', {'product_id': 'GENERATED'}, [command])
    missing = observation('unrelated.observation', {'value': 'ordinary'}, source='/source')
    missing['source'] = {'locator': 'only-a-locator', 'collected_utc': '2026-11-16T00:00:00Z'}
    path = package(tmp_path, [generated, missing])
    text = render(path)
    assert command in (path / CURRENT).read_text()
    general = (path / 'reports/PRODUTOS_E_CAMINHOS_SAS.txt').read_text()
    assert 'Origem não registada.\nResultado: only-a-locator' in general
    assert 'Comando: 2026-11-16' not in general
    assert 'Registo de geração indisponível' in text


def test_duplicated_generation_status_conflict_is_not_reported_as_success(tmp_path):
    first = generation('/sas', 'current')
    conflicting = copy.deepcopy(first)
    conflicting['value']['status'] = 'failed'
    path = package(tmp_path, [first, conflicting])
    text = render(path)
    assert 'Atual: estados divergentes; rever extrato' in text
    assert text.count('- SASHome: /sas') == 1

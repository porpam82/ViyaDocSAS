"""Short component summaries describe observed roots without database claims."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from tests.test_sas94_shell_package import directory, jsonl, observation, payloads

ROOT = Path(__file__).resolve().parents[1]
RENDERER = ROOT / 'collectors/sas94/render_sas94_report.awk'


def component(kind, name, root, status='identified', **extra):
    return observation('sas.components', {'id': kind + ':' + str(root), 'type': kind,
        'name': name, 'paths': {'root': root}, 'identification_status': status,
        'collection_status': 'completed', **extra}, source=root or '/collector/inventory')


def report(tmp_path, rows, *, command=None, shard=None):
    path = directory(tmp_path / 'package', payloads())
    (path / 'reports').mkdir(exist_ok=True)
    inputs = [path / name for name in ['collection.json', 'validation/report.json',
              'validation/events.jsonl', 'evidence/files.jsonl', 'collection/hardware/facts.jsonl']]
    if rows is not None:
        source = path / 'collection/sas_configuration/components.jsonl'
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(jsonl(rows))
        inputs.append(source)
    if shard is not None:
        source = path / 'collection/sas_configuration/components-0002.jsonl'
        source.write_bytes(jsonl(shard))
        inputs.append(source)
    result = subprocess.run([*(command or ['awk']), '-f', str(RENDERER), *map(str, inputs)],
        check=True, capture_output=True, text=True, timeout=10,
        env={**os.environ, 'LC_ALL': 'C', 'S94_COLLECTION_DIR': str(path),
             'S94_REPORT_DIR': str(path / 'reports')})
    return result.stdout, path


@pytest.mark.parametrize('program', ['awk', 'mawk', 'busybox'])
def test_summary_uses_component_names_and_paths_across_environments(tmp_path, program):
    if not shutil.which(program):
        pytest.skip(program + ' unavailable')
    rows = [
        component('web_database', 'PortalData', '/srv/customer-A/Lev2/PortalData'),
        component('postgresql_data_server', 'Finance Database', '/custom/root/Finance Database', 'candidate'),
        component('postgresql_data_server', 'Decisões', '/second/Lev4/Decisões'),
        component('application_context', 'SASApp', '/srv/customer-A/Lev2/SASApp'),
        component('application_context', 'Risk Compute', '/second/Lev4/Risk Compute', 'candidate'),
        component('web_app_server', 'SHOULD_NOT_APPEAR', '/web/server'),
        observation('irrelevant.component', {'type': 'postgresql_data_server', 'name': 'ALSO_IGNORED'}),
    ]
    text, path = report(tmp_path, rows, command=[program, 'awk'] if program == 'busybox' else [program])
    assert 'Data servers encontrados (identificados ou candidatos): 3' in text
    assert 'Contextos de aplicação SAS encontrados: 2' in text
    assert 'PortalData | /srv/customer-A/Lev2/PortalData | identificado' in text
    assert 'Finance Database | /custom/root/Finance Database | candidato; por confirmar' in text
    assert 'Decisões | /second/Lev4/Decisões | identificado' in text
    assert 'Risk Compute | /second/Lev4/Risk Compute | candidato; por confirmar' in text
    assert 'Cobertura: nas raízes analisadas, não levantamento completo.' in text
    assert 'Número de bases internas não apurado. Serviços ativos não validados.' in text
    assert 'SHOULD_NOT_APPEAR' not in text and 'ALSO_IGNORED' not in text
    assert 'system.memory_bytes' in (path / 'reports/HARDWARE.txt').read_text()
    assert '2. FICHEIROS DE ORIGEM' in text and '5. ÍNDICE:' in text


def test_summary_does_not_infer_database_count_or_running_services(tmp_path):
    text, _ = report(tmp_path, [component('postgresql_data_server', 'OneCluster', '/any/OneCluster',
        database_count=999, databases=['PRIVATE_DATABASE_NAME'], running=True)])
    assert 'Data servers encontrados (identificados ou candidatos): 1' in text
    assert '999' not in text and 'PRIVATE_DATABASE_NAME' not in text and 'running' not in text
    assert 'Número de bases internas não apurado. Serviços ativos não validados.' in text


def test_summary_handles_empty_and_absent_inventory_honestly(tmp_path):
    empty, _ = report(tmp_path, [])
    assert 'Data servers encontrados (identificados ou candidatos): 0' in empty
    assert 'Contextos de aplicação SAS encontrados: 0' in empty
    assert 'não levantamento completo' in empty and 'não apurado' in empty
    old_root = tmp_path / 'old'
    old_root.mkdir()
    absent, _ = report(old_root, None)
    assert 'COMPONENTES DE DADOS E CONTEXTOS SAS' not in absent


def test_summary_deduplicates_component_roots_across_shards_and_keeps_conflicts(tmp_path):
    first = component('postgresql_data_server', 'Finance', '/any/Finance', 'candidate')
    second = component('postgresql_data_server', 'Finance', '/any/Finance', 'identified')
    text, _ = report(tmp_path, [first, first], shard=[second])
    assert 'Data servers encontrados (identificados ou candidatos): 1' in text
    assert text.count('Finance | /any/Finance |') == 1
    assert 'identificação divergente; rever evidências' in text


def test_summary_does_not_invent_missing_path_or_identification(tmp_path):
    text, _ = report(tmp_path, [component('application_context', 'Custom Context', None, 'unknown')])
    assert 'Custom Context | caminho não registado | identificação não confirmada' in text
    assert 'Contextos de aplicação SAS encontrados: 1' in text


def test_summary_limits_long_lists_without_hiding_total(tmp_path):
    rows = [component('postgresql_data_server', f'Cluster-{i}', f'/custom/Cluster-{i}', 'candidate')
            for i in range(60)]
    text, _ = report(tmp_path, rows)
    assert 'Data servers encontrados (identificados ou candidatos): 60' in text
    assert 'Mostrados 50 de 60; restantes no inventário técnico de componentes.' in text
    assert 'Cluster-49 | /custom/Cluster-49' in text
    assert 'Cluster-50 | /custom/Cluster-50' not in text

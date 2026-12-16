"""Exercise the real shell-to-importer-to-cover mapping, with synthetic inputs."""
import json
import subprocess

import pytest

from app.platforms.sas94.cover import CoverData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_cover import licence
from tests.test_sas94_shell_entry import run, package, interactive, SCRIPT


@pytest.mark.parametrize('option,expected', [
    ('single', 'Single Machine Deployment'), ('multi', 'Multi-Machine Deployment')])
def test_shell_deployment_and_sid_names_feed_cover_without_python(tmp_path, option, expected):
    inputs = tmp_path / 'inputs'
    inputs.mkdir()
    licence(inputs / 'SAS94_example.txt', ['Base SAS', 'SAS Example Solution'])
    result, destination = run(tmp_path, '--offline', '--additional', inputs,
                              '--deployment-type', option)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(destination)
    fact = next(f for f in bundle['facts'] if f['key'] == 'deployment.type')
    assert fact['value'] == expected
    assert fact['scope']['host'] is None
    assert fact['method'] == 'manual' and fact['evidence_class'] == 'manual_user'
    assert fact['source']['path'] == 'operator_prompt'
    assert fact['source']['locator'] == 'deployment_type; scope=complete_environment'
    # An offline media capture proves contents only. Corroborate the site
    # with a separately verified installation before checking the cover.
    from app.platforms.sas94.evidence import consolidate
    from tests.test_sas94_general_summary import sample
    assert not CoverData(Resolver(bundle, {})).products[0]['value']
    machine = sample(order='EXAMPLE')
    machine['client'] = bundle['client']
    cover = CoverData(Resolver(consolidate([bundle, machine]), {}))
    assert cover.resolve('deployment.topology', 11)['value'] == expected
    assert [r['value'] for r in cover.products] == ['Base SAS', 'SAS Example Solution']
    assert all(r['evidence_classes'] == ['supplied_license'] for r in cover.products)
    assert [r['sources'][0]['line'] for r in cover.products] == [6, 7]
    assert cover.page_mapping()['language'] == 'en'


def test_omitted_option_records_gap_without_inventing_deployment(tmp_path):
    result, destination = run(tmp_path, '--offline')
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(destination)
    assert not any(f['key'] == 'deployment.type' for f in bundle['facts'])
    events = [json.loads(line) for line in (directory / 'validation/events.jsonl').read_text().splitlines()]
    assert any(e['probe'] == 'deployment.type' and e['outcome'] == 'NOT_APPLICABLE' for e in events)


def test_invalid_deployment_option_is_rejected_before_collection(tmp_path):
    result = subprocess.run(['/bin/sh', str(SCRIPT), '--deployment-type', 'All-in-One'],
                            cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2 and 'single or multi' in result.stderr
    assert not list(tmp_path.iterdir())


def test_interactive_environment_deployment_survives_import(tmp_path):
    result, transcript, destination, _ = interactive(tmp_path, cli_args=('--deployment-type', 'multi'))
    assert result == 0, transcript
    _, _, bundle = package(destination)
    record = CoverData(Resolver(bundle, {})).resolve('deployment.topology', 11)
    assert record['value'] == 'Multi-Machine Deployment'
    assert record['status'] == 'provided'

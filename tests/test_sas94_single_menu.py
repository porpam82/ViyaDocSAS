"""Exercise the actual menu and package; SAS production access is not simulated here."""
import pytest

from app.platforms.sas94.cover import CoverData, mapping_markdown
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.branding import prepare_branding
from app.platforms.sas94.evidence import validate_bundle
from tests.test_sas94_shell_entry import interactive, run, package
from tests.test_sas94_branding_deployment import logo_manifest
from tests.test_sas94_cover import model


def test_all_in_one_tier_collects_every_local_component_without_a_layout_question(tmp_path):
    result, transcript, destination, _ = interactive(tmp_path, roles='7')
    assert result == 0, transcript
    assert '7 Single Machine (All in One)' in transcript
    assert 'Instalação (' not in transcript
    assert transcript.count('Tier deste servidor (') == 1
    _, _, bundle = package(destination)
    fact = next(f for f in bundle['facts'] if f['key'] == 'deployment.type')
    assert fact['value'] == 'Single Machine Deployment'
    assert fact['scope']['host'] is None and fact['method'] == 'manual'
    assert fact['source']['locator'] == 'role_selection:all-in-one; scope=complete_environment'
    policy = next(f['value'] for f in bundle['facts'] if f['key'] == 'collection.discovery.policy')
    assert 'all' in policy['selected_roles'].split(',')
    assert any(f['key'] == 'configuration.MEMSIZE' for f in bundle['facts'])
    assert CoverData(Resolver(bundle, {})).resolve('deployment.topology', 11)['value'] == 'Single Machine Deployment'


@pytest.mark.parametrize('selection,expected', [('8\n9', 'auto'), ('A\n9', 'auto'), ('10\n9', 'auto'), ('5', 'grid-execution'), ('1,2', 'metadata,compute')])
def test_other_menu_options_keep_discovery_without_declaring_topology(tmp_path, selection, expected):
    result, transcript, destination, _ = interactive(tmp_path, roles=selection)
    assert result == 0, transcript
    assert '8 Outros' not in transcript
    if '\n' in selection:
        assert 'Seleção inválida.' in transcript
    assert '9 Deteção automática' in transcript
    assert 'Instalação (' not in transcript
    menu = transcript.split('--- Qual é o tier deste servidor? ---', 1)[1].split('Tier deste servidor (', 1)[0]
    assert '—' not in menu and 'Serve para orientar' not in menu
    assert 'A Todos os componentes' not in menu
    _, _, bundle = package(destination)
    assert not any(f['key'] == 'deployment.type' for f in bundle['facts'])
    policy = next(f['value'] for f in bundle['facts'] if f['key'] == 'collection.discovery.policy')
    assert set(expected.split(',')) <= set(policy['selected_roles'].split(','))
    assert any(f['key'] == 'configuration.MEMSIZE' for f in bundle['facts'])


@pytest.mark.parametrize('declared,expected', [('multi', 'Multi-Machine Deployment'), ('auto', None)])
def test_identifying_compute_locally_does_not_decide_environment_layout(tmp_path, declared, expected):
    result, transcript, destination, _ = interactive(tmp_path, roles='9', cli_args=('--deployment-type', declared))
    assert result == 0, transcript
    _, _, bundle = package(destination)
    facts = [f for f in bundle['facts'] if f['key'] == 'deployment.type']
    assert ([f['value'] for f in facts]) == ([expected] if expected else [])
    assert 'Funções sugeridas pela descoberta local: Compute' in transcript
    assert 'Instalação do ambiente completo: ' + (expected or 'por confirmar') in transcript
    assert 'Recolha prevista neste servidor: Compute' in transcript
    assert any(f['key'] == 'configuration.MEMSIZE' for f in bundle['facts'])


def test_named_cli_all_in_one_is_attributed_and_rejects_multi_conflict(tmp_path):
    result, destination = run(tmp_path, '--offline', '--roles', 'all-in-one')
    assert result.returncode == 0, result.stderr
    _, _, bundle = package(destination)
    assert next(f for f in bundle['facts'] if f['key'] == 'deployment.type')['value'] == 'Single Machine Deployment'
    other = tmp_path / 'conflict'
    other.mkdir()
    result, destination = run(other, '--offline', '--roles', 'all-in-one', '--deployment-type', 'multi')
    assert result.returncode == 2 and 'conflicts' in result.stderr
    assert not destination.exists()


def test_revising_an_existing_logo_collection_does_not_duplicate_sources(tmp_path):
    bundle, _ = model(tmp_path / 'inputs')
    manifest = logo_manifest(tmp_path)
    first, _ = prepare_branding(bundle, website='https://www.example.com/', logo_manifest=manifest)
    second, logo = prepare_branding(first, logo_manifest=manifest)
    assert first == second and logo['record']['value'] == 'Synthetic logo fixture'
    assert validate_bundle(second)['passed']


def test_mapping_accepts_textual_operator_origin_as_well_as_logo_metadata(tmp_path):
    bundle, _ = model(tmp_path)
    for source in bundle['sources']:
        source['origin'] = 'Explicit operator context'
    text = mapping_markdown(CoverData(Resolver(bundle, {})).page_mapping())
    assert 'Actual Project Client' in text

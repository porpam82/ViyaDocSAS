"""Exercise the actual menu and package; SAS production access is not simulated here."""
import pytest
from zipfile import ZipFile
from lxml import etree

from app.documents.text_ranges import text_of
from app.platforms.sas94.cover import CoverData, mapping_markdown
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.platforms.sas94.installation_distribution import DistributionData, distribution_bounds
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
    assert transcript.count('Tiers deste servidor (') == 1
    _, _, bundle = package(destination)
    fact = next(f for f in bundle['facts'] if f['key'] == 'deployment.type')
    assert fact['value'] == 'Single Machine Deployment'
    assert fact['scope']['host'] is None and fact['method'] == 'manual'
    assert fact['source']['locator'] == 'role_selection:all-in-one; scope=complete_environment'
    policy = next(f['value'] for f in bundle['facts'] if f['key'] == 'collection.discovery.policy')
    assert 'all' in policy['selected_roles'].split(',')
    assert any(f['key'] == 'configuration.MEMSIZE' for f in bundle['facts'])
    assert CoverData(Resolver(bundle, {})).resolve('deployment.topology', 11)['value'] == 'Single Machine Deployment'


@pytest.mark.parametrize('selection,expected', [('9\n2', 'compute'), ('auto\n2', 'compute'), ('A\n2', 'compute'), ('10\n2', 'compute'), ('5', 'grid-execution'), ('1, 2,1', 'metadata,compute')])
def test_other_menu_options_keep_discovery_without_declaring_topology(tmp_path, selection, expected):
    result, transcript, destination, _ = interactive(tmp_path, roles=selection)
    assert result == 0, transcript
    assert '8 Outros' not in transcript
    if '\n' in selection:
        assert 'Seleção inválida.' in transcript
    assert '9 Deteção automática' not in transcript
    assert 'Instalação (' not in transcript
    menu = transcript.split('--- Quais são os tiers deste servidor? ---', 1)[1].split('Tiers deste servidor (', 1)[0]
    assert '—' not in menu and 'Serve para orientar' not in menu
    assert 'A Todos os componentes' not in menu
    _, _, bundle = package(destination)
    assert not any(f['key'] == 'deployment.type' for f in bundle['facts'])
    policy = next(f['value'] for f in bundle['facts'] if f['key'] == 'collection.discovery.policy')
    assert set(expected.split(',')) <= set(policy['selected_roles'].split(','))
    assert any(f['key'] == 'configuration.MEMSIZE' for f in bundle['facts'])
    declared = next(f for f in bundle['facts'] if f['key'] == 'collection.roles')
    assert declared['value'] == expected
    assert declared['method'] == 'manual' and declared['scope']['host']
    assert DistributionData(Resolver(bundle, {})).role(bundle['hosts'][0]['hostname'])['value']


@pytest.mark.parametrize('selection,expected', [
    ('1,2', 'Metadata Server / Compute Server'),
    ('1,2,3', 'Metadata Server / Compute Server / Middle Tier'),
    ('4,5', 'Grid Control / Management / Grid Node'),
])
def test_multiple_selected_tiers_survive_discovery_import_and_word_generation(tmp_path, selection, expected):
    def add_metadata(root):
        metadata = root / 'SASMeta/MetadataServer'
        metadata.mkdir(parents=True)
        (metadata / 'omaconfig.xml').write_text('<OMA PORT="8561"/>\n')
    code, transcript, output, _ = interactive(tmp_path, roles=selection, config_setup=add_metadata)
    assert code == 0, transcript
    _, _, bundle = package(output)
    assert len(bundle['hosts']) == 1
    assert not any(f['key'] == 'deployment.type' for f in bundle['facts'])
    policy = next(f['value'] for f in bundle['facts'] if f['key'] == 'collection.discovery.policy')
    assert 'custom' in policy['effective_roles'].split(','), 'Exercise the discovered internal-role regression'
    declared = next(f for f in bundle['facts'] if f['key'] == 'collection.roles')
    assert 'custom' not in declared['value'] and 'workspace' not in declared['value']
    host = bundle['hosts'][0]['hostname']
    assert DistributionData(Resolver(bundle, {})).role(host)['value'] == expected
    document = tmp_path / 'synthetic-multiple-tiers.docx'
    generate_report(bundle, document)
    with ZipFile(document) as archive:
        tree = etree.fromstring(archive.read('word/document.xml'))
    _, _, headings = distribution_bounds(tree)
    body = list(tree.find('w:body', NS))
    assert len(headings) == 1
    heading = text_of(body[headings[0]])
    assert heading.startswith(expected + ' ('), heading
    assert 'To be confirmed' not in heading and 'custom' not in heading


@pytest.mark.parametrize('declared,expected', [('multi', 'Multi-Machine Deployment'), ('auto', None)])
def test_identifying_compute_locally_does_not_decide_environment_layout(tmp_path, declared, expected):
    result, transcript, destination, _ = interactive(tmp_path, roles='2', cli_args=('--deployment-type', declared))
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

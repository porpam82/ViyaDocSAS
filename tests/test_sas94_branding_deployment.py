"""Cover sourcing and topology decisions; no customer data or network calls."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from app.platforms.sas94.branding import prepare_branding, website_url
from app.platforms.sas94.cover import CoverData, revise_cover, ASSETS, NS
from app.platforms.sas94.evidence import _adapt_collection, consolidate, validate_bundle
from app.platforms.sas94.report import Resolver, generate_report
from tests.test_sas94_cover import model
from tests.test_sas94_shell_entry import run, package


def host_bundle(host, fqdn=None, sas=True):
    source = {'file': '/collection/observations.json', 'sha256': 'a' * 64, 'locator': 'host observation'}
    facts = [{'key': 'system.hostname', 'value': host, 'host': host, 'status': 'confirmed',
              'source': source, 'evidence_class': 'live_system'}]
    if fqdn:
        facts.append(dict(facts[0], key='system.fqdn', value=fqdn))
    if sas:
        facts.append(dict(facts[0], key='sas.version', value='9.4M9', evidence_class='sas_session'))
    return _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'PROD',
        'hostname': host, 'collected_utc': '2026-11-05T12:00:00Z', 'facts': facts},
        {'path': host + '.json', 'sha256': hashlib.sha256(host.encode()).hexdigest()})


def test_automatic_multi_uses_consolidated_observed_sas_machines():
    bundle = consolidate([host_bundle('machine-a'), host_bundle('machine-b')])
    assert validate_bundle(bundle)['passed']
    cover = CoverData(Resolver(bundle, {}))
    record = cover.resolve('deployment.topology', 11)
    assert record['value'] == 'Multi-Machine Deployment' and record['method'] == 'derived'
    assert record['status'] == 'confirmed' and len(record['sources']) >= 2


def test_linux_only_samples_and_explicit_aliases_never_prove_multi():
    for bundles in ([host_bundle('a', sas=False), host_bundle('b', sas=False)],
                    [host_bundle('a', 'a.example.com'), host_bundle('a.example.com')]):
        cover = CoverData(Resolver(consolidate(bundles), {}))
        assert cover.resolve('deployment.topology', 11)['value'] is None


def test_one_observed_sas_machine_is_a_suggestion_not_exhaustive_proof():
    cover = CoverData(Resolver(host_bundle('one'), {}))
    assert cover.resolve('deployment.topology', 11)['value'] is None
    assert cover.deployment_evidence()['suggestion'] == 'Single Machine Deployment'
    assert cover.deployment_evidence()['status'] == 'inferred'


def test_manual_single_conflicts_with_two_observed_sas_hosts():
    cover = CoverData(Resolver(consolidate([host_bundle('a'), host_bundle('b')]), {}))
    cover.resolver.facts.append({'key': 'deployment.type', 'status': 'confirmed',
        'value': 'Single Machine Deployment', 'method': 'manual', 'source': cover.resolver.facts[0]['source']})
    record = cover.resolve('deployment.topology', 11)
    assert record['value'] is None and record['status'] == 'conflict'


def test_plan_suggestion_excludes_client_workstations_and_conflicts(tmp_path):
    bundle, _ = model(tmp_path)
    bundle['inventories']['planned_machines'] = [
        {'purposes': ['Metadata Server', 'Middle Tier'], 'status': 'confirmed', 'source': bundle['facts'][0]['source']},
        {'purposes': ['Clients - Administrative'], 'status': 'confirmed', 'source': bundle['facts'][0]['source']}]
    cover = CoverData(Resolver(bundle, {}))
    assert cover.deployment_evidence()['suggestion'] == 'Single Machine Deployment'
    assert cover.resolve('deployment.topology', 11)['value'] is None
    bundle['inventories']['planned_machines'][0]['status'] = 'conflict'
    assert cover.deployment_evidence()['suggestion'] is None


def logo_manifest(tmp_path, site='https://www.example.com/'):
    png = (ASSETS / 'customer-logo-missing-en.png').read_bytes()
    (tmp_path / 'logo.png').write_bytes(png)
    path = tmp_path / 'logo.json'
    path.write_text(json.dumps({'schema': 'sas94-customer-logo-v1', 'image': 'logo.png',
        'sha256': hashlib.sha256(png).hexdigest(), 'website': site, 'source_url': site,
        'locator': '#header img.logo', 'retrieved_at': '2026-11-05T12:00:00Z',
        'name': 'Synthetic logo fixture', 'original_asset_sha256': hashlib.sha256(png).hexdigest(),
        'transformation': 'Synthetic test PNG; not a real website lookup.'}))
    return path


def test_sourced_logo_has_hash_provenance_and_preserves_all_other_content(tmp_path):
    bundle, _ = model(tmp_path / 'inputs')
    base = tmp_path / 'base.docx'
    generate_report(bundle, base)
    manifest = logo_manifest(tmp_path)
    enriched, logo = prepare_branding(bundle, website='https://www.example.com/', logo_manifest=manifest)
    assert validate_bundle(enriched)['passed']
    assert not any(f['key'] == 'identity.customer_website' for f in bundle['facts'])
    out = tmp_path / 'cover.docx'
    result = revise_cover(enriched, base, out, logo=logo)
    assert not any(g['element'] == 'Customer logo' for g in result['diagnostics']['missing'])
    entry = next(f for f in result['page_mapping']['fields'] if f['field'] == 'customer.logo')['records'][0]
    assert entry['status'] == 'confirmed' and entry['sources'][0]['sha256']
    assert any(s.get('origin', {}).get('website') == 'https://www.example.com/'
               for s in result['page_mapping']['source_catalog'])
    with ZipFile(base) as before, ZipFile(out) as after:
        assert before.read('word/document.xml').split(b'<w:tbl>', 1)[1] == after.read('word/document.xml').split(b'<w:tbl>', 1)[1]
        for name in before.namelist():
            if name not in {'word/document.xml', 'word/media/image4.png'}:
                assert before.read(name) == after.read(name)
    generated = generate_report(enriched, tmp_path / 'full.docx', logo=logo)
    assert any(f['field'] == 'customer.logo' and f['status'] == 'confirmed' for f in generated['coverage']['fields'])


def test_logo_cannot_cross_customers_or_ignore_hash_failure(tmp_path):
    bundle, _ = model(tmp_path / 'inputs')
    manifest = logo_manifest(tmp_path)
    with pytest.raises(ValueError, match='must match'):
        prepare_branding(bundle, website='https://different.example.com/', logo_manifest=manifest)
    (tmp_path / 'logo.png').write_bytes((tmp_path / 'logo.png').read_bytes() + b'changed')
    with pytest.raises(ValueError, match='hash differs'):
        prepare_branding(bundle, website='https://www.example.com/', logo_manifest=manifest)


@pytest.mark.parametrize('url', ['https://user:secret@example.com/', 'https://example.com/?token=x',
                                'https://example.com/#fragment', 'file:///etc/passwd', 'not a website'])
def test_website_rejects_credentials_and_non_website_values(url):
    with pytest.raises(ValueError):
        website_url(url)


def test_shell_stores_website_for_later_lookup_with_manual_provenance(tmp_path):
    result, destination = run(tmp_path, '--offline', '--customer-website', 'https://www.example.com/', '--deployment-type', 'auto')
    assert result.returncode == 0, result.stderr
    _, _, bundle = package(destination)
    fact = next(f for f in bundle['facts'] if f['key'] == 'identity.customer_website')
    assert fact['value'] == 'https://www.example.com/' and fact['scope']['host'] is None
    assert fact['method'] == 'manual' and fact['source']['path'] == 'operator_prompt'


def test_publication_logo_snapshot_is_validated_and_reused_offline(tmp_path, monkeypatch):
    from app.platforms.sas94 import logo_acquisition as acquisition
    bundle, _ = model(tmp_path/'inputs')
    site = 'https://www.example.com/'
    bundle, _ = prepare_branding(bundle, website=site)
    logo = (ASSETS/'customer-logo-missing-en.png').read_bytes()
    def download(url, _site):
        if url == site:
            return b'<header><img alt="Logo" src="/brand.png"></header>'
        assert url == site + 'brand.png'
        return logo
    monkeypatch.setattr(acquisition, '_download', download)
    _, first = acquisition.publication_branding(bundle, tmp_path/'saved')
    assert first['manifest']['original_asset_sha256'] == hashlib.sha256(logo).hexdigest()
    monkeypatch.setattr(acquisition, '_download', lambda *_: pytest.fail('Cache replay made a network request'))
    _, replay = acquisition.publication_branding(bundle, tmp_path/'saved')
    assert first == replay


def test_logo_download_blocks_private_addresses_and_offsite_assets(monkeypatch):
    from types import SimpleNamespace
    from app.platforms.sas94 import logo_acquisition as acquisition
    monkeypatch.setattr(acquisition.subprocess, 'run', lambda *a, **k: SimpleNamespace(stdout=b'127.0.0.1 STREAM example'))
    site = 'https://www.example.com/'
    with pytest.raises(acquisition.LogoUnavailable, match='public address'):
        acquisition._download(site, site)
    with pytest.raises(acquisition.LogoUnavailable, match='official website'):
        acquisition._download('https://different.example.com/image.png', site)


@pytest.mark.parametrize('pixels', [(600, 150), (120, 480), (256, 256)])
def test_cover_logo_fits_original_frame_without_changing_asset(pixels):
    from io import BytesIO
    from PIL import Image
    from lxml import etree
    from app.platforms.sas94.cover import translate_missing_logo
    from app.platforms.sas94.template import DEFAULT_TEMPLATE

    png = BytesIO()
    Image.new('RGBA', pixels).save(png, format='PNG')
    logo = {'bytes': png.getvalue(), 'record': {'value': 'Test logo'}}
    with ZipFile(DEFAULT_TEMPLATE) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    tree = etree.fromstring(parts['word/document.xml'])
    anchor = tree.find(".//{*}docPr[@name='customer.logo']/..")
    extent = anchor.find('{*}extent')
    box = tuple(int(extent.get(axis)) for axis in ('cx', 'cy'))
    offsets = [anchor.find('{*}position' + axis + '/{*}posOffset') for axis in 'HV']
    origin = [int(el.text) for el in offsets]
    for _ in range(2):
        translate_missing_logo(parts, tree, logo)
        width, height = (int(extent.get(axis)) for axis in ('cx', 'cy'))
        assert width <= box[0] and height <= box[1]
        assert width == box[0] or height == box[1]
        assert width / height == pytest.approx(pixels[0] / pixels[1], rel=0.00001)
        assert extent.attrib == anchor.find('.//{*}pic/{*}spPr/{*}xfrm/{*}ext').attrib
        assert [int(el.text) for el in offsets] == [
            origin[0] + (box[0] - width) // 2, origin[1] + (box[1] - height) // 2]
        assert not anchor.find('.//{*}srcRect').attrib
        assert parts['word/media/image4.png'] == logo['bytes']


@pytest.mark.parametrize('bad_input', ['invalid_image', 'invalid_cache'])
def test_optional_logo_validation_uses_no_logo_without_bypassing_checks(tmp_path, monkeypatch, bad_input):
    from app.platform_service import render_installation
    from app.platforms.sas94 import logo_acquisition, processing

    site = 'https://www.example.com/'
    bundle, _ = prepare_branding(host_bundle('synthetic'), website=site)
    job = {'platform': 'sas94', 'answers': {}}
    if bad_input == 'invalid_cache':
        cache = tmp_path / 'branding' / hashlib.sha256(site.encode()).hexdigest()
        cache.mkdir(parents=True)
        (cache / 'manifest.json').write_text('[]')
    monkeypatch.setattr(logo_acquisition, '_site_logo', lambda url: (b'invalid', url, 'header'))

    def generate(bundle, target, *, answers, source_paths, logo):
        assert logo is None
        return {'coverage': {}, 'identity_preparation': {}}

    monkeypatch.setattr(processing, 'generate', generate)
    result = render_installation(job, bundle, tmp_path/'result.docx', 1)
    assert 'sem o logótipo' in result['extracted']['_web_logo_warning']
    assert '_web_logo_warning' not in bundle


def test_rejected_site_image_still_allows_validated_manual_fallback(tmp_path, monkeypatch):
    from app.platforms.sas94 import logo_acquisition

    site = 'https://www.example.com/'
    bundle, _ = prepare_branding(host_bundle('synthetic'), website=site)
    monkeypatch.setattr(logo_acquisition, '_site_logo', lambda url: (b'invalid', url, 'header'))
    _, logo = logo_acquisition.publication_branding(bundle, tmp_path/'branding', ASSETS/'customer-logo-missing-en.png')
    assert logo['manifest']['origin'] == 'operator_assertion'
    assert hashlib.sha256(logo['bytes']).hexdigest() == logo['manifest']['sha256']

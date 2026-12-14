"""Real controlled-template Word generation for synthetic multi-host installations."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
from PIL import Image
import pytest

from app.platforms.sas94.architecture import ArchitectureData, validate_architecture
from app.platforms.sas94.evidence import _adapt_collection, consolidate
from app.platforms.sas94.host_identity import review
from app.platforms.sas94.physical_diagram import render_pages
from app.platforms.sas94.report import Resolver, generate_report
from app.platforms.sas94.template import DEFAULT_TEMPLATE, load_contract


def installation(root, count, *, grid=True):
    """Original synthetic property captures remain separate from generated output."""
    root = Path(root); root.mkdir(parents=True, exist_ok=True)
    bundles, identities = [], []
    for index in range(count):
        short = f'synthetic-{index + 1}'
        fqdn = short + '.example.test'
        roles = (['metadata', 'compute', 'middle-tier'] if count == 1 else
                 ['metadata'] if index == 0 else ['compute', 'grid-controller'] if index == 1 else
                 ['middle-tier'] if index == 2 else ['grid-node'])
        if not grid:
            roles = [role for role in roles if not role.startswith('grid')]
        source = root / (short + '.properties')
        source.write_text(f'hostname={short}\nfqdn={fqdn}\nroles={",".join(roles)}\nsas_home=/opt/sas\n')
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        def fact(key, value, line=1, kind='live_system'):
            return {'key': key, 'value': value, 'host': short, 'status': 'confirmed', 'evidence_class': kind,
                    'source': {'file': str(source), 'sha256': digest, 'line': line, 'locator': 'properties:' + str(line)}}
        facts = [fact('system.hostname', short), fact('system.fqdn', fqdn, 2),
                 fact('system.os', 'Red Hat Enterprise Linux release 9.8 (Plow)'),
                 fact('sas.version', '9.4M9', kind='sas_session'),
                 fact('sas.paths.home', '/opt/sas', 4, 'installation_registry'),
                 fact('collection.roles', roles, 3, 'operator_assertion'),
                 fact('sas.products', {'name': 'Base SAS', 'product_id': 'base', 'version': '9.4',
                                       'installation_path': '/opt/sas/SASFoundation/9.4'}, kind='installation_registry')]
        if count == 1:
            facts.append(fact('deployment.type', 'Single Machine Deployment', kind='operator_assertion'))
        bundles.append(_adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Synthetic example',
                         'environment': 'TEST', 'hostname': short, 'collected_utc': '2026-12-10T12:00:00Z', 'facts': facts},
                         {'path': short + '.json', 'sha256': digest}))
        def record(value, line, prop):
            return {'value': value, 'source': {'path': source.name, 'sha256': digest, 'line': line, 'property': prop}}
        identities.append({'classification_reason': 'Synthetic original paired hostname capture; no service alias.',
                           'machine_short_name': record(short, 1, 'hostname'), 'machine_fqdn': record(fqdn, 2, 'fqdn'),
                           'sas_aliases': []})
    manifest = root / 'host-identity.json'
    manifest.write_text(json.dumps({'schema': 'sas94-host-identity-v2',
                                   'environments': [{'environment': 'TEST', 'hosts': identities}]}))
    return consolidate(bundles), manifest


@pytest.mark.parametrize('count', [1, 3, 5, 10])
def test_final_word_contains_every_host_and_matches_original_evidence(tmp_path, count):
    bundle, manifest = installation(tmp_path / 'originals', count)
    output = tmp_path / f'hosts-{count}.docx'
    result = generate_report(bundle, output, identity_manifest=manifest, identity_environment='TEST')
    assert result['validation']['architecture']['host_count'] == count
    assert result['validation']['architecture']['checked_after_final_mutations']
    assert result['validation']['machine_identity']['delivery_ready']
    assert result['validation']['confidentiality']['validation']['passed']
    assert len(result['architecture_mapping']['hosts']) == count
    expected = {f'synthetic-{i + 1}.example.test' for i in range(count)}
    pages = render_pages(result['architecture_mapping'])
    assert {name for page in pages for name in page['plan']['hosts']} == expected
    assert all(page['plan']['size'][1] <= 1050 for page in pages)
    with ZipFile(output) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    assert validate_architecture(contents, result['architecture_mapping'])['status'] == 'passed'
    with ZipFile(DEFAULT_TEMPLATE) as template:
        for name in load_contract()['immutable_parts']:
            assert contents[name] == template.read(name)
    # Post-finalization tampering cannot be hidden behind previously passed tests.
    contents['word/media/architecture-panel-1.png'] += b'changed'
    with pytest.raises(ValueError, match='differs'):
        validate_architecture(contents, result['architecture_mapping'])


def test_one_partial_collection_does_not_assert_single_machine_or_internal_communication(tmp_path):
    bundle, _ = installation(tmp_path, 3)
    # Keep just one observed host, without adding a complete-scope declaration.
    bundle['facts'] = [f for f in bundle['facts'] if f.get('scope', {}).get('host') == 'synthetic-1']
    bundle['hosts'] = bundle['hosts'][:1]
    bundle['inventories'] = {k: [r for r in rows if r.get('scope', {}).get('host') == 'synthetic-1']
                            for k, rows in bundle['inventories'].items()}
    mapping = ArchitectureData(Resolver(bundle, {})).mapping()
    labels = ' '.join(item['text'] for page in render_pages(mapping) for item in page['plan']['labels'])
    assert 'internal (localhost' not in labels
    assert 'Single Machine Deployment' not in labels


def test_only_explicit_host_bound_relationships_are_drawn(tmp_path):
    bundle, _ = installation(tmp_path, 3)
    prototype = next(f for f in bundle['facts'] if f['key'] == 'collection.roles')
    known = deepcopy(prototype); known.update(key='topology.relationship', id='relationship-known',
                   value={'from': 'synthetic-1', 'to': 'synthetic-2', 'type': 'Metadata configuration'})
    unknown = deepcopy(known); unknown.update(id='relationship-unknown', value={'from': 'synthetic-1', 'to': 'unverified.example.test', 'type': 'TCP'})
    bundle['facts'].extend([known, unknown])
    mapping = ArchitectureData(Resolver(bundle, {})).mapping()
    assert len(mapping['relationships']) == 1
    assert mapping['relationships'][0]['evidence_state'] == 'operator-declared'
    assert mapping['unresolved_relationships'] == ['relationship-unknown']
    assert len(mapping['hosts']) == 3


def test_identity_manifest_builder_requires_original_bytes_and_conflict_free_lines(tmp_path):
    from app.platforms.sas94.host_identity import build_identity_manifest, fingerprint
    bundle, _ = installation(tmp_path / 'originals', 3)
    captures = {fingerprint(path): path for path in (tmp_path / 'originals').glob('*.properties')}
    ready = build_identity_manifest(bundle, captures, tmp_path / 'verified')
    assert ready['status'] == 'ready'
    assert len(json.loads(Path(ready['manifest']).read_text())['environments'][0]['hosts']) == 3
    pending = build_identity_manifest(bundle, {}, tmp_path / 'missing')
    assert pending['status'] == 'incomplete' and not (tmp_path / 'missing').exists()
    # A forged source path cannot cause arbitrary local file reads.
    forged = deepcopy(bundle)
    forged['facts'][0]['source']['path'] = '/etc/passwd'
    with pytest.raises(ValueError, match='Invalid evidence bundle'):
        build_identity_manifest(forged, captures, tmp_path / 'forged')
    capture = next(iter(captures.values()))
    capture.write_text(capture.read_text() + 'changed\n')
    pending = build_identity_manifest(bundle, captures, tmp_path / 'changed')
    assert pending['status'] == 'incomplete'


def test_known_roles_remain_manual_and_shared_host_needs_its_own_identity(tmp_path):
    bundle, _ = installation(tmp_path, 3)
    source = deepcopy(next(f for f in bundle['facts'] if f['key'] == 'collection.roles'))
    source.update(key='infrastructure.roles', id='shared-role', value=['storage'])
    source['scope']['host'] = 'shared-storage'
    bundle['facts'].append(source)
    mapping = ArchitectureData(Resolver(bundle, {})).mapping()
    assert len(mapping['hosts']) == 3  # Role declaration alone creates no machine.
    for key, value in [('system.hostname', 'shared-storage'), ('system.fqdn', 'shared-storage.example.test')]:
        fact = deepcopy(source); fact.update(key=key, value=value, id=key + '-shared', evidence_class='live_system')
        bundle['facts'].append(fact)
    bundle['hosts'].append({'hostname': 'shared-storage', 'fqdn': 'shared-storage.example.test'})
    mapping = ArchitectureData(Resolver(bundle, {})).mapping()
    shared = next(host for host in mapping['hosts'] if host['hostname'].get('value') == 'shared-storage.example.test')
    assert shared['roles'][0]['value'] == 'Shared storage'
    assert shared['roles'][0]['evidence_state'] == 'operator-declared'


def test_scheduler_roles_follow_named_hosts_not_query_client(tmp_path):
    bundle, _ = installation(tmp_path, 4, grid=False)
    client = next(f for f in bundle['facts'] if f['key'] == 'system.hostname')
    for probe, records in [
        ('lsid', [{'key': 'master name', 'value': 'synthetic-2'}]),
        ('bhosts', [{'HOST_NAME': 'synthetic-2.example.test', 'STATUS': 'ok'},
                    {'HOST_NAME': 'synthetic-3', 'STATUS': 'unavail'},
                    {'HOST_NAME': 'synthetic-4', 'STATUS': 'ok'}])]:
        bundle['facts'].append(dict(client, key='inventory.grid_observations',
                                    value={'probe': probe, 'records': records}))
    hosts = ArchitectureData(Resolver(bundle, {})).hosts()
    roles = {h['hostname']['value']: {r['value'] for r in h['roles'] if r['sources']} for h in hosts}
    assert roles['synthetic-1.example.test'] == {'Metadata'}
    assert roles['synthetic-2.example.test'] == {'Compute', 'Grid Control (LSF master)', 'Grid Node (LSF execution)'}
    assert roles['synthetic-3.example.test'] == {'Midtier'}
    assert roles['synthetic-4.example.test'] == {'Grid Node (LSF execution)'}


@pytest.mark.parametrize('configured', ['node.example.test', 'alias.example.test'])
def test_uname_fqdn_needs_original_paired_installer_short_name(tmp_path, configured):
    from app.platforms.sas94.host_identity import build_identity_manifest
    from app.platforms.sas94.processing import identity_sources
    fqdn = 'node.example.test'
    inputs = tmp_path / 'inputs'
    inputs.mkdir()
    path = inputs / 'install.properties'
    path.write_text(f'os.localhost.host.name=node\nos.localhost.fqdn.host.name={configured}\nsas.startup.location=/media\n')
    capture = inputs / 'hostname'
    capture.write_text(fqdn + '\n')
    facts = []
    for key, value, original, line in [
            ('system.hostname', fqdn, capture, 1), ('system.fqdn', fqdn, capture, 1),
            ('configuration.os.localhost.host.name', 'node', path, 1),
            ('configuration.os.localhost.fqdn.host.name', configured, path, 2),
            ('configuration.sas.startup.location', '/media', path, 3)]:
        facts.append(dict(key=key, value=value, host=fqdn, status='confirmed',
            evidence_class='live_system' if original == capture else 'file_configuration',
            source=dict(file=str(original), sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                        line=line, locator=str(line))))
    bundle = _adapt_collection(dict(schema='sas94-collection-v1', client='Synthetic', environment='TEST',
        hostname=fqdn, collected_utc='2026-12-10T12:00:00Z', facts=facts), dict(path='test.json', sha256='a'*64))
    originals = identity_sources([inputs], bundle, tmp_path / 'captures')
    result = build_identity_manifest(bundle, originals, tmp_path / 'verified')
    assert result['status'] == ('ready' if configured == fqdn else 'incomplete')
    for row in facts:
        if row['source']['file'] == str(path):
            row['source']['sanitized_from'] = {'sha256': 'c'*64, 'bytes': path.stat().st_size+10}
    filtered = _adapt_collection(dict(schema='sas94-collection-v1', client='Synthetic', environment='TEST',
        hostname=fqdn, collected_utc='2026-12-10T12:00:00Z', facts=facts), dict(path='test.json', sha256='a'*64))
    assert build_identity_manifest(filtered, originals, tmp_path / 'filtered')['status'] == 'incomplete'

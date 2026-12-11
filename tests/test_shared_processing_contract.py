"""Equivalent deterministic CLI/web processing, with no private fixtures."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
import pytest

from app import jobs
from app.platform_service import extract_installation, render_installation, fields_and_records, _sas_identities
from app.platforms.sas94.cli import configure_parser, execute, read_answers
from app.platforms.sas94.evidence import (_adapt_collection, consolidate,
    validate_consolidation_identities, validate_bundle)
from app.platforms.sas94.host_identity import build_identity_manifest
from app.platforms.sas94.processing import load_collections
from tests.test_web_platforms import sas_packages


def machine(fqdn, *, alias=None, observed=True):
    facts = [{'key': 'system.hostname', 'value': 'shared', 'host': 'shared',
              'status': 'confirmed', 'evidence_class': 'live_system',
              'source': {'file': '/identity/hostname.txt', 'sha256': 'a' * 64, 'line': 1}}]
    if observed:
        facts.append({'key': 'system.fqdn', 'value': fqdn, 'host': 'shared',
                      'status': 'confirmed', 'evidence_class': 'live_system',
                      'source': {'file': '/identity/fqdn.txt', 'sha256': hashlib.sha256(fqdn.encode()).hexdigest(), 'line': 1}})
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Synthetic example',
        'environment': 'TEST', 'hostname': 'shared', 'collected_utc': '2026-12-11T00:00:00Z', 'facts': facts},
        {'path': fqdn + '.json', 'sha256': hashlib.sha256(fqdn.encode()).hexdigest()})
    bundle['hosts'][0]['fqdn'] = alias or fqdn
    return bundle


@pytest.mark.parametrize('entry', [consolidate, _sas_identities, validate_consolidation_identities])
def test_same_host_scope_cannot_merge_distinct_physical_machines(entry):
    with pytest.raises(ValueError, match='Conflicting machine identities'):
        entry([machine('shared.alpha.test'), machine('shared.beta.test')])


def test_configured_service_aliases_do_not_override_evidenced_physical_identity():
    left = machine('shared.machine.test', alias='metadata.service.test')
    right = machine('shared.machine.test', alias='compute.service.test')
    result = consolidate([left, right])
    assert len(result['hosts']) == 1
    assert {f['value'] for f in result['facts'] if f['key'] == 'system.fqdn'} == {'shared.machine.test'}
    assert validate_bundle(result)['passed']
    assert left['hosts'][0]['fqdn'] == 'metadata.service.test'
    assert right['hosts'][0]['fqdn'] == 'compute.service.test'


def test_unclassified_contradictory_configured_names_require_identity_evidence():
    with pytest.raises(ValueError, match='Conflicting machine identities'):
        consolidate([machine('shared.alpha.test', observed=False), machine('shared.beta.test', observed=False)])


def test_public_consolidation_remains_independently_mutable_and_idempotent():
    original = machine('shared.example.test')
    snapshot = deepcopy(original)
    merged = consolidate([original, original])
    assert len(merged['facts']) == len(original['facts'])
    merged['facts'][0]['source']['locator'] = 'changed output only'
    assert original == snapshot


def test_publication_rebasing_copies_only_changed_branches_and_preserves_aliases(tmp_path):
    old, new = tmp_path / 'attempt', tmp_path / 'final'
    records = [{'source': {'path': '/recorded/source.cfg'}, 'value': i} for i in range(500)]
    changed = {'path': str(old / 'identity' / 'host-identity.json')}
    tree = {'facts': records, 'same_facts': records, 'identity': changed, 'same_identity': changed}
    result = jobs._publication_paths(tree, old, new)
    assert result is not tree
    assert result['facts'] is records and result['same_facts'] is records
    assert result['identity'] is result['same_identity']
    assert result['identity']['path'] == str(new / 'identity' / 'host-identity.json')
    assert changed['path'] == str(old / 'identity' / 'host-identity.json')
    assert jobs._publication_paths(records, old, new) is records


def test_streamed_publication_json_retains_every_value_without_dumps_copy(tmp_path, monkeypatch):
    value = {'facts': [{'value': i, 'source': {'path': '/synthetic/config'}} for i in range(1000)]}
    monkeypatch.setattr(jobs.json, 'dumps', lambda *a, **k: pytest.fail('giant JSON string allocation'))
    output = tmp_path / 'streamed.json'
    jobs._write_json(output, value)
    assert json.loads(output.read_text()) == value


def _technical_content(path):
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(path) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
        # Compare visible runs and highlights, not ZIP timestamps or IDs.
        normalized = []
        for paragraph in root.findall('.//w:p', ns):
            runs = []
            for run in paragraph.findall('w:r', ns):
                text = ''.join(run.itertext())
                highlight = run.find('w:rPr/w:highlight', ns)
                runs.append((text, highlight.get('{' + ns['w'] + '}val') if highlight is not None else None))
            normalized.append(runs)
        tables = [len(table.findall('w:tr', ns)) for table in root.findall('.//w:tbl', ns)]
    return normalized, tables


@pytest.mark.parametrize('count', [1, 3, 5])
def test_actual_cli_and_web_generate_equivalent_technical_word_and_diagrams(tmp_path, count):
    folder = tmp_path / 'web-installation'
    source_folder = folder / 'input'
    source_folder.mkdir(parents=True)
    records, paths = [], []
    for filename, raw in sas_packages(tmp_path / 'fixtures', count):
        path = source_folder / filename
        path.write_bytes(raw)
        paths.append(path)
        records.append({'stored': filename, 'name': filename, 'active': True,
                        'sha256': hashlib.sha256(raw).hexdigest()})
    answers_path = tmp_path / 'answers.json'
    answers_path.write_text(json.dumps({'document.author': {'value': 'Synthetic author', 'note': 'Synthetic fixture'},
        'architecture.roles@synthetic-1': {'value': 'Metadata, Compute', 'note': 'Synthetic declared roles'}}))
    job = {'platform': 'sas94', 'collections': records, 'answers': read_answers(answers_path),
           'attachments': {}, 'versions': [], 'customer': 'Synthetic example', 'environment': 'TEST'}
    extracted = extract_installation(job, folder)
    original_facts = extracted['facts']
    web_path = tmp_path / 'web-output' / 'report.docx'
    web = render_installation(job, extracted, web_path, 1, source_folder=source_folder)
    assert web['extracted']['facts'] is original_facts
    assert '_web_coverage' not in extracted
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    args = ['generate', str(paths[0]), str(tmp_path / 'cli-output'), '--answers', str(answers_path)]
    for path in paths[1:]:
        args.extend(['--additional-collection', str(path)])
    cli = execute(parser.parse_args(args))
    cli_path = Path(cli['document'])
    assert _technical_content(cli_path) == _technical_content(web_path)
    cli_validation = json.loads((tmp_path / 'cli-output/Validation_Report.json').read_text())['document']
    assert cli_validation['machine_identity']['delivery_ready']
    assert web['validation']['machine_identity']['delivery_ready']
    assert cli_validation['architecture']['host_count'] == web['validation']['architecture']['host_count'] == count
    cli_svg = next(cli_path.parent.glob('*.architecture/architecture.svg'))
    web_svg = next(web_path.parent.glob('*.architecture/architecture.svg'))
    assert cli_svg.read_bytes() == web_svg.read_bytes()
    repeated = tmp_path / 'web-repeat' / 'report.docx'
    render_installation(job, extract_installation(job, folder), repeated, 1, source_folder=source_folder)
    assert _technical_content(repeated) == _technical_content(web_path)


@pytest.mark.parametrize('short_status', ['confirmed', 'conflict'])
def test_original_short_capture_is_required_without_deriving_it_from_fqdn(tmp_path, short_status):
    captures = {}
    facts = []
    for key, value, status in [('system.hostname', 'node.example.test', 'confirmed'),
                              ('system.short_hostname', 'node', short_status),
                              ('system.fqdn', 'node.example.test', 'confirmed')]:
        raw = (value + '\n').encode()
        path = tmp_path / (key + '.txt')
        path.write_bytes(raw)
        checksum = hashlib.sha256(raw).hexdigest()
        captures[checksum] = path
        facts.append({'key': key, 'value': value, 'host': 'node.example.test', 'status': status,
                      'evidence_class': 'live_system',
                      'source': {'file': str(path), 'sha256': checksum, 'line': 1}})
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Synthetic example',
        'environment': 'TEST', 'hostname': 'node.example.test', 'facts': facts},
        {'path': 'synthetic.json', 'sha256': 'a' * 64})
    identity = build_identity_manifest(bundle, captures, tmp_path / 'identity')
    assert (identity['status'] == 'ready') is (short_status == 'confirmed')
    if short_status == 'confirmed':
        manifest = json.loads(Path(identity['manifest']).read_text())
        record = manifest['environments'][0]['hosts'][0]['machine_short_name']
        assert record['value'] == 'node'
        assert record['source']['sha256'] == hashlib.sha256(b'node\n').hexdigest()
    else:
        assert any(gap.get('field') == 'system.short_hostname' for gap in identity['gaps'])


def test_optional_omissions_retain_web_diagnostics_and_editable_keys(tmp_path):
    from tests.test_sas94_key_configuration import sample
    bundle = sample(all_in_one=False)
    job = {'platform': 'sas94', 'answers': {}, 'versions': []}
    rendered = render_installation(job, bundle, tmp_path / 'report.docx', 1)
    assert {'product_folders_mapping', 'key_configuration_mapping', 'product_repositories_mapping',
            'log_locations_mapping', 'remaining_sections_mapping'} <= rendered['artifacts'].keys()
    extracted = rendered['extracted']
    review = extracted['_web_review_fields']
    assert review and all(not row['rendered_in_document'] and not row['required'] for row in review)
    visible = {row['answer_key'] for row in extracted['_web_coverage']['fields'] if row.get('answer_key')}
    assert any(row['answer_key'] not in visible for row in review)
    fields, records = fields_and_records({**job, 'extracted': extracted})
    assert all(row['answer_key'] in records for row in review)
    assert all(records[row['answer_key']]['omission_reason'] for row in review)

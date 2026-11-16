"""Readable source-shaped exports remain tied to sanitized collector evidence."""
import copy
import json
import os
from pathlib import Path
import subprocess
import shutil
import tarfile

import pytest

from app.platforms.sas94 import shell_collection
from tests.test_sas94_shell_package import archive, digest, directory, jsonl, observation, payloads, seal

ROOT = Path(__file__).resolve().parents[1]
RENDERER = ROOT / 'collectors/sas94/render_sas94_report.awk'


def projected(sources, *, hashes=True):
    """Each source is (path, original bytes, selected values or full snapshot)."""
    entries, facts, projections = [], [], {}
    for number, (source, original, selected) in enumerate(sources, 1):
        name = f'evidence/configuration/{number:06d}-source.jsonl'
        source_hash = digest(original) if hashes else None
        if selected == 'complete':
            selected = [('sas.configuration.source_text', dict(
                value=original.decode(), bytes=len(original), complete=True, encoding='utf-8'))]
        rows = [observation(key, value, source=source) for key, value in selected]
        rows.append(observation('collection.file_parse', {'mode': 'cfg', 'status': 'completed',
                    'records': len(rows), 'omitted': 0}, source=source))
        for row in rows:
            row['source']['sha256'] = source_hash
        entries.append(dict(path=source, bytes=len(original), sha256=source_hash, status='completed',
             reason='interpreted_allowlist_review_parse_status', content_status='sanitized_fields',
             collected_content=dict(path=name, format='sanitized_projection', original_copy=False,
                                    status='completed')))
        facts.extend(rows)
        projections[name] = jsonl(rows)
    data = payloads(hashes=hashes, inventory=entries, facts=facts)
    data.update(projections)
    return seal(data, hashes)


def render(path, command=None):
    (path / 'reports').mkdir(exist_ok=True)
    files = [path / 'collection.json', path / 'validation/report.json',
             path / 'validation/events.jsonl', path / 'evidence/files.jsonl']
    files.extend(sorted(path.glob('collection/*/facts*.jsonl')))
    files.extend(sorted(path.glob('evidence/configuration/*.jsonl')))
    run = subprocess.run([*(command or ['awk']), '-f', str(RENDERER), *map(str, files)], check=True,
          env={**os.environ, 'LC_ALL': 'C', 'S94_REPORT_DIR': str(path / 'reports'),
               'S94_COLLECTION_DIR': str(path)}, text=True, capture_output=True, timeout=60)
    (path / 'reports/RELATORIO_RECOLHA.txt').write_text(run.stdout)
    return run.stdout


def reseal(path, hashes=True):
    data = seal({file.relative_to(path).as_posix(): file.read_bytes()
                 for file in path.rglob('*') if file.is_file()}, hashes)
    for name in [shell_collection.MANIFEST, shell_collection.CHECKSUMS]:
        if name in data:
            target = path / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data[name])
    return data


def index(path):
    return [json.loads(line) for line in (path / 'evidence/source-tree.jsonl').read_text().splitlines()]


def test_tree_preserves_instances_unicode_spaces_and_exact_snapshot_bytes(tmp_path):
    names = ['/sas/Lev1/Context "A"/sasv9.cfg', "/other/Lev2/João's $(false)/sasv9.cfg",
             '/sas/Lev1/sasv9_usermods.cfg', '/sas/Lev1/ObjectSpawner_usermods.sh']
    complete = b'/* retained spacing */\r\n-MEMSIZE 4G\r\n  -WORK "/sas/tmp"'
    settings = [('sas.configuration', {'key': 'memsize', 'value': '4G'})]
    sources = [(names[0], b'-MEMSIZE 4G\n-METAPASS DO_NOT_EXPORT_94\n', settings),
               (names[1], b'-MEMSIZE 4G\n', settings), (names[2], complete, 'complete'),
               (names[3], b'unrecognized statement\n', [('sas.configuration.unresolved',
                 {'reason': 'unsupported_statement', 'expression_exported': False})])]
    path = directory(tmp_path / 'package', projected(sources))
    report = render(path)
    rows = index(path)
    assert [row['kind'] for row in rows] == ['partial_extract', 'partial_extract', 'complete_copy',
                                          'no_useful_content']
    assert [row['useful_records'] for row in rows] == [1, 1, 1, 0]
    for row, name in zip(rows, names):
        assert row['source'] == name
        assert row['path'].startswith('ficheiros' + name)
        assert row['path'] in report
    assert (path / rows[2]['path']).read_bytes() == complete
    assert not (path / (rows[2]['path'] + '.extrato.txt')).exists()
    assert not list((path / 'reports').glob('CONFIG_*'))
    assert 'SEM VALORES ÚTEIS EXTRAÍDOS' in (path / rows[3]['path']).read_text()
    assert b'DO_NOT_EXPORT_94' not in b''.join(file.read_bytes() for file in (path / 'ficheiros').rglob('*') if file.is_file())
    data = reseal(path)
    for target in [path, archive(tmp_path / 'result.tar.gz', data, compressed=True)]:
        collected, provenance = shell_collection.read_shell_collection(target)
        assert provenance['verification']['verified']
        assert sum(row['key'] == 'sas.configuration' for row in collected['facts']) == 2
    before = {file.relative_to(path): file.read_bytes() for file in (path / 'ficheiros').rglob('*') if file.is_file()}
    assert render(path) == report
    after = {file.relative_to(path): file.read_bytes() for file in (path / 'ficheiros').rglob('*') if file.is_file()}
    assert before == after
    reseal(path)
    shell_collection.read_shell_collection(path)


@pytest.mark.parametrize('hashes,wrong_snapshot', [(False, False), (True, True)])
def test_complete_name_requires_verified_hash_and_source_bytes(tmp_path, hashes, wrong_snapshot):
    source = '/sas/sasv9_usermods.cfg'
    data = projected([(source, b'-MEMSIZE 4G\n', 'complete')], hashes=hashes)
    if wrong_snapshot:
        for name in ['collection/hardware/facts.jsonl', 'evidence/configuration/000001-source.jsonl']:
            rows = [json.loads(line) for line in data[name].splitlines()]
            rows[0]['value']['value'] = '-MEMSIZE 8G\n'
            data[name] = jsonl(rows)
    path = directory(tmp_path / 'package', seal(data, hashes))
    render(path)
    assert index(path)[0]['kind'] == 'partial_extract'
    assert not (path / ('ficheiros' + source)).exists()
    reseal(path, hashes)
    shell_collection.read_shell_collection(path)


@pytest.mark.parametrize('source', ['/sas/../outside.cfg', '/sas/./x.cfg', '/sas//x.cfg', r'/sas/a\b.cfg'])
def test_renderer_does_not_normalize_unsafe_source_paths(tmp_path, source):
    path = directory(tmp_path / 'package', projected([(source, b'x\n', [('sas.configuration', {'value': '4G'})])]))
    render(path)
    row, = index(path)
    assert row['source'] == source and row['kind'] == 'not_exported' and row['path'] is None
    assert not (path / 'ficheiros').exists()
    reseal(path)
    shell_collection.read_shell_collection(path)


def test_tree_exporter_does_not_follow_existing_output_links(tmp_path):
    path = directory(tmp_path / 'package', projected([('/sas/a.cfg', b'x\n', [('sas.configuration', '4G')])]))
    outside = tmp_path / 'outside'
    outside.mkdir()
    (path / 'ficheiros').mkdir()
    (path / 'ficheiros/sas').symlink_to(outside, target_is_directory=True)
    render(path)
    assert index(path)[0]['kind'] == 'not_exported'
    assert not list(outside.iterdir())


@pytest.mark.parametrize('mutation', ['raw-without-index', 'foreign-path', 'false-copy', 'changed-copy',
    'snapshot-mismatch', 'wrong-count', 'wrong-kind', 'unlinked-file', 'missing-file', 'duplicate-index',
    'missing-index-entry', 'wrong-header'])
def test_importer_rejects_unbound_or_misrepresented_tree_payloads(tmp_path, mutation):
    source = '/sas/sasv9_usermods.cfg'
    path = directory(tmp_path / 'package', projected([(source, b'-MEMSIZE 4G\n', 'complete')]))
    render(path)
    data = reseal(path)
    rows = index(path)
    row = rows[0]
    if mutation == 'raw-without-index':
        del data['evidence/source-tree.jsonl']
    elif mutation == 'foreign-path':
        row['path'] = 'ficheiros/elsewhere/sasv9_usermods.cfg'
    elif mutation == 'false-copy':
        del data['evidence/source-tree.jsonl']
        data['ficheiros/sas/unrelated.cfg'] = b'arbitrary\n'
    elif mutation == 'changed-copy':
        data[row['path']] = b'-MEMSIZE 8G\n'
    elif mutation == 'snapshot-mismatch':
        for name in ['collection/hardware/facts.jsonl', row['projection']]:
            records = [json.loads(line) for line in data[name].splitlines()]
            records[0]['value']['value'] = '-MEMSIZE 8G\n'
            data[name] = jsonl(records)
    elif mutation == 'wrong-count':
        row['useful_records'] = 0
    elif mutation == 'wrong-kind':
        row['kind'] = 'binary'
    elif mutation == 'unlinked-file':
        data['ficheiros/sas/extra.cfg'] = b'x\n'
    elif mutation == 'missing-file':
        del data[row['path']]
    elif mutation == 'duplicate-index':
        rows.append(copy.deepcopy(row))
    elif mutation == 'missing-index-entry':
        rows.clear()
    elif mutation == 'wrong-header':
        old = row['path']
        row.update(kind='partial_extract', path=old + '.extrato.txt')
        data[row['path']] = data.pop(old)
    if 'evidence/source-tree.jsonl' in data:
        data['evidence/source-tree.jsonl'] = jsonl(rows)
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', seal(data)))


@pytest.mark.parametrize('name,kind', [('sas94-test-host/ficheiros/../../escape', tarfile.REGTYPE),
    ('sas94-test-host/ficheiros/link', tarfile.SYMTYPE),
    ('sas94-test-host/ficheiros/link', tarfile.LNKTYPE)])
def test_archive_tree_rejects_traversal_and_links(tmp_path, name, kind):
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', payloads(), extra=[(name, kind, b'x')]))


def test_domain_fact_shards_append_to_one_readable_view(tmp_path):
    path = directory(tmp_path / 'package', payloads())
    shard = path / 'collection/hardware/facts-0002.jsonl'
    shard.write_bytes(jsonl([observation('system.cores', 16)]))
    report = render(path)
    view = (path / 'reports/HARDWARE.txt').read_text()
    assert 'system.memory_bytes' in view and 'system.cores' in view
    assert view.count('OBSERVAÇÕES RECOLHIDAS') == 1
    assert 'HARDWARE.txt: 3 observações' in report
    reseal(path)
    shell_collection.read_shell_collection(path)


def test_dispersed_source_tree_stays_inside_importer_member_limit(tmp_path):
    sources = [(f'/root-{number}/config/Lev1/sasv9.cfg', b'-MEMSIZE 4G\n',
                [('sas.configuration', {'key': 'memsize', 'value': '4G'})])
               for number in range(2000)]
    path = directory(tmp_path / 'package', projected(sources))
    report = render(path)
    rows = index(path)
    assert any(row['kind'] == 'partial_extract' for row in rows)
    assert any(row['kind'] == 'not_exported' for row in rows)
    assert 'limite de tamanho/pastas atingido' in report
    assert len(list(path.rglob('*'))) < shell_collection.MAX_FILES
    reseal(path)
    shell_collection.read_shell_collection(path)


@pytest.mark.parametrize('program', ['mawk', 'busybox'])
def test_source_tree_uses_portable_awk_and_preserves_unicode(tmp_path, program):
    if not shutil.which(program):
        pytest.skip(program + ' is unavailable')
    source = '/sas/João/sasv9_usermods.cfg'
    original = '-MEMSIZE 4G\r\n-WORK "/sas/temporário"'.encode()
    path = directory(tmp_path / 'package', projected([(source, original, 'complete')]))
    render(path, command=[program, 'awk'] if program == 'busybox' else [program])
    row, = index(path)
    assert row['kind'] == 'complete_copy'
    assert (path / row['path']).read_bytes() == original
    reseal(path)
    shell_collection.read_shell_collection(path)

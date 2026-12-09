"""Later configuration sources survive a full stream without exceeding reader bounds."""
import os
from pathlib import Path
import shlex
import subprocess


SOURCE = Path(__file__).resolve().parents[1] / 'collectors/sas94/collect_sas94.sh'
LIMIT = 16 * 1024 * 1024


def shell(tmp_path, statements):
    output, private = tmp_path / 'out', tmp_path / 'private'
    private.mkdir(exist_ok=True)
    code = SOURCE.read_text()
    function = code[code.index('append_facts() {'):code.index('run_bounded() {')]
    script = '\n'.join([
        'OUT=' + shlex.quote(str(output)), 'S94_PRIVATE=' + shlex.quote(str(private)),
        'bytes() { wc -c < "$1"; }', 'event() { printf "%s\\n" "$*"; }',
        function, *statements,
    ])
    return subprocess.run(['sh'], input=script, text=True, capture_output=True,
                          check=True, timeout=10, env={**os.environ, 'LC_ALL': 'C'})


def test_rollover_keeps_chunks_and_never_refills_earlier_stream(tmp_path):
    domain = tmp_path / 'out/collection/sas_configuration'
    domain.mkdir(parents=True)
    first = domain / 'facts.jsonl'
    original = b' ' * (LIMIT - 100)
    first.write_bytes(original)
    large, small = tmp_path / 'large', tmp_path / 'small'
    large.write_bytes(b'L' * 200)
    small.write_bytes(b'S' * 10)
    statements = [f'append_facts {shlex.quote(str(first))} {shlex.quote(str(p))}'
                  for p in (large, small)]
    result = shell(tmp_path, statements)
    assert result.stdout == ''
    assert first.read_bytes() == original
    assert (domain / 'facts-0002.jsonl').read_bytes() == large.read_bytes() + small.read_bytes()
    assert all(p.stat().st_size <= LIMIT for p in domain.glob('*.jsonl'))


def test_oversized_chunk_and_total_limit_are_explicit_without_losing_next_source(tmp_path):
    domain = tmp_path / 'out/collection/sas_configuration'
    domain.mkdir(parents=True)
    target = domain / 'facts.jsonl'
    large, small = tmp_path / 'large', tmp_path / 'small'
    with large.open('wb') as stream:
        stream.truncate(LIMIT + 1)
    small.write_bytes(b'needed source\n')
    command = lambda p: f'append_facts {shlex.quote(str(target))} {shlex.quote(str(p))}'
    result = shell(tmp_path, [command(large), command(small),
                              'STRUCTURED_BYTES=268435456', command(small), ':'])
    assert 'structured_output_file_limit' in result.stdout
    assert 'structured_output_total_limit' in result.stdout
    assert target.read_bytes() == small.read_bytes()


def test_record_budget_prevents_a_package_exceeding_importer_limit(tmp_path):
    domain = tmp_path / 'out/collection/sas_configuration'
    domain.mkdir(parents=True)
    target = domain / 'facts.jsonl'
    source = tmp_path / 'source'
    source.write_text('first\nsecond\n')
    command = f'append_facts {shlex.quote(str(target))} {shlex.quote(str(source))}'
    result = shell(tmp_path, ['STRUCTURED_RECORDS=499998', command, command, ':'])
    assert 'structured_output_record_limit' in result.stdout
    assert target.read_bytes() == source.read_bytes()


def test_large_sas_query_splits_at_record_boundaries_without_losing_rows(tmp_path):
    domain = tmp_path / 'out/collection/metadata'
    domain.mkdir(parents=True)
    source = tmp_path / 'query.jsonl'
    row = b'{"value":"' + b'x' * 4096 + b'"}\n'
    source.write_bytes(row * 5000)
    target = domain / 'facts.jsonl'
    code = SOURCE.read_text()
    helper = code[code.index('append_sas_facts() {'):code.index('sas_literal() {')]
    result = shell(tmp_path, [helper,
        f'append_sas_facts {shlex.quote(str(target))} {shlex.quote(str(source))}'])
    assert not result.stdout and not result.stderr
    chunks = [target, *sorted(domain.glob('facts-*.jsonl'))]
    assert len(chunks) == 2 and all(p.stat().st_size <= LIMIT for p in chunks)
    assert b''.join(p.read_bytes() for p in chunks) == source.read_bytes()
    assert all(p.read_bytes().endswith(b'\n') for p in chunks)

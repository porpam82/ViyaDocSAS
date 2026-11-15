"""Generated technical extracts are bounded and cannot disguise inventory as content."""
import hashlib
import json

from tests.test_sas94_shell_entry import package, run


def source_file(tmp_path, content):
    home = tmp_path / 'installation'
    source = home / 'SASFoundation/9.4/sasv9_local.cfg'
    source.parent.mkdir(parents=True)
    source.write_text(content)
    return home, source


def source_entry(directory, source):
    return next(json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()
                if json.loads(line)['path'] == str(source))


def test_content_budget_failure_preserves_facts_without_claiming_a_delivered_file(tmp_path):
    home, source = source_file(tmp_path, '-MEMSIZE 4G\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--max-total-bytes', '100')
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(output)
    entry = source_entry(directory, source)
    assert archives and entry['status'] == 'partial'
    assert entry['content_status'] == 'not_exported' and entry['collected_content'] is None
    assert any(f['source'].get('path') == str(source) and f['value'] == '4G'
               for f in bundle['facts'])
    assert not list((directory / 'evidence/configuration').iterdir())


def test_no_supported_content_produces_diagnostic_not_an_empty_successful_extract(tmp_path):
    home, source = source_file(tmp_path, '-metapass OMITTED_CREDENTIAL_FIXTURE\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    entry = source_entry(directory, source)
    assert entry['status'] == 'partial' and entry['content_status'] == 'not_exported'
    assert entry['collected_content'] is None
    assert not list((directory / 'evidence/configuration').iterdir())
    assert 'OMITTED_CREDENTIAL_FIXTURE' not in '\n'.join(p.read_text() for p in directory.rglob('*') if p.is_file())


def test_source_content_without_hash_tool_remains_downloadable_and_explicitly_unverified(tmp_path):
    home, source = source_file(tmp_path, '-MEMSIZE 4G\n-SORTSIZE 1G\n')
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    result, output = run(tmp_path, '--offline', '--sas-home', home)
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(output)
    entry = source_entry(directory, source)
    content = entry['collected_content']
    assert archives and content['original_copy'] is False
    assert content['format'] == 'sanitized_projection' and entry['sha256'] is None
    assert bundle['package_verification']['verified'] is False
    rows = [json.loads(line) for line in (directory / content['path']).read_text().splitlines()]
    assert all(row['source']['file'] == str(source) and 'sha256' not in row['source'] for row in rows)
    assert any(row['value'].get('value') == '4G' for row in rows if isinstance(row['value'], dict))
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash

"""Original bytes remain private; workstation parsing follows full validation."""
import copy
import json
from pathlib import Path
import subprocess

import pytest

from app.platforms.sas94 import original_files, shell_collection
from app.platforms.sas94.evidence import consolidate, validate_bundle
from tests.test_sas94_shell_package import archive, digest, directory, jsonl, observation, payloads, seal


SOURCE = '/opt/sas/SASConfig/Lev1/SASApp/sasv9.cfg'
RAW_PATH = 'ficheiros' + SOURCE
STAMP = '2026-11-02T00:00:00Z'
SECRET = 'PRIVATE_SYNTHETIC_PASSWORD_94'


def originals(sources=None, *, hashes=True, facts=None):
    sources = sources or [(SOURCE, 'cfg', b'-MEMSIZE 4G\n-METAPASS ' + SECRET.encode() + b'\n')]
    entries, index, files = [], [], {}
    for source, mode, raw in sources:
        name = 'ficheiros' + source
        sha = digest(raw) if hashes else None
        files[name] = raw
        index.append(dict(path=name, parser=mode, bytes=len(raw), sha256=sha,
                          source=dict(file=source, sha256=sha, collected_utc=STAMP), host='host-a.example'))
        entries.append(dict(path=source, bytes=len(raw), sha256=sha, status='completed',
                            content_status='original', original_content=dict(
                                path=name, parser=mode, format='original', original_copy=True,
                                status='completed')))
    data = payloads(hashes=hashes, facts=facts or [], inventory=entries)
    data.update(files)
    data[shell_collection.ORIGINAL_INDEX] = jsonl(index)
    return seal(data, hashes)


def generated(data, name, mode, raw, command='viewregistry -out /private/output'):
    index = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    index.append(dict(path=name, bytes=len(raw), sha256=digest(raw), parser=mode,
                      source=dict(command=command, sha256=digest(raw), collected_utc=STAMP),
                      host='host-a.example'))
    data[shell_collection.ORIGINAL_INDEX] = jsonl(index)
    data[name] = raw
    return seal(data)


@pytest.mark.parametrize('kind', ['directory', 'tar', 'gzip'])
@pytest.mark.parametrize('hashes', [False, True])
def test_original_private_content_is_parsed_on_workstation_with_source_provenance(tmp_path, kind, hashes):
    data = originals(hashes=hashes)
    path = (directory(tmp_path / 'package', data) if kind == 'directory' else
            archive(tmp_path / ('package.tgz' if kind == 'gzip' else 'package.tar'), data,
                    compressed=kind == 'gzip'))
    collected, package = shell_collection.read_shell_collection(path)
    settings = [row for row in collected['facts'] if row['key'] == 'sas.configuration']
    assert [row['value'] for row in settings] == [{'key': 'MEMSIZE', 'value': '4G'}]
    setting = settings[0]
    assert setting['source']['file'] == SOURCE
    assert setting['source']['sha256'] == (digest(data[RAW_PATH]) if hashes else None)
    assert setting['source']['line'] == setting['validation']['shell_payload_line'] == 1
    assert setting['source']['collected_utc'] == STAMP
    assert setting['validation']['shell_payload'] == RAW_PATH
    assert setting['validation']['parser_location'] == 'analysis_machine'
    assert package['integrity_verified'] is hashes
    assert SECRET.encode() in data[RAW_PATH]
    assert SECRET not in json.dumps(collected)
    assert validate_bundle(consolidate([path]))['passed']


@pytest.mark.parametrize('source,mode,raw,key,needle', [
    ('/sas/Lev1/logconfig.xml', 'xml', b'<logging:configuration xmlns:logging="http://www.sas.com/xml/logging/1.0"><appender name="File"><param name="FileNamePattern" value="/logs/meta_%d.log"/></appender></logging:configuration>', 'sas.log_locations', '/logs/meta_'),
    ('/sas/Lev1/install.properties', 'properties', b'SAS_HOME=/sas/SASHome\nmetadata.host.name=meta.example\n', 'sas.configuration', '/sas/SASHome'),
    ('/sas/Lev1/pg.conf', 'postgresql', b"port = 9432\nmax_connections = 128\npassword = 'PRIVATE_SYNTHETIC_PASSWORD_94'\n", 'sas.configuration', '9432'),
    ('/sas/Lev1/setenv.sh', 'shell_env', b'JAVA_OPTS="-Xms1G -Xmx4G"\n', 'inventory.jvm_options', '4G'),
    ('/sas/Lev1/autoexec.sas', 'sas', b"%include '/sas/config/local.sas';\noptions metapass='PRIVATE_SYNTHETIC_PASSWORD_94';\n", 'sas.configuration', '/sas/config/local.sas'),
    ('/sas/Lev1/sasv9_usermods.cfg', 'cfg', b'/* keep whitespace */\r\n  -MEMSIZE "4G"', 'inventory.configuration_source_text', 'keep whitespace'),
])
def test_existing_trusted_parser_covers_original_configuration_types(tmp_path, source, mode, raw, key, needle):
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', originals([(source, mode, raw)])))
    assert any(row['key'] == key and needle in json.dumps(row['value']) for row in collected['facts'])
    assert SECRET not in json.dumps(collected)


def test_raw_shell_text_and_path_are_never_executed_and_environment_is_isolated(tmp_path, monkeypatch):
    marker = tmp_path / 'executed'
    source = '/sas/$(touch marker)/setenv.sh'
    raw = ('touch ' + str(marker) + '\nJAVA_OPTS="-Xmx4G"\n').encode()
    # These variables instruct the AWK helper to read/write files if inherited.
    for variable in ('S94_SECRET_FILE', 'S94_CERT_REFERENCES', 'S94_COMPONENT_OBSERVATIONS', 'ENV', 'BASH_ENV'):
        monkeypatch.setenv(variable, str(marker))
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', originals([(source, 'shell_env', raw)])))
    assert not marker.exists()
    assert any(row['key'] == 'inventory.jvm_options' for row in collected['facts'])


@pytest.mark.parametrize('mutation', [
    'payload-missing', 'orphan', 'index-missing', 'duplicate-index', 'duplicate-inventory',
    'wrong-size', 'wrong-hash', 'source-hash', 'missing-hash', 'wrong-host', 'null-host',
    'bad-timestamp', 'missing-timestamp', 'source-traversal', 'source-mismatch', 'unsafe-mode',
    'index-array', 'reference-missing', 'reference-mode', 'reference-format', 'reference-copy',
    'reference-status', 'reference-size', 'reference-hash', 'inventory-missing', 'inventory-state',
    'inventory-hash', 'inventory-size', 'inventory-host', 'inventory-time',
    'projection-also', 'bad-event', 'bad-report', 'bad-fact',
])
def test_entire_package_is_validated_before_any_original_parser(tmp_path, monkeypatch, mutation):
    data = originals()
    index = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    entries = [json.loads(line) for line in data['evidence/files.jsonl'].splitlines()]
    row, entry = index[0], entries[0]
    ref = entry['original_content']
    if mutation == 'payload-missing': del data[RAW_PATH]
    elif mutation == 'orphan': data['ficheiros/other.cfg'] = b'other'
    elif mutation == 'duplicate-index': index.append(copy.deepcopy(row))
    elif mutation == 'duplicate-inventory': entries.append(copy.deepcopy(entry))
    elif mutation == 'wrong-size': row['bytes'] += 1
    elif mutation == 'wrong-hash': row['sha256'] = 'a' * 64
    elif mutation == 'source-hash': row['source']['sha256'] = 'a' * 64
    elif mutation == 'missing-hash': row['source'].pop('sha256')
    elif mutation == 'wrong-host': row['host'] = 'other.example'
    elif mutation == 'null-host': row['host'] = None
    elif mutation == 'bad-timestamp': row['source']['collected_utc'] = '2026-13-99T00:00:00Z'
    elif mutation == 'missing-timestamp': row['source'].pop('collected_utc')
    elif mutation == 'source-traversal': row['source']['file'] = '/sas/../' + SOURCE[1:]
    elif mutation == 'source-mismatch': row['source']['file'] = '/different.cfg'
    elif mutation == 'unsafe-mode': row['parser'] = 'suggestions'
    elif mutation == 'reference-missing': entry.pop('original_content')
    elif mutation == 'reference-mode': ref['parser'] = 'shell_env'
    elif mutation == 'reference-format': ref['format'] = 'sanitized_projection'
    elif mutation == 'reference-copy': ref['original_copy'] = False
    elif mutation == 'reference-status': ref['status'] = 'partial'
    elif mutation == 'reference-size': ref['bytes'] = row['bytes'] + 1
    elif mutation == 'reference-hash': ref['sha256'] = 'a' * 64
    elif mutation == 'inventory-missing': entries.clear()
    elif mutation == 'inventory-state': entry['status'] = 'not_available'
    elif mutation == 'inventory-hash': entry['sha256'] = 'a' * 64
    elif mutation == 'inventory-size': entry['bytes'] += 1
    elif mutation == 'inventory-host': entry['host'] = 'different.example'
    elif mutation == 'inventory-time': entry['collected_utc'] = '2026-11-03T00:00:00Z'
    elif mutation == 'projection-also': entry['collected_content'] = {'path': 'evidence/configuration/000001-source.jsonl'}
    elif mutation == 'bad-event': data['validation/events.jsonl'] = jsonl([{'status': 'invalid'}])
    elif mutation == 'bad-report': data['validation/report.json'] = b'[]'
    elif mutation == 'bad-fact': data['collection/hardware/facts.jsonl'] = jsonl([{'key': 'broken'}])
    data[shell_collection.ORIGINAL_INDEX] = jsonl(index)
    data['evidence/files.jsonl'] = jsonl(entries)
    if mutation == 'index-missing': del data[shell_collection.ORIGINAL_INDEX]
    if mutation == 'index-array': data[shell_collection.ORIGINAL_INDEX] = b'[]'
    def unexpected(*args, **kwargs):
        pytest.fail('Raw parsing happened before full validation')
    monkeypatch.setattr(shell_collection, 'parse_original', unexpected)
    with pytest.raises(ValueError) as error:
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', seal(data)))
    assert SECRET not in str(error.value)


def test_registry_current_history_and_generated_diagnostics_remain_distinct(tmp_path):
    text = b'SAS Installed Software And Components\nSASHOME: /sas/SASHome\nHost: Linux for x64\nProduct: base\nVersion: 9.4\nDisplay Name: Base SAS\nDisplay Version: 9.4M8\n'
    data = originals(facts=[observation('sas.registry_generation', {'scope': scope}, source='/sas/deploymntreg') for scope in ('current', 'all')])
    current = 'gerados/registry-0001-current/DeploymentRegistry.txt'
    history = 'gerados/registry-0001-all/DeploymentRegistry.txt'
    data = generated(data, current, 'registry_text', text, ['viewregistry -out /private/current'])
    data = generated(data, history, 'registry_history', text.replace(b'9.4M8', b'9.4M7'), 'viewregistry -all -out /private/all')
    data = generated(data, 'gerados/registry-0001-current/DeploymentRegistry.html', 'none', b'<html>' + SECRET.encode())
    data = generated(data, 'gerados/sas-runtime/batch.log', 'none', SECRET.encode(), ['sas', '-sysin', '/private/runtime.sas'])
    path = archive(tmp_path / 'package.tar', data)
    collected, _ = shell_collection.read_shell_collection(path)
    current_rows = [row for row in collected['facts'] if row['key'] == 'sas.products']
    historical = [row for row in collected['facts'] if row['key'] == 'inventory.registry_history_products']
    assert current_rows and historical
    assert current_rows[0]['source']['command'] == ['viewregistry -out /private/current']
    assert historical[0]['source']['command'] == ['viewregistry -all -out /private/all']
    assert current_rows[0]['validation']['shell_payload'] == current
    assert historical[0]['validation']['shell_payload'] == history
    assert SECRET not in json.dumps(collected)
    bundle = consolidate([path])
    assert validate_bundle(bundle)['passed']
    assert not bundle['validation']['conflicts']
    assert len([row for row in bundle['facts'] if row['key'] == 'inventory.registry_generation']) == 2


@pytest.mark.parametrize('mutation', ['orphan', 'duplicate', 'wrong-mode', 'wrong-kind', 'source-file',
                                     'two-identities', 'empty-command', 'command-control', 'command-secret'])
def test_generated_outputs_require_consistent_provenance_before_parsing(tmp_path, monkeypatch, mutation):
    name = 'gerados/registry-0001-current/DeploymentRegistry.html'
    data = generated(originals(), name, 'none', SECRET.encode())
    rows = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    row = rows[-1]
    if mutation == 'orphan': rows.pop()
    elif mutation == 'duplicate': rows.append(copy.deepcopy(row))
    elif mutation == 'wrong-mode': row['parser'] = 'registry_text'
    elif mutation == 'wrong-kind':
        row['path'] = 'gerados/arbitrary/file.html'
        data[row['path']] = data.pop(name)
    elif mutation == 'source-file': row['source'] = {'file': '/source/output', 'sha256': row['sha256'], 'collected_utc': STAMP}
    elif mutation == 'two-identities': row['source']['file'] = '/source/output'
    elif mutation == 'empty-command': row['source']['command'] = []
    elif mutation == 'command-control': row['source']['command'] = 'awk\nother'
    elif mutation == 'command-secret': row['source']['command'] = 'sas password=' + SECRET
    data[shell_collection.ORIGINAL_INDEX] = jsonl(rows)
    monkeypatch.setattr(shell_collection, 'parse_original', lambda *a, **k: pytest.fail('Parser ran before validation'))
    with pytest.raises(ValueError) as error:
        shell_collection.read_shell_collection(archive(tmp_path / 'invalid.tar', seal(data)))
    assert SECRET not in str(error.value)


def test_offline_originals_keep_null_host_and_unparsed_metaparms_stays_private(tmp_path):
    source = '/sas/Lev2/metaparms.sas'
    data = originals([(source, 'none', b"options metapass='" + SECRET.encode() + b"';\n")])
    envelope = json.loads(data['collection.json'])
    envelope['mode'] = 'offline_files_only'
    data['collection.json'] = jsonl([envelope])
    row = json.loads(data[shell_collection.ORIGINAL_INDEX])
    row['host'] = None
    data[shell_collection.ORIGINAL_INDEX] = jsonl([row])
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', seal(data)))
    assert SECRET not in json.dumps(collected)
    assert all(row.get('host') is None for row in collected['facts'])
    assert not any(row['key'] == 'inventory.file_parse' for row in collected['facts'])


@pytest.mark.parametrize('status,code', [('failed', 2), ('partial', 124), ('partial', 0), ('completed', 0)])
def test_registry_partial_command_keeps_readable_evidence_without_confirming_products(tmp_path, status, code):
    name = 'gerados/registry-0001-current/DeploymentRegistry.txt'
    raw = b'SAS Installed Software And Components\nProduct: base\nVersion: 9.4\nDisplay Name: Base SAS\n'
    data = generated(originals(), name, 'registry_text', raw)
    rows = [json.loads(line) for line in data[shell_collection.ORIGINAL_INDEX].splitlines()]
    rows[-1].update(status=status, exit_code=code)
    rows[-1]['source'].update(cwd='/sas/deploymntreg', output_file='/private/current/DeploymentRegistry.txt')
    data[shell_collection.ORIGINAL_INDEX] = jsonl(rows)
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', seal(data)))
    product = next(row for row in collected['facts'] if row['key'] == 'sas.products')
    assert product['status'] == ('confirmed' if status == 'completed' else 'inferred')
    assert product['validation']['command_status'] == status
    assert product['validation']['command_exit_code'] == code
    assert product['source']['sha256'] == digest(raw)
    assert product['source']['output_file'] == '/private/current/DeploymentRegistry.txt'


def test_internal_discovery_tsv_is_preserved_without_being_evaluated(tmp_path):
    name = 'gerados/descoberta/observations.tsv'
    data = generated(originals(), name, 'none', b'PRIVATE_DISCOVERY_RAW\n', ['collect_sas94.sh internal:discovery'])
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', data))
    assert 'PRIVATE_DISCOVERY_RAW' not in json.dumps(collected)


@pytest.mark.parametrize('failure', ['timeout', 'failure', 'output-limit', 'missing-awk'])
def test_parser_failures_are_bounded_and_never_echo_private_input(tmp_path, monkeypatch, failure):
    if failure == 'missing-awk':
        monkeypatch.setattr(original_files.shutil, 'which', lambda *a, **k: None)
    elif failure == 'output-limit':
        monkeypatch.setattr(original_files, 'MAX_OUTPUT_BYTES', 8)
    else:
        def run(*args, **kwargs):
            assert kwargs['stderr'] is subprocess.DEVNULL
            assert kwargs['timeout'] <= original_files.PARSER_TIMEOUT
            assert 'ulimit -f' in args[0][2]
            if failure == 'timeout':
                raise subprocess.TimeoutExpired('awk', 30, output=SECRET.encode(), stderr=SECRET.encode())
            return subprocess.CompletedProcess(args[0], 1, stderr=SECRET.encode())
        monkeypatch.setattr(original_files.subprocess, 'run', run)
    with pytest.raises(ValueError) as error:
        shell_collection.read_shell_collection(directory(tmp_path / 'package', originals()))
    assert SECRET not in str(error.value)


def test_empty_original_index_preserves_legacy_package_behavior(tmp_path):
    data = payloads()
    data[shell_collection.ORIGINAL_INDEX] = b''
    collected, _ = shell_collection.read_shell_collection(directory(tmp_path / 'package', seal(data)))
    assert any(row['key'] == 'system.memory_bytes' for row in collected['facts'])


@pytest.mark.parametrize('tamper', ['source', 'derivative', 'copy_flag', 'size'])
def test_sanitized_binding_is_checked_before_parsing(tmp_path, tamper, monkeypatch):
    body=b'-MEMSIZE 4G\n'
    data=originals([(SOURCE,'cfg',body)])
    inv=json.loads(data['evidence/files.jsonl'])
    idx=json.loads(data[shell_collection.ORIGINAL_INDEX])
    ref=inv.pop('original_content')
    ref.update(format='sanitized',original_copy=False,sha256=digest(body),bytes=len(body))
    idx['sanitized_from']=dict(sha256='a'*64,bytes=len(body)+10)
    inv.update(content_status='sanitized',sanitized_content=ref,**idx['sanitized_from'])
    if tamper=='source':inv['sha256']='b'*64
    if tamper=='derivative':ref['sha256']='b'*64
    if tamper=='copy_flag':ref['original_copy']=True
    if tamper=='size':idx['sanitized_from']['bytes']+=1
    data['evidence/files.jsonl']=jsonl([inv])
    data[shell_collection.ORIGINAL_INDEX]=jsonl([idx])
    monkeypatch.setattr(shell_collection,'parse_original',lambda *a,**kw:pytest.fail('parsed invalid copy'))
    with pytest.raises(ValueError,match='inventory reference|reference size'):
        shell_collection.read_shell_collection(directory(tmp_path/'package',seal(data,True)))

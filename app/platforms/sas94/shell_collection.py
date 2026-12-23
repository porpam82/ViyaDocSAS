"""Bounded reader for the portable shell collector's JSONL/tar envelope.

This runs on the analysis machine, never on the SAS collection host. It reads
archives without extracting them, checks every declared payload and preserves
the distinction between reported source hashes and locally computed package
hashes. The existing evidence adapter owns fact/report normalization.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import time

from .parsers import safe_value
from .original_files import PARSER_MODES, PACKAGE_PARSE_TIMEOUT, parse_original


SCHEMA = 'sas94-shell-collection-v1'
MAX_FILES = 50000
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
MAX_RECORDS = 500000
MAX_LINE_BYTES = 1024 * 1024
MANIFEST = 'manifest/files.jsonl'
CHECKSUMS = 'manifest/SHA256SUMS'
ORIGINAL_INDEX = 'evidence/original-files.jsonl'
SERVICE_IDENTITIES = 'collection/services/process-identities.tsv'
DOMAINS = {'system', 'hardware', 'network', 'services', 'sas_installation',
           'sas_configuration', 'sas_session', 'metadata', 'grid', 'logs', 'security'}
FACT_STATES = {'confirmed', 'inferred', 'not_found', 'not_applicable', 'error', 'conflict'}
STATE_MAP = {'completed': 'confirmed', 'partial': 'inferred', 'failed': 'error',
             'not_available': 'not_found', 'not_applicable': 'not_applicable'}
ROW_KEYS = {'sas.endpoints': 'inventory.shell_endpoints',
            'collection.file_parse': 'inventory.file_parse',
            'collection.parser': 'inventory.result_parser',
            'security.tls': 'inventory.tls_configuration',
            'security.authentication': 'inventory.authentication_configuration',
            'sas.grid': 'inventory.grid_observations',
            'sas.jvm.options': 'inventory.jvm_options',
            'sas.configuration.expressions': 'inventory.configuration_expressions',
            'sas.configuration.source_text': 'inventory.configuration_source_text',
            'sas.configuration.unresolved': 'inventory.configuration_gaps',
            'sas.registry_generation': 'inventory.registry_generation',
            'sas.registry_history.products': 'inventory.registry_history_products',
            'sas.registry_history.hotfixes': 'inventory.registry_history_hotfixes',
            'sas.registry_history.maintenance': 'inventory.registry_history_maintenance',
            'sas.registry_history.paths.home': 'inventory.registry_history_paths_home'}


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON property in shell collection')
            result[key] = value
        return result

    def constant(value):
        raise ValueError('Non-finite JSON number in shell collection')

    try:
        value = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=pairs,
                           parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('Invalid UTF-8 JSON in shell collection') from exc
    pending = [(value, 0)]
    while pending:
        item, depth = pending.pop()
        if depth > 20:
            raise ValueError('Shell JSON nesting limit')
        if isinstance(item, dict):
            pending.extend((v, depth + 1) for v in item.values())
        elif isinstance(item, list):
            pending.extend((v, depth + 1) for v in item)
    return value


def _records(raw):
    rows = []
    for number, line in enumerate(raw.splitlines(), 1):
        if len(line) > MAX_LINE_BYTES:
            raise ValueError('Shell JSONL line byte limit')
        if not line.strip():
            continue
        row = _json(line)
        if not isinstance(row, dict):
            raise ValueError('Shell JSONL records must be objects')
        rows.append((number, row))
        if len(rows) > MAX_RECORDS:
            raise ValueError('Shell JSONL record limit')
    return rows


def _relative_name(name, *, directory=False):
    if not isinstance(name, str) or not name or re.search(r'[\x00-\x1f\x7f\\]', name):
        raise ValueError('Unsafe shell collection member path')
    stripped = name.rstrip('/') if directory else name
    path = PurePosixPath(stripped)
    if (not path.parts or path.is_absolute() or '..' in path.parts
            or ':' in path.parts[0] or str(path) != stripped):
        raise ValueError('Unsafe shell collection member path')
    return stripped


def _projection_name(name):
    if not isinstance(name, str):
        return False
    match = re.fullmatch(r'evidence/configuration/([0-9]{6})-[A-Za-z0-9_.-]{1,80}\.jsonl', name)
    return bool(match and 1 <= int(match[1]) <= 5000)


def _payload_name(name):
    _relative_name(name)
    if name in {'collection.json', MANIFEST, CHECKSUMS, 'evidence/files.jsonl',
                'validation/events.jsonl', 'validation/report.json', 'README.txt',
                'evidence/source-tree.jsonl', ORIGINAL_INDEX, SERVICE_IDENTITIES}:
        return True
    if _projection_name(name):
        return True
    parts = PurePosixPath(name).parts
    if len(parts) >= 2 and parts[0] == 'ficheiros':
        return len(name) <= 3100 and all(len(part.encode('utf-8')) <= 255 for part in parts)
    if _generated_name(name):
        return True
    if len(parts) == 3 and parts[0] == 'collection' and parts[1] in DOMAINS:
        return bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*\.jsonl', parts[2]))
    if len(parts) == 2 and parts[0] == 'reports':
        return bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*\.(?:txt|md|json)', parts[1]))
    return False


def _generated_name(name):
    return isinstance(name, str) and bool(re.fullmatch(
        r'gerados/(?:registry-[0-9]{4,6}-(?:current|all)/DeploymentRegistry\.(?:txt|html)'
        r'|descoberta/(?:(?:observations|roots|outcomes|endpoints|plan)\.tsv|entries\.nul)'
        r'|comandos/[0-9]{6}-[A-Za-z0-9_.-]{1,80}/(?:stdout|stderr)\.txt'
        r'|sas-(?:metadata|runtime)/(?:stdout\.txt|stderr\.txt|batch\.log)'
        r'|sas-runtime/resultado-[0-9]{4,6}/(?:runtime-(?:context|options|libraries|status)\.csv|product-status\.log|setinit\.log)'
        r'|sas-metadata/resultado-[0-9]{4,6}/metadata-(?:context|objects|attributes|associations|status)\.csv)', name))


def _absolute_original_name(name):
    if (not isinstance(name, str) or not name.startswith('/') or name.startswith('//')
            or len(name.encode('utf-8')) > 3072):
        raise ValueError('Invalid original file source path')
    _relative_name(name[1:])
    return name


def _file_bytes(path, maximum):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('Shell collection requires regular files')
    if before.st_size > maximum:
        raise ValueError('Shell collection file byte limit')
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError('Shell collection changed while opening')
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    named = path.lstat()
    signature = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    if (signature(before) != signature(after) or signature(after) != signature(named)
            or len(raw) != after.st_size):
        raise ValueError('Shell collection changed while reading')
    if len(raw) > maximum:
        raise ValueError('Shell collection file byte limit')
    return raw


def is_shell_collection(path):
    """Recognize only the explicit shell envelope or its tar file suffixes."""
    path = Path(path)
    if path.is_file() and path.name.lower().endswith(('.tar', '.tar.gz', '.tgz')):
        return True
    envelope = path / 'collection.json' if path.is_dir() else path
    if envelope.name != 'collection.json' or not envelope.exists():
        return False
    value = _json(_file_bytes(envelope, MAX_FILE_BYTES))
    return isinstance(value, dict) and value.get('schema') == SCHEMA


class _BoundedStream:
    """Bound expanded tar headers as well as the members exposed by tarfile."""
    def __init__(self, source, maximum):
        self.source, self.remaining = source, maximum

    def read(self, size=-1):
        size = self.remaining + 1 if size < 0 else min(size, self.remaining + 1)
        raw = self.source.read(size)
        self.remaining -= len(raw)
        if self.remaining < 0:
            raise ValueError('Shell archive expanded stream byte limit')
        return raw


def _read_payloads(path):
    payloads, total, count = {}, 0, 0
    if path.is_dir():
        for parent, directories, files in os.walk(path, followlinks=False):
            for name in directories + files:
                count += 1
                if count > MAX_FILES:
                    raise ValueError('Shell collection member count limit')
                item = Path(parent) / name
                info = item.lstat()
                relative = item.relative_to(path).as_posix()
                _relative_name(relative)
                if stat.S_ISDIR(info.st_mode):
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('Links and special shell collection files are forbidden')
                if not _payload_name(relative):
                    raise ValueError('Unsupported shell collection payload')
                raw = _file_bytes(item, min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - total))
                total += len(raw)
                payloads[relative] = raw
        return payloads
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_TOTAL_BYTES:
        raise ValueError('Invalid or oversized shell archive')
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as raw_stream:
        opened = os.fstat(raw_stream.fileno())
        if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
            raise ValueError('Shell archive changed while opening')
        magic = raw_stream.read(2)
        raw_stream.seek(0)
        source = gzip.GzipFile(fileobj=raw_stream, mode='rb') if magic == b'\x1f\x8b' else raw_stream
        expanded = _BoundedStream(source, MAX_TOTAL_BYTES + MAX_FILES * 8192)
        names, roots = set(), set()
        try:
            with tarfile.open(fileobj=expanded, mode='r|') as archive:
                for entry in archive:
                    count += 1
                    if count > MAX_FILES:
                        raise ValueError('Shell collection member count limit')
                    name = _relative_name(entry.name, directory=entry.isdir())
                    if name in names:
                        raise ValueError('Duplicate shell archive member')
                    names.add(name)
                    roots.add(PurePosixPath(name).parts[0])
                    if len(roots) != 1:
                        raise ValueError('Shell archive must have one top directory')
                    if entry.isdir():
                        continue
                    if not entry.isfile() or getattr(entry, 'sparse', None) is not None:
                        raise ValueError('Links and special shell archive members are forbidden')
                    parts = PurePosixPath(name).parts
                    if len(parts) < 2:
                        raise ValueError('Shell archive payloads need a top directory')
                    relative = '/'.join(parts[1:])
                    if not _payload_name(relative):
                        raise ValueError('Unsupported shell collection payload')
                    if entry.size > MAX_FILE_BYTES or total + entry.size > MAX_TOTAL_BYTES:
                        raise ValueError('Shell collection expanded member byte limit')
                    stream = archive.extractfile(entry)
                    if stream is None:
                        raise ValueError('Unreadable shell archive member')
                    with stream:
                        data = stream.read(min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - total) + 1)
                    if len(data) != entry.size or len(data) > MAX_FILE_BYTES:
                        raise ValueError('Incomplete shell archive member')
                    total += len(data)
                    payloads[relative] = data
        except (tarfile.TarError, OSError, EOFError) as exc:
            raise ValueError('Invalid shell tar archive') from exc
        finally:
            if source is not raw_stream:
                source.close()
        after = os.fstat(raw_stream.fileno())
        named = path.lstat()
        fields = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        if fields(info) != fields(after) or fields(after) != fields(named):
            raise ValueError('Shell archive changed while reading')
    return payloads


def _safe_object(value, label):
    if safe_value(value) != value:
        raise ValueError('Unsafe ' + label + ' in shell collection')


def _operation_outcome(row, reason_key):
    if 'outcome' not in row:
        return  # Legacy packages retain their recorded states.
    state, reason = row.get('status'), row.get(reason_key)
    # New diagnostic classes distinguish deliberate exclusions and optional
    # catalog omissions from real incompleteness. Require the exact reason;
    # never trust an arbitrary SKIPPED label or let it mask a failed operation.
    category = ('failure' if state in ('failed', 'error') else
                'expected_exclusion' if isinstance(reason, str) and re.fullmatch(
                    r'(reference|historical_candidate|payload)_(subtree_not_inspected|content_not_interpreted_or_used_as_live_configuration)', reason) else
                'optional_omission' if reason == 'not_found_within_selected_roots_and_bounds;optional' else
                'operator_skip' if reason in ('explicitly_skipped', 'optional_not_supplied',
                                             'operator_excluded_additional_component') else
                'not_applicable' if state == 'not_applicable' else
                'success' if state in ('completed', 'confirmed') else 'significant_warning')
    if 'diagnostic_class' in row and row['diagnostic_class'] != category:
        raise ValueError('Inconsistent shell diagnostic class')
    informational = 'diagnostic_class' in row and category in ('expected_exclusion', 'optional_omission')
    expected = ('FAILED' if state in ('failed', 'error') else
                'SKIPPED' if informational or reason in ('explicitly_skipped', 'optional_not_supplied',
                                       'operator_excluded_additional_component') else
                'NOT_APPLICABLE' if state == 'not_applicable' else
                'SUCCESS' if state in ('completed', 'confirmed') else 'WARNING')
    if row['outcome'] != expected:
        raise ValueError('Inconsistent shell operation outcome')


def _digest_value(value):
    if value is not None and (not isinstance(value, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', value)):
        raise ValueError('Invalid declared SHA-256 in shell collection')
    return value.lower() if value else None


def _verify(payloads):
    required = {'collection.json', MANIFEST, 'evidence/files.jsonl', 'validation/events.jsonl'}
    if not required <= payloads.keys():
        raise ValueError('Shell package is missing required envelope files')
    envelope = _json(payloads['collection.json'])
    if not isinstance(envelope, dict) or envelope.get('schema') != SCHEMA:
        raise ValueError('Unsupported shell collection schema')
    _safe_object(envelope, 'envelope')
    for field in ('environment', 'hostname', 'collection_id', 'collector_version', 'collected_utc'):
        if (not isinstance(envelope.get(field), str) or not envelope[field].strip()
                or re.search(r'[\x00-\x1f\x7f]', envelope[field])):
            raise ValueError('Shell collection has an invalid identity field')
    roles = envelope.get('roles')
    if not isinstance(roles, list) or not roles or any(not isinstance(r, str) or not r for r in roles):
        raise ValueError('Shell collection roles must be a nonempty string list')
    # v5.2.58 deliberately asks report identity only on Metadata/SingleMachine.
    # Legacy packages still require client; missing identity needs an explicit
    # selected-tier declaration, independent of discovery's effective roles.
    selected = envelope.get('selected_roles')
    applicability = envelope.get('report_identity_applicable')
    if 'report_identity_applicable' in envelope:
        allowed = {'metadata', 'compute', 'workspace', 'object-spawner', 'stored-process',
                   'middle-tier', 'web', 'grid', 'grid-control', 'grid-execution',
                   'visual-analytics', 'vaar', 'lasr', 'all', 'auto', 'custom'}
        if (type(applicability) is not bool or not isinstance(selected, list) or not selected
                or any(not isinstance(r, str) or r not in allowed for r in selected)
                or applicability != ('metadata' in selected)):
            raise ValueError('Invalid shell report identity scope')
    client = envelope.get('client')
    deferred = applicability is False and client is None
    if not deferred and (not isinstance(client, str) or not client.strip()
                         or re.search(r'[\x00-\x1f\x7f]', client)):
        raise ValueError('Shell collection has an invalid client identity')
    if envelope.get('hash_algorithm') == 'sha256' and envelope.get('hash_status') == 'completed':
        hash_available = True
    elif envelope.get('hash_algorithm') is None and envelope.get('hash_status') == 'not_available':
        hash_available = False
    else:
        raise ValueError('Shell package has inconsistent hash availability')
    declared = set()
    for _, row in _records(payloads[MANIFEST]):
        name = row.get('path')
        if not isinstance(name, str) or not _payload_name(name) or name in declared:
            raise ValueError('Invalid or duplicate shell manifest member')
        declared.add(name)
        size = row.get('bytes')
        if type(size) is not int or size < 0 or name not in payloads or len(payloads[name]) != size:
            raise ValueError('Shell manifest size mismatch')
        digest = _digest_value(row.get('sha256'))
        if hash_available:
            if digest is None or digest != _hash(payloads[name]):
                raise ValueError('Shell manifest hash mismatch')
        elif digest is not None:
            raise ValueError('Shell manifest claims an unavailable hash')
    if declared != payloads.keys() - {MANIFEST, CHECKSUMS}:
        raise ValueError('Shell manifest does not cover exactly the payloads')
    if hash_available:
        if CHECKSUMS not in payloads:
            raise ValueError('Shell package is missing SHA256SUMS')
        names = set()
        try:
            lines = payloads[CHECKSUMS].decode('utf-8').splitlines()
        except UnicodeError as exc:
            raise ValueError('Invalid shell checksum text') from exc
        for line in lines:
            digest, separator, name = line.partition('  ')
            if (not separator or name in names or name not in payloads
                    or _digest_value(digest) != _hash(payloads[name])):
                raise ValueError('Shell checksum mismatch')
            names.add(name)
        if names != payloads.keys() - {CHECKSUMS}:
            raise ValueError('Shell checksums do not cover exactly the payloads')
    elif CHECKSUMS in payloads:
        raise ValueError('Shell package supplies checksums while hashing is unavailable')
    verification = {'verified': hash_available, 'structure_verified': True,
                    'declared_sizes_verified': True,
                    'hash_verification': 'completed' if hash_available else 'not_available',
                    'manifest_sha256': _hash(payloads[MANIFEST]),
                    'manifest_hash_basis': 'computed_on_analysis_machine',
                    'authentication': 'No source-host identity or authenticity claim; manifest is not a signature.'}
    return envelope, verification


def _fact(record, envelope, *, payload, line, source_hashes):
    _safe_object(record, 'fact')
    fact = dict(record)
    if not isinstance(fact.get('key'), str) or not fact['key'] or 'value' not in fact:
        raise ValueError('Shell fact requires key and value')
    state = fact.get('status')
    if not isinstance(state, str):
        raise ValueError('Invalid shell fact state')
    normalized = STATE_MAP.get(state, state)
    if normalized not in FACT_STATES:
        raise ValueError('Invalid shell fact state')
    fact['status'] = normalized
    if not isinstance(fact.get('method', 'automatic'), str) or fact.get('method', 'automatic') not in {'automatic', 'manual'}:
        raise ValueError('Invalid shell fact collection method')
    fact.setdefault('method', 'automatic')
    if fact.get('evidence_class') is not None and not isinstance(fact['evidence_class'], str):
        raise ValueError('Invalid shell fact evidence class')
    if fact.get('host') is not None and not isinstance(fact['host'], str):
        raise ValueError('Invalid shell fact host')
    src = fact.get('source')
    if not isinstance(src, dict):
        raise ValueError('Shell fact requires a source object')
    src = dict(src)
    if fact.get('value') is not None and not (src.get('locator') or src.get('line') or src.get('command')):
        raise ValueError('Populated shell fact has no field or command locator')
    if src.get('line') is not None and (type(src['line']) is not int or src['line'] < 1):
        raise ValueError('Invalid shell source line')
    if src.get('locator') is not None and not isinstance(src['locator'], str):
        raise ValueError('Invalid shell source locator')
    command = src.get('command')
    if command is not None and not (isinstance(command, str) or isinstance(command, list)
                                    and all(isinstance(item, str) for item in command)):
        raise ValueError('Invalid shell source command')
    if not (src.get('file') or src.get('path') or src.get('command') or src.get('input')):
        raise ValueError('Shell fact has no source identity')
    original_path = src.get('file') or src.get('path')
    if original_path is not None and (not isinstance(original_path, str) or re.search(r'[\x00-\x1f\x7f]', original_path)):
        raise ValueError('Invalid shell source path')
    digest = _digest_value(src.get('sha256'))
    declared = source_hashes.get(original_path)
    if digest and declared and digest != declared:
        raise ValueError('Shell fact and source inventory hash mismatch')
    src['sha256'] = digest or declared
    src.setdefault('collection_host', envelope['hostname'])
    src.setdefault('collected_utc', envelope['collected_utc'])
    fact['source'] = src
    validation = fact.get('validation', {})
    if not isinstance(validation, dict):
        raise ValueError('Invalid shell fact validation')
    fact['validation'] = {**validation, 'shell_payload': payload, 'shell_payload_line': line,
                          'reported_status': state,
                          'original_source_hash': 'reported' if src['sha256'] else 'not_available'}
    if src.get('sanitized_from'):
        fact['validation']['content_status'] = 'sanitized'
    if fact['key'] in ROW_KEYS and (isinstance(fact['value'], (dict, list))
                                  or fact['key'].startswith('sas.registry_')):
        # These are multiple independent rows, not contradictory scalar values.
        # Original Metadata CSV rows still derive the report endpoint inventory.
        original_key = fact['key']
        fact['key'] = ROW_KEYS[original_key]
        fact['validation']['collector_key'] = original_key
    return fact


def _fact_identity(fact):
    return json.dumps({key: value for key, value in fact.items() if key != 'validation'},
                      sort_keys=True, ensure_ascii=True, separators=(',', ':'))


def _verify_service_identities(payloads, envelope, facts):
    """Bind process facts to the exact received seven-column projection.

    The single allowed filename does not permit arbitrary process listings.
    Unreferenced observations remain internal evidence; only matching source
    lines can establish an effective service account downstream.
    """
    selected = [fact for fact in facts if fact['key'] == 'sas.service.runtime_identity']
    raw = payloads.get(SERVICE_IDENTITIES)
    if raw is None:
        if selected:
            raise ValueError('Service identity projection source is missing')
        return
    try:
        lines = raw.decode('utf-8').splitlines()
    except UnicodeError as exc:
        raise ValueError('Invalid service identity projection encoding') from exc
    if len(lines) > MAX_RECORDS:
        raise ValueError('Service identity projection record limit')
    rows = {}
    for number, line in enumerate(lines, 1):
        values = line.split('\t')
        if len(line.encode('utf-8')) > MAX_LINE_BYTES or len(values) != 7:
            raise ValueError('Invalid service identity projection columns')
        pid, ticks, uid, account, kind, path, process = values
        if (not all(re.fullmatch(r'[0-9]{1,20}', value) for value in (pid, ticks, uid))
                or int(pid) < 1 or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.@\\$-]{0,127}', account)
                or kind not in {'config', 'directory'}
                or not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', process)):
            raise ValueError('Invalid service identity projection value')
        _absolute_original_name(path)
        expected = dict(pid=int(pid), start_ticks=ticks, effective_uid=int(uid),
                        effective_user=account, binding_kind=kind, binding_path=path,
                        process_name=process, identity_stable=True,
                        observation_basis='selected_proc_fields_and_ps_effective_identity')
        _safe_object(expected, 'service identity projection')
        rows[number] = expected
    digest = _hash(raw)
    for fact in selected:
        source, value = fact['source'], fact['value']
        expected = rows.get(source.get('line'))
        if (source.get('file') != SERVICE_IDENTITIES or source.get('command') is not None
                or source.get('sha256') != digest
                or source.get('collected_utc') != envelope['collected_utc']
                or source.get('collection_host') != envelope['hostname']
                or fact.get('host') != envelope['hostname']
                or fact.get('evidence_class') != 'live_process_identity'
                or fact.get('status') != 'confirmed' or value != expected
                or not isinstance(value, dict) or type(value.get('pid')) is not int
                or type(value.get('effective_uid')) is not int or value.get('identity_stable') is not True):
            raise ValueError('Service identity fact differs from its captured source line')


def _verify_projections(payloads, inventory, envelope, source_hashes, known_facts):
    """Verify downloadable selected-field extracts without importing facts twice.

    Source hashes describe the files read on the collection host; payload hashes
    describe these deliberately different, sanitized projections. Old packages
    have neither projection files nor links and remain valid.
    """
    linked, originals = set(), set()
    for _, entry in inventory:
        reference = entry.get('collected_content')
        content_status = entry.get('content_status')
        if content_status is not None and (not isinstance(content_status, str)
                                          or content_status not in {'not_exported', 'sanitized_fields', 'original', 'sanitized'}):
            raise ValueError('Invalid shell file content status')
        if reference is None:
            if content_status == 'sanitized_fields':
                raise ValueError('Shell content status has no collected projection')
            continue
        if (not isinstance(reference, dict)
                or reference.get('format') != 'sanitized_projection'
                or reference.get('original_copy') is not False
                or not _projection_name(reference.get('path'))):
            raise ValueError('Invalid shell collected-content reference')
        if content_status == 'not_exported':
            raise ValueError('Shell collected projection marked as not exported')
        if not isinstance(entry.get('status'), str) or entry['status'] not in {'completed', 'partial'}:
            raise ValueError('Shell collected projection has an unavailable inventory status')
        if 'status' in reference and reference['status'] != entry['status']:
            raise ValueError('Shell collected-content status differs from inventory')
        name, original = reference['path'], entry['path']
        if name not in payloads or name in linked or original in originals:
            raise ValueError('Missing or duplicate shell collected projection')
        linked.add(name)
        originals.add(original)
        rows = _records(payloads[name])
        if not rows:
            raise ValueError('Empty shell collected projection')
        parser_rows = 0
        for number, row in rows:
            fact = _fact(row, envelope, payload=name, line=number, source_hashes=source_hashes)
            source = row['source']
            if source.get('file') != original:
                raise ValueError('Shell collected projection refers to another source')
            if _digest_value(source.get('sha256')) != _digest_value(entry.get('sha256')):
                raise ValueError('Shell collected projection source hash differs from inventory')
            if _fact_identity(fact) not in known_facts:
                raise ValueError('Shell collected projection differs from collected facts')
            parser_rows += row['key'] == 'collection.file_parse'
        if parser_rows != 1:
            raise ValueError('Shell collected projection needs exactly one parser result')
    if linked != {name for name in payloads if _projection_name(name)}:
        raise ValueError('Unreferenced shell collected projection')



def _useful_projection_row(row):
    key, value = row.get('key', ''), row.get('value')
    return (not key.startswith('collection.') and key != 'sas.configuration.unresolved'
            and not key.endswith(('.assessment', '.parse_status'))
            and value is not None and value != '' and value != {} and value != [])


def _verify_source_tree(payloads, inventory, original_paths=frozenset()):
    """Bind readable paths to projections; complete copies must equal source bytes.

    Older packages have no tree. New partial extracts are deliberately named as
    text views, never as original SAS/XML/shell configuration files.
    """
    tree_files = {name for name in payloads if name.startswith('ficheiros/')} - original_paths
    index = payloads.get('evidence/source-tree.jsonl')
    if index is None:
        if tree_files:
            raise ValueError('Shell source tree is missing its index')
        return
    references = {entry['collected_content']['path']: entry for _, entry in inventory
                  if entry.get('collected_content')}
    linked, projected = set(), set()
    for _, row in _records(index):
        source, projection = row.get('source'), row.get('projection')
        if projection not in references or projection in projected:
            raise ValueError('Unknown or duplicate source-tree projection')
        projected.add(projection)
        entry = references[projection]
        if source != entry['path']:
            raise ValueError('Source-tree path differs from projection source')
        records = [record for _, record in _records(payloads[projection])]
        useful_count = sum(_useful_projection_row(record) for record in records)
        if type(row.get('useful_records')) is not int or row['useful_records'] != useful_count:
            raise ValueError('Source-tree useful content count differs from projection')
        name, kind = row.get('path'), row.get('kind')
        if kind == 'not_exported':
            if name is not None:
                raise ValueError('Unexported source-tree view has a payload')
            continue
        if kind not in {'complete_copy', 'partial_extract', 'no_useful_content'}:
            raise ValueError('Invalid source-tree content kind')
        if (not isinstance(source, str) or not source.startswith('/')
                or source.startswith('//') or len(source.encode('utf-8')) > 3072):
            raise ValueError('Unsafe source-tree original path')
        _relative_name(source[1:])
        expected = 'ficheiros' + source + ('' if kind == 'complete_copy' else '.extrato.txt')
        if (name != expected or not _payload_name(name) or name not in tree_files
                or name in linked):
            raise ValueError('Missing, duplicated or misnamed source-tree payload')
        linked.add(name)
        if kind == 'complete_copy':
            snapshots = [record for record in records if record['key'] == 'sas.configuration.source_text']
            if len(snapshots) != 1:
                raise ValueError('Complete copy requires one source snapshot')
            snapshot = snapshots[0]
            value = snapshot.get('value')
            if (not isinstance(value, dict) or value.get('complete') is not True
                    or value.get('encoding') != 'utf-8' or not isinstance(value.get('value'), str)
                    or type(value.get('bytes')) is not int):
                raise ValueError('Complete copy requires a complete UTF-8 source snapshot')
            raw = value['value'].encode('utf-8')
            digest = _digest_value(entry.get('sha256'))
            if (not digest or _digest_value(snapshot['source'].get('sha256')) != digest
                    or raw != payloads[name] or len(raw) != value['bytes']
                    or len(raw) != entry.get('bytes') or _hash(raw) != digest):
                raise ValueError('Complete copy differs from verified source snapshot')
            if (PurePosixPath(source).name.lower() == 'metaparms.sas'
                    or re.search(r'password|passwd|metapass|secret|token|credential|private.?key|'
                                 r'authorization.?code|installation.?key|access.?key', value['value'], re.I)):
                raise ValueError('Sensitive source snapshot cannot become an original copy')
        else:
            if (kind == 'no_useful_content') != (useful_count == 0):
                raise ValueError('Source-tree content kind contradicts useful settings')
            header = ('EXTRATO TÉCNICO LEGÍVEL\nFicheiro de origem: ' + source + '\n').encode('utf-8')
            if not payloads[name].startswith(header):
                raise ValueError('Partial source-tree view lacks its explicit extract header')
    if projected != references.keys() or linked != tree_files:
        raise ValueError('Source-tree index does not cover exactly its projections and payloads')


def _verify_originals(payloads, inventory, envelope):
    """Bind every original to an inventory row or an identified generated output.

    Raw bytes intentionally do not pass the selected-fact sanitizer. All index
    metadata, identities, membership, sizes and available hashes must pass before
    any original is sent to the trusted workstation parser.
    """
    indexed = _records(payloads.get(ORIGINAL_INDEX, b''))
    originals, file_sources, generated = {}, set(), set()
    execution_groups, output_sources = {}, set()
    expected_host = None if envelope.get('mode') == 'offline_files_only' else envelope['hostname']
    hashes = envelope['hash_status'] == 'completed'
    inventory_by_path = {}
    for _, entry in inventory:
        inventory_by_path.setdefault(entry['path'], []).append(entry)
    for _, row in indexed:
        _safe_object(row, 'original file index')
        name, mode, source = row.get('path'), row.get('parser'), row.get('source')
        if (not isinstance(name, str) or not _payload_name(name) or name in originals
                or name not in payloads or not isinstance(mode, str) or mode not in PARSER_MODES):
            raise ValueError('Invalid, missing or duplicate original file payload')
        if 'host' not in row or row['host'] != expected_host:
            raise ValueError('Original file index host differs from collection host')
        if not isinstance(source, dict) or ('file' in source) == ('command' in source):
            raise ValueError('Original file requires exactly one source identity')
        for field in ('cwd', 'output_file'):
            if field in source:
                if not (field == 'cwd' and source[field] == '/'):
                    _absolute_original_name(source[field])
        stamp = source.get('collected_utc')
        if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z', stamp):
            raise ValueError('Invalid original file collection timestamp')
        try:
            datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        except ValueError:
            raise ValueError('Invalid original file collection timestamp') from None
        size, digest = row.get('bytes'), _digest_value(row.get('sha256'))
        if type(size) is not int or size != len(payloads[name]):
            raise ValueError('Original file byte count differs from payload')
        if ('sha256' not in row or 'sha256' not in source
                or _digest_value(source['sha256']) != digest
                or (hashes and (digest is None or digest != _hash(payloads[name])))
                or (not hashes and digest is not None)):
            raise ValueError('Original file source hash differs from payload or hash availability')
        if 'sanitized_from' in source:
            raise ValueError('Unexpected nested copy declaration')
        if 'sanitized_from' in row and ('file' not in source or mode.startswith('system:') or not hashes):
            raise ValueError('Sanitized copies require both SHA-256 digests and a file source')
        if 'file' in source:
            original = _absolute_original_name(source['file'])
            if mode.startswith(('command:', 'sas:')) or 'output_file' in source:
                raise ValueError('Original file has a command-only parser or identity')
            if name != 'ficheiros' + original or original in file_sources:
                raise ValueError('Original payload path differs from its source')
            file_sources.add(original)
            entries = inventory_by_path.get(original, [])
            if len(entries) != 1:
                raise ValueError('Original file requires one matching inventory entry')
            entry = entries[0]
            derivative = 'sanitized_from' in row
            kind = 'sanitized' if derivative else 'original'
            reference = entry.get(kind + '_content')
            if derivative:
                origin = row['sanitized_from']
                if (not isinstance(origin, dict) or set(origin) != {'bytes', 'sha256'} or type(origin.get('bytes')) is not int
                        or origin['bytes'] < size or not _digest_value(origin.get('sha256'))
                        or origin['sha256'].lower() == digest or entry.get('original_content') is not None
                        or not isinstance(reference, dict) or not {'bytes','sha256'} <= reference.keys()):
                    raise ValueError('Invalid sanitized source binding')
            else:
                origin = row
                if entry.get('sanitized_content') is not None:
                    raise ValueError('Original source cannot also be sanitized')
            if (entry.get('content_status') != kind or entry.get('collected_content') is not None
                    or entry.get('status') != 'completed' or entry.get('bytes') != origin['bytes']
                    or ('host' in entry and entry['host'] != row['host'])
                    or ('collected_utc' in entry and entry['collected_utc'] != stamp)
                    or _digest_value(entry.get('sha256')) != _digest_value(origin['sha256'])
                    or not isinstance(reference, dict) or reference.get('path') != name
                    or reference.get('parser') != mode or reference.get('format') != kind
                    or reference.get('original_copy') is not (kind == 'original') or reference.get('status') != 'completed'):
                raise ValueError('Original file inventory reference differs from index')
            if (('bytes' in reference and (type(reference['bytes']) is not int or reference['bytes'] != size))
                    or ('sha256' in reference and _digest_value(reference['sha256']) != digest)):
                raise ValueError('Original file reference size or hash differs from index')
        else:
            command = source['command']
            parts = command if isinstance(command, list) else [command]
            if (not parts or any(not isinstance(part, str) or not part.strip()
                                 or re.search(r'[\x00-\x1f\x7f]', part) for part in parts)
                    or sum(len(part.encode('utf-8')) for part in parts) > 8192
                    or not _generated_name(name)):
                raise ValueError('Invalid generated original command or path')
            if name.startswith('gerados/comandos/'):
                match = re.fullmatch(r'gerados/comandos/([0-9]{6})-([A-Za-z0-9_.-]{1,80})/(stdout|stderr)\.txt', name)
                expected_mode = 'command:stdout' if match[3] == 'stdout' else 'none'
                if (row.get('probe') != match[2] or 'cwd' not in source
                        or row.get('status') not in {'completed', 'partial', 'failed', 'not_available'}
                        or type(row.get('exit_code')) is not int or not 0 <= row['exit_code'] <= 255
                        or (row['status'] == 'completed') != (row['exit_code'] == 0)):
                    raise ValueError('Invalid original command execution metadata')
                group = str(PurePosixPath(name).parent)
                execution = (source['command'], source['cwd'], stamp, row['host'], row['probe'], row['status'], row['exit_code'])
                if group in execution_groups and execution_groups[group] != execution:
                    raise ValueError('Original command streams have inconsistent execution metadata')
                execution_groups[group] = execution
            elif '/resultado-' in name:
                expected_mode = 'sas:runtime' if name.startswith('gerados/sas-runtime/') else 'sas:metadata'
                if ('output_file' not in source or 'cwd' not in source
                        or PurePosixPath(source['output_file']).name != PurePosixPath(name).name):
                    raise ValueError('SAS result requires its original output filename')
                if (row.get('status') not in {'completed', 'partial', 'failed', 'not_available'}
                        or type(row.get('exit_code')) is not int or not 0 <= row['exit_code'] <= 255
                        or (row['status'] == 'completed') != (row['exit_code'] == 0)):
                    raise ValueError('SAS result requires consistent invocation status')
                original_output = source['output_file']
                if original_output in output_sources:
                    raise ValueError('Duplicate original SAS result source')
                output_sources.add(original_output)
                group = str(PurePosixPath(name).parent)
                execution = (source['command'], source['cwd'], stamp, row['host'],
                             str(PurePosixPath(original_output).parent), expected_mode,
                             row['status'], row['exit_code'])
                if group in execution_groups and execution_groups[group] != execution:
                    raise ValueError('SAS result group has inconsistent source identities')
                execution_groups[group] = execution
                entries = inventory_by_path.get(original_output, [])
                if entries:
                    if len(entries) != 1:
                        raise ValueError('SAS result has duplicate inventory references')
                    inv = entries[0]
                    reference = inv.get('original_content')
                    if (inv.get('content_status') != 'original' or inv.get('status') != 'completed'
                            or inv.get('collected_content') is not None or inv.get('bytes') != size
                            or ('host' in inv and inv['host'] != row['host'])
                            or ('collected_utc' in inv and inv['collected_utc'] != stamp)
                            or _digest_value(inv.get('sha256')) != digest
                            or not isinstance(reference, dict) or reference.get('path') != name
                            or reference.get('parser') != mode or reference.get('format') != 'original'
                            or reference.get('original_copy') is not True or reference.get('status') != 'completed'):
                        raise ValueError('SAS result inventory differs from its index')
                    file_sources.add(original_output)
            else:
                expected_mode = ('none' if name.endswith('.html') or name.startswith(('gerados/sas-', 'gerados/descoberta/'))
                                 else 'registry_history' if '-all/' in name else 'registry_text')
                if name.startswith('gerados/registry-') and ('status' in row or 'exit_code' in row):
                    if (row.get('status') not in {'completed', 'partial', 'failed', 'not_available'}
                            or type(row.get('exit_code')) is not int or not 0 <= row['exit_code'] <= 255
                            or (row['status'] == 'completed' and row['exit_code'] != 0)):
                        raise ValueError('Invalid registry output execution metadata')
            if mode != expected_mode:
                raise ValueError('Generated registry parser differs from output kind')
            if mode in {'registry_text', 'registry_history'} and len(parts) != 1:
                raise ValueError('Parsed generated source requires one command description')
            generated.add(name)
        originals[name] = row
    for _, entry in inventory:
        if ((entry.get('content_status') in ('original', 'sanitized') or entry.get('original_content') is not None
             or entry.get('sanitized_content') is not None)
                and entry['path'] not in file_sources):
            raise ValueError('Original inventory entry is missing its index reference')
    if generated != {name for name in payloads if name.startswith('gerados/')}:
        raise ValueError('Original file index does not cover generated payloads')
    return originals


def _agent_stat_up(content):
    """Recognise the literal forwarded stat argument and its accepting guard."""
    lines = [line.strip() for line in content.decode('ascii', errors='replace').splitlines()
             if line.strip() and not line.lstrip().startswith('#')]
    return (lines.count('agent_stat () {') == lines.count('stat)') == 1
            and lines[lines.index('agent_stat () {') + 1:lines.index('agent_stat () {') + 2]
            == ['if [ "$1" != "up" ] && [ "$1" != "down" ] ; then']
            and lines[lines.index('stat)') + 1:lines.index('stat)') + 4]
            == ['shift', 'read_pid', 'agent_stat "$@" "-v"'])


def _installation_settings(path, content):
    """Read only the local installation and service keys used in evidence joins."""
    from .component_scope import retained_configuration
    from .parsers import properties
    file = PurePosixPath(path)
    if retained_configuration(path):
        return
    if file.name == 'install.properties':
        prefix, keys = '', {'sid.site.num'}
    elif file.parent.name == 'Utilities' and file.name.endswith('.configuration.properties'):
        prefix = file.name.removesuffix('configuration.properties')
        keys = {'legal.name', 'configobj.name', 'short.name', 'host', 'port',
                'webinfdsvrc.dbhost', 'webinfdsvrc.dbport'}
    elif file.name == 'geode-locator.sh':
        for line, text in enumerate(content.decode('utf-8', 'replace').splitlines(), 1):
            port = re.fullmatch(r'\s*(?:export\s+)?LOCATOR_PORT=([0-9]{1,5})\s*(?:#.*)?', text)
            if port and 0 < int(port[1]) <= 65535:
                yield 'configuration.LOCATOR_PORT', str(int(port[1])), line, 'LOCATOR_PORT'
        return
    else:
        return
    allowed = {prefix + k for k in keys}
    account_keys = set()
    if prefix:
        from .identity_data import WIZARD_USAGE, wizard_accounts
        account_keys = {key for component, key in WIZARD_USAGE if component == prefix[:-1]}
    try:
        entries, warnings, _ = properties(content, allowed_key=(allowed | account_keys).__contains__)
    except UnicodeError:
        return
    if any(w['kind'] == 'unterminated_continuation' for w in warnings):
        return
    if account_keys:
        yield from wizard_accounts(prefix[:-1], entries)
    if prefix and not any(item['key'] in {prefix + 'configobj.name', prefix + 'legal.name'}
                          and (item['value'] or '').endswith(' Data Server') for item in entries):
        return
    for item in entries:
        key, value = item['key'], item['value']
        if key not in allowed or not value:
            continue
        if prefix:
            yield 'inventory.data_server_setting', {'key': key[len(prefix):], 'value': value}, item['line'], key
        elif re.fullmatch('[0-9]+', value):
            yield 'configuration.sid.site.num', value, item['line'], key


def _original_facts(payloads, originals, envelope, source_hashes, events):
    deadline = time.monotonic() + PACKAGE_PARSE_TIMEOUT
    for name, entry in sorted(originals.items()):
        if entry['parser'].startswith(('system:', 'command:', 'sas:')):
            continue
        source = entry['source']
        path = source.get('file', '')
        if (entry['parser'] in {'commercial', 'order_summary'}
                and _digest_value(source.get('sha256')) == _hash(payloads[name])):
            from .commercial_sites import media_fields
            try:
                fields = list(media_fields(path, payloads[name]))
            except (ValueError, SyntaxError):
                fields = []  # Existing parser records malformed source diagnostics.
            for key, value, line in fields:
                locator = 'Technical site ' + value['field'] if isinstance(value, dict) else key
                row = {'key': key, 'value': value, 'host': None,
                       'source': dict(source, line=line, locator=locator),
                       'status': 'confirmed', 'evidence_class': 'software_order'}
                yield _fact(row, envelope, payload=name, line=line, source_hashes=source_hashes)
        if entry['parser'] in {'sid', 'lsf_license'} and source.get('sha256'):
            from .licensing import configured_license_records
            for value, line in configured_license_records(payloads[name]):
                row = {'key': 'inventory.lsf_license_records', 'value': value, 'host': entry['host'],
                       'source': dict(source, line=line, locator=value['kind']),
                       'status': 'confirmed', 'evidence_class': 'file_configuration'}
                yield _fact(row, envelope, payload=name, line=line, source_hashes=source_hashes)
        if entry['parser'] == 'lsf_license':
            continue
        if (entry['parser'] == 'grid' and re.search(r'/lsf\.cluster\.[\w.-]+$', path)
                and _digest_value(source.get('sha256')) == _hash(payloads[name])):
            from .identity_data import cluster_admins
            from .component_scope import retained_configuration
            if not retained_configuration(path):
                for value, line in cluster_admins(payloads[name]):
                    row = {'key': 'configuration.LSF_CLUSTER_ADMINS', 'value': value, 'host': entry['host'],
                           'source': dict(source, line=line, locator='ClusterAdmins/Administrators'),
                           'status': 'confirmed', 'evidence_class': 'file_configuration'}
                    yield _fact(row, envelope, payload=name, line=line, source_hashes=source_hashes)
        if (path.endswith(('/install.properties', '.configuration.properties', '/geode-locator.sh'))
                and _digest_value(source.get('sha256')) == _hash(payloads[name])):
            for key, value, line, locator in _installation_settings(path, payloads[name]):
                row = {'key': key, 'value': value, 'host': entry['host'], 'status': 'confirmed',
                       'source': dict(source, line=line, locator=locator), 'evidence_class': 'file_configuration'}
                yield _fact(row, envelope, payload=name, line=line, source_hashes=source_hashes)
        if (source.get('file', '').endswith(('/conf/server.xml','/conf/sas.conf','/conf/catalina.properties',
                                                       '/conf/startup.prerequisites'))
                and _digest_value(source.get('sha256')) == _hash(payloads[name])):
            from .web_routes import configured_routes
            for value, ref in configured_routes(source['file'],payloads[name]):
                row = {'key':'inventory.web_routes','value':value,'host':entry['host'],
                       'source':dict(source,**ref),'status':'confirmed','evidence_class':'file_configuration'}
                yield _fact(row,envelope,payload=name,line=ref['line'],source_hashes=source_hashes)
        if (entry['parser'] == 'xml' and source.get('file', '').endswith('/ConfigData/status.xml')
                and _digest_value(source.get('sha256')) == _hash(payloads[name])):
            from .parsers import configured_orders, xml_tree
            try:
                root = xml_tree(payloads[name])
            except (ValueError, SyntaxError):
                pass  # The existing file parser still records its diagnostic.
            else:
                for order, ref in configured_orders(root):
                    row = {'key': 'inventory.configured_order', 'value': order, 'host': entry['host'],
                           'source': dict(source, **ref), 'status': 'confirmed', 'evidence_class': 'file_configuration'}
                    yield _fact(row, envelope, payload=name, line=ref['line'], source_hashes=source_hashes)
        raw = parse_original(payloads[name], entry, timeout=deadline - time.monotonic())
        rows = _records(raw)
        # The Deployment Agent administration script has a literal public
        # dispatcher, while its surrounding shell contains constructs that
        # the generic bounded lexer deliberately leaves opaque. Project the
        # documented commands from the verified bytes here. The script is
        # never executed and the source hash remains bound to the collection.
        if (entry['parser'] == 'service_control'
                and path.endswith('/SASDeploymentAgent/9.4/agentadmin.sh')):
            text = payloads[name].decode('ascii', errors='replace')
            labels = re.findall(r'^\s*(start|stop|stat|setjre)\)\s*$', text, re.MULTILINE)
            if all(label in labels for label in ('start', 'stop', 'stat', 'setjre')):
                line = next((i for i, value in enumerate(text.splitlines(), 1)
                             if re.fullmatch(r'\s*stat\)\s*', value)), 1)
                source_record = dict(source, line=line,
                                     locator='Deployment Agent public dispatcher; source not executed')
                rows.append((0, {'key': 'sas.service.actions',
                                 'value': {'actions': ['start', 'stop', 'stat up'],
                                           'scope': 'documented_public_usage',
                                           'complete': False, 'runtime_tested': False},
                                 'host': entry['host'], 'status': 'confirmed',
                                 'method': 'automatic',
                                 'evidence_class': 'literal_source_not_executed',
                                 'source': source_record}))
        if (entry['parser'] == 'service_control'
                and path.endswith('/Web/Applications/RemoteServices/RemoteServices.sh')):
            text = payloads[name].decode('ascii', errors='replace')
            if re.search(r'Usage:\s*\$?\w+\s+\{start\|stop\|status\|restart\}', text):
                line = next((i for i, value in enumerate(text.splitlines(), 1)
                             if 'Usage:' in value and 'start|stop|status|restart' in value), 1)
                rows.append((0, {'key': 'sas.service.actions',
                                 'value': {'actions': ['start', 'stop', 'restart', 'status'],
                                           'scope': 'documented_public_usage',
                                           'complete': False, 'runtime_tested': False},
                                 'host': entry['host'], 'status': 'confirmed',
                                 'method': 'automatic',
                                 'evidence_class': 'literal_source_not_executed',
                                 'source': dict(source, line=line,
                                                locator='Remote Services public usage; source not executed')}))
        if entry['parser'] == 'none':
            if rows:
                raise ValueError('Unparsed original unexpectedly produced facts')
            continue
        results = [row for _, row in rows if row.get('key') == 'collection.file_parse']
        if (len(results) != 1 or not isinstance(results[0].get('value'), dict)
                or results[0]['value'].get('mode') != entry['parser']):
            raise ValueError('Original file parser did not produce one matching result')
        for number, row in rows:
            source = row.get('source')
            original = entry['source']
            if not isinstance(source, dict):
                raise ValueError('Original file parser produced an invalid source')
            if 'file' in original:
                matching = source.get('file') == original['file'] and 'command' not in source
            else:
                command = original['command']
                matching = source.get('command') == (command if isinstance(command, list) else [command]) and 'file' not in source
            if (not matching or _digest_value(source.get('sha256')) != _digest_value(original['sha256'])
                    or source.get('collected_utc') != original['collected_utc']
                    or row.get('host') not in (entry['host'], None)):
                raise ValueError('Original file parser source differs from verified index')
            if (row.get('key') == 'sas.service.actions'
                    and source.get('file', '').endswith('/SASDeploymentAgent/9.4/agentadmin.sh')
                    and _agent_stat_up(payloads[name])):
                row['value']['stat_up_handler'] = True
            if 'sanitized_from' in entry:
                # The copy can prove visible settings, never completeness or absence.
                if row.get('key') in {'sas.jvm.xms_absence', 'sas.configuration.source_text'}:
                    continue
                source['sanitized_from'] = entry['sanitized_from']
            fact = _fact(row, envelope, payload=name, line=source.get('line', 1),
                         source_hashes=source_hashes)
            fact['validation'].update(parser_location='analysis_machine', parser_output_line=number)
            if name.startswith('gerados/registry-') and 'status' in entry:
                fact['validation'].update(command_status=entry['status'], command_exit_code=entry['exit_code'])
                for field in ('cwd', 'output_file'):
                    if field in original:
                        fact['source'][field] = original[field]
                if entry['status'] != 'completed' and fact['status'] == 'confirmed':
                    fact['status'] = 'inferred'
            yield fact
    system_entries = {name: entry for name, entry in originals.items()
                      if entry['parser'].startswith(('system:', 'command:'))}
    sas_entries = {name: entry for name, entry in originals.items() if entry['parser'].startswith('sas:')}
    delegates = []
    if system_entries:
        from .raw_system import parse_system_sources
        delegates.append((parse_system_sources, system_entries, {}))
    if sas_entries:
        from .raw_sas_results import parse_sas_results
        delegates.append((parse_sas_results, sas_entries, {'identity_entries': system_entries,
                                                       'diagnostic_entries': originals}))
    for parser, entries, options in delegates:
        rows, parser_events = parser(payloads, entries, timeout=deadline - time.monotonic(), **options)
        for event in parser_events:
            _safe_object(event, 'original parsing event')
            if event.get('status') not in STATE_MAP:
                raise ValueError('Invalid original parsing event state')
            events.append(event)
        for row in rows:
            validation = row.get('validation') or {}
            name = validation.get('shell_payload')
            if name not in entries:
                raise ValueError('Parsed original fact lacks its verified payload identity')
            entry, source = entries[name], row.get('source')
            if not isinstance(source, dict):
                raise ValueError('Parsed original fact lacks its source')
            expected = entry['source']
            if entry['parser'].startswith('sas:'):
                expected_command = expected['command'] if isinstance(expected['command'], list) else [expected['command']]
                actual_command = source.get('command', expected_command)
                actual_command = actual_command if isinstance(actual_command, list) else [actual_command]
                matches = (source.get('file') == expected['output_file']
                           and actual_command == expected_command)
            else:
                matches = (source.get('file') == expected.get('file')
                           and source.get('command') == expected.get('command'))
            if (not matches or _digest_value(source.get('sha256')) != _digest_value(expected['sha256'])
                    or source.get('collected_utc') != expected['collected_utc']
                    or (not entry['parser'].startswith('sas:') and row.get('host') not in (None, entry['host']))):
                raise ValueError('Parsed original fact differs from verified source')
            yield _fact(row, envelope, payload=name,
                        line=validation.get('shell_payload_line', source.get('line', 1)),
                        source_hashes=source_hashes)


def read_shell_collection(path):
    """Return old collector-shaped facts plus honest shell package provenance."""
    path = Path(path).absolute()
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError('Symbolic links are not accepted as shell collection roots')
    root = path.parent if path.name == 'collection.json' else path
    payloads = _read_payloads(root)
    envelope, verification = _verify(payloads)
    operator_host = envelope['hostname'] if envelope.get('mode') != 'offline_files_only' else None
    inventory = _records(payloads['evidence/files.jsonl'])
    source_hashes = {}
    for _, row in inventory:
        _safe_object(row, 'file inventory')
        _operation_outcome(row, 'reason')
        original = row.get('path')
        if not isinstance(original, str) or not original:
            raise ValueError('Shell file inventory requires an original path')
        if re.search(r'[\x00-\x1f\x7f]', original):
            raise ValueError('Invalid shell file inventory path')
        size = row.get('bytes')
        if size is not None and (type(size) is not int or size < 0):
            raise ValueError('Invalid shell file inventory size')
        digest = _digest_value(row.get('sha256'))
        if digest:
            if original in source_hashes and source_hashes[original] != digest:
                raise ValueError('Contradictory shell source inventory hashes')
            source_hashes[original] = digest
    facts, seen_facts, duplicate_count = [], {}, 0
    for name, raw in sorted(payloads.items()):
        if name.startswith('collection/') and name.endswith('.jsonl'):
            for line, row in _records(raw):
                if isinstance(row.get('source'), dict) and 'sanitized_from' in row['source']:
                    raise ValueError('Only verified offline sources can declare a sanitized copy')
                fact = _fact(row, envelope, payload=name, line=line, source_hashes=source_hashes)
                identity = _fact_identity(fact)
                if identity in seen_facts:
                    previous = seen_facts[identity]
                    previous['validation'].setdefault('duplicate_payload_coordinates', []).append(
                        {'payload': name, 'line': line})
                    duplicate_count += 1
                    continue
                seen_facts[identity] = fact
                facts.append(fact)
                if len(facts) > MAX_RECORDS:
                    raise ValueError('Shell fact count limit')
    _verify_service_identities(payloads, envelope, facts)
    originals = _verify_originals(payloads, inventory, envelope)
    for entry in originals.values():
        original_output, digest = entry['source'].get('output_file'), _digest_value(entry['source'].get('sha256'))
        if original_output and digest:
            if original_output in source_hashes and source_hashes[original_output] != digest:
                raise ValueError('Contradictory original command output hashes')
            source_hashes[original_output] = digest
    _verify_projections(payloads, inventory, envelope, source_hashes, seen_facts)
    _verify_source_tree(payloads, inventory, original_paths=originals.keys())
    for line, row in inventory:
        reported_state = row.get('status')
        if not isinstance(reported_state, str):
            raise ValueError('Invalid shell file inventory state')
        state = STATE_MAP.get(reported_state, reported_state)
        state = state if state in FACT_STATES else 'inferred'
        facts.append({'key': 'inventory.collection_files', 'value': row,
                      'host': operator_host, 'status': state, 'method': 'automatic',
                      'evidence_class': 'collection_inventory',
                      'source': {'file': 'evidence/files.jsonl', 'sha256': _hash(payloads['evidence/files.jsonl']),
                                 'locator': 'file-inventory:line:' + str(line), 'line': line,
                                 'collection_host': envelope['hostname'],
                                 'collected_utc': envelope['collected_utc']}})
    for key, field in [('identity.roles', 'roles'), ('identity.server_label', 'server_label')]:
        if envelope.get(field) and not any(row['key'] == key for row in facts):
            facts.append({'key': key, 'value': envelope[field], 'host': operator_host,
                          'status': 'confirmed', 'method': 'manual', 'evidence_class': 'operator_context',
                          'source': {'file': 'collection.json', 'sha256': _hash(payloads['collection.json']),
                                     'locator': '/' + field, 'collection_host': envelope['hostname'],
                                     'collected_utc': envelope['collected_utc']}})
    events = []
    for _, event in _records(payloads['validation/events.jsonl']):
        _safe_object(event, 'validation event')
        _operation_outcome(event, 'detail')
        if not isinstance(event.get('status'), str) or event['status'] not in STATE_MAP:
            raise ValueError('Invalid shell validation event state')
        events.append(event)
    report = _json(payloads['validation/report.json']) if 'validation/report.json' in payloads else {}
    if not isinstance(report, dict):
        raise ValueError('Shell validation report must be an object')
    _safe_object(report, 'validation report')
    # Every envelope, fact, inventory, event and index has now been validated.
    # Original files are interpreted only after that complete validation stage.
    # Collector observations above refer to installation bytes. Offline parsers
    # consume the verified derivative and cite its own digest and source record.
    for entry in originals.values():
        if 'sanitized_from' in entry:
            entry['source']['sanitized_from'] = entry['sanitized_from']
            source_hashes[entry['source']['file']] = entry['sha256']
    for fact in _original_facts(payloads, originals, envelope, source_hashes, events):
        identity = _fact_identity(fact)
        if identity in seen_facts:
            seen_facts[identity]['validation'].setdefault('duplicate_payload_coordinates', []).append(
                {'payload': fact['validation']['shell_payload'], 'line': fact['validation']['shell_payload_line']})
            duplicate_count += 1
            continue
        seen_facts[identity] = fact
        facts.append(fact)
        if len(facts) > MAX_RECORDS:
            raise ValueError('Shell fact count limit')
    from .configuration_baseline import project
    for name, record in project(payloads, originals, envelope, facts):
        facts.append(_fact(record,envelope,payload=name,line=record['source'].get('line'),source_hashes=source_hashes))
        if len(facts)>MAX_RECORDS:
            raise ValueError('Shell fact count limit')
    if not verification['verified']:
        events.append({'kind': 'package_hash_verification', 'status': 'not_available',
                       'reason': 'Collector had no SHA-256 tool; membership and sizes checked, source authenticity not established.'})
    if duplicate_count:
        events.append({'kind': 'duplicate_shell_observations', 'status': 'completed',
                       'count': duplicate_count,
                       'reason': 'Exact observations merged; all payload coordinates retained in fact validation.'})
    fingerprint = _hash(json.dumps([(name, _hash(raw)) for name, raw in sorted(payloads.items())],
                                   separators=(',', ':'), ensure_ascii=True).encode('utf-8'))
    package_source = {'path': str(path), 'sha256': fingerprint,
                      'hash_basis': 'received_payload_set_computed_on_analysis_machine',
                      'manifest_sha256': _hash(payloads[MANIFEST]),
                      'integrity_verified': verification['verified'], 'verification': verification,
                      'operator_roles': envelope['roles'], 'server_label': envelope.get('server_label'),
                      'selected_roles': envelope.get('selected_roles', envelope['roles']),
                      'report_identity_deferred': (envelope.get('report_identity_applicable') is False
                                                   and envelope.get('client') is None)}
    collection = {**envelope, 'schema': 'sas94-collection-v1',
                  'mode': envelope.get('mode', 'live_linux_host'), 'facts': facts, 'events': events,
                  'validation': {**report, 'events': events, 'shell_package': verification}}
    return collection, package_source

"""Bind current ViewRegistry members to their exact recorded XML input.

An XML snapshot remains historical. A successful current-generation receipt can
prove which rows in that snapshot supplied the current formatted inventory. The
join never discovers products, crosses collection packages or selects ambiguous
versions/locations. Original facts remain available alongside derived rows.
"""
from collections import Counter, defaultdict
from pathlib import PurePosixPath
import re
import shlex


MARKER = 'current_registry_input_join_v1'
PRODUCT_KEYS = {'sas.registry_history.products', 'inventory.registry_history_products'}
GENERATION_KEYS = {'sas.registry_generation', 'inventory.registry_generation'}
FIELDS = {'name': 'displayname', 'installation_path': 'location',
          'registry_status': 'status', 'order_number': 'order',
          'registry_timestamp': 'timestamp', 'installation_log': 'logfile'}
RESERVED = {'fact_id', 'scope', 'source', 'evidence_class', 'status', 'field_sources'}


def _identity(values):
    result = tuple(values.get(key) for key in ('platform', 'product_id', 'version'))
    return result if all(isinstance(value, str) and value for value in result) else None


def _capture(row):
    source = row.get('source') or {}
    scope = row.get('scope') or {}
    values = (scope.get('host'), scope.get('source_group'), source.get('path'),
              source.get('sha256'), source.get('collected_at'))
    return values if all(isinstance(value, str) and value for value in values) else None


def _generation(row, package_id):
    value, source = row.get('value'), row.get('source') or {}
    if (row.get('status') != 'confirmed' or row.get('evidence_class') != 'collection_execution'
            or not isinstance(value, dict) or not _capture(row)
            or row['scope'].get('source_group') != package_id
            or value.get('scope') != 'current' or value.get('status') != 'completed'
            or value.get('exit_code') != 0 or not isinstance(value.get('output_bytes'), int)
            or isinstance(value['output_bytes'], bool) or value['output_bytes'] <= 0
            or source.get('hash_basis') != 'source_content'
            or source.get('sha256') != value.get('output_sha256')
            or source.get('collected_at') != value.get('generated_at')
            or not all(isinstance(value.get(key), str) and re.fullmatch(r'[0-9a-f]{64}', value[key])
                       for key in ('registry_sha256', 'output_sha256'))
            or not isinstance(value.get('registry'), str) or not value['registry'].startswith('/')
            or not isinstance(value.get('sas_home'), str) or not value['sas_home'].startswith('/')
            or value['registry'] != value['sas_home'].rstrip('/') + '/deploymntreg/registry.xml'
            or not source.get('command')):
        return False
    # Preserve the declared scope, but also reject an explicitly contradictory
    # command. Tokenization interprets no shell code and reads no supplied path.
    command = source['command']
    if not isinstance(command, list) or not all(isinstance(item, str) for item in command):
        return False
    try:
        tokens = shlex.split(command[0]) if len(command) == 1 else command
    except ValueError:
        return False
    return '-all' not in tokens


def enrich_current_registry(bundle, package_id):
    """Enrich one newly adapted package; leave every original fact unchanged."""
    from .evidence import _Output

    products = bundle.get('inventories', {}).get('products', [])
    if not products:
        return
    sources = {source['id']: source for source in bundle['sources']}
    generations, history = defaultdict(list), defaultdict(list)
    for fact in bundle['facts']:
        if fact.get('key') in GENERATION_KEYS and _generation(fact, package_id):
            generations[_capture(fact)].append(fact)
        elif fact.get('key') in PRODUCT_KEYS and isinstance(fact.get('value'), dict):
            source, host = fact.get('source') or {}, fact.get('scope', {}).get('host')
            declared = sources.get(source.get('source_id'), {})
            identity = _identity(fact['value'])
            if (identity and host and source.get('path') and source.get('sha256')
                    and declared.get('parser') == 'deployment_registry_xml'
                    and source.get('hash_basis') == 'source_content'
                    and fact.get('scope', {}).get('source_group') ==
                    package_id + ':' + str(PurePosixPath(source['path']).parent)):
                history[(host, source['path'], source['sha256'], identity)].append(fact)
    if not generations:
        return
    # Original-mode analysis timestamps the indexed TXT at collection time.
    # Reuse the release join's integrity, command and package checks. Never
    # accept timestamp drift on a plain formatted inventory.
    from .licensing import LicenseData
    from .report import Resolver
    model = LicenseData(Resolver(bundle, {}))
    current = {f['id']: f for f in bundle['facts'] if f.get('key') == 'inventory.products'}
    counts = Counter((_capture(row), _identity(row)) for row in products)
    selected, joined, issues = [], 0, []
    for row in list(products):
        selected.append(row)
        capture, identity = _capture(row), _identity(row)
        receipts = generations.get(capture, [])
        if capture and not receipts and row.get('fact_id') in current:
            receipts = [proof for key, group in generations.items() if key[:-1] == capture[:-1]
                        for proof in group if model._release_capture(current[row['fact_id']], proof)]
        if not receipts or not identity or row.get('derivation') == MARKER:
            continue
        reason = None
        if (len(receipts) != 1 or counts[capture, identity] != 1
                or row.get('status') != 'confirmed'
                or row.get('evidence_class') not in {'installation_registry', 'formatted_registry'}):
            reason = 'ambiguous_or_unconfirmed_current_membership'
        else:
            receipt = receipts[0]
            proof = receipt['value']
            matches = history.get((capture[0], proof['registry'], proof['registry_sha256'], identity), [])
            if len(matches) != 1:
                reason = 'no_unique_input_product'
            elif matches[0].get('status') != 'confirmed' or matches[0].get('evidence_class') != 'installation_registry':
                reason = 'unconfirmed_input_product'
        if reason:
            issues.append({'fact_id': row['fact_id'], 'reason': reason})
            continue
        original = matches[0]
        details = {field: original['value'].get(field, original['value'].get(raw))
                   for field, raw in FIELDS.items()}
        if any(value is not None and not isinstance(value, str) for value in details.values()):
            issues.append({'fact_id': row['fact_id'], 'reason': 'invalid_input_product_details'})
            continue
        if any(row.get(field) not in (None, '') and value not in (None, '')
               and row[field] != value for field, value in details.items()):
            issues.append({'fact_id': row['fact_id'], 'reason': 'current_and_input_details_disagree'})
            continue
        additions = {field: value for field, value in details.items()
                     if row.get(field) in (None, '') and value not in (None, '')}
        if not additions:
            continue
        values = {key: value for key, value in row.items() if key not in RESERVED}
        values.update(additions, derivation=MARKER,
                      registry_membership_fact_id=row['fact_id'],
                      registry_generation_fact_id=receipt['id'], registry_input_fact_id=original['id'])
        refs = dict(row.get('field_sources') or {})
        for field in additions:
            refs[field] = {**original['source'], 'line': None,
                           'locator': (original['source'].get('locator') or 'Registry INSTALL product')
                                      + '/Value[@name="' + FIELDS[field] + '"]/@data',
                           'related_sources': [row['source'], receipt['source']],
                           'derivation': 'Current member and exact XML input linked by successful ViewRegistry generation.'}
        out = _Output(bundle, sources[row['source']['source_id']])
        out.scope = dict(row['scope'])
        out.record('products', values, field_sources=refs,
                   locator=row['source'].get('locator'), line=row['source'].get('line'),
                   host=row['scope']['host'], evidence_class=row['evidence_class'], status='confirmed')
        selected[-1] = products[-1]
        joined += 1
    # Keep original inventory facts for provenance without duplicating their
    # visible product rows. Derived rows retain the current TXT as primary source.
    products[:] = selected
    bundle['events'].append({'kind': 'registry_current_details', 'derivation': MARKER,
                             'collection_id': package_id, 'enriched_product_rows': joined,
                             'unresolved': issues,
                             'history_promoted_to_current': False})

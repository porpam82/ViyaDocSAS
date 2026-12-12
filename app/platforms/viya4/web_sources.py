"""Bounded Viya supplementary sources for the web adapter.

These files are read as evidence, never executed. A rendered project is a
candidate configuration until the operator selects a compatible context; it
does not prove that those settings were deployed. JWT payloads are not signature
or entitlement verification. Raw files remain in the caller's restricted store.
"""
from collections.abc import Mapping
from copy import deepcopy
import hashlib
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile, BadZipFile, LargeZipFile

from ...redaction import redact, sanitize_value
from ...provenance import SOURCE, VALIDATION
from .source_facts import (inspect_projects, license_facts, audit_url_text,
    validated_project_members, _project_read)

UPLOAD_LIMITS = {'project_zip': 50 * 1024 * 1024, 'license': 1024 * 1024,
                 'procsetinit': 10 * 1024 * 1024}
_URL_EXTENSIONS = {'.yaml', '.yml', '.json', '.html', '.htm', '.txt', '.md', '.conf', '.ini', '.sh', '.log'}
MAX_URL_CANDIDATES = 10000


def _display(value):
    value = str(value).replace('\\', '/').rsplit('/', 1)[-1]
    return redact(''.join(c for c in value if c.isprintable()))[:200] or 'source'


def _value(record):
    return str(record.get('value', '') if isinstance(record, Mapping) else record or '').strip()


def _identity(value):
    return ' '.join(str(value or '').split()).casefold()


def _replace_source_names(value, before, after):
    if isinstance(value, dict):
        return {key: (_replace_source_names(item, before, after)) for key, item in value.items()}
    if isinstance(value, list):
        return [_replace_source_names(item, before, after) for item in value]
    return value.replace(before + '!', after + '!') if isinstance(value, str) else value


def _technical_fact(record, explanation):
    return {**sanitize_value(record), 'status': 'review', 'content_origin': SOURCE,
            'note': explanation, 'note_parts': [{'text': explanation, 'origin': VALIDATION}]}


def _merge_fact(result, key, candidate, conflicts, *, normalize=_identity):
    """Keep both inputs on a disagreement; no last-upload-wins semantics."""
    facts = result.setdefault('facts', {})
    current = facts.get(key)
    if current and current.get('alternatives'):
        alternatives = deepcopy(current['alternatives'])
        if not any(normalize(_value(item)) == normalize(_value(candidate)) and item.get('source') == candidate.get('source') for item in alternatives):
            alternatives.append(deepcopy(candidate))
        facts[key] = {**current, 'alternatives': alternatives}
        prior_conflict = next((item for item in conflicts if item['key'] == key), None)
        if prior_conflict:
            prior_conflict['alternatives'] = deepcopy(alternatives)
        else:
            conflicts.append({'key': key, 'alternatives': deepcopy(alternatives)})
    elif not current or not _value(current):
        facts[key] = deepcopy(candidate)
    elif normalize(_value(current)) == normalize(_value(candidate)):
        facts[key] = {**current, 'supporting_sources': [*current.get('supporting_sources', []),
                                                     deepcopy(candidate)]}
    else:
        alternatives = [deepcopy(current), deepcopy(candidate)]
        conflicts.append({'key': key, 'alternatives': alternatives})
        facts[key] = {'value': '', 'source': '', 'status': 'review', 'content_origin': SOURCE,
                      'note': 'Collected evidence and supplementary configuration disagree; select the applicable value explicitly.',
                      'note_parts': [{'text': 'Collected evidence and supplementary configuration disagree; select the applicable value explicitly.',
                                      'origin': VALIDATION}],
                      'alternatives': [{**item, 'content_origin': item.get('content_origin', SOURCE)} for item in alternatives]}


def _hosts(extracted):
    urls = [c.get('url') for c in extracted.get('url_candidates', []) if isinstance(c, dict)]
    urls += [c.get('url') for c in extracted.get('additional_urls', []) if isinstance(c, dict)]
    for key, record in extracted.get('facts', {}).items():
        if key.startswith('urls.'):
            urls += _value(record).splitlines()
    result = set()
    for url in urls:
        try:
            host = urlsplit(str(url or '')).hostname
            if host:
                result.add(host.rstrip('.').casefold())
        except ValueError:
            continue
    return result


def _licence_compatibility(licence, order, customers):
    issues = []
    if not order or not licence.get('order'):
        issues.append('SAS order is missing; the supplied licence cannot be associated automatically.')
    elif _identity(licence['order']) != _identity(order):
        issues.append('SAS order differs from the primary collection.')
    if any(_identity(customer) != _identity(licence.get('holder')) for customer in customers if licence.get('holder')):
        issues.append('Licence holder differs from the installation customer.')
    return issues


def _project_candidate(project, checksum, namespace, order, customers, primary_hosts):
    result = deepcopy(project)
    # Digest and root identity are stable across renamed uploads and reruns.
    root = project['source'].split('!', 1)[-1]
    result['id'] = checksum + ':' + hashlib.sha256(root.encode()).hexdigest()[:20]
    licence = result.get('license', {})
    result['order'] = licence.get('order', '')
    result['holder'] = licence.get('holder', '')
    issues, corroboration = [], []
    licence_contexts = {(_identity(l.get('order')), _identity(l.get('holder')), str(l.get('site')),
                         tuple(l.get('products', []))) for l in result.get('licenses', [])}
    if len(licence_contexts) > 1:
        issues.append('The rendered project contains contradictory licence payloads; no payload is selected implicitly.')
    if not namespace or _identity(result.get('namespace')) != _identity(namespace):
        issues.append('Project namespace is absent or differs from the primary collection.')
    if any(_identity(item) != _identity(namespace) for item in result.get('resource_namespaces', [])):
        issues.append('Rendered resources contain a different namespace; contexts must remain separate.')
    if order and result['order']:
        if _identity(order) != _identity(result['order']):
            issues.append('Project SAS order differs from the primary collection.')
        else:
            corroboration.append('SAS order matches the primary collection.')
    for customer in customers:
        if result['holder'] and _identity(customer) != _identity(result['holder']):
            issues.append('Project licence holder differs from the installation customer.')
        elif result['holder']:
            corroboration.append('Recorded customer matches the supplied licence holder.')
    if _hosts(project) & primary_hosts:
        corroboration.append('An explicitly configured application host also occurs in the primary collection.')
    if not corroboration:
        issues.append('Namespace alone does not identify an installation; matching order, customer or collected application host is required.')
    result.update(eligible=not issues, issues=list(dict.fromkeys(issues)), corroboration=list(dict.fromkeys(corroboration)),
                  selected=False, evidence_status='Rendered configuration; deployment execution is not verified.')
    return sanitize_value(result)


def _procsetinit(raw, source, licences):
    text = raw.decode('utf-8', errors='replace')
    site = re.search(r'^\s*Site number:\s*(\d+)\s*$', text, re.M | re.I)
    holder = re.search(r"^\s*Site name:\s*'((?:[^']|'')*)'\.\s*$", text, re.M | re.I)
    products = re.findall(r'^\s*---(.+?)\s+\d{2}[A-Z]{3}\d{4}\b', text, re.M | re.I)
    result = {'source': source, 'site': site[1] if site else '',
              'holder': holder[1].replace("''", "'") if holder else '',
              'products': list(dict.fromkeys(redact(' '.join(p.split())) for p in products)),
              'product_count': len(products), 'matched': False,
              'execution_verified': False,
              'verification': 'Supplied PROC SETINIT text; execution and licence entitlement are not verified.'}
    result['matched'] = any(licence.get('eligible') and result['site'] and result['holder']
                            and result['site'] == licence.get('site')
                            and _identity(result['holder']) == _identity(licence.get('holder')) for licence in licences)
    return sanitize_value(result)


def apply_web_sources(extracted, attachments, answers=None, *, selected_project=None, installation_customer=None):
    """Return an independent sanitized extraction with explicit source candidates.

    ``attachments`` is a sequence of ``{kind, path, name}`` mappings. Supported
    kinds are project_zip, license and procsetinit. The caller verifies immutable
    upload ownership/digests and invokes this inside its resource-limited worker.
    No arbitrary folder scanning, extraction to disk or executable imports occur.
    """
    result = deepcopy(extracted)
    answers = answers or {}
    facts = extracted.get('facts', {})
    namespace = str(extracted.get('summary', {}).get('namespace') or _value(facts.get('deployment.namespace')))
    order = _value(facts.get('software.order_number'))
    customers = list(dict.fromkeys(v for v in (_value(facts.get('customer.name')),
                                              _value(answers.get('customer.name')), _value(installation_customer)) if v))
    state = {'projects': [], 'licenses': [], 'procsetinit': [], 'conflicts': [],
             'url_audit': {'scanned_text_members': [], 'candidates': []},
             'selected_project': None, 'warnings': [],
             'originals_embedded': False}
    for licence in result.get('collected_licenses', []):
        issues = _licence_compatibility(licence, order, customers)
        state['licenses'].append({**licence, 'issues': issues, 'eligible': not issues})
        state['warnings'].extend(issues)
    records = list(result.get('source_records', []))
    pending_proc = []
    seen_kinds = set()
    for item in attachments or []:
        if not isinstance(item, Mapping) or item.get('kind') not in UPLOAD_LIMITS:
            raise ValueError('Unsupported Viya supplementary source kind.')
        kind = item['kind']
        if kind in seen_kinds:
            raise ValueError('Only one supplementary file of each kind may be supplied.')
        seen_kinds.add(kind)
        path = Path(item['path'])
        if path.is_symlink() or not path.is_file() or path.stat().st_size > UPLOAD_LIMITS[kind]:
            raise ValueError('Supplementary source is missing, linked or exceeds the upload limit.')
        name = _display(item.get('name') or path.name)
        with path.open('rb') as stream:
            checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
        source_id = 'sha256:' + checksum
        records.append({'source_id': source_id, 'sha256': checksum, 'collected_at': None, 'kind': kind})
        source = name + ' [' + source_id + ']'
        try:
            if kind == 'project_zip':
                projects = inspect_projects(path)
                for project in projects:
                    project = _replace_source_names(project, path.name, name)
                    state['projects'].append(_project_candidate(project, checksum, namespace, order, customers, _hosts(extracted)))
                with ZipFile(path) as archive:
                    for member in validated_project_members(archive):
                        if member.is_dir() or Path(member.filename).suffix.lower() not in _URL_EXTENSIONS:
                            continue
                        label = name + '!' + member.filename
                        state['url_audit']['scanned_text_members'].append(label)
                        candidates = audit_url_text(_project_read(archive, member.filename).decode('utf-8', errors='replace'),
                                                    label, 'Unselected rendered project; ownership requires explicit review')
                        state['url_audit']['candidates'].extend(candidates)
                        if len(state['url_audit']['candidates']) > MAX_URL_CANDIDATES:
                            raise ValueError('Project URL inventory exceeds the supported limit.')
                if not projects:
                    state['warnings'].append('No paired site.yaml/kustomization.yaml project was found in the supplied ZIP.')
            elif kind == 'license':
                licence = sanitize_value(license_facts(path.read_bytes(), source))
                licence['issues'] = _licence_compatibility(licence, order, customers)
                licence['eligible'] = not licence['issues']
                licence['source_id'] = source_id
                state['licenses'].append(licence)
            else:
                pending_proc.append((path.read_bytes(), source))
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, OSError, BadZipFile, LargeZipFile, RecursionError):
            # Do not serialize parser tracebacks or source text to the UI.
            raise ValueError('The ' + kind + ' source is invalid or exceeds safe parsing limits.') from None
    if selected_project:
        chosen = next((p for p in state['projects'] if p['id'] == selected_project), None)
        if chosen is None or not chosen['eligible']:
            raise ValueError('The selected project is unavailable or does not match the primary collection context.')
        chosen['selected'] = True
        state['selected_project'] = chosen['id']
        for key, record in chosen.get('facts', {}).items():
            if key in chosen.get('license', {}).get('facts', {}):
                continue  # All supplied licences are compared before promotion.
            _merge_fact(result, key, _technical_fact(record,
                'Operator-selected rendered configuration; deployment execution was not verified.'), state['conflicts'])
        result['selected_project_configuration'] = deepcopy(chosen.get('kustomization', {}))
        if not result.get('kustomization', {}).get('text') and chosen.get('kustomization'):
            result['kustomization'] = deepcopy(chosen['kustomization'])
        for candidate in chosen.get('additional_urls', []):
            if not candidate.get('exclusion_reason'):
                result.setdefault('additional_urls', []).append({**candidate, 'status': 'review',
                    'note': 'Operator-selected configuration; endpoint availability was not verified.'})
        # Resource URL candidates stay explicitly configured/review data. URL
        # candidates found only by text search never become installation facts.
        for candidate in chosen.get('url_candidates', []):
            if not candidate.get('exclusion_reason'):
                state['url_audit']['candidates'].append({**candidate, 'context': 'Operator-selected rendered project'})
        if chosen.get('license'):
            licence = deepcopy(chosen['license'])
            licence['issues'] = _licence_compatibility(licence, order, customers)
            licence['eligible'] = not licence['issues']
            state['licenses'].append(licence)
    elif state['projects']:
        state['warnings'].append('Projects are candidates only. Select a compatible project explicitly to use its configuration.')
    eligible = [licence for licence in state['licenses'] if licence.get('eligible')]
    # Two supplied payloads which disagree cannot silently replace each other.
    licence_signatures = {(_identity(l.get('holder')), str(l.get('site')), tuple(l.get('products', []))) for l in eligible}
    if len(licence_signatures) > 1:
        state['warnings'].append('Compatible-order licence payloads disagree. Review them before selecting product/customer facts.')
        eligible = []
    for licence in eligible:
        for key, record in licence.get('facts', {}).items():
            _merge_fact(result, key, _technical_fact(record,
                'Value supplied by the licence payload; cryptographic signature and entitlement were not verified.'), state['conflicts'])
        if licence.get('site'):
            result['license_site'] = licence['site']
    for raw, source in pending_proc:
        proc = _procsetinit(raw, source, eligible)
        state['procsetinit'].append(proc)
        if not proc['matched']:
            state['warnings'].append('PROC SETINIT site/holder does not match an eligible licence; its inventory remains separate.')
        elif proc['products']:
            result['procsetinit_inventory'] = {'products': proc['products'], 'source': proc['source'],
                                              'status': 'supplied', 'execution_verified': False}
            for key in ('customer.name', 'software.products'):
                if result.get('facts', {}).get(key, {}).get('value'):
                    result['facts'][key]['source'] += '; ' + proc['source'] + ' / matching supplied site and holder'
    result['source_records'] = list({r.get('source_id', r.get('sha256')): r for r in records}.values())
    state['url_audit']['candidates'].sort(key=lambda item: (item.get('source', ''), item.get('url', '')))
    result['web_sources'] = sanitize_value(state)
    return sanitize_value(result)

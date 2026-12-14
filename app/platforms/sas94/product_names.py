"""Deterministic presentation names, independent of installation/licence scope.

The shared local catalogue describes known aliases, not product presence or
ownership. Unknown explicit names are kept verbatim. This module deliberately
does not title-case identifiers or infer an installed product from a URL.
"""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re


CATALOGUE = Path(__file__).with_name('assets') / 'web-application-names.json'


@lru_cache(maxsize=1)
def _catalogue():
    raw = CATALOGUE.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def catalogue_source():
    """A reproducible source locator; no external requests are made."""
    _, digest = _catalogue()
    return {'path': str(CATALOGUE), 'sha256': digest}


def application_entry(application):
    """Return a copy of an exact WAR entry, including its Metadata association."""
    catalogue, _ = _catalogue()
    return deepcopy(catalogue['applications'].get(str(application).casefold(), {}))


def _key(value):
    return ' '.join(value.split()).casefold() if isinstance(value, str) else ''


def _entries(catalogue):
    # Registry/Metadata-only aliases share the catalogue without inventing a
    # WAR association. application_entry remains limited to actual WAR entries.
    for section in ('applications', 'products'):
        for identifier, entry in catalogue.get(section, {}).items():
            yield section+'['+identifier+']', identifier, entry


def _match(value):
    """Only known complete names and explicitly scoped version patterns match."""
    key = _key(value)
    if not key:
        return None
    catalogue, _ = _catalogue()
    matches = []
    for locator, application, entry in _entries(catalogue):
        aliases = [entry['name'], application, *entry.get('aliases', [])]
        if key in {_key(alias) for alias in aliases}:
            matches.append((locator, entry, 'catalogue_exact_alias'))
        elif any(re.fullmatch(pattern, value.strip(), re.IGNORECASE)
                 for pattern in entry.get('versioned_aliases', [])):
            matches.append((locator, entry, 'catalogue_versioned_alias'))
    # Ambiguous aliases cannot silently combine distinct components.
    if len({entry['name'] for _, entry, _ in matches}) == 1:
        return matches[0]
    return None


def _identifier_match(identifier):
    if not isinstance(identifier, str) or not identifier:
        return None
    catalogue, _ = _catalogue()
    matches = []
    for locator, application, entry in _entries(catalogue):
        identifiers = [application, *entry.get('identifiers', [])]
        if entry.get('metadata_stem'):
            identifiers.append(entry['metadata_stem'])
        if _key(identifier) in {_key(value) for value in identifiers}:
            matches.append((locator, entry, 'catalogue_identifier'))
    return matches[0] if len(matches) == 1 else None


def _normalization(value, identifier):
    direct = _match(value)
    if direct:
        return direct
    identified = _identifier_match(identifier)
    if identified and (value in (None, '') or _key(value) == _key(identifier)
                       or _key(value) in {_key(alias) for alias in
                                        identified[1].get('identifier_only_aliases', [])}):
        return identified
    return None


def canonical_name(value, *, identifier=None):
    """Normalize a known alias; retain unrelated/custom explicit source names.

    ``identifier`` must be an explicit application identifier from the caller's
    evidence. It may label an absent name or the identifier itself, but cannot
    overwrite a different recorded legal name. It is never extracted from URLs.
    """
    match = _normalization(value, identifier)
    return match[1]['name'] if match else value


def normalize_product_record(record, *, identifier=None):
    """Copy an existing name record with an audit; preserve field evidence.

    Missing values, SID labels, statuses, highlighting, sources and fact IDs are
    not changed by presentation normalization. The caller owns evidence status.
    """
    result = deepcopy(record)
    if (not result.get('value') or result.get('evidence_class') == 'supplied_license'
            or 'supplied_license' in (result.get('evidence_classes') or [])):
        return result
    match = _normalization(result['value'], identifier)
    if not match:
        return result
    locator, entry, rule = match
    value = entry['name']
    if value == result['value']:
        return result
    audit = {'original_value': result['value'], 'identifier': identifier,
             'canonical_name': value, 'rule': rule,
             'catalogue': {**catalogue_source(), 'locator': locator}}
    result['value'] = value
    result.setdefault('naming_audit', []).append(audit)
    return result


def normalize_product_row(row):
    """Normalize a projected string-label row after its edit keys are resolved."""
    result = deepcopy(row)
    label = result.get('product_record', {'value': result.get('product')})
    normalized = normalize_product_record(label)
    result['product'] = normalized.get('value')
    if 'product_record' in result:
        result['product_record'] = normalized
    elif normalized.get('naming_audit'):
        result.setdefault('naming_audit', []).extend(normalized['naming_audit'])
    return result


def instance_key(value):
    """Sort numbered instances by integer parts, retaining text suffixes."""
    import re
    return tuple((len(part.lstrip('0')),part.lstrip('0')) if part.isdecimal() else part.casefold()
                 for part in re.split(r'(\d+)', value or ''))


def normalize_service_record(record):
    """Present a service name after resolving edits; retain original identity.

    Deployment component names remain valid product inventory evidence. Only
    this explicit service context uses the separate catalogue aliases.
    """
    result = deepcopy(record)
    value = result.get('display_value', result.get('value'))
    catalogue, _ = _catalogue()
    matches = [(identifier, entry) for identifier, entry in catalogue.get('services', {}).items()
               if _key(value) in {_key(alias) for alias in [entry['name'], *entry.get('aliases', [])]}]
    if len(matches) != 1:
        return result
    identifier, entry = matches[0]
    if entry['name'] != value:
        result['display_value'] = entry['name']
        result.setdefault('naming_audit', []).append({
            'original_value': value, 'canonical_name': entry['name'],
            'rule': 'service_context_exact_alias',
            'catalogue': {**catalogue_source(), 'locator': 'services['+identifier+']'}})
    return result

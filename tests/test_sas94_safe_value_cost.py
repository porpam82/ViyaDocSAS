"""Preserve the privacy boundary while avoiding quadratic hash sanitation."""
import random
import re

from app.platforms.sas94 import parsers


# Reference oracle: the complete pre-optimization predicate, deliberately kept
# separate from the guarded URL branch being tested.
LEGACY_SECRET_VALUE = re.compile(
    r'-----BEGIN .*PRIVATE KEY-----|\{sas00[1-9]\}|'
    r'(?:password|passwd|pwd|metapass|secret|token|credential)\s*[:=]|'
    r'[a-z][a-z0-9+.-]*://[^/\s]*@|^\s*(?:jdbc|odbc):|'
    r'applylasrlic\s|\b(?:setinit|password)\s*\(', re.I)


def legacy_value(value):
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, dict):
        return {str(k): legacy_value(v) for k, v in value.items()
                if not parsers.SECRET_KEY.search(str(k))}
    if isinstance(value, (list, tuple)):
        return [legacy_value(v) for v in value]
    value = str(value)
    if len(value) > 8192 or '\x00' in value or LEGACY_SECRET_VALUE.search(value):
        return None
    if re.match(r'^[a-z][a-z0-9+.-]*://', value, re.I) and ('?' in value or '#' in value):
        return None
    return value


def test_scalar_and_nested_sanitation_matches_previous_security_policy():
    values = [None, True, 42, 2.5, '', 'a' * 64, 'f' * 4096, 'x' * 8192, 'x' * 8193,
              'ordinary-path/file.cfg', 'plain@example.org', '\x00invalid',
              'password=value', 'PASSWD : value', 'pwd=value', 'metapass=value',
              'secret=value', 'token:value', 'credential=value', '{SAS002}opaque',
              '-----BEGIN PRIVATE KEY-----', 'applylasrlic argument', 'setinit (',
              'password(', ' jdbc:vendor', 'ODBC:vendor',
              'https://person:secret@host.example/path',
              'prefix https://person@host.example/path suffix',
              '1https://person@host.example/path', 'https://host.example/path',
              'https://host.example/path?query=value', 'https://host.example/path#part',
              'prefix https://host.example/path?query=value',
              'custom+scheme://user@host', 'invalid scheme ://user@host',
              'https://host/path@segment', '://user@host']
    rng = random.Random(94)
    fragments = ['abc123', '.', '-', '+', ':', '/', '@', '?', '#', ' ', 'https',
                 '://', 'password', '=', '{SAS003}', 'host.example', 'file.cfg']
    values.extend(''.join(rng.choice(fragments) for _ in range(rng.randrange(1, 16)))
                  for _ in range(300))
    for value in values:
        assert parsers.safe_value(value) == legacy_value(value)
    nested = {'sources': [{'sha256': 'a' * 64, 'path': '/synthetic/config.cfg'}] * 30,
              'safe': values, 'nested': {'password': 'must be omitted', 'port': 8561}}
    assert parsers.safe_value(nested) == legacy_value(nested)
    assert parsers.safe_value(nested, _string_cache={}) == legacy_value(nested)


def test_hash_and_identifier_volume_never_enters_scheme_backtracking(monkeypatch):
    class ObservedPattern:
        def __init__(self, pattern):
            self.pattern, self.calls = pattern, 0

        def search(self, value):
            self.calls += 1
            return self.pattern.search(value)

    observed = ObservedPattern(parsers.SECRET_URL_VALUE)
    monkeypatch.setattr(parsers, 'SECRET_URL_VALUE', observed)
    # Source records repeat SHA-256 values and long dotted identifiers. This
    # operation-count assertion is independent of runner speed/load.
    for length in (64, 256, 1024, 4096, 8192):
        values = ['a' * length] * 100
        assert parsers.safe_value(values) == values
    assert observed.calls == 0
    assert parsers.safe_value('https://user:private@host.example') is None
    assert observed.calls == 1


def test_call_owned_cache_is_bounded_and_rechecks_mutable_containers():
    cache = {}
    value = {'rows': ['safe text', 'password=synthetic-value']}
    assert parsers.safe_value(value, _string_cache=cache) == {'rows': ['safe text', None]}
    assert cache['password=synthetic-value'] is None
    value['rows'][0] = 'https://user:synthetic-value@host.example'
    value['secret'] = 'newly added sensitive field'
    assert parsers.safe_value(value, _string_cache=cache) == {'rows': [None, None]}
    assert all(isinstance(key, str) and (item is None or isinstance(item, str))
               for key, item in cache.items())
    oversized_for_cache = 'x' * (parsers.SAFE_VALUE_CACHE_STRING_CHARS + 1)
    assert parsers.safe_value(oversized_for_cache, _string_cache=cache) == oversized_for_cache
    assert oversized_for_cache not in cache
    for i in range(parsers.SAFE_VALUE_CACHE_ENTRIES + 10):
        candidate = 'synthetic-safe-' + str(i)
        assert parsers.safe_value(candidate, _string_cache=cache) == candidate
    assert len(cache) == parsers.SAFE_VALUE_CACHE_ENTRIES
    assert parsers.safe_value('credential=after-cap', _string_cache=cache) is None


def test_validator_cache_reduces_repeated_checks_without_weakening_integrity(monkeypatch):
    from copy import deepcopy
    from app.platforms.sas94 import evidence

    bundle = evidence._blank_bundle('Synthetic', 'Validation')
    for i in range(40):
        source = {'id': 'source-' + str(i), 'path': '/synthetic/configuration/sasv9.cfg',
                  'relative_path': 'sasv9.cfg', 'source_group': 'synthetic', 'sha256': 'c' * 64,
                  'parser': 'synthetic', 'status': 'parsed',
                  'package': {'sha256': 'd' * 64, 'verification': {'verified': True}}}
        bundle['sources'].append(source)
        out = evidence._Output(bundle, source)
        out.fact('configuration.SASROOT', '/synthetic/SASFoundation/9.4', host='node', locator='line:1')
        out.record('configuration', {'key': 'WORK', 'value': '/synthetic/work'}, host='node', locator='line:2')
    evidence._finish(bundle)

    class CountPattern:
        calls = 0

        def search(self, value):
            self.calls += 1
            return original_pattern.search(value)

    original_pattern = parsers.SECRET_VALUE
    pattern = CountPattern()
    monkeypatch.setattr(parsers, 'SECRET_VALUE', pattern)
    cached = evidence.validate_bundle(bundle)
    cached_calls = pattern.calls
    assert cached['passed']
    pattern.calls = 0
    assert evidence.validate_bundle(bundle) == cached
    assert pattern.calls == cached_calls  # Fresh cache; no cross-validation reuse.

    original_safe_value = evidence.safe_value
    pattern.calls = 0
    with monkeypatch.context() as uncached:
        uncached.setattr(evidence, 'safe_value', lambda value, **kwargs: original_safe_value(value))
        assert evidence.validate_bundle(bundle) == cached
    assert cached_calls < pattern.calls / 4

    # Call-local caching must not bless changed containers or bypass hashes.
    for mutation in ('secret', 'hash', 'fact_id', 'inventory'):
        changed = deepcopy(bundle)
        if mutation == 'secret':
            changed['sources'][0]['package']['nested'] = {'password': 'synthetic-secret'}
        elif mutation == 'hash':
            changed['sources'][0]['sha256'] = 'e' * 64
        elif mutation == 'fact_id':
            changed['facts'][0]['id'] = 'tampered'
        else:
            changed['inventories']['configuration'][0]['value'] = '/changed/path'
        checked = evidence.validate_bundle(changed)
        assert not checked['passed']
        with monkeypatch.context() as uncached:
            uncached.setattr(evidence, 'safe_value', lambda value, **kwargs: original_safe_value(value))
            assert evidence.validate_bundle(changed) == checked

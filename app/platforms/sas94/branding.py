"""Import a sourced logo at the report workstation; never fetch on SAS hosts."""
import hashlib
import json
from pathlib import Path
import re
import struct
from urllib.parse import urlsplit


def website_url(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'https://[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z][A-Za-z0-9-]*(?:/[A-Za-z0-9._~%/-]*)?', value):
        raise ValueError('Use a public HTTPS website without credentials, query or fragment.')
    return value


def customer_website(bundle, answers=None):
    from .report import Resolver
    key = 'identity.customer_website'
    answer = (answers or {}).get(key)
    if isinstance(answer, dict) and answer.get('scope_review_required'):
        answer = None
    resolver = Resolver(bundle, {key: answer} if answer else {})
    return resolver.manual_record(key, resolver.pick(key))


def prepare_branding(bundle, *, website=None, logo_manifest=None, answers=None):
    """Return an enriched copy and validated image; preserve field provenance."""
    from .evidence import _Output, _hash, _identifier, _now, _json
    from .report import _source_record
    result = {**bundle, **{key: list(bundle[key]) for key in ('facts', 'sources', 'events')}}
    if website:
        website_url(website)
        raw = _json({'identity.customer_website': website}).encode()
        source = {'id': _identifier('report-website', website), 'path': 'operator:report-website',
                  'relative_path': 'operator:report-website', 'source_group': 'operator:report-website',
                  'sha256': _hash(raw), 'hash_basis': 'canonical_operator_website_argument',
                  'parser': 'operator_context', 'status': 'parsed', 'bytes': len(raw), 'collected_at': _now()}
        if not any(s['id'] == source['id'] for s in result['sources']):
            result['sources'].append(source)
            _Output(result, source).fact('identity.customer_website', website, locator='operator-argument:customer-website',
                                          method='manual', evidence_class='operator_assertion')
    if logo_manifest is None:
        return result, None
    manifest_path = Path(logo_manifest).resolve()
    if manifest_path.stat().st_size > 65536:
        raise ValueError('Logo manifest exceeds the size limit.')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or manifest.get('schema') != 'sas94-customer-logo-v1':
        raise ValueError('Unsupported customer logo manifest.')
    site = website_url(manifest.get('website'))
    expected = customer_website(result, answers)
    if expected.get('status') == 'conflict' or not expected.get('value') or urlsplit(website_url(expected['value'])).hostname != urlsplit(site).hostname:
        raise ValueError('The logo website must match the attributed customer website; resolve absent or conflicting identities first.')
    name = manifest.get('image')
    if not isinstance(name, str) or Path(name).name != name or not name.endswith('.png'):
        raise ValueError('The logo image must be a PNG beside its manifest.')
    image_path = manifest_path.parent / name
    if image_path.is_symlink() or image_path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError('Unsafe or oversized logo image.')
    image = image_path.read_bytes()
    if len(image) < 45 or not image.startswith(b'\x89PNG\r\n\x1a\n') or image[12:16] != b'IHDR':
        raise ValueError('Invalid PNG logo.')
    width, height = struct.unpack('>II', image[16:24])
    if not 1 <= width <= 8192 or not 1 <= height <= 8192 or width * height > 16_000_000:
        raise ValueError('Logo dimensions exceed the supported bounds.')
    digest = hashlib.sha256(image).hexdigest()
    if digest != manifest.get('sha256'):
        raise ValueError('Logo image hash differs from its manifest.')
    for field in ('source_url', 'locator', 'retrieved_at', 'name', 'original_asset_sha256', 'transformation'):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            raise ValueError('Logo provenance is missing: ' + field)
    website_url(manifest['source_url'])
    source = {'id': _identifier('customer-logo', digest, manifest), 'path': str(image_path),
              'relative_path': name, 'source_group': 'customer-logo', 'sha256': digest,
              'hash_basis': 'rendered_png', 'parser': 'customer_logo_manifest', 'status': 'parsed',
              'bytes': len(image), 'collected_at': manifest['retrieved_at'],
              'origin': manifest, 'manifest_path': str(manifest_path),
              'manifest_sha256': _hash(manifest_path.read_bytes())}
    existing = next((s for s in result['sources'] if s['id'] == source['id']), None)
    if existing:
        source = existing
    else:
        result['sources'].append(source)
    fact = next((f for f in result['facts'] if f['key'] == 'customer.logo'
                 and f['source']['source_id'] == source['id'] and f['value'] == manifest['name']), None)
    if fact is None:
        fact = _Output(result, source).fact('customer.logo', manifest['name'], locator=manifest['locator'],
                                            evidence_class=('operator_assertion' if manifest.get('origin') == 'operator_assertion'
                                                            else 'official_website_asset'))
    if not fact:
        raise ValueError('The logo provenance contains an unsupported value.')
    return result, {'bytes': image, 'record': _source_record(manifest['name'], fact), 'manifest': manifest}

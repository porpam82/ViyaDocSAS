"""Acquire declared site branding before the offline report-generation step."""
import errno
import hashlib
import http.client
import io
import ipaddress
import json
import re
import socket
import ssl
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit

from lxml import etree, html
from PIL import Image

from .branding import customer_website, prepare_branding, website_url


class LogoUnavailable(ValueError):
    """Safe, bounded diagnostic for the operator."""


# Validation and bounded network failures are recoverable at the branding boundary.
_LOGO_ERRORS = (ValueError, OSError, subprocess.SubprocessError, http.client.HTTPException,
                etree.LxmlError, Image.DecompressionBombError, SyntaxError)


def _raise_if_resource_failure(exc):
    if isinstance(exc, OSError) and exc.errno in {errno.ENOSPC, errno.EDQUOT, errno.ENOMEM}:
        raise exc


def _download(url, site):
    """Pin the connection to a checked DNS answer, with normal HTTPS verification."""
    website_url(url)
    host = urlsplit(url).hostname
    if host != urlsplit(site).hostname:
        raise LogoUnavailable('Logo must be hosted on the declared official website.')
    result = subprocess.run(['getent', 'ahostsv4', host], capture_output=True, timeout=4)
    addresses = [ipaddress.ip_address(row.split()[0].decode()) for row in result.stdout.splitlines()]
    if not addresses or any(not ip.is_global or ip.is_multicast for ip in addresses):
        raise LogoUnavailable('Official website has no permitted public address.')
    connection = http.client.HTTPSConnection(host, timeout=8)
    deadline = time.monotonic() + 15
    with socket.create_connection((str(addresses[0]), 443), timeout=5) as raw:
        try:
            raw.settimeout(8)
            connection.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
            connection.request('GET', urlsplit(url).path or '/', headers={'Accept-Encoding': 'identity'})
            response = connection.getresponse()
            if response.status != 200:
                raise LogoUnavailable('Official website did not return HTTP 200.')
            data = bytearray()
            while len(data) <= 4 * 1024 * 1024:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LogoUnavailable('Official website timed out.')
                chunk = response.read1(65536)
                if not chunk:
                    return bytes(data)
                data.extend(chunk)
            raise LogoUnavailable('Official website response exceeds the size limit.')
        finally:
            connection.close()


def _site_logo(site):
    page = _download(site, site)
    inline = []
    def preserve(match):
        inline.append(match.group())
        return b'<svg data-brand-index="%d"></svg>' % (len(inline) - 1)
    document = html.fromstring(re.sub(rb'<svg\b[^>]*>.*?</svg\s*>', preserve, page, flags=re.I | re.S))
    for node in document.xpath('//svg[@data-brand-index] | //img[@src]'):
        parent = node.getparent()
        if parent is None:
            continue
        labels = ' '.join(filter(None, [node.get('alt'), node.get('id'),
            parent.get('id'), parent.get('data-title')])).strip()
        if not re.fullmatch(r'(?:[\w.-]+[ -])?logo', labels, re.I):
            continue
        if not any(parent.tag == 'header' or 'header' in parent.get('class', '').lower()
                   or parent.get('id') == 'logo' for parent in node.iterancestors()):
            continue
        locator = document.getroottree().getpath(node)
        if node.tag == 'svg':
            index = int(node.get('data-brand-index'))
            if not 0 <= index < len(inline):
                raise LogoUnavailable('Invalid inline logo reference.')
            return inline[index], site, locator
        asset = urljoin(site, node.get('src'))
        return _download(asset, site), asset, locator
    raise LogoUnavailable('No explicitly labelled logo in the official website header.')


def _png(raw):
    if raw.lstrip().startswith(b'<'):
        root = etree.fromstring(raw, etree.XMLParser(resolve_entities=False, no_network=True))
        if (root.tag != '{http://www.w3.org/2000/svg}svg' or root.getroottree().docinfo.doctype
                or any(not isinstance(n.tag, str) or etree.QName(n).localname not in
                       {'svg','g','title','desc','path','circle','ellipse','rect','polygon','polyline','line','style'}
                       for n in root.iter())
                or re.search(rb'href|url\s*\(|@|\\\\|<\?', etree.tostring(root), re.I)):
            raise LogoUnavailable('Unsupported external or active SVG content.')
        raw = subprocess.run(['rsvg-convert','--width','750','--height','400','--keep-aspect-ratio'],
            input=etree.tostring(root), capture_output=True, check=True, timeout=8).stdout
    with Image.open(io.BytesIO(raw), formats=['PNG','JPEG','WEBP']) as image:
        if image.width * image.height > 8_000_000:
            raise LogoUnavailable('Logo dimensions exceed the limit.')
        image.thumbnail((900, 600))
        png = io.BytesIO()
        image.convert('RGBA').save(png, format='PNG')
        return png.getvalue()


def publication_branding(bundle, directory, fallback=None, *, answers=None):
    """Reuse a validated site-specific snapshot; fetch only on a cache miss."""
    record = customer_website(bundle, answers)
    site = record.get('value')
    if not site or record.get('status') in {'conflict', 'not_applicable'}:
        return bundle, None
    try:
        website_url(site)
        directory = Path(directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        cache = directory / hashlib.sha256(site.encode()).hexdigest()
        manifest = cache / 'manifest.json'
        if manifest.is_file():
            return prepare_branding(bundle, logo_manifest=manifest, answers=answers)
        with TemporaryDirectory(dir=directory) as tmp:
            stage = Path(tmp) / 'asset'
            stage.mkdir(mode=0o700)
            try:
                raw, url, locator = _site_logo(site)
                png = _png(raw)
                origin = 'official_website_asset'
            except _LOGO_ERRORS as exc:
                _raise_if_resource_failure(exc)
                if not fallback:
                    raise LogoUnavailable('Automatic customer logo retrieval failed.') from exc
                raw = Path(fallback).read_bytes()
                png = _png(raw)
                url, locator, origin = site, 'operator-uploaded fallback', 'operator_assertion'
            digest = hashlib.sha256(png).hexdigest()
            (stage/'logo.png').write_bytes(png)
            (stage/'manifest.json').write_text(json.dumps({'schema':'sas94-customer-logo-v1',
                'website':site, 'source_url':url, 'name':'Customer logo', 'locator':locator,
                'image':'logo.png', 'sha256':digest, 'original_asset_sha256':hashlib.sha256(raw).hexdigest(),
                'retrieved_at':datetime.now(timezone.utc).isoformat(), 'origin':origin,
                'transformation':'Bounded rasterization and PNG encoding'}))
            try:
                stage.rename(cache)
            except OSError:
                if not manifest.is_file():
                    raise
        return prepare_branding(bundle, logo_manifest=manifest, answers=answers)
    except _LOGO_ERRORS as exc:
        _raise_if_resource_failure(exc)
        raise LogoUnavailable('Customer logo acquisition or validation failed. Check the official site or supply a fallback image.') from exc

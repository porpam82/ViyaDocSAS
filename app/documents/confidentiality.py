"""Confidentiality boundary for newly generated DOCX packages, never originals.

The renderer should project source data before it creates text and provenance.
This final pass covers every XML part and relationship, including less visible
content. Unrecognized binary attachments are not permitted in a report.
"""
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from functools import lru_cache
from io import BytesIO
import hashlib
import struct
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

from lxml import etree
from PIL import Image, UnidentifiedImageError

from ..redaction import REDACTED, redact, is_secret_key

POLICY_VERSION = 'vds-confidentiality-v1'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_FORBIDDEN_PART = re.compile(r'(?i)(?:^customXml/|(?:^|/)(?:embeddings|activeX)/|vbaProject|comments(?:Extended|Extensible|Ids)?\.|people\.xml|(?:^|/)afchunk)')
_FORBIDDEN_REL = {'oleobject', 'package', 'afchunk', 'attachedtemplate', 'customxml', 'customxmlprops', 'comments', 'commentsextended', 'commentsextensible', 'commentsids', 'people', 'vbaproject', 'control', 'activexcontrolbinary'}
_FORBIDDEN_NODES = {'OLEObject', 'object', 'altChunk', 'control', 'commentRangeStart', 'commentRangeEnd', 'commentReference', 'del', 'moveFrom', 'delText', 'delInstrText', 'script', 'foreignObject'}


def evidence_record(source, index=0):
    """Allowlisted source identity, digest and time; no raw path or payload."""
    source = source if isinstance(source, Mapping) else {}
    digest = str(source.get('sha256', source.get('hash', '')))
    digest = digest.lower() if re.fullmatch(r'[a-fA-F0-9]{64}', digest) else ''
    ident = source.get('source_id', source.get('id'))
    ident = str(ident)[:120] if ident else ('sha256:' + digest if digest else f'source-{index + 1}')
    when = str(source.get('collected_at', source.get('date', '')))
    # Dates supplied by evidence can be absent. Never use generation time as a
    # fabricated collection timestamp or expose arbitrary text in this field.
    if when and not re.fullmatch(r'\d{4}-\d\d-\d\d(?:[T ][0-9:.+Z-]+)?', when):
        when = ''
    return {'source_id': redact(ident), 'sha256': digest or None,
            'collected_at': when or None, 'policy': POLICY_VERSION}


def _root(data, name):
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('Unsafe XML declaration in generated document: ' + name)
    try:
        return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    except etree.XMLSyntaxError as exc:
        raise ValueError('Malformed XML in generated document: ' + name) from exc


def _safe_external(target):
    try:
        parsed = urlsplit(target)
        return parsed.scheme.lower() in {'http', 'https', 'mailto'} and not parsed.username and not parsed.password and redact(target) == target
    except ValueError:
        return False


def _project_xml(root, name, removed_parts):
    changed = False
    removed_ids = set()
    if name.endswith('.rels'):
        for node in list(root):
            typ = node.get('Type', '').rsplit('/', 1)[-1].lower()
            target = node.get('Target', '')
            external = node.get('TargetMode', '').lower() == 'external'
            if typ in _FORBIDDEN_REL or _FORBIDDEN_PART.search(target.lstrip('/')) or (external and (typ != 'hyperlink' or not _safe_external(target))):
                removed_ids.add(node.get('Id', ''))
                root.remove(node)
                changed = True
    if name == '[Content_Types].xml':
        for node in list(root):
            part = node.get('PartName', '').lstrip('/')
            content_type = node.get('ContentType', '').lower()
            if part in removed_parts or any(term in content_type for term in ('oleobject', 'activex', 'vba', 'macroenabled', 'ms-package')):
                root.remove(node)
                changed = True
    for node in list(root.iter()):
        if not isinstance(node.tag, str):
            if node.getparent() is not None:
                node.getparent().remove(node)
                changed = True
            continue
        local = etree.QName(node).localname
        hidden = node.tag == W + 'r' and node.find(W + 'rPr/' + W + 'vanish') is not None
        if local in _FORBIDDEN_NODES or hidden:
            if node.getparent() is not None:
                node.getparent().remove(node)
                changed = True
            continue
        if name == 'docProps/core.xml' and local in {'revision', 'lastPrinted'}:
            # Word interprets these optional properties as a revision number
            # and timestamp. Omitting them avoids publishing empty typed values.
            root.remove(node)
            changed = True
            continue
        if name.startswith('docProps/') and local in {'creator', 'lastModifiedBy'}:
            if node.text:
                node.text = ''
                changed = True
        # Credentials may be split over several Word runs or SVG spans.
        if node.tag == W + 'p' or (local == 'text' and 'svg' in (etree.QName(node).namespace or '')):
            leaves = [x for x in node.iter() if x.tag in {W + 't', W + 'instrText'} or (isinstance(x.tag, str) and etree.QName(x).localname in {'text', 'tspan'} and x.text)]
            if node.tag == W + 'p':
                leaves = [x for x in leaves if next((p for p in x.iterancestors() if p.tag == W + 'p'), None) is node]
            combined = ''.join('\n' if x.tag == W + 'br' else (x.text or '') for x in node.iter() if x in leaves or x.tag == W + 'br')
            safe = redact(combined)
            if safe != combined and leaves:
                leaves[0].text = safe
                for leaf in leaves[1:]:
                    leaf.text = ''
                changed = True
        # XML configuration-like property/value pairs are not Word markup but
        # may occur in SVG metadata or document properties.
        key = re.sub(r'[^a-z0-9]', '', (node.get('name', '') or local).lower())
        secret_key = is_secret_key(key)
        if secret_key and name.startswith('docProps/') and local == 'property':
            # Typed property values are descendants (vt:lpwstr, vt:blob, etc.).
            # Dropping the sensitive property avoids invalid typed replacement
            # values and covers nested/opaque payloads in its entirety.
            if node.getparent() is not None:
                node.getparent().remove(node)
                changed = True
            continue
        if secret_key:
            for child in node.iterdescendants():
                if child.text and child.text.strip():
                    child.text = REDACTED
                    changed = True
        for attr, value in list(node.attrib.items()):
            attr_name = etree.QName(attr).localname.lower()
            if name.endswith('.svg') and (attr_name.startswith('on') or (attr_name == 'href' and not value.startswith('#'))):
                del node.attrib[attr]
                changed = True
                continue
            safe = REDACTED if secret_key and etree.QName(attr).localname in {'value', 'val', 'content'} else redact(value)
            if safe != value:
                node.set(attr, safe)
                changed = True
        if node.text:
            safe = REDACTED if secret_key and not list(node) else redact(node.text)
            if safe != node.text:
                node.text = safe
                changed = True
        if node.tail:
            safe = redact(node.tail)
            if safe != node.tail:
                node.tail = safe
                changed = True
    return changed, removed_ids


@lru_cache(maxsize=1)
def _trusted_artwork():
    """Only byte-identical artwork from the shipped controlled templates."""
    from ..config import ROOT
    hashes = set()
    for template in (ROOT/'report-templates').glob('*/*.docx'):
        with ZipFile(template) as archive:
            hashes.update(hashlib.sha256(archive.read(name)).digest() for name in archive.namelist()
                          if name.startswith(('word/media/', 'docProps/thumbnail.')))
    # Controlled missing-customer-logo artwork is substituted by the native
    # cover renderer and later recognized by byte identity. It contains no
    # customer input; trust this exact shipped resource, never a filename.
    placeholder = ROOT/'app/platforms/sas94/assets/customer-logo-missing-en.png'
    hashes.add(hashlib.sha256(placeholder.read_bytes()).digest())
    return hashes


def _media(data, name):
    if hashlib.sha256(data).digest() in _trusted_artwork():
        return data
    # Names/extensions are not a binary allowlist. Decode actual raster data;
    # opaque vector/container formats are accepted only as trusted artwork.
    try:
        with Image.open(BytesIO(data)) as check:
            if check.format not in {'PNG', 'JPEG', 'GIF', 'TIFF', 'ICO'} or check.width*check.height > 20000000:
                raise ValueError('Unsupported or oversized generated artwork: ' + name)
            check.verify()
        with Image.open(BytesIO(data)) as picture:
            picture.load()
            if getattr(picture, 'n_frames', 1) != 1:
                raise ValueError('Animated/multipage artwork is not supported in reports: ' + name)
            info = picture.info
            safe_keys = {'jfif', 'jfif_version', 'jfif_unit', 'jfif_density', 'dpi', 'gamma', 'srgb', 'transparency', 'version', 'background'}
            rewrite = bool(set(info) - safe_keys)
            if picture.format == 'PNG':
                offset = 8
                allowed = {b'IHDR',b'PLTE',b'IDAT',b'IEND',b'tRNS',b'gAMA',b'cHRM',b'sRGB',b'pHYs'}
                while offset + 12 <= len(data):
                    size = struct.unpack('>I', data[offset:offset+4])[0]
                    kind = data[offset+4:offset+8]
                    if kind not in allowed:
                        rewrite = True
                    offset += size + 12
                    if kind == b'IEND':
                        break
                rewrite |= offset != len(data)
                # Re-encoding also removes opaque data concealed after the
                # compressed pixel stream inside an otherwise valid IDAT.
                # Our generated Pillow panels already use this encoding.
                canonical = BytesIO()
                picture.save(canonical, format='PNG')
                return canonical.getvalue()
            elif picture.format == 'JPEG':
                rewrite |= not data.endswith(b'\xff\xd9')
                for marker, payload in getattr(picture, 'applist', []):
                    jfif = marker == 'APP0' and payload.startswith(b'JFIF\x00') and len(payload) == 14 and payload[-2:] == b'\x00\x00'
                    adobe = marker == 'APP14' and payload.startswith(b'Adobe') and len(payload) == 12
                    if not (jfif or adobe):
                        rewrite = True
            else:
                # Generated charts use PNG. Other unknown artwork would need
                # format-specific opaque metadata checks, so fail closed.
                raise ValueError('Use a controlled PNG/JPEG derivative for artwork: ' + name)
            if not rewrite:
                return data
            output = BytesIO()
            picture.save(output, format=picture.format)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError('Invalid raster artwork in generated document: ' + name) from exc


def sanitize_docx(parts, *, source_records=()):
    """Mutate a generated package dict and return its external policy audit."""
    removed = [name for name in parts if _FORBIDDEN_PART.search(name)]
    for name in removed:
        del parts[name]
    modified = []
    ids_by_owner = {}
    for name, data in list(parts.items()):
        if not name.endswith(('.xml', '.rels', '.svg')):
            # A DOCX has XML and rendered raster artwork. Arbitrary non-XML
            # payloads outside these known containers are not deliverable.
            if not (name.startswith(('word/media/', 'docProps/thumbnail.')) and name.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.emf', '.wmf', '.tiff', '.tif', '.ico'))):
                raise ValueError('Unrecognized binary part in generated document: ' + name)
            safe_media = _media(data, name)
            if safe_media != data:
                parts[name] = safe_media
                modified.append(name)
            continue
        root = _root(data, name)
        changed, removed_ids = _project_xml(root, name, set(removed))
        if name.endswith('.rels') and removed_ids:
            owner = name.replace('/_rels/', '/').removesuffix('.rels')
            ids_by_owner[owner] = removed_ids
        if changed:
            parts[name] = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            modified.append(name)
    # Keep visible labels for removed unsafe hyperlinks but drop their targets.
    for owner, ids in ids_by_owner.items():
        if owner not in parts:
            continue
        root = _root(parts[owner], owner)
        changed = False
        for node in root.iter():
            for attr in (R + 'id', R + 'embed', R + 'link'):
                if node.get(attr) in ids:
                    del node.attrib[attr]
                    changed = True
        if changed:
            parts[owner] = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            modified.append(owner)
    return {'policy': POLICY_VERSION, 'generated_at': datetime.now(timezone.utc).isoformat(),
            'originals_embedded': False, 'removed_parts': sorted(removed),
            'sanitized_parts': sorted(set(modified)),
            'sources': [evidence_record(s, i) for i, s in enumerate(source_records)]}


def validate_docx_confidentiality(path_or_contents):
    """Reject a package that still needs a confidentiality transformation."""
    if isinstance(path_or_contents, Mapping):
        parts = dict(path_or_contents)
    else:
        with ZipFile(Path(path_or_contents)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError('Duplicate document package parts.')
            if archive.comment or any(info.comment or info.extra for info in archive.infolist()):
                raise ValueError('Unprojected ZIP metadata in generated document.')
            parts = {name: archive.read(name) for name in names}
    original = dict(parts)
    audit = sanitize_docx(parts)
    if parts != original:
        raise ValueError('Generated document failed confidentiality policy; unsafe or unprojected content remains.')
    return {'passed': True, 'policy': POLICY_VERSION, 'originals_embedded': False,
            'checked_parts': len(parts), 'checked_xml_parts': sum(n.endswith(('.xml', '.rels', '.svg')) for n in parts)}

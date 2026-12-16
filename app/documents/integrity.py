"""Deterministic, non-repairing OPC/Word integrity and atomic publication.

This lightweight gate covers the package invariants and the settings sequence
used by our generators. It is not a complete OOXML schema validator. The release
suite additionally validates generated packages with Microsoft's Open XML SDK;
neither .NET nor an Office application is required by the product runtime.
"""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import os
from pathlib import Path, PurePosixPath
import posixpath
import tempfile
from urllib.parse import unquote
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from lxml import etree

DCTERMS = '{http://purl.org/dc/terms/}'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
PKG = '{http://schemas.openxmlformats.org/package/2006/relationships}'
CT = '{http://schemas.openxmlformats.org/package/2006/content-types}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
SL = '{http://schemas.openxmlformats.org/schemaLibrary/2006/main}'
W14 = '{http://schemas.microsoft.com/office/word/2010/wordml}'
W15 = '{http://schemas.microsoft.com/office/word/2012/wordml}'

# CT_Settings sequence, ECMA-376 / ISO 29500. Checked against the Microsoft
# Open-XML-SDK v3.5.1 Settings particle at commit
# 3139fdfd27414548a41555f7848d5728f6e71a42, data/schemas/
# schemas_openxmlformats_org_wordprocessingml_2006_main.json.
_SETTINGS_W = '''writeProtection view zoom removePersonalInformation removeDateAndTime
doNotDisplayPageBoundaries displayBackgroundShape printPostScriptOverText
printFractionalCharacterWidth printFormsData embedTrueTypeFonts embedSystemFonts
saveSubsetFonts saveFormsData mirrorMargins alignBordersAndEdges
bordersDoNotSurroundHeader bordersDoNotSurroundFooter gutterAtTop hideSpellingErrors
hideGrammaticalErrors activeWritingStyle proofState formsDesign attachedTemplate
linkStyles stylePaneFormatFilter stylePaneSortMethod documentType mailMerge
revisionView trackRevisions doNotTrackMoves doNotTrackFormatting documentProtection
autoFormatOverride styleLockTheme styleLockQFSet defaultTabStop autoHyphenation
consecutiveHyphenLimit hyphenationZone doNotHyphenateCaps showEnvelope summaryLength
clickAndTypeStyle defaultTableStyle evenAndOddHeaders bookFoldRevPrinting
bookFoldPrinting bookFoldPrintingSheets drawingGridHorizontalSpacing
drawingGridVerticalSpacing displayHorizontalDrawingGridEvery
displayVerticalDrawingGridEvery doNotUseMarginsForDrawingGridOrigin
drawingGridHorizontalOrigin drawingGridVerticalOrigin doNotShadeFormData
noPunctuationKerning characterSpacingControl printTwoOnOne strictFirstAndLastChars
noLineBreaksAfter noLineBreaksBefore savePreviewPicture doNotValidateAgainstSchema
saveInvalidXml ignoreMixedContent alwaysShowPlaceholderText doNotDemarcateInvalidXml
saveXmlDataOnly useXSLTWhenSaving saveThroughXslt showXMLTags alwaysMergeEmptyNamespace
updateFields hdrShapeDefaults footnotePr endnotePr compat docVars rsids'''.split()
SETTINGS_ORDER = tuple([W + name for name in _SETTINGS_W] + [M + 'mathPr'] +
    [W + name for name in '''uiCompat97To2003 attachedSchema themeFontLang
    clrSchemeMapping doNotIncludeSubdocsInStats doNotAutoCompressPictures
    forceUpgrade captions readModeInkLockDown'''.split()] + [SL + 'schemaLibrary'] +
    [W + name for name in ('shapeDefaults', 'decimalSymbol', 'listSeparator')] +
    [W14 + name for name in ('docId', 'discardImageEditingData', 'defaultImageDpi', 'conflictMode')] +
    [W15 + name for name in ('chartTrackingRefBased', 'docId')])
_SETTINGS_RANK = {name: index for index, name in enumerate(SETTINGS_ORDER)}
_SETTINGS_REPEATABLE = {W + 'activeWritingStyle', W + 'attachedSchema'}


class DocxIntegrityError(ValueError):
    def __init__(self, findings):
        self.findings = tuple(findings)
        self.codes = tuple(sorted({item['code'] for item in findings}))
        self.report = {'schema': 'docx-integrity-v1', 'status': 'blocked',
                       'publication_status': 'blocked', 'download_allowed': False,
                       'findings': [{'severity': 'critical', **item} for item in findings]}
        super().__init__('DOCX integrity validation failed: ' + ', '.join(self.codes))


def core_timestamp(value):
    """Use UTC whole seconds for Word properties only. Keep the report clock intact."""
    instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if instant.tzinfo is None:
        raise ValueError('Core timestamps require an explicit time zone.')
    return instant.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def valid_core_timestamps(core):
    """Check the final core properties without repairing the saved metadata."""
    for field in ('created', 'modified'):
        nodes = core.findall(DCTERMS + field)
        if len(nodes) != 1 or not nodes[0].text:
            return False
        try:
            if core_timestamp(nodes[0].text) != nodes[0].text:
                return False
        except (ValueError, OverflowError):
            return False
    return True


def settings_issues(settings):
    """Check known settings in schema order without rewriting any source XML."""
    issues, seen, previous = [], Counter(), -1
    if settings.tag != W + 'settings':
        return ['DOCX_SETTINGS_ROOT_INVALID']
    for child in settings:
        rank = _SETTINGS_RANK.get(child.tag)
        if rank is None:
            # Later Office extensions are handled by the SDK release validator.
            if isinstance(child.tag, str) and child.tag.startswith(W):
                issues.append('DOCX_SETTINGS_ELEMENT_INVALID')
            continue
        seen[child.tag] += 1
        if rank < previous:
            issues.append('DOCX_SETTINGS_ORDER_INVALID')
        if seen[child.tag] > 1 and child.tag not in _SETTINGS_REPEATABLE:
            issues.append('DOCX_SETTINGS_DUPLICATE_PROPERTY')
        previous = max(rank, previous)
    return sorted(set(issues))


def set_update_fields(settings, enabled):
    """Construct updateFields in its schema slot, including inherited elements.

    Do not reorder unrelated properties or conceal duplicate settings. This is
    called while building the document, never as a repair of a finished report.
    """
    updates = settings.findall(W + 'updateFields')
    if len(updates) > 1:
        raise DocxIntegrityError([{'code': 'DOCX_SETTINGS_DUPLICATE_PROPERTY'}])
    update = updates[0] if updates else etree.Element(W + 'updateFields')
    if updates:
        settings.remove(update)
    update.set(W + 'val', 'true' if enabled else 'false')
    rank = _SETTINGS_RANK[update.tag]
    boundary = next((index for index, node in enumerate(settings)
                     if _SETTINGS_RANK.get(node.tag, -1) > rank), len(settings))
    settings.insert(boundary, update)
    return update


def _xml(data):
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('Unsafe XML declaration')
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))


def validate_docx_integrity(source, *, raise_on_error=True, require_core_timestamps=False):
    """Inspect the exact bytes or a construction part map; emit safe rule codes."""
    findings, parts, roots, digest = [], {}, {}, None
    def finding(code, **location):
        item = {'code': code, **location}
        if item not in findings:
            findings.append(item)
    try:
        if isinstance(source, dict):
            parts = source
        else:
            raw = source if isinstance(source, bytes) else Path(source).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            with ZipFile(BytesIO(raw)) as archive:
                names = archive.namelist()
                if len(names) != len(set(names)):
                    finding('DOCX_DUPLICATE_PART')
                if archive.testzip():
                    finding('DOCX_CRC_FAILURE')
                parts = {name: archive.read(name) for name in names}
        if not {'[Content_Types].xml', '_rels/.rels', 'word/document.xml'} <= parts.keys():
            finding('DOCX_REQUIRED_PART_MISSING')
        for name, data in parts.items():
            decoded = unquote(name)
            if (name.startswith('/') or '\\' in decoded or '..' in PurePosixPath(decoded).parts
                    or posixpath.normpath(decoded) != decoded):
                finding('DOCX_INVALID_PART_PATH')
            if name.endswith(('.xml', '.rels', '.svg')):
                roots[name] = _xml(data)
    except (OSError, ValueError, BadZipFile, etree.XMLSyntaxError, KeyError):
        finding('DOCX_INVALID_PACKAGE')

    if require_core_timestamps:
        core = roots.get('docProps/core.xml')
        if core is None or not valid_core_timestamps(core):
            finding('DOCX_CORE_TIMESTAMP_INVALID', part='docProps/core.xml')

    types = roots.get('[Content_Types].xml')
    if types is not None:
        defaults, overrides = {}, {}
        if types.tag != CT + 'Types':
            finding('DOCX_CONTENT_TYPES_INVALID')
        for item in types:
            if item.tag == CT + 'Default':
                key, table = item.get('Extension'), defaults
            elif item.tag == CT + 'Override':
                key, table = item.get('PartName'), overrides
                if not key or not key.startswith('/') or unquote(key[1:]) not in parts:
                    finding('DOCX_CONTENT_TYPE_TARGET_MISSING')
            else:
                finding('DOCX_CONTENT_TYPES_INVALID')
                continue
            if not key or key in table or not item.get('ContentType'):
                finding('DOCX_CONTENT_TYPES_INVALID')
            table[key] = item.get('ContentType')
        for name in parts:
            if name != '[Content_Types].xml' and '/' + name not in overrides and name.rsplit('.', 1)[-1] not in defaults:
                finding('DOCX_CONTENT_TYPE_MISSING', part=name)
        main_type = overrides.get('/word/document.xml', defaults.get('xml'))
        if main_type != 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml':
            finding('DOCX_MAIN_CONTENT_TYPE_INVALID')

    relation_maps = {}
    for name, root in roots.items():
        if not name.endswith('.rels'):
            continue
        owner = '' if name == '_rels/.rels' else name.replace('/_rels/', '/').removesuffix('.rels')
        if root.tag != PKG + 'Relationships' or (owner and owner not in parts):
            finding('DOCX_RELATIONSHIPS_INVALID', part=name)
        relations = {}
        for item in root:
            ident = item.get('Id')
            if item.tag != PKG + 'Relationship' or not ident or not item.get('Type') or not item.get('Target'):
                finding('DOCX_RELATIONSHIPS_INVALID', part=name)
            if ident in relations:
                finding('DOCX_DUPLICATE_RELATIONSHIP', part=name)
            relations[ident] = item
            if item.get('TargetMode') == 'External':
                continue
            if item.get('TargetMode') not in {None, 'Internal'}:
                finding('DOCX_RELATIONSHIPS_INVALID', part=name)
            target = unquote(item.get('Target', '').split('#', 1)[0])
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(owner), target)) if not target.startswith('/') else target[1:]
            if resolved not in parts:
                finding('DOCX_BROKEN_RELATIONSHIP', part=name)
        relation_maps[owner] = relations
    main = [item for item in relation_maps.get('', {}).values() if item.get('Type') == R[1:-1] + '/officeDocument']
    if len(main) != 1 or main[0].get('TargetMode') == 'External' or main[0].get('Target', '').lstrip('/') != 'word/document.xml':
        finding('DOCX_MAIN_RELATIONSHIP_INVALID')
    for name, root in roots.items():
        relations = relation_maps.get(name, {})
        for element in root.iter():
            # These row properties use CT_OnOffOnly, whose ST_OnOffOnly enum
            # admits on/off (or omitted val), not the CT_OnOff true/false/1/0
            # spellings used by e.g. updateFields. SDK regression confirmed.
            if (element.tag in {W+'cantSplit',W+'tblHeader'}
                    and element.get(W+'val') not in {None,'on','off'}):
                finding('DOCX_ROW_FLAG_VALUE_INVALID',part=name,
                        element=etree.QName(element).localname,attribute='val')
            if element.tag in {W+'tblBorders',W+'tblCellMar'}:
                sequence=['top','left','start','bottom','right','end']
                if element.tag==W+'tblBorders':sequence+=['insideH','insideV']
                ranks={W+child:index for index,child in enumerate(sequence)}
                selected=[ranks[child.tag] for child in element if child.tag in ranks]
                # Unknown/MC extensions are left to SDK validation; do not
                # reinterpret them as ordinary WordprocessingML children.
                if selected!=sorted(set(selected)):
                    finding('DOCX_TABLE_PROPERTY_ORDER_INVALID',part=name,
                            element=etree.QName(element).localname)
            for attribute in ('id', 'embed', 'link'):
                value = element.get(R + attribute)
                if value and value not in relations:
                    finding('DOCX_UNBOUND_RELATIONSHIP', part=name)
        if root.tag == W + 'settings' or name == 'word/settings.xml':
            for code in settings_issues(root):
                finding(code, part=name)
    document = roots.get('word/document.xml')
    if document is not None:
        body = document.find(W + 'body')
        if document.tag != W + 'document' or body is None:
            finding('DOCX_DOCUMENT_BODY_MISSING')
        elif len(body.findall(W + 'sectPr')) > 1 or any(child.tag == W + 'sectPr' for child in list(body)[:-1]):
            finding('DOCX_SECTION_PROPERTIES_INVALID', part='word/document.xml')
    report = {'schema': 'docx-integrity-v1', 'passed': not findings,
              'document_sha256': digest, 'findings': findings,
              'native_microsoft_word_tested': False,
              'scope': 'OPC relationships/content types, safe XML, settings sequence, row flag values, table border/margin order and body structure; SDK release validation is additional.'}
    if findings and raise_on_error:
        raise DocxIntegrityError(findings)
    return report


@contextmanager
def staged_docx(parts, target, *, overwrite=False, require_core_timestamps=False):
    """Publish a complete validated file only after all caller checks succeed.

    Exclusive hard-link publication prevents concurrent jobs from replacing a
    report version. Legacy overwrite callers atomically replace only on success.
    The temporary file is private and is removed on failure or interruption.
    """
    validate_docx_integrity(parts)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite and target.exists():
        raise FileExistsError(target)
    descriptor, name = tempfile.mkstemp(prefix='.' + target.name + '-', suffix='.pending', dir=target.parent)
    staged = Path(name)
    try:
        with os.fdopen(descriptor, 'w+b') as stream:
            with ZipFile(stream, 'w', ZIP_DEFLATED) as archive:
                for part, data in parts.items():
                    archive.writestr(part, data)
            stream.flush()
            os.fsync(stream.fileno())
        digest = validate_docx_integrity(staged)['document_sha256']
        yield staged
        # Detect accidental mutations performed by a caller's final validation.
        final = validate_docx_integrity(staged, require_core_timestamps=require_core_timestamps)
        if final['document_sha256'] != digest:
            raise DocxIntegrityError([{'code': 'DOCX_CHANGED_DURING_VALIDATION'}])
        if overwrite:
            os.replace(staged, target)
        else:
            os.link(staged, target)
        directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        staged.unlink(missing_ok=True)


def write_docx(parts, target, *, overwrite=False):
    with staged_docx(parts, target, overwrite=overwrite):
        pass

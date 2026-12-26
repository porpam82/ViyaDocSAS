"""Deterministic publication gate for the actual SAS 9.4 Word package.

This checks document values, not Collector diagnostics, and never repairs the
document or supplies missing facts. Findings contain rule codes and coordinates;
source values and exception text are deliberately excluded from error messages.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from functools import lru_cache
import hashlib
from io import BytesIO
from pathlib import Path, PurePosixPath
import posixpath
import re
from zipfile import BadZipFile, ZipFile

from lxml import etree

from ...documents.text_ranges import text_of
from .template import DEFAULT_TEMPLATE, load_contract

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS = {'w': W, 'r': R}
MISSING = 'To be confirmed'
HEADERS = {
    ('SAS Product Bundle', 'Installation Folder'): 'installation_folders',
    ('SAS Product', 'Configuration files/folder'): 'configuration_files',
    ('SAS Product', 'Repository Location'): 'repositories',
    ('SAS Product', 'Log File Location'): 'logs',
}
PATH_FIELDS = {
    'installation_folders': 'servers[].installation_folders.item.installation_folder',
    'configuration_files': 'servers[].configuration_files.item.path',
    'repositories': 'servers[].repositories.item.path',
    'logs': 'servers[].logs.item.path',
}
_DIAGNOSTIC = re.compile(
    r'(?i)(?:runtime (?:not verified|unverified)|active logging not verified|'
    r'configured appender|ARM instrumentation|collection diagnostics?|parser diagnostics?|'
    r'absolute destination unverified|relative policy value|observed files only|'
    r'(?:^|[;\s])(?:AppName|GetTimes|LogName|WSLogAppender)\s*=|;\s*configuration\s*:)')
_MAX_FINDINGS = 200


class DocumentValidationError(ValueError):
    """A safe, machine-readable rejection for CLI and web publication."""

    def __init__(self, report):
        self.report = report
        self.findings = tuple(report.get('findings', ()))
        self.codes = tuple(sorted({item['code'] for item in self.findings
                                   if item.get('severity') == 'critical'}))
        super().__init__('Report publication validation failed: ' + ', '.join(self.codes))


def _xml(data):
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('Unsafe XML declaration')
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))


@lru_cache(maxsize=1)
def _chapter_labels():
    contract = load_contract()
    with ZipFile(DEFAULT_TEMPLATE) as archive:
        nodes = list(_xml(archive.read('word/document.xml')).find('w:body', NS))
    original = {item['original_index']: nodes[i] for i, item in enumerate(contract['body_map'])
                if item.get('original_index') is not None}
    return tuple((chapter['original_start'], text_of(original[chapter['original_start']]).strip())
                 for chapter in contract['chapters'] if chapter['original_start'])


def _yellow_mask(node):
    """Text-position marking, including accidental yellow cell shading."""
    marked, black = [], []
    for leaf in node.findall('.//w:t', NS):
        run = next((parent for parent in leaf.iterancestors() if parent.tag == '{'+W+'}r'), None)
        colour = run.find('w:rPr/w:color', NS) if run is not None else None
        yellow = False
        for parent in (run, *leaf.iterancestors()):
            if parent is None:
                continue
            for child in parent:
                if child.tag not in {'{'+W+'}rPr', '{'+W+'}pPr', '{'+W+'}tcPr'}:
                    continue
                highlight = child.find('w:highlight', NS)
                shade = child.find('w:shd', NS)
                yellow |= ((highlight is not None and highlight.get('{'+W+'}val') == 'yellow')
                           or (shade is not None and shade.get('{'+W+'}fill', '').upper() in {'FFFF00', 'YELLOW'}))
        size = len(leaf.text or '')
        marked.extend([yellow] * size)
        black.extend([colour is None or colour.get('{'+W+'}val', '').lower() in {'000000', 'auto'}] * size)
    return marked, black


def _record_text(record):
    value = record.get('rendered', record.get('display_value', record.get('value')))
    return str(MISSING if value is None else value).replace('\n', '')


def _variant(record):
    # Platform target codes alone do not establish different installed variants.
    rows = record.get('supporting_product_records') or []
    variants = {(r.get('product_id'), r.get('version'), r.get('installation_variant')) for r in rows}
    return next(iter(variants)) if len(variants) == 1 else None


def _location_valid(family, text):
    if _DIAGNOSTIC.search(text):
        return False
    if family == 'installation_folders':
        from .product_folders import normalized_installation_path
        return normalized_installation_path(text) is not None
    if family == 'configuration_files':
        from .key_configuration import absolute
        return absolute(text)
    if family == 'repositories':
        from .product_repositories import repository_path
        return repository_path(text)
    from .log_locations import report_location
    return report_location(text)


def validate_cover_products(document_root, source_bundle, *, raise_on_error=True):
    """Check the actual cover against the applicable environment inventory.

    This deliberately derives the expected names from source rows, independently
    of CoverData, page mappings and emitted field provenance. A renderer cannot
    make a truncated cover pass by emitting an equally truncated mapping. Only
    the paragraphs before the first body table belong to this check; occurrences
    in the licence chapter cannot compensate for an omitted cover product.
    """
    from .cover import COVER_END, PRODUCT_START, PRODUCT_END
    from .licensing import supplied_products, LicenseData, cover_license_groups
    from .report import ACCEPTED, Resolver

    expected = {}
    supplied = False
    unresolved = False
    resolver = Resolver(source_bundle or {}, {})
    # Use the same environment-scoped commercial selection as CoverData.  The
    # validator still derives its expected names independently from the Word
    # bytes, while avoiding a different licence scope from the generator.
    licence_model = LicenseData(resolver)
    cover_groups, _selection = cover_license_groups(licence_model)
    for row in supplied_products(resolver, model=licence_model, groups=cover_groups):
        supplied = True
        name = ' '.join(row['name'].split()) if isinstance(row.get('name'), str) else ''
        if row.get('status', 'confirmed') not in ACCEPTED or not name:
            unresolved = True
            continue
        expected.setdefault(name.casefold(), name)

    if not supplied and (source_bundle or {}).get('inventories', {}).get('licensed_products'):
        supplied = unresolved = True
    findings = []
    actual = []
    if supplied:
        body = document_root.find('w:body', NS)
        nodes = list(body) if body is not None else []
        boundary = next((i for i, node in enumerate(nodes) if node.tag == '{'+W+'}tbl'), None)
        if (boundary is None or boundary < COVER_END
                or any(node.tag != '{'+W+'}p' for node in nodes[:boundary])):
            findings.append({'code': 'COVER_PRODUCT_STRUCTURE_INVALID', 'severity': 'critical'})
        else:
            product_end = PRODUCT_END + boundary - COVER_END
            paragraphs = [node for node in nodes[PRODUCT_START:product_end] if text_of(node).strip()]
            actual = [text_of(node) for node in paragraphs]
            expected_display = list(expected.values()) + ([MISSING] if unresolved else [])
            if product_end - PRODUCT_START != max(PRODUCT_END - PRODUCT_START, len(expected_display)):
                findings.append({'code': 'COVER_PRODUCT_STRUCTURE_INVALID', 'severity': 'critical'})
            counts = Counter(' '.join(name.split()).casefold() for name in actual)
            if any(count > 1 for count in counts.values()):
                findings.append({'code': 'COVER_PRODUCT_DUPLICATE', 'severity': 'critical'})
            if actual != expected_display:
                findings.append({'code': 'COVER_LICENCE_PRODUCTS_MISMATCH', 'severity': 'critical'})
            else:
                for index, paragraph in enumerate(paragraphs):
                    marked, black = _yellow_mask(paragraph)
                    missing = unresolved and index == len(expected)
                    if (any(mark != missing for mark in marked)
                            or any(mark and not colour for mark, colour in zip(marked, black))):
                        findings.append({'code': 'COVER_PRODUCT_HIGHLIGHT_MISMATCH', 'severity': 'critical'})
                        break

    report = {'schema': 'sas94-cover-products-validation-v1',
              'status': 'blocked' if findings else 'passed',
              'checked': supplied, 'expected_products': len(expected),
              'actual_products': len(actual) - int(unresolved and actual[-1:] == [MISSING]),
              'unresolved_product_names': unresolved, 'findings': findings,
              'download_allowed': not findings}
    if findings and raise_on_error:
        raise DocumentValidationError(report)
    return report


def validate_document(document, *, fields=None, expected_hosts=None, identity=None,
                      architecture_mapping=None, sections=(), source_bundle=None,
                      raise_on_error=True):
    """Inspect final bytes; return an audit or raise a safe publication error.

    Source records are the generator's final field provenance, not input answers.
    Without them a standalone syntax/structure review remains a draft. Existing
    identity and architecture mechanisms keep their original-evidence contracts.
    """
    findings, total_findings = [], 0

    def finding(code, severity='critical', **coordinates):
        nonlocal total_findings
        total_findings += 1
        if len(findings) < _MAX_FINDINGS:
            findings.append({'code': code, 'severity': severity, **coordinates})

    path = Path(document)
    digest = None
    parts, roots = {}, {}
    try:
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        with ZipFile(BytesIO(raw)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                finding('DOCX_DUPLICATE_PART')
            if archive.testzip() is not None:
                finding('DOCX_CRC_FAILURE')
            if any(name.startswith('/') or '..' in PurePosixPath(name).parts or '\\' in name for name in names):
                finding('DOCX_INVALID_PART_PATH')
            parts = {name: archive.read(name) for name in names}
        required = {'[Content_Types].xml', '_rels/.rels', 'word/document.xml',
                    'word/styles.xml', 'word/numbering.xml', 'word/settings.xml', 'docProps/core.xml'}
        if not required <= parts.keys():
            finding('DOCX_REQUIRED_PART_MISSING')
        for name, data in parts.items():
            if name.endswith(('.xml', '.rels', '.svg')):
                roots[name] = _xml(data)
    except (OSError, ValueError, BadZipFile, etree.XMLSyntaxError, KeyError):
        finding('DOCX_INVALID_PACKAGE')

    checks = {'technical_tables': 0, 'technical_rows': 0, 'mapped_fields': 0,
              'highlighted_characters': 0, 'required_chapters': 0}
    if 'word/document.xml' in roots:
        document_root = roots['word/document.xml']
        body = document_root.find('w:body', NS)
        if document_root.tag != '{'+W+'}document' or body is None:
            finding('DOCX_DOCUMENT_BODY_MISSING')
        else:
            try:
                _check_package(parts, roots, finding)
                _check_structure(document_root, body, expected_hosts, finding, checks, fields)
                _check_technical_tables(document_root, fields, expected_hosts, finding, checks)
                _check_remaining_technical_tables(document_root, expected_hosts, finding, checks)
                _check_service_coverage(document_root, fields, finding)
                _check_fields(roots, fields, finding, checks)
                cover = validate_cover_products(document_root, source_bundle, raise_on_error=False)
                checks['cover_licence_products'] = cover['expected_products']
                for item in cover['findings']:
                    finding(item['code'], item['severity'])
            except (ValueError, KeyError, TypeError, IndexError, etree.XMLSyntaxError, etree.XPathError):
                finding('DOCX_INVALID_STRUCTURE')
            try:
                from ...documents.confidentiality import validate_docx_confidentiality
                validate_docx_confidentiality(path)
            except (ValueError, OSError, BadZipFile, etree.XMLSyntaxError):
                finding('CONFIDENTIALITY_POLICY_FAILED')
            if architecture_mapping is not None:
                try:
                    from .architecture import validate_architecture
                    validate_architecture(parts, architecture_mapping)
                except (ValueError, KeyError, TypeError, IndexError, etree.XMLSyntaxError):
                    finding('ARCHITECTURE_ASSOCIATION_FAILED')
            else:
                finding('ARCHITECTURE_EVIDENCE_UNAVAILABLE', 'warning')

    identity = identity or {}
    if identity.get('status') in {'failed', 'blocked'} or (identity.get('delivery_ready') and identity.get('status') != 'passed'):
        finding('MACHINE_IDENTITY_FAILED')
    elif identity.get('delivery_ready') and (identity.get('docx_sha256') != digest
            or not identity.get('manifest_sha256') or not identity.get('diagram_svg_sha256')):
        finding('MACHINE_IDENTITY_AUDIT_UNBOUND')
    elif not identity.get('delivery_ready'):
        finding('MACHINE_IDENTITY_REVIEW_REQUIRED', 'warning')
    if fields is None:
        finding('FIELD_PROVENANCE_UNAVAILABLE', 'warning')
    missing = sum(1 for row in fields or () if row.get('required') and
                  (row.get('value') is None or row.get('status') in {'missing', 'not_found', 'conflict', 'unresolved'}))
    review = sum(1 for row in fields or () if row.get('highlight') or row.get('status') in {'inferred', 'partial', 'review'})
    omitted = sum(1 for row in sections if row.get('optional_rows_omitted') or row.get('optional_rows_omitted_on_some_hosts'))
    if missing:
        finding('LEGITIMATE_MISSING_INFORMATION', 'warning', count=missing)
    if review:
        finding('INFORMATION_REVIEW_REQUIRED', 'warning', count=review)
    if omitted:
        finding('OPTIONAL_INFORMATION_OMITTED', 'info', count=omitted)
    critical = any(item['severity'] == 'critical' for item in findings)
    report = {'schema': 'sas94-document-validation-v1', 'document_sha256': digest,
              'status': 'blocked' if critical else 'passed',
              'publication_status': 'blocked' if critical else 'valid_draft' if
                  (missing or review or not identity.get('delivery_ready') or fields is None
                   or architecture_mapping is None) else 'valid_final',
              'download_allowed': not critical, 'findings': findings,
              'finding_count': total_findings, 'findings_truncated': total_findings > len(findings),
              'checks': checks, 'legitimate_missing_fields': missing,
              'review_fields': review, 'optional_omission_sections': omitted,
              'limitations': ['Checks do not establish service operation or complete collection scope.',
                             'Pagination depends on the Word renderer and is not certified by this gate.',
                             'Image labels use exact source-backed image bindings; this gate does not perform OCR.']}
    if critical and raise_on_error:
        raise DocumentValidationError(report)
    return report


def _check_package(parts, roots, finding):
    from ...documents.integrity import validate_docx_integrity
    for item in validate_docx_integrity(parts, raise_on_error=False, require_core_timestamps=True)['findings']:
        finding(item['code'])
    for name, root in roots.items():
        if name.endswith('.rels'):
            owner = '' if name == '_rels/.rels' else name.replace('/_rels/', '/').removesuffix('.rels')
            relations = {item.get('Id'): item for item in root}
            if len(relations) != len(root):
                finding('DOCX_DUPLICATE_RELATIONSHIP')
            for item in root:
                if item.get('TargetMode') == 'External':
                    continue
                target = item.get('Target', '').split('#', 1)[0]
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(owner), target)) if not target.startswith('/') else target[1:]
                if resolved not in parts:
                    finding('DOCX_BROKEN_RELATIONSHIP')
            if owner in roots:
                for element in roots[owner].iter():
                    for attribute in ('id', 'embed', 'link'):
                        value = element.get('{'+R+'}'+attribute)
                        if value and value not in relations:
                            finding('DOCX_UNBOUND_RELATIONSHIP')
        if re.fullmatch(r'word/(?:document|header\d+|footer\d+)\.xml', name):
            from .word_review import canonical_properties
            if canonical_properties(deepcopy(root)):
                finding('DOCX_PROPERTY_ORDER_INVALID')
    from .word_review import inspect_fields
    audit = inspect_fields(parts)
    if audit['errors']:
        finding('DOCX_FIELD_STRUCTURE_INVALID')
    if any(re.match(r'(?:INCLUDETEXT|INCLUDEPICTURE|LINK|DDE|DDEAUTO|DATABASE)\b', field['instruction'], re.I)
           for field in audit['fields']):
        finding('DOCX_EXTERNAL_FIELD_FORBIDDEN')
    from .word_integrity import paragraph_id_issues
    if paragraph_id_issues(parts):
        finding('DOCX_PARAGRAPH_IDENTIFIERS_INVALID')
    for name, expected in load_contract()['immutable_parts'].items():
        if name not in parts or hashlib.sha256(parts[name]).hexdigest() != expected:
            finding('TEMPLATE_RESOURCE_CHANGED')


def _check_structure(root, body, expected_hosts, finding, checks, fields=None):
    starts = root.findall('.//w:bookmarkStart', NS)
    ends = root.findall('.//w:bookmarkEnd', NS)
    if Counter(item.get('{'+W+'}id') for item in starts) != Counter(item.get('{'+W+'}id') for item in ends):
        finding('DOCX_BOOKMARKS_UNBALANCED')
    if len({item.get('{'+W+'}name') for item in starts}) != len(starts):
        finding('DOCX_BOOKMARK_NAME_DUPLICATE')
    paragraphs = [paragraph for paragraph in body.findall('w:p', NS)
                  if not str(paragraph.find('w:pPr/w:pStyle', NS).get('{'+W+'}val', '')
                             if paragraph.find('w:pPr/w:pStyle', NS) is not None else '').startswith('TOC')]
    texts = Counter(text_of(paragraph).strip() for paragraph in paragraphs)
    positions = {label: [index for index, paragraph in enumerate(paragraphs)
                        if text_of(paragraph).strip() == label] for _, label in _chapter_labels()}
    last_position = -1
    for origin, label in _chapter_labels():
        if origin == 549 and not texts[label] and not texts['SAS Visual Analytics'] and not any(
                (record.get('normalized_field') or '').startswith('visual_analytics.') for record in fields or ()):
            continue
        minimum = (expected_hosts or 1) if origin == 333 else 1
        if texts[label] < minimum:
            finding('MANDATORY_CHAPTER_MISSING', chapter=origin)
        elif positions[label][0] <= last_position:
            finding('MANDATORY_CHAPTER_ORDER_INVALID', chapter=origin)
        if positions[label]:
            last_position = positions[label][-1]
        checks['required_chapters'] += 1
    if any(re.search(r'\{\{[^{}]+\}\}', text_of(paragraph)) for paragraph in root.findall('.//w:p', NS)):
        finding('UNRESOLVED_TEMPLATE_EXPRESSION')


def _check_technical_tables(root, fields, expected_hosts, finding, checks):
    actual, table_counts = defaultdict(list), Counter()
    for number, table in enumerate(root.findall('.//w:tbl', NS), 1):
        rows = table.findall('w:tr', NS)
        if not rows:
            finding('DOCX_TABLE_WITHOUT_ROWS', table=number)
            continue
        header = tuple(text_of(cell).strip() for cell in rows[0].findall('w:tc', NS))
        family = HEADERS.get(header)
        if not family:
            continue
        checks['technical_tables'] += 1
        table_counts[family] += 1
        if family == 'repositories' and len(rows) == 1:
            finding('EMPTY_REPOSITORY_TABLE', table=number)
        for index, row in enumerate(rows[1:], 1):
            cells = row.findall('w:tc', NS)
            if len(cells) != 2:
                finding('TECHNICAL_TABLE_COLUMN_COUNT', table=number, row=index)
                continue
            product, value = (text_of(cell) for cell in cells)
            item = {'table': number, 'row': index, 'cells': cells, 'product': product, 'value': value}
            actual[family].append(item)
            checks['technical_rows'] += 1
            if not value or not product:
                finding('TECHNICAL_TABLE_EMPTY_VALUE', table=number, row=index)
            if value != MISSING and not _location_valid(family, value):
                finding('TECHNICAL_LOCATION_INVALID', table=number, row=index, column=2)
            if _DIAGNOSTIC.search(value) or _DIAGNOSTIC.search(product):
                finding('DIAGNOSTIC_IN_TECHNICAL_COLUMN', table=number, row=index)
            if family == 'logs' and value == MISSING:
                finding('UNRESOLVED_OPTIONAL_LOG_ROW', table=number, row=index)
        products = [text_of(row.find('w:tc', NS)).casefold() for row in rows[1:] if row.find('w:tc', NS) is not None]
        from .product_names import instance_key
        sort_keys = list(map(instance_key,products)) if family=='configuration_files' else products
        if family == 'logs':
            from .log_locations import log_sort_key
            sort_keys = [log_sort_key(text_of(cells[0]), text_of(cells[1])) for row in rows[1:]
                         if len(cells := row.findall('w:tc', NS)) == 2]
        if sort_keys != sorted(sort_keys):
            finding('TECHNICAL_ROWS_NOT_SORTED', table=number)
    if expected_hosts is not None:
        for family in HEADERS.values():
            count = table_counts[family]
            if family == 'installation_folders':
                from .product_folders import EMPTY_FOLDERS
                count += sum(text_of(p).strip()==EMPTY_FOLDERS for p in root.findall('w:body/w:p',NS))
            if family == 'repositories':
                from .product_repositories import EMPTY_REPOSITORIES
                count += sum(text_of(p).strip() == EMPTY_REPOSITORIES
                             for p in root.findall('w:body/w:p', NS))
            if count < expected_hosts or (family != 'configuration_files' and count != expected_hosts):
                finding('MANDATORY_TECHNICAL_TABLE_MISSING', family=family)
    expected = {family: [record for record in fields or () if record.get('normalized_field') == field]
                for family, field in PATH_FIELDS.items()}
    for family, records in expected.items():
        rows = actual[family]
        if fields is not None and len(records) != len(rows):
            finding('TECHNICAL_ROW_COUNT_MISMATCH', family=family)
        seen = defaultdict(list)
        for index, row in enumerate(rows):
            record = records[index] if index < len(records) else None
            if fields is not None and record is not None:
                if row['value'] != _record_text(record):
                    finding('TECHNICAL_VALUE_PROVENANCE_MISMATCH', table=row['table'], row=row['row'], column=2)
                else:
                    _check_highlight(row['cells'][1], record, finding, table=row['table'], row=row['row'], column=2)
                if record.get('product_label') is not None and record['product_label'] != row['product']:
                    finding('TECHNICAL_PRODUCT_PROVENANCE_MISMATCH', table=row['table'], row=row['row'], column=1)
                if record.get('status') in {'inferred', 'conflict', 'missing', 'not_found', 'unresolved'} and row['value'] != MISSING and not record.get('highlight'):
                    finding('UNCONFIRMED_VALUE_NOT_MARKED', table=row['table'], row=row['row'], column=2)
                if family in {'repositories', 'logs', 'installation_folders'} and row['value'] == MISSING:
                    if not record.get('requirement') and not record.get('required_location'):
                        # Required repository policies are explicit on their row.
                        # Generic template 'required' does not make an optional
                        # inventory location mandatory.
                        finding('UNRESOLVED_OPTIONAL_LOCATION_ROW', table=row['table'], row=row['row'], column=2)
            if row['value'] != MISSING and row['product'] != MISSING:
                key = (row['table'], row['product'], row['value'])
                seen[key].append((row, record))
        for duplicates in seen.values():
            if len(duplicates) < 2:
                continue
            variants = [_variant(record or {}) for _, record in duplicates]
            meaningful = family == 'installation_folders' and all(variant is not None for variant in variants) and len(set(variants)) == len(variants)
            if not meaningful:
                row = duplicates[-1][0]
                finding('DUPLICATE_TECHNICAL_ROW', table=row['table'], row=row['row'])


def _check_remaining_technical_tables(root, expected_hosts, finding, checks):
    """Validate column contracts independently of the renderer's own mapping."""
    from .product_names import canonical_name, normalize_service_record
    from .product_urls import valid_url
    headers = {
        ('Service Type', 'Script Location', 'Operands', 'Run As', 'Depends On'): 'services',
        ('SASLIBRARY', 'SAS Engine', 'Location/Connection'): 'libraries',
        ('SAS Library', 'SAS Engine', 'Location/Connection'): 'libraries',
        ('SAS Product', 'URL'): 'urls',
    }
    service_diagnostics = re.compile(
        r'(?i)(?:flow unresolved|declared conditional reference|external source or eval|'
        r'sas\.servers(?:\.(?:pre|mid))?:[0-9]+|\$\{?[A-Za-z_]|start[0-9]+_tag)')
    counts = Counter()
    for number, table in enumerate(root.findall('.//w:tbl', NS), 1):
        rows = table.findall('w:tr', NS)
        if not rows:
            continue
        header = tuple(text_of(cell).strip() for cell in rows[0].findall('w:tc', NS))
        family = headers.get(header)
        if not family:
            continue
        counts[family] += 1
        checks['technical_tables'] += 1
        seen = set()
        for index, row in enumerate(rows[1:], 1):
            cells = row.findall('w:tc', NS)
            if len(cells) != len(header):
                finding('TECHNICAL_TABLE_COLUMN_COUNT', table=number, row=index)
                continue
            values = tuple(text_of(cell).strip() for cell in cells)
            checks['technical_rows'] += 1
            if any(_DIAGNOSTIC.search(value) for value in values):
                finding('DIAGNOSTIC_IN_TECHNICAL_COLUMN', table=number, row=index)
            if family == 'services':
                if not any(values):
                    finding('EMPTY_SERVICE_ROW', table=number, row=index)
                if any(service_diagnostics.search(value) for value in values[:3]):
                    finding('SERVICE_INTERNAL_EXPRESSION', table=number, row=index)
                if values[1] not in {'', MISSING} and not _location_valid('configuration_files', values[1]):
                    finding('SERVICE_SCRIPT_LOCATION_INVALID', table=number, row=index, column=2)
            elif family == 'urls':
                if values[1] != MISSING and not valid_url(values[1]):
                    finding('PRODUCT_URL_INVALID', table=number, row=index, column=2)
            name=(normalize_service_record({'value':values[0]}).get('display_value',values[0])
                  if family=='services' else canonical_name(values[0]))
            if family in {'services', 'urls'} and name != values[0]:
                finding('PRODUCT_NAME_NOT_CANONICAL', table=number, row=index, column=1)
            # Relative filesystem values and credential-free remote connection
            # descriptions are valid library configuration. Their source/field
            # evidence and yellow status are checked by _check_fields.
            if values in seen and any(value not in {'', MISSING} for value in values):
                finding('DUPLICATE_TECHNICAL_ROW', table=number, row=index)
            seen.add(values)
    if expected_hosts is not None:
        # Libraries and product URLs are evidence-driven optional sections.
        # Their absence is valid when the renderer removed the empty section.
        if counts['services'] != expected_hosts:
            finding('MANDATORY_TECHNICAL_TABLE_MISSING', family='services')


def _check_service_coverage(root, fields, finding):
    """Bind each host's coverage assessment to the notice beside its table."""
    if fields is None:
        return
    records=[record for record in fields
             if record.get('normalized_field')=='servers[].services.inventory_coverage']
    tables=[(number,table) for number,table in enumerate(root.findall('.//w:tbl',NS),1)
            if tuple(text_of(cell).strip() for cell in table.findall('w:tr/w:tc',NS)[:5])==
               ('Service Type','Script Location','Operands','Run As','Depends On')]
    if len(records)!=len(tables):
        finding('SERVICE_COVERAGE_PROVENANCE_MISSING')
    for number,table in tables:
        paragraph=table.getprevious()
        xpath=root.getroottree().getpath(paragraph) if paragraph is not None else None
        bound=[record for record in records if record.get('paragraph_xpath')==xpath
               and record.get('document_part','word/document.xml')=='word/document.xml']
        if len(bound)!=1 or paragraph is None or paragraph.tag!='{'+W+'}p':
            finding('SERVICE_COVERAGE_PROVENANCE_MISSING',table=number)
            continue
        record=bound[0]
        heading=paragraph.getprevious()
        while heading is not None and heading.tag=='{'+W+'}p':
            if text_of(heading).startswith(('Service Created (','Service Definitions (')):
                break
            heading=heading.getprevious()
        heading_xpath=(root.getroottree().getpath(heading)
                       if heading is not None and heading.tag=='{'+W+'}p' else None)
        identities=[item for item in fields
                    if item.get('paragraph_xpath')==heading_xpath
                    and item.get('document_part','word/document.xml')=='word/document.xml'
                    and item.get('normalized_field')=='servers[].summary.machine_name'
                    and str(item.get('location','')).endswith(':server-heading')]
        host=identities[0].get('host') if len(identities)==1 else None
        expected_field='servers['+host+'].services.inventory_coverage' if isinstance(host,str) and host else None
        if (expected_field is None or record.get('host')!=host
                or record.get('field')!=expected_field or record.get('source_field')!=expected_field):
            finding('SERVICE_COVERAGE_HOST_MISMATCH',table=number)
        status=record.get('coverage_status')
        if status not in {'partial','recorded'}:
            finding('SERVICE_COVERAGE_PROVENANCE_MISSING',table=number)
            continue
        notice=''
        if text_of(paragraph)!=notice or _record_text(record)!=notice:
            finding('SERVICE_COVERAGE_NOTICE_MISMATCH',table=number)
        _check_highlight(paragraph,{'highlight':False},finding,table=number)
        if status=='partial':
            finding('SERVICE_INVENTORY_COVERAGE_UNVERIFIED','warning',table=number)


def _check_highlight(node, record, finding, **coordinates):
    text = text_of(node)
    marked, black = _yellow_mask(node)
    expected = [bool(record.get('highlight'))] * len(text)
    for match in re.finditer(re.escape(MISSING), text, re.I):
        expected[match.start():match.end()] = [True] * (match.end()-match.start())
    if marked != expected:
        finding('EVIDENCE_HIGHLIGHT_MISMATCH', **coordinates)
    if any(is_yellow and not is_black for is_yellow, is_black in zip(marked, black)):
        finding('YELLOW_TEXT_NOT_BLACK', **coordinates)


def _check_fields(roots, fields, finding, checks):
    grouped = defaultdict(list)
    for record in fields or ():
        if record.get('paragraph_xpath'):
            grouped[(record.get('document_part', 'word/document.xml'), record['paragraph_xpath'])].append(record)
        elif any(key in record for key in ('document_part', 'rendered_character_ranges', 'matching_character_offsets')):
            finding('FIELD_COORDINATE_MISSING')
    for (part, xpath), records in grouped.items():
        root = roots.get(part)
        matches = root.xpath(xpath, namespaces=NS) if root is not None else []
        if (not isinstance(matches, list) or len(matches) != 1
                or not isinstance(matches[0], etree._Element) or matches[0].tag != '{'+W+'}p'):
            finding('FIELD_COORDINATE_MISSING')
            continue
        paragraph = matches[0]
        text = text_of(paragraph)
        marked, black = _yellow_mask(paragraph)
        reviewed = [False] * len(text)
        expected = [False] * len(text)
        assigned = [None] * len(text)
        for record in records:
            value = _record_text(record)
            if (record.get('whole_cell') or record.get('whole_paragraph')) and text != value:
                finding('FIELD_VALUE_PROVENANCE_MISMATCH')
                continue
            spans = record.get('rendered_character_ranges')
            offsets = record.get('matching_character_offsets')
            if spans is not None:
                if (not isinstance(spans, list) or any(not isinstance(span, (list, tuple)) or len(span) != 2
                        or any(type(position) is not int for position in span)
                        or not 0 <= span[0] <= span[1] <= len(text)
                        or span[1] - span[0] != len(value) for span in spans)):
                    finding('FIELD_RANGE_INVALID')
                    continue
                bound_offsets = [span[0] for span in spans]
                if offsets is not None and offsets != bound_offsets:
                    finding('FIELD_RANGE_INVALID')
                    continue
                offsets = bound_offsets
            if offsets is None:
                # A legacy whole-cell record has one unambiguous bound value.
                # Mixed prose requires source coordinates: another occurrence
                # cannot compensate for a missing/changed intended field.
                if record.get('whole_cell') and text == value:
                    offsets = [0] if value else []
                else:
                    finding('FIELD_RANGE_UNAVAILABLE')
                    continue
            if (not isinstance(offsets, list) or any(type(offset) is not int or offset < 0
                    or offset + len(value) > len(text) or text[offset:offset+len(value)] != value for offset in offsets)
                    or len(offsets) != len(set(offsets))):
                finding('FIELD_RANGE_INVALID')
                continue
            if value and not offsets:
                finding('FIELD_VALUE_PROVENANCE_MISMATCH')
                continue
            for offset in offsets:
                reviewed[offset:offset+len(value)] = [True] * len(value)
                highlight = bool(record.get('expected_highlight', record.get('highlight')))
                if any(previous is not None and previous != highlight for previous in assigned[offset:offset+len(value)]):
                    finding('FIELD_RANGE_CONFLICT')
                assigned[offset:offset+len(value)] = [highlight] * len(value)
                if highlight:
                    expected[offset:offset+len(value)] = [True] * len(value)
            checks['mapped_fields'] += 1
        for match in re.finditer(re.escape(MISSING), text, re.I):
            expected[match.start():match.end()] = [True] * (match.end()-match.start())
        if any(check and actual != intended for check, actual, intended in zip(reviewed, marked, expected)):
            finding('EVIDENCE_HIGHLIGHT_MISMATCH')
        if any(yellow and not foreground for yellow, foreground in zip(marked, black)):
            finding('YELLOW_TEXT_NOT_BLACK')
        checks['highlighted_characters'] += sum(marked)

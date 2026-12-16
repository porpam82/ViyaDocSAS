"""Semantic Word checks not covered by basic Open XML schema validation."""
from collections import Counter
from datetime import datetime, timezone
from lxml import etree

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
DCTERMS = '{http://purl.org/dc/terms/}'
PARA_ID = '{http://schemas.microsoft.com/office/word/2010/wordml}paraId'
TEXT_ID = '{http://schemas.microsoft.com/office/word/2010/wordml}textId'


def core_timestamp(value):
    """Use UTC whole seconds for Word properties only. Keep the report clock intact."""
    instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if instant.tzinfo is None:
        raise ValueError('Core timestamps require an explicit time zone.')
    return instant.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def valid_core_timestamps(core):
    """Check the final SAS 9.4 package without repairing the saved metadata."""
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


def write_docx(parts, target):
    """Apply the same final timestamp gate to SAS 9.4 revisions and review."""
    from ...documents.integrity import staged_docx
    with staged_docx(parts, target, require_core_timestamps=True):
        pass


def paragraph_id_issues(parts):
    issues = []
    for name, data in parts.items():
        if not name.startswith('word/') or not name.endswith('.xml'):
            continue
        root = etree.fromstring(data)
        # Word also puts paragraph-mark IDs on table rows (w:tr).
        ids = [p.get(PARA_ID) for p in root.iter() if p.get(PARA_ID) is not None]
        normalized = [f'{int(value, 16):08X}' if _valid(value) else value for value in ids]
        duplicates = {value: count for value, count in Counter(normalized).items() if count > 1}
        invalid = [value for value in ids if not _valid(value)]
        # MS-DOCX 2.6.2.4 applies to both paragraphs and table rows. textId
        # is a version, not a unique identifier, and requires a local paraId.
        bad_versions = [root.getroottree().getpath(node) for node in root.iter()
                        if TEXT_ID in node.attrib and
                        (PARA_ID not in node.attrib or not _valid(node.get(TEXT_ID)))]
        if duplicates or invalid or bad_versions:
            issues.append({'part': name, 'duplicate_ids': duplicates, 'invalid_ids': invalid,
                           'invalid_text_id_locations': bad_versions})
    return issues


def _valid(value):
    try:
        return len(value) == 8 and 0 < int(value, 16) < 0x80000000
    except ValueError:
        return False


def repair_paragraph_ids(parts):
    """Keep original unique IDs; assign fresh IDs to cloned/invalid paragraphs.

    These reports contain no paragraph-ID-based comments. Refuse ambiguous
    comment anchors rather than changing their target as a side effect.
    """
    before = paragraph_id_issues(parts)
    if any(issue['invalid_text_id_locations'] for issue in before):
        raise ValueError('Invalid Word textId or missing companion paraId.')
    if before and any(name.startswith('word/comments') for name in parts):
        raise ValueError('Paragraph ID repair requires reviewing comment anchors.')
    changes = []
    for issue in before:
        name = issue['part']
        root = etree.fromstring(parts[name])
        paragraphs = [p for p in root.iter() if p.get(PARA_ID) is not None]
        used = {int(p.get(PARA_ID), 16) for p in paragraphs if _valid(p.get(PARA_ID))}
        seen = set()
        candidate = 1
        for p in paragraphs:
            old = p.get(PARA_ID)
            identity = int(old, 16) if _valid(old) else None
            if identity is not None and identity not in seen:
                seen.add(identity)
                continue
            while candidate in used:
                candidate += 1
            if candidate >= 0x80000000:
                raise ValueError('No available Word paragraph ID.')
            new = f'{candidate:08X}'
            p.set(PARA_ID, new)
            used.add(candidate)
            seen.add(candidate)
            changes.append({'part': name, 'xpath': root.getroottree().getpath(p), 'before': old, 'after': new})
        parts[name] = etree.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
    if paragraph_id_issues(parts):
        raise ValueError('Unresolved Word paragraph identifiers.')
    return {'before': before, 'reassigned_count': len(changes), 'changes': changes,
            'after': [], 'technical_text_and_styles_preserved': True}

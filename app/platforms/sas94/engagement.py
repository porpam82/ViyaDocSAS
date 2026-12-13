"""Engagement Summary: original page 8, ending at the engagement scope.

The report owner designated section 3.3 as standard text. Only its customer,
environment and SAS version vary. Standard prose is attributed to the template,
not classified as a measured installation fact. Dates reuse Document History.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .document_history import customer_record, explicit_record, resolve_history
from .template import DEFAULT_TEMPLATE, load_contract

MISSING = 'To be confirmed'
FIELDS = {
    'customer.name': ('3.2.1 / 3.3 Customer', 'Collector customer/project answer; never the licence site name.'),
    'engagement.dates': ('3.1 Dates of Engagement', 'Reuse the Document History month/year, as explicitly requested by the report owner; retain yellow visual verification.'),
    'engagement.customer_contacts[].name': ('3.2.1 Customer personnel / Name', 'Ask for the confirmed customer participants; never infer from operating-system accounts or e-mail recipients.'),
    'engagement.customer_contacts[].role': ('3.2.1 Customer personnel / Role\\Title', 'Ask for each participant\'s role/title; keep it paired with the name.'),
    'engagement.sas_contacts[].name': ('3.2.2 SAS personnel / Name', 'Prefer confirmed SAS participants. Use the collected document author when no participants were supplied.'),
    'engagement.sas_contacts[].role': ('3.2.2 SAS personnel / Role\\Title', 'Ask for each SAS participant\'s role/title; do not assume Technical Consultant.'),
    'engagement.deployment_summary': ('3.3 Environment summary', 'Original standard text; replace only environment and SAS version using project identity and installation evidence.'),
    'engagement.preparation_summary': ('3.3 Planning and preparation', 'Original standard text; replace only customer and environment.'),
    'engagement.collaboration_and_migration': ('3.3 Collaboration and migration', 'Original standard text; replace only customer and environment.'),
    'engagement.scope': ('3.3 Scope', 'Original standard text; replace only customer and SAS version.'),
    'engagement.knowledge_transfer': ('3.3 Knowledge transfer', 'Original standard text; replace only customer.'),
}
STANDARD_PATH = Path(__file__).with_name('assets') / 'engagement-standard.json'


def standard_catalog():
    catalog = json.loads(STANDARD_PATH.read_text(encoding='utf-8'))
    if catalog['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Standard engagement text does not match the original template contract.')
    return catalog


def missing(reason, status='not_found'):
    return {'value': None, 'status': status, 'sources': [], 'fact_ids': [], 'method': 'unresolved', 'reason': reason}


class EngagementData:
    def __init__(self, resolver, *, history_date=None):
        self.resolver = resolver
        self.history_date = history_date

    def contacts(self, kind):
        key = 'engagement.' + kind
        record = explicit_record(self.resolver, key)
        value = record.get('value')
        if value is None:
            if kind == 'sas_contacts' and record['status'] == 'not_found' and key not in self.resolver.manual:
                from .web_editing import appended_rows
                author = explicit_record(self.resolver, 'document.author')
                if (isinstance(author.get('value'), str) and author['value'].strip()
                        and author.get('fact_ids') and not appended_rows(self.resolver, kind)):
                    return [{key+'[].name': dict(author, mapped_from='document.author',
                                                 derivation=FIELDS[key+'[].name'][1]),
                             key+'[].role': missing(FIELDS[key+'[].role'][1])}]
            return []
        # The portable collector stores a single environment-scoped list; the
        # workstation also accepts structured, attributed JSON answers.
        if isinstance(value, str):
            entries = value.split(';')
            if any(entry.count('|') != 1 or not entry.split('|')[0].strip() for entry in entries):
                return []
            value = [dict(zip(('name', 'role'), (v.strip() for v in entry.split('|')))) for entry in entries]
        if not isinstance(value, list) or any(not isinstance(v, dict) or not isinstance(v.get('name'), str)
                                             or not v['name'].strip() or not isinstance(v.get('role', ''), str) for v in value):
            return []
        result = []
        for i, item in enumerate(value):
            row = {}
            for column in ('name', 'role'):
                field = key + '[].' + column
                cell = item.get(column, '').strip()
                row[field] = dict(record, value=cell, item_index=i, item_property=column,
                                  derivation=FIELDS[field][1]) if cell else missing(FIELDS[field][1])
            result.append(row)
        return result

    def resolve(self, key):
        if key == 'customer.name':
            if key in self.resolver.manual:
                return explicit_record(self.resolver, key)
            return customer_record(self.resolver)
        if key == 'engagement.dates':
            record = self.history_date if self.history_date is not None else resolve_history(self.resolver, 'document.reviewers[].date')
            return dict(record, mapped_from='document.reviewers[].date', highlight=True,
                        derivation=FIELDS[key][1], validation_status='pending_visual_review')
        if key in standard_catalog()['paragraphs']:
            return self.standard_paragraph(key)
        if 'contacts[].' in key:
            kind, column = key.removeprefix('engagement.').split('[].')
            rows = self.contacts(kind)
            if rows:
                records = [row[key] for row in rows]
                # Mapping lists preserve row pairing and any partial role.
                return {'value': '\n'.join(str(r['value'] or MISSING) for r in records),
                        'status': 'partial' if any(r['value'] is None for r in records) else 'provided',
                        'method': 'manual', 'sources': [s for r in records for s in r['sources']],
                        'fact_ids': list(dict.fromkeys(i for r in records for i in r['fact_ids'])), 'rows': records}
            parent = explicit_record(self.resolver, 'engagement.' + kind)
            return dict(missing(FIELDS[key][1], parent['status'] if parent['status'] == 'conflict' else 'not_found'),
                        rejected_input=parent if parent.get('value') else None)
        return missing(FIELDS[key][1])

    def installed_release(self):
        from .report import ACCEPTED, _source_record
        facts = [f for f in self.resolver.facts if f.get('key') == 'sas.release'
                 and f.get('status') in ACCEPTED and f.get('evidence_class') in
                 {'formatted_registry', 'installation_registry', 'sas_session', 'sas_runtime'} and f.get('source')]
        versions = {}
        for fact in facts:
            raw = str(fact.get('value', ''))
            match = re.fullmatch(r'(?:SAS\s*)?9\.?4(?:[ _-]*(?:TS1)?M(\d+))?', raw, re.I)
            if match is None:
                match = re.fullmatch(r'9\.04\.01M(\d+)P(?:\d{6}|\d{8})', raw, re.I)
            if match:
                release = 'SAS 9.4' + (' TS1M' + match[1] if match[1] else '')
                versions.setdefault(release, []).append(fact)
        if len(versions) != 1:
            return missing('A consistent installed release is required; planned releases and commercial dates are excluded.',
                           'conflict' if len(versions) > 1 else 'not_found')
        release, evidence = next(iter(versions.items()))
        result = _source_record(release, evidence, derivation='Normalize the installed maintenance level; retain all registry/runtime sources.')
        result['limitations'] = 'An unobserved build revision is not copied from the template.'
        result['release_observations'] = [{'value': f['value'], 'source': f['source'], 'fact_id': f['id']} for f in evidence]
        return result

    def media_revision(self):
        """Ship-event revision of each installed or uniquely configured order.

        A licence, plan or arbitrary depot order alone cannot attribute media
        to this installation. Keep the media revision distinct from SYSVLONG4.
        """
        from .report import ACCEPTED, _source_record
        from .software_order import report_orders, preferred_media
        installed = report_orders(self.resolver)
        if any(f['status'] == 'conflict' for f in installed):
            return missing('Resolve conflicting installation orders before attributing media.', 'conflict')
        release = self.installed_release()
        if not installed or not release.get('value'):
            return missing('Revision needs order.xml ship_event linked to the deployment order and maintenance level.')
        maintenance = re.search(r'TS1M\d+$', release['value'])
        if maintenance is None:
            return missing('The installed maintenance level is not known; media revision cannot be attributed.')
        by_source = {}
        for fact in self.resolver.facts:
            if (fact.get('key') in {'order.number', 'order.maintenance', 'order.ship_event'}
                    and fact.get('status') in ACCEPTED and fact.get('evidence_class') == 'software_order'
                    and fact.get('source', {}).get('source_id')):
                by_source.setdefault(fact['source']['source_id'], []).append(fact)
        expected = {str(f['value']) for f in installed}
        revisions, evidence, contexts, covered = set(), list(installed), [], set()
        matching = []
        for facts in by_source.values():
            values = {key: {str(f['value']) for f in facts if f['key'] == key}
                      for key in ('order.number', 'order.maintenance', 'order.ship_event')}
            if len(values['order.number']) != 1 or not values['order.number'].issubset(expected):
                continue
            if values['order.maintenance'] != {maintenance[0]}:
                continue
            candidates = values['order.ship_event']
            if not candidates or any(not re.fullmatch(r'940_\d{2}w(?:0[1-9]|[1-4]\d|5[0-3])', v, re.I) for v in candidates):
                continue
            matching.append((facts, values, candidates))
        for facts, values, candidates in matching:
            eligible = [fs[0] for fs, vs, _ in matching if vs['order.number'] == values['order.number']]
            if facts[0] not in preferred_media(eligible):
                continue
            covered.update(values['order.number'])
            revisions.update(v.lower() for v in candidates)
            evidence.extend(facts)
            contexts.append({'order_number': next(iter(values['order.number'])),
                             'revisions': sorted(candidates), 'source_id': facts[0]['source']['source_id']})
        if len(revisions) > 1:
            return dict(missing('Installed-order media revisions disagree; resolve the order/tier context.', 'conflict'), candidates=contexts)
        if covered != expected or not revisions:
            return dict(missing('Matching order.xml ship_event is missing for at least one installed order.'),
                        missing_orders=sorted(expected-covered), candidates=contexts)
        result = _source_record(next(iter(revisions)), evidence,
                                derivation='order.xml /order/@ship_event, matched by /order/@number to registry last_order and by /order/@maint_level to installed SAS maintenance.')
        result.update(revision_kind='software_order_ship_event', order_contexts=contexts,
                      limitation='Software media revision; not a conversion of the SAS runtime build date or evidence of later hotfix application.')
        return result

    def standard_paragraph(self, key):
        from .cover import environment_label
        catalog = standard_catalog()
        rule = catalog['paragraphs'][key]
        records = {}
        for field in dict.fromkeys(re.findall(r'\{\{([^{}]+)\}\}', rule['text'])):
            if field == 'customer.name':
                record = self.resolve(field)
            elif field == 'sas.release':
                record = self.installed_release()
            elif field == 'sas.revision':
                record = self.media_revision()
            else:
                record = self.resolver.pick('identity.environment')
                if record.get('value') is not None:
                    record = dict(record, value=environment_label(record['value'], suffix=False))
            records[field] = record
        value = re.sub(r'\{\{([^{}]+)\}\}', lambda m: str(records[m[1]].get('value') or MISSING), rule['text'])
        return {'value': value, 'status': 'partial' if any(r.get('value') is None for r in records.values()) else 'generated',
                'method': 'template_standard', 'rule': catalog['rule'], 'dynamic_fields': records,
                'sources': [{'type': 'template_standard', 'path': catalog['source_template_name'],
                             'sha256': catalog['source_template_sha256'], 'locator': rule['source_locator']},
                            *[s for r in records.values() for s in r['sources']]],
                'fact_ids': list(dict.fromkeys(i for r in records.values() for i in r.get('fact_ids', []))),
                'reason': 'Standard prose explicitly designated by the report owner; only dynamic substitutions are installation/project evidence.'}

    def mapping(self):
        fields = [{'field': key, 'section': section, 'rule': rule, 'record': self.resolve(key),
                   'collection_method': 'Optional participant questions / attributed answers' if 'contacts[]' in key else
                   'Document History' if key == 'engagement.dates' else 'Standard template with evidenced substitutions' if key.startswith('engagement.') else 'Collector customer answer'}
                  for key, (section, rule) in FIELDS.items()]
        return {'schema': 'sas94-page-mapping-v1', 'template_page': 8, 'section_id': 'engagement-summary',
                'language': 'en', 'generated_at': self.resolver.now, 'fields': fields,
                'summary': dict(Counter(f['record']['status'] for f in fields)),
                'source_catalog': self.resolver.bundle.get('sources', []),
                'standard_policy': standard_catalog()['rule'],
                'scope': 'Document History date, key personnel and original standard section 3.3 including knowledge transfer; licence introduction and licence tables are unchanged.'}


def engagement_bounds(tree):
    from .report import NS
    children = list(tree.find('w:body', NS))
    starts = [i for i, n in enumerate(children) if text_of(n) == 'Engagement Summary']
    if len(starts) != 1:
        raise ValueError('Expected exactly one Engagement Summary heading.')
    start = starts[0]
    # Original template has fixed paragraph/table blocks before page 9's
    # knowledge-transfer paragraph. Values may change, structure must not.
    end = next((i for i in range(start+1, len(children)) if text_of(children[i]) == 'Licensed Software Components'), None)
    if end is None or end - start != 18:
        raise ValueError('Engagement Summary structure differs from the controlled template.')
    return start, end + 2  # include visible licence introduction for language-only correction


def history_date_from_document(tree, base_docx):
    """Reuse the current-version review date actually shown in Document History."""
    from .report import NS
    records = []
    for table in tree.find('w:body', NS).findall('w:tbl', NS):
        rows = table.findall('w:tr', NS)
        if not rows or [text_of(c).strip() for c in rows[0].findall('w:tc', NS)] != ['Version', 'Date', 'Reviewed By']:
            continue
        for row in rows[1:]:
            cells = row.findall('w:tc', NS)
            if len(cells) == 3 and text_of(cells[0]).strip() == '1.00':
                value = text_of(cells[1]).strip()
                if re.fullmatch(r'(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}', value):
                    records.append((value, tree.getroottree().getpath(cells[1])))
    if len({value for value, _ in records}) != 1:
        return missing('The current-version Document History month is missing or inconsistent.', 'conflict' if records else 'not_found')
    return {'value': records[0][0], 'status': 'generated', 'method': 'derived', 'fact_ids': [],
            'sources': [{'type': 'existing_document_history', 'path': str(Path(base_docx).resolve()),
                         'sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(), 'locator': locator}
                        for _, locator in records],
            'reason': 'Explicit report-owner rule: same date as Document History; retain yellow visual verification.'}


def revise_engagement(bundle, base_docx, output_docx, *, manual_answers=None):
    from .evidence import validate_bundle
    from .report import NS, TAG, Resolver, _format_audit
    if not validate_bundle(bundle)['passed']:
        raise ValueError('The evidence package failed validation.')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    contract = load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('The controlled template has changed.')
    with ZipFile(DEFAULT_TEMPLATE) as z:
        template = etree.fromstring(z.read('word/document.xml'))
    with ZipFile(base_docx) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    for name, digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('Original resource differs: ' + name)
    original = parts['word/document.xml']
    tree = etree.fromstring(original)
    body, template_body = tree.find('w:body', NS), template.find('w:body', NS)
    start, end = engagement_bounds(tree)
    a, b = engagement_bounds(template)
    # Knowledge transfer is part of the approved standard 3.3 text. The final
    # spacer, licence heading and licence introduction stay as in the base.
    prototypes = list(template_body)[a:b-3] + list(body)[end-3:end]
    replacements = [deepcopy(n) for n in prototypes]
    model = EngagementData(Resolver(bundle, manual_answers), history_date=history_date_from_document(tree, base_docx))

    def fill(node, records=None):
        paragraphs = [node] if node.tag == '{' + NS['w'] + '}p' else node.findall('.//w:p', NS)
        for p in paragraphs:
            for match in reversed(list(TAG.finditer(text_of(p)))):
                key = match[1]
                record = records[key] if records and key in records else model.resolve(key)
                value = str(record['value']) if record.get('value') is not None else MISSING
                replace_range(p, match.start(), match.end(), value.replace('{{', '{ {').replace('}}', '} }'))
                if record.get('highlight'):
                    highlight_phrases(p, value)
            highlight_phrases(p, MISSING)

    for node in replacements[:-3]:
        for kind in ('customer_contacts', 'sas_contacts'):
            if 'engagement.' + kind + '[].name' not in text_of(node):
                continue
            rows = model.contacts(kind)
            if rows:
                prototype = node.findall('w:tr', NS)[1]
                index = node.index(prototype)
                for offset, records in enumerate(rows):
                    row = deepcopy(prototype)
                    if offset:
                        for mark in list(row.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS)):
                            mark.getparent().remove(mark)
                    fill(row, records)
                    node.insert(index + offset, row)
                node.remove(prototype)
        fill(node)
    translations = {'Por confirmar': MISSING,
                    'Os quadros seguintes descrevem os ficheiros de licença fornecidos. A aplicação efetiva e os direitos contratuais exigem validação própria.':
                    'The following tables describe the supplied licence files. Actual application and contractual entitlements require separate validation.'}
    language_changes = []
    for node in replacements[-3:]:
        old = text_of(node)
        if old in translations:
            replace_range(node, 0, len(old), translations[old])
            highlight_phrases(node, MISSING)
            language_changes.append({'before': old, 'after': translations[old], 'method': 'translation_only', 'new_installation_claims': False})
    formatting = _format_audit(prototypes, replacements)
    for old, new in zip(list(body)[start:end], replacements):
        body.replace(old, new)
    spans = body_child_spans(original)
    lo, hi = spans[start][0], spans[end-1][1]
    serialized = etree.tostring(tree, encoding='UTF-8')
    new_spans = body_child_spans(serialized)
    parts['word/document.xml'] = original[:lo] + serialized[new_spans[start][0]:new_spans[end-1][1]] + original[hi:]
    etree.fromstring(parts['word/document.xml'])
    output.parent.mkdir(parents=True, exist_ok=True)
    from ...documents.integrity import write_docx
    write_docx(parts, output)
    mapping = model.mapping()
    mapping['language_only_changes'] = language_changes
    return {'document': str(output.resolve()), 'page_mapping': mapping, 'validation': {
        'status': 'passed', 'outside_reviewed_xml_byte_identical': True, 'other_zip_members_byte_identical': True,
        'formatting': formatting, 'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'physical_pagination': 'Requires separate rendering validation.'}}


def mapping_markdown(mapping):
    def cell(value):
        return str(value).replace('|', '\\|').replace('\n', '<br>')
    lines = ['# Engagement Summary — original template page 8', '', mapping['scope'], '',
             '| Field | Value / status | Source | Rule / collection |', '|---|---|---|---|']
    for field in mapping['fields']:
        rec = field['record']
        sources = '; '.join(f"{s.get('path', s.get('type'))} — {s.get('locator', '')}; line {s.get('line', 'not recorded')}" for s in rec['sources'])
        lines.append('| ' + ' | '.join(map(cell, (field['field'], f"{rec['value'] or MISSING} ({rec['status']})", sources, field['rule']))) + ' |')
    if mapping.get('language_only_changes'):
        lines += ['', '## Language-only carry-over corrections', '',
                  'The following original-page-9 text is visible on this rendered page. Its existing meaning is retained; no new installation values or licence-table changes are introduced.', '']
        for change in mapping['language_only_changes']:
            lines.append('- ' + change['after'])
    return '\n'.join(lines) + '\n'

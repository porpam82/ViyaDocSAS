import copy
import hashlib
import json
import re
from datetime import datetime, timezone
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree
import yaml

from ...redaction import redact, sanitize_value, sanitize_source_text
from ...documents.confidentiality import (POLICY_VERSION, evidence_record,
                                          sanitize_docx, validate_docx_confidentiality)
from .collector import resolve
from ...config import TEMPLATE_PATH
from ...provenance import AI, SOURCE, TEMPLATE, TECHNICIAN, CREATED, VALIDATION, GENERATED, ORIGINS, Content, origin
from .template_fields import personnel_template
from .url_presentation import group_application_urls, url_exclusion_reason
from .product_table import product_table
from ...documents.word import (NS, W, PARSER, SOURCE_STYLE, GENERATED_STYLE,
                               STYLES, PROVENANCE_ATTR, text_of, set_p, set_p_parts,
                               set_cell, set_rows, lines, replace_text, collect_provenance)
from .template import (COVER_FIELDS, EMPTY_INCIDENT_TEXT, EMPTY_INCIDENT_REFERENCE,
                       COMMAND_EXAMPLE_PARAMETERS, template_tail_start)

ROUTINE_URL_NOTES = {
    'Configured route; admission or availability was not confirmed.',
    'Multiple URLs were found. Confirm the applicable URL; no candidate was silently discarded.',
}


def _cover_review_status(paragraph):
    """Neutralize the controlled cover label without replacing its Word runs."""
    if text_of(paragraph).strip() != 'Status: Final':
        raise ValueError('O estado da capa do modelo Word mudou; reveja a correspondência antes de gerar.')
    before = {node: node.text for node in paragraph.iter(W+'t')}
    reference = 'Report generation metadata: new document requires review; generation is not approval.'
    replace_text(paragraph, 'Final', 'For review', [Content('For review', SOURCE, reference)])
    # The label/value can share a run or span several runs. Classify the whole
    # changed text node so preserved prefixes still have complete provenance.
    for node, original in before.items():
        if node.text and node.text != original:
            node.set(PROVENANCE_ATTR, json.dumps({'origin': SOURCE, 'reference': reference}))


def sanitized_kustomization(value):
    value = sanitize_source_text(value, format_hint='yaml')
    try:
        document = yaml.safe_load(value)
        if isinstance(document,dict) and 'secretGenerator' in document:
            document['secretGenerator'] = '[REDACTED — secret definitions omitted from the report]'
            return yaml.safe_dump(document, sort_keys=False, allow_unicode=True)
    except yaml.YAMLError:
        return '[Collected YAML requires validation before it can be included.]'
    return value


def generate(extracted, answers, target, version=1, history=None, deployment_report=None, deployment_warnings=None):
    """Fill only classified installation fields; retain the controlled template."""
    from .fields import CLUSTER_KEYS, LDAP_KEYS, URL_KEYS
    resolved = sanitize_value(resolve(extracted, answers))
    extracted['report_url_exclusions'] = [c for c in extracted.get('url_candidates', []) if c.get('exclusion_reason')]
    # Apply the same rule to older saved extractions lacking route metadata.
    for key in URL_KEYS:
        rec = resolved[key]
        if not rec['value']:
            continue
        included = []
        for value in rec['value'].splitlines():
            candidate = {'url': value, 'source': rec.get('source', ''), 'key': key}
            reason = url_exclusion_reason(candidate)
            if reason:
                extracted['report_url_exclusions'].append({**candidate, 'exclusion_reason': reason})
            else:
                included.append(value)
        if len(included) != len(rec['value'].splitlines()):
            rec['value'] = '\n'.join(included)
            if not included:
                rec.update(status='missing', note_parts=[{'text': 'No concrete application access URL was supplied.', 'origin': VALIDATION}])
    with ZipFile(TEMPLATE_PATH) as template:
        contents = {i.filename: template.read(i.filename) for i in template.infolist()}
    root = etree.fromstring(contents['word/document.xml'], PARSER)
    body = root.find(W+'body')
    original = list(body)
    tables = body.findall(W+'tbl')
    tail = template_tail_start(original)
    if (len(tables) != 15
            or text_of(original[90]).strip() != 'Kustomization YAML file'
            or text_of(original[153]).strip() != 'Custom Configurations'
            or text_of(original[202]).strip() != 'Perform an Ad Hoc Backup'):
        raise ValueError('O modelo Word mudou. É necessário rever a correspondência dos campos antes de gerar.')
    extracted['template'] = {'file': TEMPLATE_PATH.name,
                             'sha256': hashlib.sha256(TEMPLATE_PATH.read_bytes()).hexdigest()}
    immutable = {i: etree.tostring(original[i]) for i in range(78, 86)}
    # Temporary per-text metadata is removed before serializing. Existing template
    # content keeps its exact OOXML; copying it never changes its origin.
    tree = root.getroottree()
    template_locations = {p: tree.getpath(p) for p in root.iter(W+'p')}
    for node in root.iter(W+'t'):
        node.set(PROVENANCE_ATTR, json.dumps({'origin': TEMPLATE,
                 'reference': TEMPLATE_PATH.name + '!word/document.xml#' + tree.getpath(node)}))
    trace = []
    report_review = {'inline_source_citations': False, 'omitted_notes': []}
    shown_notes = set()

    def omit_note(key, text, reference, reason):
        report_review['omitted_notes'].append({'key': key, 'text': text,
                                             'reference': reference, 'reason': reason})

    def paragraph(value, category, reference):
        p = etree.Element(W+'p')
        set_p(p, redact(value), category, redact(reference))
        return p

    def after(anchor, value, category=SOURCE, reference='Report generation metadata'):
        p = paragraph(value, category, reference)
        anchor.addnext(p)
        return p

    def review(anchor, message, reference='app/report.py: generated validation rule'):
        return after(anchor, message, VALIDATION, reference)

    def supported(anchor, value, category, reference):
        return after(anchor, value, category, reference or ('Explicitly generated value' if category in GENERATED else ''))

    def annotations(anchor, key, rec):
        # Citations remain on the classified values in the audit, not as Word
        # paragraphs. Keep substantive warnings and literal technician notes.
        missing_label = '[INFORMATION NOT PROVIDED]\n' if rec['status'] in {'missing', 'optional'} and not rec['value'] else ''
        validation_notes, references = [], []
        for part in rec.get('note_parts', []):
            if part['origin'] in GENERATED:
                reference = part.get('source') or rec.get('source') or 'app/collector.py: field validation rule'
                reason = ''
                if rec['status'] == 'optional' and not rec['value'] and part['text'] == 'Information was not found in the supplied sources.':
                    reason = 'Empty optional field; retained in questionnaire/audit.'
                elif key.startswith('urls.') and rec['value'] and rec['content_origin'] not in GENERATED and part['text'] in ROUTINE_URL_NOTES:
                    reason = 'Configured URLs are supplied; availability diagnostics retained in audit.'
                elif rec.get('alternatives') and part['text'] == 'Confirm the deployment method used for this installation.':
                    reason = 'The retained conflict warning already requests resolution.'
                elif (key, part['text']) in shown_notes:
                    reason = 'This field warning already appears in the report.'
                if reason:
                    omit_note(key, part['text'], reference, reason)
                    continue
                shown_notes.add((key, part['text']))
                validation_notes.append(part['text'])
                if reference not in references:
                    references.append(reference)
            else:
                if key == 'software.products' and rec['value'] and rec['content_origin'] == SOURCE and part['text'].startswith('Technician response:'):
                    omit_note(key, part['text'], part.get('source') or rec['source'],
                              'Products are supplied by the installation evidence; previous answer retained in audit.')
                    continue
                anchor = after(anchor, part['text'], part['origin'], part.get('source') or rec['source'])
        if validation_notes:
            anchor = review(anchor, missing_label + 'Needs validation: ' + ' '.join(validation_notes), '; '.join(references))
        return anchor

    def record(key, requested):
        rec = resolved[key]
        trace.append({'key': key, 'requested': requested, **rec})
        return rec

    def present(anchor, key, requested=None):
        rec = record(key, requested or text_of(anchor))
        if rec['value']:
            if key == 'software.products':
                section = root.find('.//'+W+'sectPr')
                size, margins = section.find(W+'pgSz'), section.find(W+'pgMar')
                width = int(size.get(W+'w')) - sum(int(margins.get(W+k, '0')) for k in ('left', 'right', 'gutter'))
                reference = rec.get('source') or ('Explicitly generated value' if rec['content_origin'] in GENERATED else '')
                table = product_table(rec['value'], rec['content_origin'], reference, width)
                anchor.addnext(table)
                anchor = table
            else:
                anchor = supported(anchor, rec['value'], rec['content_origin'], rec.get('source'))
        if rec.get('alternatives'):
            for alternative in rec['alternatives']:
                label = {SOURCE: 'Extracted value: ', TECHNICIAN: 'Technician-provided: '}.get(alternative['content_origin'], '')
                anchor = supported(anchor, label + alternative['value'], alternative['content_origin'], alternative['source'])
        return annotations(anchor, key, rec)

    def cell_value(cell, key, preserve=False, requested=None, remove_empty_anchor=False):
        rec = resolved[key]
        paras = cell.findall(W+'p')
        anchor = paras[-1] if paras else etree.SubElement(cell, W+'p')
        if not preserve:
            # The left-hand label is the field; the right-hand text is an example value.
            for p in paras:
                for child in list(p):
                    if child.tag != W+'pPr':
                        p.remove(child)
        present(anchor, key, requested)
        if remove_empty_anchor and not preserve:
            # Discard cleared example paragraphs only in the requested cells,
            # leaving value/note formatting and cell properties intact.
            for p in paras or [anchor]:
                if len(cell.findall(W+'p')) > 1:
                    cell.remove(p)

    extracted['cover_fields'] = {}
    for box in original[0].findall('.//'+W+'txbxContent'):
        paras = box.findall(W+'p')
        for field_index, answer_index, key, placeholder in COVER_FIELDS:
            rec = record(key, text_of(paras[field_index]))
            values = [rec] if rec['value'] else rec.get('alternatives', [])
            # The cover identifies the engagement named by the technician. A
            # licence-holder conflict remains attributed in the report/audit;
            # it does not replace that identity with the licence's holder text.
            selected = next((value for value in values if value['content_origin'] == TECHNICIAN), None)
            if selected is None and len(values) == 1:
                selected = values[0]
            if selected and selected['content_origin'] not in GENERATED:
                extracted['cover_fields'][key] = {k: selected[k] for k in ('value', 'source', 'content_origin')}
                set_p(paras[field_index], selected['value'], selected['content_origin'], selected['source'])
                set_p(paras[answer_index], '')
                continue
            # Without an established cover value, retain the requested field
            # and preserve any supplied uncertainty/inference separately.
            parts = []
            for value in values:
                parts.append(Content((' / ' if parts else '') + value['value'], value['content_origin'],
                                     value.get('source') or 'Explicitly generated value'))
            if rec['status'] in {'missing', 'review'}:
                parts.append(Content(('\nNeeds validation.' if parts else '[INFORMATION NOT PROVIDED]'), VALIDATION,
                                     'app/report.py: cover field validation'))
            set_p_parts(paras[answer_index], parts)
        set_p(paras[17], f'Version {version}.0')
        _cover_review_status(paras[18])
        set_p(paras[19], 'Date: ' + datetime.now(timezone.utc).strftime('%B %d, %Y'))
    extracted['customer_substitutions'] = []
    customer = resolved['customer.name']
    for index, placeholder in [(45, '[CUSTOMER NAME]'), (51, '[CUSTOMER]')]:
        if customer['value'] and customer['content_origin'] not in GENERATED and customer['status'] in {'provided', 'observed'}:
            p = original[index]
            txt = text_of(p)
            prefix, suffix = txt.split(placeholder, 1)
            reference = TEMPLATE_PATH.name + '!word/document.xml#' + template_locations[p]
            parts = ([Content(prefix, TEMPLATE, reference)] if prefix else [])
            parts.append(Content(customer['value'], customer['content_origin'], customer['source']))
            if suffix:
                parts.append(Content(suffix, TEMPLATE, reference))
            replace_text(p, txt, txt.replace(placeholder, customer['value'], 1), parts)
            extracted['customer_substitutions'].append({'index': index, 'placeholder': placeholder, **customer})
            record('customer.name', txt)
        else:
            present(original[index], 'customer.name')
    if extracted['customer_substitutions']:
        # Refresh the cached TOC labels without collapsing its hyperlink runs,
        # tabs or page fields. Word will update page numbers on opening.
        for node in original[7].iter(W+'t'):
            for placeholder in ('[CUSTOMER NAME]', '[CUSTOMER]'):
                if placeholder not in (node.text or ''):
                    continue
                reference = json.loads(node.get(PROVENANCE_ATTR))['reference']
                prefix, suffix = node.text.split(placeholder, 1)
                parts = ([Content(prefix, TEMPLATE, reference)] if prefix else [])
                parts.append(Content(customer['value'], customer['content_origin'], customer['source']))
                if suffix:
                    parts.append(Content(suffix, TEMPLATE, reference))
                node.text = ''.join(part.text for part in parts)
                node.set(PROVENANCE_ATTR, json.dumps({'parts': [
                    {'text': p.text, 'origin': p.origin, 'reference': p.reference} for p in parts]}))
                extracted['customer_substitutions'].append({'index': 7, 'placeholder': placeholder, **customer})
    # Replace the example range in its original paragraph, retaining its layout.
    date_keys = ('engagement.start_date', 'engagement.end_date')
    if all(resolved[key]['value'] and resolved[key]['status'] in {'provided', 'observed'}
           and resolved[key]['content_origin'] not in GENERATED
           and not resolved[key].get('alternatives') for key in date_keys):
        parts = []
        for key, label in zip(date_keys, ('start', 'end')):
            rec = record(key, 'Dates of Engagement — ' + label)
            if parts:
                parts.append(Content(' - ', TECHNICIAN,
                                     'User-supplied date-range format: YYYY-MM-DD - YYYY-MM-DD'))
            parts.append(Content(rec['value'], rec['content_origin'], rec['source']))
        set_p_parts(original[42], parts)
        anchor = original[42]
        for key in date_keys:
            anchor = annotations(anchor, key, resolved[key])
    else:
        # Keep unresolved dates and their alternatives/review notes explicit.
        set_p(original[42], '')
        anchor = present(original[42], date_keys[0], 'Dates of Engagement — start')
        present(anchor, date_keys[1], 'Dates of Engagement — end')
    # Fill the service-summary sentence once, with separately attributed spans.
    extracted['field_substitutions'] = []
    summary_fields = {'[CUSTOMER]': 'customer.name', '[SAS ORDER NUMBER]': 'software.order_number',
                      '[CADENCE AND VERSION]': 'software.version'}
    txt = text_of(original[53])
    reference = TEMPLATE_PATH.name + '!word/document.xml#' + template_locations[original[53]]
    parts, offset, mapped = [], 0, set()
    for match in re.finditer('|'.join(re.escape(p) for p in summary_fields), txt):
        if match.start() > offset:
            parts.append(Content(txt[offset:match.start()], TEMPLATE, reference))
        key = summary_fields[match.group()]
        rec = resolved[key]
        if rec['value'] and rec['content_origin'] not in GENERATED and rec['status'] in {'provided', 'observed'}:
            parts.append(Content(rec['value'], rec['content_origin'], rec['source']))
            extracted['field_substitutions'].append({'index': 53, 'key': key, 'placeholder': match.group(), **rec})
            mapped.add(key)
            record(key, match.group())
        else:
            parts.append(Content(match.group(), TEMPLATE, reference))
        offset = match.end()
    if offset < len(txt):
        parts.append(Content(txt[offset:], TEMPLATE, reference))
    if mapped:
        replace_text(original[53], txt, ''.join(p.text for p in parts), parts)
    anchor = original[53]
    for placeholder, key in summary_fields.items():
        anchor = annotations(anchor, key, resolved[key]) if key in mapped else present(anchor, key, placeholder)
    products = resolved['software.products']
    if products['value'] and products['content_origin'] not in GENERATED and products['status'] in {'provided', 'observed'}:
        placeholder = text_of(original[54])
        label = placeholder.strip('[]')
        set_p(original[54], label, TEMPLATE, TEMPLATE_PATH.name + '!word/document.xml#' + template_locations[original[54]])
        extracted['field_substitutions'].append({'index': 54, 'key': 'software.products', 'placeholder': placeholder, 'value': label})
    present(original[54], 'software.products')
    for index, key in [(57, 'engagement.issues_encountered'), (59, 'engagement.resolved_issues'),
                       (61, 'engagement.outstanding_issues'), (154, 'deployment.custom_configurations')]:
        if index != 154 and not resolved[key]['value'] and not any(p['origin'] not in GENERATED for p in resolved[key].get('note_parts', [])) and not resolved[key].get('alternatives'):
            record(key, text_of(original[index-1]))
            set_p(original[index], EMPTY_INCIDENT_TEXT, TECHNICIAN, EMPTY_INCIDENT_REFERENCE)
        else:
            present(original[index], key, text_of(original[index]) or text_of(original[index-1]))
    # Additional URL rows retain the original template's cell formatting even
    # after the mapped rows have discarded their empty example paragraphs.
    url_row_prototype = copy.deepcopy(tables[8].findall(W+'tr')[1])
    for ti, keys in [(6, CLUSTER_KEYS), (7, LDAP_KEYS), (8, URL_KEYS)]:
        for row, key in zip(tables[ti].findall(W+'tr')[1:], keys):
            cells = row.findall(W+'tc')
            cell_value(cells[1], key, requested=text_of(cells[0]), remove_empty_anchor=True)
    for row in tables[11].findall(W+'tr')[1:]:
        for cell, key in zip(row.findall(W+'tc'), ['deployment.server', 'deployment.directory']):
            cell_value(cell, key, remove_empty_anchor=True)

    # Personnel tables contain exactly the named rows supplied by the technician.
    # Template roles seed Excel, rather than leaving empty roles alongside new rows.
    template_people = personnel_template()
    extracted['personnel_rows'] = {}
    for ti, key, entity in [(3, 'engagement.customer_personnel', 'Customer'), (4, 'engagement.sas_personnel', 'SAS')]:
        rec = record(key, text_of(tables[ti].find(W+'tr')))
        entries = [row for row in lines(rec['value'], 2) if row[0]] if rec['value'] else []
        extracted['personnel_rows'][key] = entries
        originals = tables[ti].findall(W+'tr')[1:]
        prototype = copy.deepcopy(originals[0])
        for row in originals:
            tables[ti].remove(row)
        for name, role in entries or [('', '')]:
            row = copy.deepcopy(prototype)
            cells = row.findall(W+'tc')
            set_cell(cells[0], name, TECHNICIAN, rec['source'])
            default = next((r for r in template_people[entity] if r['role'] and r['role'] == role), None)
            set_cell(cells[1], role, TEMPLATE if default else TECHNICIAN,
                     default['role_reference'] if default else rec['source'])
            tables[ti].append(row)
        annotations(tables[ti], key, rec)

    for ti, key, width in [(1, 'document.distribution', 3), (5, 'engagement.support_cases', 4)]:
        rec = record(key, text_of(tables[ti].find(W+'tr')))
        entries = lines(rec['value'], width) if rec['value'] else []
        for entry in entries:
            available = next((r for r in tables[ti].findall(W+'tr')[1:] if not text_of(r).strip()), None)
            if available is None:
                available = copy.deepcopy(tables[ti].findall(W+'tr')[1])
                tables[ti].append(available)
            for cell, val in zip(available.findall(W+'tc'), entry):
                set_cell(cell, val, rec['content_origin'], rec['source'])
        if key == 'engagement.support_cases' and not entries and not rec.get('technician_response') and not any(p['origin'] not in GENERATED for p in rec.get('note_parts', [])):
            after(tables[ti], EMPTY_INCIDENT_TEXT, TECHNICIAN, EMPTY_INCIDENT_REFERENCE)
        else:
            annotations(tables[ti], key, rec)

    rows = tables[2].findall(W+'tr')[1:]
    revisions = [([f"{old['number']}.0", '', old['created_at'][:10], ''], False) for old in reversed(history or [])]
    revisions.append(([f'{version}.0', resolved['document.author']['value'], datetime.now(timezone.utc).date().isoformat(), ''], False))
    for index, (values, yellow) in enumerate(revisions):
        row = rows[index] if index < len(rows) else copy.deepcopy(rows[0])
        if index >= len(rows):
            tables[2].append(row)
        for column, (cell, val) in enumerate(zip(row.findall(W+'tc'), values)):
            if column == 1 and index == len(revisions) - 1 and val:
                rec = resolved['document.author']
                set_cell(cell, val, rec['content_origin'], rec['source'])
            else:
                set_cell(cell, val)

    # One readable application row for its distinct configured endpoints.
    groups = group_application_urls(extracted.get('additional_urls', []))
    extracted['report_url_exclusions'].extend(c for group in groups for c in group['excluded'])
    extracted['report_url_groups'] = [g for g in groups if g['urls']]
    for group in extracted['report_url_groups']:
        row = copy.deepcopy(url_row_prototype)
        cells = row.findall(W+'tc')
        set_cell(cells[0], group['name'], SOURCE, '; '.join(dict.fromkeys(a['source'] for a in group['candidates'])))
        first, *remaining = group['urls']
        set_cell(cells[1], first['url'], origin(first.get('content_origin')), first['source'])
        anchor = cells[1].find(W+'p')
        for app in remaining:
            anchor = supported(anchor, app['url'], origin(app.get('content_origin')), app['source'])
        notes = set()
        for app in group['urls']:
            if app.get('note') and app['note'] not in notes:
                notes.add(app['note'])
                if origin(app.get('content_origin')) not in GENERATED and app['note'] in ROUTINE_URL_NOTES:
                    omit_note(app['component'], app['note'], app['source'],
                              'Configured URL is supplied; availability diagnostics retained in audit.')
                else:
                    anchor = review(anchor, 'Needs validation: ' + app['note'], app['source'])
        tables[8].append(row)
    missing_urls = any(not resolved[k]['value'] and not resolved[k].get('alternatives') for k in URL_KEYS)
    ns = resolved['deployment.namespace']
    namespace = ns['value'] if ns['status'] in {'observed', 'provided'} and ns['content_origin'] not in GENERATED else ''
    if missing_urls:
        safe_ns = namespace if re.fullmatch(r'[a-z0-9][a-z0-9-]*', namespace) else '<name-of-namespace>'
        command = f'kubectl -n {safe_ns} get ingress -o yaml'
        if extracted.get('summary', {}).get('platform') == 'OpenShift':
            command += f'\nkubectl -n {safe_ns} get routes.route.openshift.io -o yaml'
        anchor = review(tables[8], 'Needs validation: some application URLs were not found in the supplied sources.')
        after(anchor, 'Suggested retrieval command:\n' + command, CREATED, 'app/report.py: retrieval recommendation')

    asset = extracted.get('kustomization', {})
    asset_pending = asset.get('status') != 'observed'
    if asset.get('text') and not asset.get('context_conflict'):
        prototype = copy.deepcopy(original[92])
        for element in original[92:152]:
            body.remove(element)
        for line in sanitized_kustomization(asset['text']).splitlines():
            p = copy.deepcopy(prototype)
            category = VALIDATION if line == '[Collected YAML requires validation before it can be included.]' else SOURCE
            set_p(p, line, category, asset['source'])
            original[152].addprevious(p)
        if asset.get('note'):
            if asset['note'] == 'Confirm that these collected assets match the configuration used for this installation.':
                omit_note('kustomization', asset['note'], asset['source'],
                          'Supplied configuration has no detected context conflict; generic caution retained in audit.')
            else:
                review(original[91], 'Needs validation: ' + asset['note'])
    else:
        review(original[91], 'Needs validation: the installation kustomization.yaml was not supplied or its context could not be verified. The following template example is unverified.')

    # Only installation placeholders in command examples are eligible for substitution.
    operator_license_section = False
    for element in original[155:tail]:
        if element.tag != W+'p':
            continue
        if text_of(element).strip() == 'Update Using the Deployment Operator':
            operator_license_section = True
        changed = False
        unresolved = False
        operator_example_filename = False
        example_parameters = set()
        for p in element.iter(W+'p'):
            if p.find('.//'+W+'p') is not None:
                continue
            txt = text_of(p)
            if not ('kubectl' in txt or 'sas-orchestration' in txt):
                continue
            updated = txt
            command_parts = []
            if namespace and re.fullmatch(r'[a-z0-9][a-z0-9-]*', namespace):
                reference = TEMPLATE_PATH.name + '!word/document.xml#' + template_locations[p]
                offset = 0
                for match in re.finditer(r'<name-of-namespace>|name-of-namespace|[–-]n\s+(?P<example>viya)(?=\s|$)', txt):
                    start, stop = match.span('example') if match.group('example') else match.span()
                    if start > offset:
                        command_parts.append(Content(txt[offset:start], TEMPLATE, reference))
                    command_parts.append(Content(namespace, ns['content_origin'], ns['source']))
                    offset = stop
                if command_parts:
                    if offset < len(txt):
                        command_parts.append(Content(txt[offset:], TEMPLATE, reference))
                    updated = ''.join(part.text for part in command_parts)
            if updated != txt:
                # Preserve runs, formatting and drawing/textbox containers.
                replace_text(p, txt, updated, command_parts)
                changed = True
            example_parameters.update(COMMAND_EXAMPLE_PARAMETERS.findall(updated))
            # Pod/application names are deliberately chosen by the reader. They
            # remain literal template syntax, not missing installation evidence.
            installation_values = COMMAND_EXAMPLE_PARAMETERS.sub('', updated)
            if operator_license_section and 'viya1-sasdeployment.yaml' in installation_values:
                # The user requested an unmarked 4.3.3 example, covered by the
                # documentation note in 4.3. The filename remains illustrative;
                # genuine missing installation values (e.g. namespace) still count.
                installation_values = installation_values.replace('viya1-sasdeployment.yaml', '')
                operator_example_filename = True
            if re.search(r'<[^>]+>|name-of-namespace|SASViyaV4_69SWC4|\bviya1\b|2021\.1|/home/user/', installation_values):
                unresolved = True
        example_reference = TEMPLATE_PATH.name + '!word/document.xml#' + template_locations[element]
        if example_parameters:
            omit_note('command.parameters', ', '.join(sorted(example_parameters)), example_reference,
                      'User-selected parameters in an original template example; intentionally left for the reader.')
        if operator_example_filename:
            omit_note('command.operator_license_example', 'viya1-sasdeployment.yaml', example_reference,
                      'User requested removal of the 4.3.3 example warning; the section 4.3 documentation note covers the illustrative filename.')
        command_notes = []
        if unresolved:
            command_notes.append('unresolved example values remain in this command; confirm the required resource names, files and paths before use.')
        if element is original[204] and re.search(r'--from(?:=|\s+)cronjobs?/sas-start-all\b', text_of(element)):
            command_notes.append('the template backup example invokes sas-start-all. Confirm the intended backup CronJob before executing this command.')
        elif 'kubectl' in text_of(element) and ('–' in text_of(element) or ' all -n ' in text_of(element)):
            syntax_note = 'the template command contains typographic dashes or repeated namespace arguments. Validate its syntax before execution.'
            if example_parameters and not unresolved:
                omit_note('command.syntax', syntax_note, example_reference,
                          'User requested unmarked pod/application examples; original template syntax diagnostics retained in audit.')
            else:
                command_notes.append(syntax_note)
        if command_notes:
            review(element, 'Needs validation: ' + ' '.join(command_notes))
        if changed:
            trace.append({'key': 'deployment.namespace', 'requested': 'Command namespace placeholder', **ns})

    from .documentation_links import apply_documentation_links
    documentation, documentation_note = apply_documentation_links(contents, root, resolved['software.version'])
    extracted['documentation_links'] = documentation
    if documentation['status'] != 'matched':
        review(documentation_note, 'The documentation release could not be confirmed. Select the installed release in SAS Help Center before following its procedures.')

    # New reports contain an allowlisted evidence summary, never raw originals.
    # Source files and historical reports remain intact in restricted storage.
    deployment = extracted.get('deployment', {})
    artifacts = deployment.get('artifacts', [])
    extracted['embedded_attachments'] = []
    extracted['report_evidence'] = [evidence_record(item, i) for i, item in enumerate(artifacts)]
    anchor = original[tail + 3]
    if artifacts:
        for index, (artifact, evidence) in enumerate(zip(artifacts, extracted['report_evidence'])):
            # Verify the source identity without copying its payload into DOCX.
            from pathlib import Path
            source_path = Path(artifact['location'])
            if hashlib.sha256(source_path.read_bytes()).hexdigest() != artifact.get('sha256'):
                raise ValueError('O ficheiro original mudou após a recolha de evidência.')
            p = original[tail + 3] if index == 0 else etree.Element(W+'p')
            if index:
                anchor.addnext(p)
            label = ('Evidence reference: ' + evidence['source_id'] + '\nSHA-256: ' + (evidence['sha256'] or 'not available')
                     + '\nCollection date: ' + (evidence['collected_at'] or 'not recorded')
                     + '\nConfidentiality policy: ' + POLICY_VERSION + '. Original file retained separately; not embedded.')
            set_p(p, label, SOURCE, evidence['source_id'])
            artifact.update(included=False, embedded=False, summary_included=bool(artifact.get('processed')))
            artifact.pop('embedding', None)
            anchor = p
            if not artifact.get('processed'):
                anchor = review(anchor, 'This source has no verified export summary. Its original is retained separately for authorized review.', evidence['source_id'])
        if deployment.get('kind') == 'viya4-ark' and deployment.get('text'):
            anchor = after(anchor, redact(deployment['text']), SOURCE, 'Allowlisted viya4-ark evidence summary')
    else:
        anchor = review(anchor, 'NEEDS REVIEW: the HTML Deployment Report was not provided for this installation. Supply the HTML report to complete this reference.')
    extracted['collection_evidence'] = [evidence_record(item, i) for i, item in enumerate(extracted.get('source_records', []))]
    for evidence in extracted['collection_evidence']:
        anchor = after(anchor, 'Collection evidence: ' + evidence['source_id']
                       + '\nSHA-256: ' + (evidence['sha256'] or 'not available')
                       + '\nCollection date: ' + (evidence['collected_at'] or 'not recorded')
                       + '\nConfidentiality policy: ' + POLICY_VERSION, SOURCE, evidence['source_id'])
    if deployment_report and not deployment:
        # Legacy caller-supplied text is retained as technician input, never proof of HTML inclusion.
        anchor = after(anchor, 'Supplied deployment text:\n' + deployment_report, TECHNICIAN, 'Technician-supplied deployment text')
        anchor = review(anchor, 'Technician text is separate from the original evidence files; no original is embedded.')
    for warning in deployment_warnings or []:
        anchor = review(anchor, 'Needs validation: ' + warning)

    extracted['report_review'] = report_review
    for i, xml in immutable.items():
        bookkeeping = [(node, node.attrib.pop(PROVENANCE_ATTR)) for node in original[i].iter(W + 't') if PROVENANCE_ATTR in node.attrib]
        try:
            if etree.tostring(original[i]) != xml:
                raise ValueError('A read-only template section was modified.')
        finally:
            for node, value in bookkeeping:
                node.set(PROVENANCE_ATTR, value)
    extracted['report_trace'] = trace
    contents['word/document.xml'] = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
    styles = etree.fromstring(contents['word/styles.xml'], PARSER)
    for category, ident in STYLES.items():
        if not styles.xpath('w:style[@w:styleId=$ident]', namespaces=NS, ident=ident):
            style = etree.SubElement(styles, W+'style', {W+'type': 'character', W+'styleId': ident})
            etree.SubElement(style, W+'name').set(W+'val', ORIGINS[category])
            etree.SubElement(style, W+'basedOn').set(W+'val', 'DefaultParagraphFont')
    contents['word/styles.xml'] = etree.tostring(styles, xml_declaration=True, encoding='UTF-8', standalone=True)
    settings = etree.fromstring(contents['word/settings.xml'], PARSER)
    update = settings.find(W+'updateFields')
    if update is None:
        update = etree.SubElement(settings, W+'updateFields')
    update.set(W+'val', 'true')
    contents['word/settings.xml'] = etree.tostring(settings, xml_declaration=True, encoding='UTF-8', standalone=True)
    extracted['confidentiality'] = sanitize_docx(contents, source_records=[*extracted.get('source_records', []), *artifacts])
    safe_root = etree.fromstring(contents['word/document.xml'], PARSER)
    extracted['content_provenance'] = collect_provenance(safe_root)
    contents['word/document.xml'] = etree.tostring(safe_root, xml_declaration=True, encoding='UTF-8', standalone=True)
    validate_docx_confidentiality(contents)
    with ZipFile(target, 'w', ZIP_DEFLATED) as output:
        for name, data in contents.items():
            output.writestr(name, data)
    from .validation import validate_report
    extracted['report_validation'] = validate_report(target, extracted)
    return (sum(r['status'] in {'missing', 'review'} for r in resolved.values()) + int(asset_pending)
            + int(not artifacts) + int(documentation['status'] != 'matched'))

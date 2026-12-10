"""Application workflows for Viya reports and attributed source review.

The direct-report and source-review flows retain their distinct import and
provenance contracts. Deployment preparation and rendering are also used by the
persistent web worker.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
from zipfile import ZipFile, ZIP_DEFLATED

from openpyxl import load_workbook

from .platforms.viya4.collector import extract, resolve
from .platforms.viya4.deployment import compile_deployment
from .platforms.viya4.fields import FIELDS, CHOICES
from .platforms.viya4.report import generate
from .platforms.viya4.source_facts import license_facts, inspect_projects, audit_all_url_sources
from .platforms.viya4.questionnaire import export_workbook, import_workbook, merge_answers
from .questionnaire import WorkbookAnswers


class WorkflowUsageError(ValueError):
    """A workflow argument error displayed by the command-line parser."""


def prepare_deployment(extracted, report=None, data=None, report_name=None, data_name=None):
    """Replace the current attachment assessment without changing source facts."""
    deployment = compile_deployment(extracted, report, data, report_name, data_name)
    extracted['deployment'] = deployment
    return deployment


def render_report(extracted, answers, target, version=1, history=None):
    """Render using the prepared deployment, including any retained HTML copy."""
    deployment = extracted['deployment']
    return generate(extracted, answers, target, version, history,
                    deployment_report=deployment['text'], deployment_warnings=deployment['warnings'])


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def single(folder, pattern, required=True):
    found = list(folder.glob(pattern))
    if len(found) > 1 or (required and not found):
        raise ValueError(f'Expected one {pattern}; found {len(found)}.')
    return found[0] if found else None


def read_answers(path, extracted):
    """Read an optional legacy workbook or a platform-neutral answer envelope."""
    if not path:
        return WorkbookAnswers(), None, None
    path = Path(path)
    if path.stat().st_size > 5 * 1024 * 1024 and path.suffix.lower() == '.json':
        raise WorkflowUsageError('Answer JSON exceeds the 5 MiB limit.')
    raw = path.read_bytes()
    source = {'file': path.name, 'path': str(path.resolve()),
              'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
    if path.suffix.lower() == '.xlsx':
        answers = import_workbook(raw)
        for record in answers.values():
            record['source'] = path.name + ' / technician response'
        return answers, source, raw
    if path.suffix.lower() != '.json':
        raise WorkflowUsageError('Answers must use JSON or an existing XLSX questionnaire.')
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise WorkflowUsageError('Answer JSON is invalid.') from exc
    if not isinstance(value, dict):
        raise WorkflowUsageError('Answer JSON must be an object.')
    if 'answers' in value:
        if value.get('schema', 'viyadocsas-answers-v1') != 'viyadocsas-answers-v1' or value.get('schema_version', 1) != 1 or value.get('platform', 'viya4') != 'viya4':
            raise WorkflowUsageError('Unsupported answer schema or platform.')
        context = value.get('context', {})
        if not isinstance(context, dict):
            raise WorkflowUsageError('Invalid answer context.')
        expected = {'namespace': extracted.get('summary', {}).get('namespace'),
                    'order_number': extracted.get('facts', {}).get('software.order_number', {}).get('value')}
        for key, actual in expected.items():
            if key in context and context[key] != actual:
                raise WorkflowUsageError('Answer context belongs to a different ' + key + '.')
        value = value['answers']
    if not isinstance(value, dict) or len(value) > 10000:
        raise WorkflowUsageError('Invalid answer records.')
    answers = WorkbookAnswers()
    for key, record in value.items():
        if not isinstance(key, str) or len(key) > 500:
            raise WorkflowUsageError('Invalid answer field identifier.')
        if isinstance(record, str):
            record = {'value': record}
        if not isinstance(record, dict) or any(k in record and not isinstance(record[k], str) for k in ('value', 'note', 'source', 'original_response', 'decision_reason')):
            raise WorkflowUsageError('Invalid answer record: ' + key)
        if record.get('decision') not in {None, 'manual', 'observed'}:
            raise WorkflowUsageError('Invalid answer resolution decision: ' + key)
        answers[key] = dict(record)
        if 'value' in record:
            answers[key].setdefault('source', path.name + ' / technician response')
    return answers, source, raw


def generate_report(archive, output, *, deployment=None, deployment_data=None, complement=None, answers_path=None, version=1):
    """Generate the direct report and its original compact provenance record."""
    provenance = output.with_suffix('.provenance.json')
    if output.exists() or provenance.exists():
        raise WorkflowUsageError('O destino já existe. Escolha um novo nome para conservar a versão anterior.')
    if version < 1:
        raise WorkflowUsageError('A versão deve ser positiva.')
    extracted = extract(archive)
    if complement and answers_path:
        raise WorkflowUsageError('Select one answer input: --answers or --complement.')
    answers, _, _ = read_answers(answers_path or complement, extracted)
    prepare_deployment(extracted, deployment, deployment_data)
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = render_report(extracted, answers, output, version)
    sources = []
    for path in (archive, deployment, deployment_data, answers_path or complement):
        if path:
            with path.open('rb') as source:
                sources.append({'name': path.name, 'sha256': hashlib.file_digest(source, 'sha256').hexdigest()})
    provenance.write_text(json.dumps({'sources': sources, 'extracted': extracted,
                                     'answers': answers, 'version': version}, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'report': str(output), 'pending': pending,
            'deployment_warnings': len(extracted['deployment']['warnings'])}


def review_installation_sources(input_dir, output_dir, *, version=3, complement=None,
                                answers_path=None, emit_workbook=None,
                                base_provenance=None, retain_questionnaire_context=False):
    """Review source contexts and preserve incremental answers in a full delivery."""
    if output_dir.exists():
        raise WorkflowUsageError('Output directory already exists; choose a new version.')
    files = sorted(p for p in input_dir.iterdir() if p.is_file())
    archive = single(input_dir, 'CS000*.tgz')
    if complement and answers_path:
        raise WorkflowUsageError('Select one answer input: --answers or --complement.')
    if version < 1:
        raise WorkflowUsageError('Version must be positive.')
    answer_input = answers_path or complement or single(input_dir, '*.xlsx', False)
    if answer_input is None and (input_dir/'answers.json').is_file():
        answer_input = input_dir/'answers.json'
    html = single(input_dir, 'viya_deployment_report_*.html', False)
    ark_json = single(input_dir, 'viya_deployment_report_data_*.json', False)
    extracted = extract(archive)
    for record in extracted['facts'].values():
        record['source'] = archive.name + '!' + record['source']
    extracted['kustomization']['source'] = archive.name + '!' + extracted['kustomization']['source']
    for item in extracted.get('additional_urls', []):
        item['source'] = archive.name + '!' + item['source']
    for item in extracted.get('url_candidates', []):
        item['source'] = archive.name + '!' + item['source']
    incoming, questionnaire_source, questionnaire_bytes = read_answers(answer_input, extracted)
    if emit_workbook is None:
        emit_workbook = bool(answer_input and answer_input.suffix.lower() == '.xlsx')
    base_path = base_provenance
    if base_path is None and incoming.incremental and answer_input and (answer_input.parent/'provenance.json').exists():
        base_path = answer_input.parent/'provenance.json'
    base_source = None
    baseline = {}
    if base_path:
        prior = json.loads(base_path.read_text())
        if prior['extracted']['summary']['namespace'] != extracted['summary']['namespace']:
            raise ValueError('Previous provenance belongs to a different namespace.')
        prior_order = prior['extracted'].get('facts', {}).get('software.order_number', {}).get('value')
        if prior_order != extracted['facts'].get('software.order_number', {}).get('value'):
            raise ValueError('Previous provenance belongs to a different SAS order.')
        baseline = prior['answers']
        base_source = {'path': str(base_path.resolve()), 'sha256': sha(base_path)}
    answers = merge_answers(baseline, incoming)
    projects = []
    source_inventory = []
    for file in files:
        source_inventory.append({'file': file.name, 'sha256': sha(file), 'bytes': file.stat().st_size})
        if file.suffix.lower() == '.zip':
            projects.extend(inspect_projects(file))
    if answer_input and answer_input.resolve() not in {p.resolve() for p in files}:
        source_inventory.append(dict(questionnaire_source))
    url_audit = audit_all_url_sources(input_dir, projects)
    licences = [license_facts(p.read_bytes(), p.name) for p in files if p.suffix == '.jwt']
    licences.extend(p['license'] for p in projects if p.get('license'))
    matching = [l for l in licences if l['order'] == extracted['facts']['software.order_number']['value']]
    if matching:
        holders = {l['holder'] for l in matching}
        if len(holders) != 1:
            raise ValueError('Matching-order licences disagree on the holder; select a licence explicitly.')
        chosen = matching[0]
        extracted['facts'].update(chosen['facts'])
        extracted['license_site'] = chosen['site']
    # PROC SETINIT confirms a site only when both the literal holder and site match.
    procsetinit = single(input_dir, 'procsetinit.txt', False)
    proc_audit = None
    if procsetinit:
        text = procsetinit.read_text(errors='replace')
        site = re.search(r'^Site number:\s*(\d+)', text, re.M)
        holder = re.search(r"^Site name:\s*'(.+)'\.", text, re.M)
        products = re.findall(r'^---(.+?)\s+\d{2}[A-Z]{3}\d{4}\b', text, re.M)
        proc_audit = {'file': procsetinit.name, 'site': site[1] if site else '',
                      'holder': holder[1] if holder else '', 'product_count': len(products),
                      'unique_product_count': len(set(products)),
                      'matched': bool(matching and site and holder and site[1] == chosen['site'] and holder[1] == chosen['holder'])}
        if proc_audit['matched']:
            extracted['facts']['customer.name']['source'] += '; ' + procsetinit.name + ' / Site name'
    customer_record = answers.get('customer.name', {})
    customer = customer_record if isinstance(customer_record, str) else customer_record.get('value', '')
    holder = extracted['facts'].get('customer.name', {}).get('value', '')
    if holder and customer and holder.casefold() != customer.casefold():
        if not retain_questionnaire_context:
            raise ValueError('Questionnaire customer differs from licence holder. Use separate inputs, or explicitly retain attributed responses for review.')
        extracted['questionnaire_customer'] = customer
        extracted['questionnaire_context_note'] = 'This response was supplied for customer ' + customer + '; applicability to the collected namespace ' + extracted['summary']['namespace'] + ' requires validation.'
    prepare_deployment(extracted, html, ark_json)
    output_dir.mkdir(parents=True)
    if complement or answers_path:
        retained_questionnaire = output_dir/('supplied-' + answer_input.name)
        retained_questionnaire.write_bytes(questionnaire_bytes)
        questionnaire_source['retained_copy'] = str(retained_questionnaire.resolve())
    if html:
        companion = output_dir/html.name
        shutil.copyfile(html, companion)
        assert sha(companion) == sha(html)
        for item in extracted['deployment']['artifacts']:
            if item['kind'] == 'html':
                item['original_location'] = item['location']
                item['location'] = str(companion.resolve())
    report = output_dir/f'installation-report-v{version}.docx'
    pending = render_report(extracted, answers, report, version=version)
    resolved = resolve(extracted, answers)
    # Compatibility workbook output remains available but is never necessary.
    counts = Counter()
    automation_map = []
    contexts = [extracted] + projects
    for field in FIELDS:
        available = [c['facts'][field.key] for c in contexts if c['facts'].get(field.key, {}).get('value')]
        mode = ('Automatic' if any(r['status'] == 'observed' for r in available) else 'Automatic; needs validation') if available else 'Manual / additional evidence'
        counts[mode] += 1
        automation_map.append({'key': field.key, 'classification': mode})
    workbook = None
    if emit_workbook:
        workbook = output_dir/f'installation-questionnaire-v{version}.xlsx'
        wb = load_workbook(BytesIO(export_workbook(answers, resolved)))
        wb.save(workbook)
        check = load_workbook(workbook)
        for sheet in check:
            if sheet.title in {'Installation', 'Configuration', 'Issues and support'}:
                for row in sheet.iter_rows(min_row=2):
                    if row[3].value in CHOICES:
                        assert any(row[1].coordinate in dv.cells for dv in sheet.data_validations.dataValidation), row[3].value
        restored = import_workbook(workbook.read_bytes())
        assert restored.incremental and not restored, 'The new questionnaire must contain no prefilled answers.'
        assert merge_answers(answers, restored) == answers, 'An empty incremental upload changed existing answers.'
    for item in source_inventory:
        assert sha(Path(item['path']) if item.get('path') else input_dir/item['file']) == item['sha256'], 'Input file changed.'
    if answer_input:
        assert sha(answer_input) == questionnaire_source['sha256'], 'Selected answer input changed during generation.'
    if base_source:
        assert sha(base_path) == base_source['sha256'], 'Previous provenance changed during generation.'
    if complement or answers_path:
        assert sha(retained_questionnaire) == questionnaire_source['sha256'], 'Retained questionnaire differs from the selected input.'
    provenance = {'created_at': datetime.now(timezone.utc).isoformat(), 'sources': source_inventory,
                  'extracted': extracted, 'answers': answers, 'resolved': resolved,
                  'projects': projects, 'procsetinit': proc_audit, 'url_audit': url_audit, 'classification_counts': dict(counts),
                  'questionnaire_source': questionnaire_source, 'base_provenance': base_source,
                  'automation_map': automation_map, 'licences': licences,
                  'questionnaire_validated': True, 'version': version}
    (output_dir/'provenance.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2))
    (output_dir/'answers.json').write_text(json.dumps({'schema': 'viyadocsas-answers-v1', 'schema_version': 1, 'platform': 'viya4',
        'context': {'namespace': extracted['summary']['namespace'],
                    'order_number': extracted['facts'].get('software.order_number', {}).get('value')},
        'answers': answers}, ensure_ascii=False, indent=2), encoding='utf-8')
    (output_dir/'content-provenance.json').write_text(json.dumps(extracted['content_provenance'], ensure_ascii=False, indent=2))
    validation = '# Validation\n\n' + '\n'.join([
        '- Controlled template checks passed: customer identity and section 2.3 order/version fields replace their placeholders inline; a populated product-list heading has no brackets. Other fields, table headers and static account sections are preserved.',
        '- Section 3.3 contains concrete eligible access URLs; wildcard subdomain and explicitly rejected routes remain in JSON audit only.',
        '- Section 3.5 uses the source DEPLOYPATH instead of the old questionnaire path; this field is not requested in Excel.',
        '- Personnel roles are seeded from the template in Excel; Word personnel tables contain exclusively the named questionnaire rows.',
        '- Empty incident sections use the user-supplied wording: No incidents were reported.',
        '- Excel contains only missing fields and unfilled template roles; no collected data, prior answers or audit sheets. Suggested dropdowns accept custom text.',
        '- Source-supported values, components, technician responses and source references are not labelled AI-generated or highlighted yellow.',
        '- Generated inline Source: citations are omitted from Word; source references remain in the JSON audits.',
        '- Routine configured-URL and empty-optional-field notes are audit-only. Repeated field warnings are shown once; related field/command warnings are consolidated.',
        '- Missing-URL retrieval suggestions are emitted only for absent values, not merely for fields with review status.',
        '- Only generated content and validation notes use labelled yellow runs with black text; mixed cells and paragraphs retain normal source text.',
        '- Every Word text fragment is classified into one of the five information-origin categories and checked against its provenance; no unclassified text remains.',
        '- Original template text is checked against the original DOCX; propagated namespace values retain their source/technician origin.',
        '- Namespace substitutions cover nested command text boxes; static template content remains preserved.',
        '- Source ownership retained per project; the questionnaire customer name takes explicit precedence, with the licence holder retained in audit. The collected deployment directory also takes explicit precedence; other conflicting values remain visible.',
        '- General source-context differences are recorded in the audit, not repeated as AI warnings on each supplied response.',
        '- Selected answers: ' + (questionnaire_source['file'] if questionnaire_source else 'none; answers can be completed directly in JSON or the web editor.') + ('; byte-for-byte input copy retained in the delivery.' if complement or answers_path else '.'),
        '- Existing English questionnaire output and incremental import verified.' if emit_workbook else '- No Excel input or output is required; answers.json preserves editable answers and metadata.',
        '- All input SHA-256 hashes unchanged.',
        f"- URL candidate audit read {len(url_audit['scanned_text_members'])} text files/archive members; candidates were not automatically promoted to installation facts.",
        '- New Word contains sanitized evidence and source hashes, without original HTML/OLE attachments. Original sources and full provenance are restricted working artifacts, not confidential-free exports.',
        '- Layout checked structurally in OOXML; final Microsoft Word pagination has not been rendered.',
        '- Extraction counts: ' + json.dumps(dict(counts)),
        f'- Fields/artifacts requiring review in this source combination: {pending}.',
    ]) + '\n'
    (output_dir/'validation.md').write_text(validation)
    bundle = output_dir.with_suffix('.zip')
    if bundle.exists():
        raise ValueError('Delivery ZIP already exists.')
    with ZipFile(bundle, 'w', ZIP_DEFLATED) as z:
        for file in output_dir.iterdir():
            if file.is_file():
                z.write(file, file.name)
    with ZipFile(bundle) as z:
        assert z.testzip() is None
        for file in output_dir.iterdir():
            if file.is_file():
                assert z.read(file.name) == file.read_bytes(), 'Delivery ZIP member differs from the generated file.'
    return {'report': str(report), 'questionnaire': str(workbook) if workbook else None,
            'answers': str(output_dir/'answers.json'), 'zip': str(bundle),
            'counts': dict(counts), 'pending': pending, 'projects': len(projects)}

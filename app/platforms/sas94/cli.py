"""Local SAS 9.4 evidence, consolidation and experimental report workflows.

This platform command does not change the Viya web application's job contract.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill


def _json(path, value):
    from app.json_storage import write_json_artifact
    from .evidence import write_collection_json
    value = _mapping_source_catalog(value)
    path = Path(path)
    if path.name == 'collection.json':
        return write_collection_json(value, path)
    return write_json_artifact(path, value, compress=path.name != 'manifest.json', default=str)


def _mapping_source_catalog(value):
    """Serialize each mapping's complete source closure, keeping list format.

    The normalized collection retains the full catalog. Mapping consumers can
    still resolve every source_id locally, including nested related_sources;
    unrelated installation inputs need not be repeated in every section file.
    """
    if not isinstance(value, dict):
        return value
    if not isinstance(value.get('source_catalog'), list):
        # Targeted revision results nest their page_mapping. Do not traverse
        # normalized fact/inventory lists or copy the complete evidence bundle.
        changed = {key: _mapping_source_catalog(child) for key, child in value.items()
                   if isinstance(child, dict)}
        return ({**value, **changed} if any(child is not value[key] for key, child in changed.items()) else value)
    catalog = value['source_catalog']
    indexed = {row.get('id'): row for row in catalog if isinstance(row, dict) and row.get('id')}
    used, scanned = set(), set()
    stack = [item for key, item in value.items() if key != 'source_catalog']
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            for key, child in item.items():
                if key == 'source_id' and isinstance(child, str):
                    used.add(child)
                elif key == 'source_ids' and isinstance(child, list):
                    used.update(ident for ident in child if isinstance(ident, str))
                elif key != 'source_catalog':
                    stack.append(child)
        elif isinstance(item, (list, tuple)):
            stack.extend(item)
        if not stack:
            pending = (used & indexed.keys()) - scanned
            scanned.update(pending)
            stack.extend(indexed[ident] for ident in sorted(pending))
    # A pre-existing dangling mapping reference stays visible and cannot be
    # mistaken for successfully reduced/resolved provenance.
    missing = sorted(used - indexed.keys())
    result = {**value, 'source_catalog': [row for row in catalog if row.get('id') in used],
              'source_catalog_scope': 'referenced_sources_with_transitive_dependencies',
              'source_catalog_total_count': len(catalog)}
    if missing:
        result['source_catalog_unresolved_ids'] = missing
    return result


def _file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _unresolved_fields(coverage):
    complete = {'confirmed', 'filled', 'available', 'not_applicable', 'withheld',
                'generic', 'manual', 'provided', 'generated'}
    def standard_support(row):
        return (row.get('field') == 'support.entitlement_statement'
                and row.get('status') == 'standard' and row.get('method') == 'template_standard'
                and row.get('highlight') is False)
    return [row for row in coverage.get('fields', []) if row.get('required', True) and row.get('review_prompt') is not False
            and row.get('status') not in complete and not standard_support(row)]


def _text(value):
    if value is None:
        return ''
    text = json.dumps(value, ensure_ascii=False, default=str) if isinstance(value, (dict, list, tuple)) else str(value)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
    return text if len(text) <= 32000 else text[:31800] + '\n[Texto abreviado nesta célula; consultar o JSON completo da entrega.]'


def _workbook(path, sheets):
    """Audit tables are distinct from the Viya incremental questionnaire schema."""
    book = Workbook()
    book.remove(book.active)
    for name, headers, rows in sheets:
        sheet = book.create_sheet(name[:31])
        sheet.append(headers)
        for row in rows:
            sheet.append([_text(value) for value in row])
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        for row in sheet:
            for cell in row:
                # Source values are text, never executable spreadsheet formulas.
                if cell.value is not None:
                    cell.value = str(cell.value)
                    cell.data_type = 's'
                cell.alignment = Alignment(vertical='top', wrap_text=True)
                if cell.row == 1:
                    cell.fill = PatternFill('solid', fgColor='173D3B')
                    cell.font = Font(bold=True, color='FFFFFF')
        for cell in sheet[1]:
            sheet.column_dimensions[cell.column_letter].width = 45
    if Path(path).exists():
        raise ValueError('Refusing to replace an existing workbook.')
    book.save(path)


def read_answers(path):
    """Accept explicit JSON answers or the editable gap workbook from this CLI."""
    from .parsers import safe_value
    if path is None:
        return {}
    path = Path(path)
    if path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError('The answer file is too large.')
    if path.suffix.lower() != '.xlsx':
        value = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(value, dict):
            raise ValueError('Answers must be a JSON object keyed by field identifier.')
        if safe_value(value) != value:
            raise ValueError('Answers or their attribution contain sensitive or unsupported content.')
        fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
        return {key: {**(answer if isinstance(answer, dict) else {'value': answer}),
                      'source': {'path': str(path.resolve()), 'sha256': fingerprint, 'locator': 'answer:' + key}}
                for key, answer in value.items()}
    from zipfile import ZipFile
    with ZipFile(path) as archive:
        if len(archive.infolist()) > 1000 or sum(x.file_size for x in archive.infolist()) > 30 * 1024 * 1024:
            raise ValueError('The answer workbook exceeds the expansion limit.')
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        if 'Lacunas' not in book.sheetnames:
            raise ValueError('Use the Gap_Analysis.xlsx workbook produced by the SAS 9.4 workflow.')
        sheet = book['Lacunas']
        if sheet.max_row > 20000 or sheet.max_column > 20:
            raise ValueError('The answer workbook exceeds the row/column limit.')
        result = {}
        fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
        for number, cells in enumerate(sheet.iter_rows(min_row=2, max_col=8), 2):
            field, answer, note = cells[0], cells[6], cells[7]
            if any(cell.data_type == 'f' for cell in (field, answer, note)):
                raise ValueError('Use text, not spreadsheet formulas, in answers.')
            if answer.value is not None and str(answer.value).strip():
                key = str(field.value or '').strip()
                if not key or key in result:
                    raise ValueError('An answered field is missing its identifier or is duplicated.')
                if safe_value([key, str(answer.value), str(note.value or '')]) != [key, str(answer.value), str(note.value or '')]:
                    raise ValueError('Answers or their attribution contain sensitive or unsupported content.')
                result[key] = {'value': str(answer.value).strip(), 'note': str(note.value or '').strip(),
                               'reason': str(note.value or '').strip() or 'Resposta explícita do técnico.',
                               'source': {'path': str(path.resolve()), 'sha256': fingerprint,
                                          'locator': f'Lacunas!G{number}', 'row': number}}
        return result
    finally:
        book.close()


def _normal(field):
    from .template import normalize_field
    return normalize_field(str(field))


def _matrix(catalog, coverage):
    indexed = defaultdict(list)
    for field in coverage.get('fields', []):
        indexed[field.get('normalized_field') or _normal(field.get('field', ''))].append(field)
    rows = []
    for entry in catalog:
        row = dict(entry)
        matches = indexed.get(entry.get('normalized_field') or _normal(entry['field']), [])
        row['instances'] = [x.get('answer_key', x.get('field')) for x in matches]
        row['instance_status_counts'] = dict(Counter(x.get('status', 'unknown') for x in matches))
        row['evidence'] = [source for x in matches for source in x.get('sources', [])]
        row['state'] = ' / '.join(sorted(row['instance_status_counts'])) or 'not_instantiated_review_contract'
        rows.append(row)
    return rows


def _manifest(output, *, validated_document=None):
    records = []
    for item in sorted(Path(output).rglob('*')):
        if item.is_file():
            records.append({'path': item.relative_to(output).as_posix(), 'bytes': item.stat().st_size,
                            'sha256': _file_sha256(item)})
    if validated_document is not None:
        from ...documents.integrity import DocxIntegrityError
        name, digest = validated_document
        if not any(row['path'] == name and row['sha256'] == digest for row in records):
            raise DocxIntegrityError([{'code': 'DOCX_CHANGED_DURING_VALIDATION'}])
    _json(Path(output) / 'manifest.json', {'schema': 'sas94-delivery-v1', 'files': records,
                                        'created_at': datetime.now(timezone.utc).isoformat()})
    records.append({'path': 'manifest.json', 'sha256': _file_sha256(Path(output) / 'manifest.json')})
    with (Path(output) / 'SHA256SUMS').open('x', encoding='utf-8') as stream:
        stream.writelines(f'{row["sha256"]}  {row["path"]}\n' for row in records)


def _evidence_markdown(bundle, coverage):
    """Readable case analysis derived from the same validated evidence as Word."""
    def cell(value):
        return _text(value).replace('|', '\\|').replace('\n', '<br>')
    sources, facts = bundle.get('sources', []), bundle.get('facts', [])
    findings = bundle.get('validation', {})
    lines = ['# Análise da evidência', '',
             f'Cliente/projeto: {cell(bundle.get("client"))}. Ambiente: {cell(bundle.get("environment"))}.', '',
             f'{sum(s.get("parser") != "operator_context" for s in sources)} fontes de recolha/ficheiros '
             f'e {sum(s.get("parser") == "operator_context" for s in sources)} declarações do operador; '
             f'{len(facts)} observações; {len(bundle.get("hosts", []))} hosts explicitamente identificados.', '',
             'Uma observação confirmada tem suporte na fonte. A sua classe distingue configuração registada, '
             'planeamento, inventário, licença fornecida e consulta operacional. Estes conceitos não são equivalentes.', '',
             '## Ficheiros analisados', '', '| Ficheiro | Parser | Estado | Observações |', '| --- | --- | --- | --- |']
    counts = Counter(f.get('source', {}).get('source_id') for f in facts)
    for source in sources:
        lines.append('| ' + ' | '.join(cell(x) for x in [source.get('relative_path', source.get('path')),
            source.get('parser'), source.get('status'), counts.get(source.get('id'), 0)]) + ' |')
    lines += ['', 'Hashes, linhas/chaves XML, comandos e valores completos constam de `Evidence_Inventory.xlsx` e `collection.json`.', '',
              '## Âmbito e inventários', '']
    for host in bundle.get('hosts', []):
        lines.append(f'- Host `{cell(host.get("hostname"))}`; FQDN `{cell(host.get("fqdn"))}`; origem da identidade: `{cell(host.get("identity_basis"))}`.')
    lines += ['', '| Coleção | Registos |', '| --- | --- |']
    for family, rows in bundle.get('inventories', {}).items():
        lines.append(f'| {cell(family)} | {len(rows)} |')
    lines += ['', 'Os registos mantêm ficheiro/âmbito: contagens entre inventários não são uma contagem de produtos únicos instalados. '
              'Inventários sem identificação física permanecem ligados à fonte. Licenças fornecidas não provam aplicação '
              'nem hardware; máquinas do plano não são automaticamente servidores existentes.', '', '## Diferenças e limites', '',
              f'- Conflitos de valores: {len(findings.get("conflicts", []))}.',
              f'- Grupos de observações repetidas: {len(findings.get("duplicate_observations", []))}.']
    for comparison in findings.get('inventory_comparisons', []):
        lines.append('- Comparação de inventários: `' + cell(comparison) + '`.')
    errors = [f for f in facts if f.get('status') in {'error', 'conflict', 'not_found'}]
    for fact in errors:
        source = fact.get('source', {})
        lines.append(f'- `{cell(fact.get("key"))}`: {cell(fact.get("status"))}; '
                     f'fonte `{cell(source.get("relative_path", source.get("path")))}`; `{cell(source.get("locator"))}`.')
    lines += ['', 'Consultar `Validation_Report.json` para os achados completos. Não foi executado código SAS fornecido '
              'com as fontes. `Instructions.html` e o Word de exemplo não são origens de valores da instalação.', '',
              '## Cobertura efetiva do relatório', '', '| Secção | Estado | Preenchidos | Por confirmar |', '| --- | --- | --- | --- |']
    for section in coverage.get('sections', []):
        lines.append('| ' + ' | '.join(cell(section.get(k)) for k in ['section', 'status', 'populated', 'missing']) + ' |')
    lines += ['', 'As contagens são ocorrências no relatório, não factos independentes. A matriz cobre todos os campos '
              'do template; `Gap_Analysis.xlsx` identifica cada lacuna, âmbito e método de recolha. '
              'A integridade do pacote e a geração local não certificam o funcionamento da instalação SAS.', '']
    return '\n'.join(lines)


def publish(bundle, output, *, generate=True, answers=None, template=None, website=None, logo_manifest=None,
            source_paths=()):
    """Produce a reviewable delivery in a new directory, retaining all evidence."""
    from .evidence import validate_bundle
    from .template import coverage_catalog, load_contract
    from .report import Resolver
    from .processing import generate as generate_document
    from .document_history import report_filename
    from .branding import prepare_branding
    if website is not None or logo_manifest is not None:
        bundle, logo = prepare_branding(bundle, website=website, logo_manifest=logo_manifest)
    else:
        logo = None

    output = Path(output)
    if output.exists():
        raise ValueError('The output directory already exists; choose a new revision.')
    checks = validate_bundle(bundle)
    if not checks['passed']:
        raise ValueError('The evidence bundle failed validation; no report was generated.')
    output.mkdir(parents=True, exist_ok=False)
    if generate and logo is None:
        from .logo_acquisition import publication_branding
        bundle, logo = publication_branding(bundle, output / 'branding')
    _json(output / 'collection.json', bundle)
    _json(output / 'Evidence_Validation.json', checks)
    _json(output / 'Template_Structure.json', load_contract())
    catalog = coverage_catalog()
    document_path = output / report_filename(Resolver(bundle, answers or {}))
    if generate:
        rendered = generate_document(bundle, document_path, answers=answers or {},
                                     source_paths=source_paths, template_path=template, logo=logo)
    else:
        # Use the same resolver for coverage; the temporary document is discarded.
        with tempfile.TemporaryDirectory(prefix='sas94-coverage-') as directory:
            rendered = generate_document(bundle, Path(directory) / 'coverage.docx',
                                         answers=answers or {}, source_paths=source_paths,
                                         template_path=template, logo=logo)
    coverage = rendered.get('coverage', {'fields': [], 'sections': [], 'summary': {}})
    matrix = _matrix(catalog, coverage)
    _json(output / 'Template_Coverage_Matrix.json', matrix)
    _json(output / 'Coverage_Report.json', coverage)
    if rendered.get('cover_diagnostics'):
        _json(output / 'Cover_Diagnostics.json', rendered['cover_diagnostics'])
    if rendered.get('page_mapping'):
        from .cover import mapping_markdown
        _json(output / 'Page_01_Mapping.json', rendered['page_mapping'])
        (output / 'Page_01_Mapping.md').write_text(mapping_markdown(rendered['page_mapping']), encoding='utf-8')
    if rendered.get('software_order_mapping'):
        from .software_order import mapping_markdown as order_mapping_markdown
        _json(output / 'Software_Order_Mapping.json', rendered['software_order_mapping'])
        (output / 'Software_Order_Mapping.md').write_text(order_mapping_markdown(rendered['software_order_mapping']), encoding='utf-8')
    if rendered.get('engagement_mapping'):
        from .engagement import mapping_markdown as engagement_markdown
        _json(output / 'Page_08_Mapping.json', rendered['engagement_mapping'])
        (output / 'Page_08_Mapping.md').write_text(engagement_markdown(rendered['engagement_mapping']), encoding='utf-8')
    if rendered.get('licensing_mapping'):
        from .licensing import mapping_markdown as licensing_markdown
        _json(output / 'Page_09_Mapping.json', rendered['licensing_mapping'])
        (output / 'Page_09_Mapping.md').write_text(licensing_markdown(rendered['licensing_mapping']), encoding='utf-8')
    if rendered.get('architecture_mapping'):
        from .architecture import mapping_markdown as architecture_markdown
        _json(output / 'Page_10_Mapping.json', rendered['architecture_mapping'])
        (output / 'Page_10_Mapping.md').write_text(architecture_markdown(rendered['architecture_mapping']), encoding='utf-8')
    if rendered.get('installation_introductions_mapping'):
        from .installation import mapping_markdown as installation_markdown
        mapping = rendered['installation_introductions_mapping']
        _json(output / 'Page_10_Installation_Mapping.json', mapping)
        (output / 'Page_10_Installation_Mapping.md').write_text(installation_markdown(mapping), encoding='utf-8')
    if rendered.get('installation_distribution_mapping'):
        from .installation_distribution import mapping_markdown as distribution_markdown
        mapping = rendered['installation_distribution_mapping']
        _json(output / 'Page_11_Mapping.json', mapping)
        (output / 'Page_11_Mapping.md').write_text(distribution_markdown(mapping), encoding='utf-8')
    if rendered.get('document_history_mapping'):
        from .document_history import mapping_markdown as history_markdown
        _json(output / 'Page_06_Mapping.json', rendered['document_history_mapping'])
        (output / 'Page_06_Mapping.md').write_text(history_markdown(rendered['document_history_mapping']), encoding='utf-8')
    if rendered.get('product_folders_mapping'):
        _json(output / 'Product_Folders_Mapping.json', rendered['product_folders_mapping'])
    if rendered.get('remaining_sections_mapping'):
        from .remaining_sections import mapping_markdown
        _json(output / 'Remaining_Sections_Mapping.json',rendered['remaining_sections_mapping'])
        (output / 'Remaining_Sections_Mapping.md').write_text(mapping_markdown(rendered['remaining_sections_mapping']),encoding='utf-8')
    if rendered.get('key_configuration_mapping'):
        _json(output / 'Key_Configuration_Mapping.json', rendered['key_configuration_mapping'])
        from .key_configuration import mapping_markdown
        (output / 'Key_Configuration_Mapping.md').write_text(mapping_markdown(rendered['key_configuration_mapping']), encoding='utf-8')
    if rendered.get('log_locations_mapping'):
        from .log_locations import mapping_markdown as logs_markdown
        _json(output / 'Log_Locations_Mapping.json', rendered['log_locations_mapping'])
        (output / 'Log_Locations_Mapping.md').write_text(logs_markdown(rendered['log_locations_mapping']), encoding='utf-8')
    if rendered.get('product_repositories_mapping'):
        _json(output / 'Product_Repositories_Mapping.json', rendered['product_repositories_mapping'])
        from .product_repositories import mapping_markdown
        (output / 'Product_Repositories_Mapping.md').write_text(mapping_markdown(rendered['product_repositories_mapping']), encoding='utf-8')
    if rendered.get('hotfixes_mapping'):
        from .hotfixes import mapping_markdown as hotfixes_markdown
        _json(output / 'Hotfixes_Mapping.json', rendered['hotfixes_mapping'])
        (output / 'Hotfixes_Mapping.md').write_text(hotfixes_markdown(rendered['hotfixes_mapping']), encoding='utf-8')
    if rendered.get('general_summary_mapping'):
        from .general_summary import mapping_markdown as summary_markdown
        _json(output / 'General_Summary_Mapping.json', rendered['general_summary_mapping'])
        (output / 'General_Summary_Mapping.md').write_text(summary_markdown(rendered['general_summary_mapping']), encoding='utf-8')
    _json(output / 'provenance.json', rendered.get('provenance', {}))
    validation = {'evidence': checks, 'evidence_findings': bundle.get('validation', {}),
                  'document': rendered.get('validation', {}),
                  'execution_scope': 'Evidence parsing and document generation; not a live validation of the supplied installation.',
                  'real_server_checks_required': ['Operating-system inventory on each source host',
                                                  'Configured SAS runtime and metadata session queries',
                                                  'Application access/authentication and backup/restore tests where required']}
    _json(output / 'Validation_Report.json', validation)
    by_normal = {entry.get('normalized_field', entry['field']): entry for entry in catalog}
    gaps = _unresolved_fields(coverage)
    _json(output / 'Gap_Analysis.json', gaps)
    _workbook(output / 'Template_Coverage_Matrix.xlsx', [('Rastreabilidade',
        ['Secção do documento', 'Campo', 'Informação necessária', 'Origem', 'Componente SAS', 'Método de recolha', 'Estado', 'Validação', 'Pergunta manual', 'Evidência'],
        [[r.get('section'), r['field'], r.get('information'), r.get('origin'), r.get('component'),
          r.get('collection_method'), r['state'], r.get('validation'), r.get('manual_question'), r.get('evidence')] for r in matrix])])
    gap_rows = []
    for row in gaps:
        source = by_normal.get(row.get('normalized_field') or _normal(row.get('field', '')), {})
        gap_rows.append([row.get('answer_key', row.get('field')), row.get('section', source.get('section')), source.get('information'),
                         row.get('status'), source.get('collection_method'), source.get('manual_question'), '', '',
                         row.get('row_context'), row.get('host'), row.get('location')])
    _workbook(output / 'Gap_Analysis.xlsx', [('Lacunas',
        ['Campo', 'Secção', 'Informação', 'Estado', 'Como recolher', 'Pergunta / confirmação', 'Resposta do técnico', 'Nota / origem',
         'Contexto da linha', 'Servidor', 'Local no template'], gap_rows)])
    facts = bundle.get('facts', [])
    sources = bundle.get('sources', [])
    _workbook(output / 'Evidence_Inventory.xlsx', [
        ('Fontes', ['ID', 'Ficheiro', 'SHA256', 'Tipo', 'Estado'],
         [[s.get('id', s.get('source_id')), s.get('path'), s.get('sha256'), s.get('parser', s.get('type')), s.get('status')] for s in sources]),
        ('Factos', ['Campo', 'Valor', 'Âmbito', 'Estado', 'Classe de evidência', 'Origem'],
         [[f.get('key'), f.get('value'), f.get('scope'), f.get('status'), f.get('evidence_class'), f.get('source')] for f in facts])])
    (output / 'Evidence_Analysis.md').write_text(_evidence_markdown(bundle, coverage), encoding='utf-8')
    (output / 'Gap_Analysis.md').write_text(
        '# Gap analysis\n\n'
        f'This rendering has {len(gaps)} required unresolved field instances. These are not independent facts: '
        'a fact may appear in several report locations or host contexts.\n\n'
        'Gap_Analysis.xlsx gives the exact field, section, collection method and manual question. '
        'Fill only supported answers in the technician response column. Do not provide passwords, tokens or private keys. '
        'Pass that workbook with --answers in a new review/generation revision.\n\n'
        'Missing observations and inferred source bindings require further evidence. '
        'Client contacts, intervention history, reasons for customizations and contractual support need explicit records or responses. '
        'Use the Linux collector for host evidence and the existing SAS programs for configured-session observations.\n', encoding='utf-8')
    (output / 'README.md').write_text(
        '# SAS 9.4 evidence and experimental report\n\n'
        f'Start with {document_path.name} when present, Template_Coverage_Matrix.xlsx and Gap_Analysis.xlsx. '
        'Coverage_Report.json distinguishes complete, partial and missing sections. '
        'provenance.json traces inserted report values; collection.json retains the normalized observations.\n\n'
        'The report uses the controlled template. Missing facts are yellow; source-supported values and generic text are not. '
        'Repeated server/license blocks follow the observed topology. This can change the number of tables and pages compared with the reference example.\n\n'
        'Validation_Report.json describes performed checks and limits. A local parser or rendering test is not execution on a SAS server. '
        'Review pagination in Microsoft Word before final acceptance. Existing deliveries are never overwritten.\n', encoding='utf-8')
    _manifest(output, validated_document=(document_path.name, rendered['validation']['document_validation']['document_sha256'])
              if generate else None)
    return {'output': str(output.resolve()), 'sources': len(sources),
            'input_sources': sum(s.get('parser') != 'operator_context' for s in sources), 'facts': len(facts),
            'template_fields': len(catalog), 'pending_instances': len(gaps),
            'document': str(document_path.resolve()) if generate else None}


def configure_parser(parser):
    actions = parser.add_subparsers(dest='sas94_action', required=True)
    remaining = actions.add_parser('remaining-sections',help='Revise 4.1.7 through the final support/training section; preserve earlier sections')
    remaining.add_argument('collection',type=Path)
    remaining.add_argument('base_document',type=Path)
    remaining.add_argument('output',type=Path)
    remaining.add_argument('--answers',type=Path)
    remaining.add_argument('--section',dest='sections',action='append',
                           choices=('ports','webapps','custom','services','libraries','identities','groups','va','balancing','urls','backup','support'),
                           help='Revise only this section; repeat to select several. Default: all remaining sections.')
    logs = actions.add_parser('log-locations', help='Revise only 4.1.6 using recorded log destinations')
    logs.add_argument('collection', type=Path)
    logs.add_argument('base_document', type=Path)
    logs.add_argument('output', type=Path)
    repositories = actions.add_parser('product-repositories', help='Revise only 4.1.5 using sourced product repositories')
    repositories.add_argument('collection', type=Path)
    repositories.add_argument('base_document', type=Path)
    repositories.add_argument('output', type=Path)
    configuration = actions.add_parser('key-configuration', help='Revise only 4.1.4 using original tier specifications')
    configuration.add_argument('collection', type=Path)
    configuration.add_argument('base_document', type=Path)
    configuration.add_argument('output', type=Path)
    folders = actions.add_parser('product-folders', help='Restore original 4.1.2 prose and boundaries; preserve sourced cells')
    folders.add_argument('collection', type=Path)
    folders.add_argument('base_document', type=Path)
    folders.add_argument('output', type=Path, help='New delivery directory')
    hotfixes = actions.add_parser('hotfixes', help='Revise only SAS Product Hot Fixes installed (4.1.3)')
    hotfixes.add_argument('collection', type=Path)
    hotfixes.add_argument('base_document', type=Path)
    hotfixes.add_argument('output', type=Path, help='New delivery directory')
    summary = actions.add_parser('general-summary', help='Revise only Configuration Details / General Summary')
    summary.add_argument('collection', type=Path)
    summary.add_argument('base_document', type=Path)
    summary.add_argument('output', type=Path)
    summary.add_argument('--answers', type=Path)
    distribution = actions.add_parser('installation-distribution', help='Revise the original per-host installation resources and product lists')
    distribution.add_argument('collection', type=Path)
    distribution.add_argument('base_document', type=Path)
    distribution.add_argument('output', type=Path, help='New delivery directory')
    distribution.add_argument('--answers', type=Path, help='Attributed host-specific installation resource answers')
    installation = actions.add_parser('installation-introductions', help='Restore original section 3.5 and 3.5.1 prose; substitute environment-specific fields only')
    installation.add_argument('collection', type=Path)
    installation.add_argument('base_document', type=Path)
    installation.add_argument('output', type=Path, help='New delivery directory')
    installation.add_argument('--answers', type=Path, help='Attributed installation-account answer, if registry evidence is unavailable')
    architecture = actions.add_parser('architecture', help='Revise only the Deployed Physical Architecture diagram')
    architecture.add_argument('collection', type=Path)
    architecture.add_argument('base_document', type=Path)
    architecture.add_argument('output', type=Path, help='New delivery directory')
    history = actions.add_parser('document-history', help='Revise Document History (original template page 6)')
    history.add_argument('collection', type=Path)
    history.add_argument('base_document', type=Path)
    history.add_argument('output', type=Path)
    history.add_argument('--answers', type=Path, help='Attributed document-control answers')
    order = actions.add_parser('software-order', help='Revise only Software Order Information (original template page 7)')
    order.add_argument('collection', type=Path)
    order.add_argument('base_document', type=Path)
    order.add_argument('output', type=Path, help='New delivery directory')
    order.add_argument('--answers', type=Path, help='Attributed JSON answers or edited gap workbook; never supply secrets')
    order.add_argument('--installation-key-from-order-email', dest='installation_key_email', type=Path,
                       help='Include the Installation Key from this matching parsed order e-mail in the document')
    licenses = actions.add_parser('licenses', help='Revise only Licensed Software Components (original template page 9)')
    licenses.add_argument('collection', type=Path)
    licenses.add_argument('base_document', type=Path)
    licenses.add_argument('output', type=Path, help='New delivery directory')
    licenses.add_argument('--answers', type=Path, help='Attributed order/site-specific contract identifiers')
    engagement = actions.add_parser('engagement', help='Revise Engagement Summary using Document History date and original standard section 3.3')
    engagement.add_argument('collection', type=Path)
    engagement.add_argument('base_document', type=Path)
    engagement.add_argument('output', type=Path, help='New delivery directory')
    engagement.add_argument('--answers', type=Path, help='Attributed participant answers and document-control inputs; standard prose is fixed')
    cover = actions.add_parser('cover', help='Revise only the existing cover; preserve all subsequent report content')
    cover.add_argument('collection', type=Path)
    cover.add_argument('base_document', type=Path)
    cover.add_argument('output', type=Path, help='New delivery directory; existing deliveries are preserved')
    cover.add_argument('--version', help='Current cover revision, for example 1.01')
    cover.add_argument('--customer-website', help='Official customer HTTPS website, attributed to the report operator')
    cover.add_argument('--logo-manifest', type=Path, help='Sourced customer logo manifest and PNG at the report workstation')
    for name in ('analyze', 'review'):
        command = actions.add_parser(name, help='Analyze source files' if name == 'analyze' else 'Analyze sources and generate an experimental report')
        command.add_argument('input', type=Path)
        command.add_argument('output', type=Path)
        command.add_argument('--client', required=True)
        command.add_argument('--environment', default='unknown')
        command.add_argument('--bindings', type=Path, help='Explicit JSON source-to-host bindings; preserve their provenance')
        command.add_argument('--answers', type=Path, help='JSON answers or the edited Gap_Analysis.xlsx')
        command.add_argument('--template', type=Path)
    merge = actions.add_parser('consolidate', help='Validate and consolidate collection packages from several hosts')
    merge.add_argument('output', type=Path)
    merge.add_argument('packages', nargs='+', type=Path)
    generation = actions.add_parser('generate', help='Generate from a normalized collection or consolidated package')
    generation.add_argument('collection', type=Path)
    generation.add_argument('output', type=Path)
    generation.add_argument('--additional-collection', action='append', type=Path, default=[],
                            help='Additional archive from the same installation; repeat for each server')
    generation.add_argument('--answers', type=Path)
    generation.add_argument('--template', type=Path)
    generation.add_argument('--customer-website')
    generation.add_argument('--logo-manifest', type=Path)


def execute(args):
    from .evidence import analyze_sources, consolidate, load_collection, write_bundle
    if args.sas94_action == 'remaining-sections':
        from .remaining_sections import revise_remaining,mapping_markdown
        if args.output.exists():raise ValueError('The output directory already exists; choose a new revision.')
        bundle=load_collection(args.collection)
        result=revise_remaining(bundle,args.base_document,args.output/args.base_document.name,
                                manual_answers=read_answers(args.answers),sections=getattr(args,'sections',None))
        _json(args.output/'collection.json',bundle)
        _json(args.output/'Remaining_Sections_Review.json',result)
        (args.output/'Remaining_Sections_Mapping.md').write_text(mapping_markdown(result),encoding='utf-8')
        _json(args.output/'Remaining_Sections_Mapping.json',{'sections':result['sections'],'issues':result['issues']})
        _manifest(args.output)
        return {'document':result['document'],'validation':result['validation'],'sections':[
            {k:s.get(k) for k in ('section','host','status','pending_cells')} for s in result['sections']]}
    if args.sas94_action == 'log-locations':
        from .log_locations import revise_logs, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_logs(bundle, args.base_document, args.output / args.base_document.name)
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Log_Locations_Review.json', result)
        _json(args.output / 'Log_Locations_Mapping.json', result['page_mapping'])
        (args.output / 'Log_Locations_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'validation': result['validation']['status'],
                'hosts': [{k:h[k] for k in ('host','path_statuses','status')} for h in result['page_mapping']['hosts']]}
    if args.sas94_action == 'product-repositories':
        from .product_repositories import revise_repositories, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_repositories(bundle, args.base_document, args.output / args.base_document.name)
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Product_Repositories_Review.json', result)
        _json(args.output / 'Product_Repositories_Mapping.json', result['page_mapping'])
        (args.output / 'Product_Repositories_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'validation': result['validation']['status'],
                'hosts': [{k:h[k] for k in ('host','path_statuses','status')} for h in result['page_mapping']['hosts']]}
    if args.sas94_action == 'key-configuration':
        from .key_configuration import revise_configuration, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle=load_collection(args.collection)
        result=revise_configuration(bundle,args.base_document,args.output / args.base_document.name)
        _json(args.output / 'collection.json',bundle)
        _json(args.output / 'Key_Configuration_Review.json',result)
        _json(args.output / 'Key_Configuration_Mapping.json',result['page_mapping'])
        (args.output / 'Key_Configuration_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document':result['document'],'validation':result['validation']['status'],
                'hosts':[{k:h[k] for k in ('host','path_statuses','status')} for h in result['page_mapping']['hosts']]}
    if args.sas94_action == 'product-folders':
        from .product_folders import revise_product_folders
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_product_folders(bundle, args.base_document, args.output / args.base_document.name)
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Product_Folders_Review.json', result)
        _json(args.output / 'Product_Folders_Mapping.json', result['page_mapping'])
        _manifest(args.output)
        return {'document': result['document'], 'validation': result['validation']}
    if args.sas94_action == 'hotfixes':
        from .hotfixes import revise_hotfixes, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_hotfixes(bundle, args.base_document, args.output / args.base_document.name)
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Hotfixes_Review.json', result)
        _json(args.output / 'Hotfixes_Mapping.json', result['page_mapping'])
        (args.output / 'Hotfixes_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'validation': result['validation']['status'],
                'hosts': [{k: h[k] for k in ('host', 'registry_observations', 'distinct_hotfix_ids', 'product_rows', 'status')}
                          for h in result['page_mapping']['hosts']]}
    if args.sas94_action == 'general-summary':
        from .general_summary import revise_summary, mapping_markdown
        if args.output.exists():raise ValueError('The output directory already exists; choose a new revision.')
        bundle=load_collection(args.collection);answers=read_answers(args.answers)
        result=revise_summary(bundle,args.base_document,args.output / args.base_document.name,manual_answers=answers)
        _json(args.output / 'collection.json',bundle)
        _json(args.output / 'General_Summary_Review.json',result)
        _json(args.output / 'General_Summary_Mapping.json',result['page_mapping'])
        (args.output / 'General_Summary_Mapping.md').write_text(mapping_markdown(result['page_mapping']),encoding='utf-8')
        if answers:_json(args.output / 'General_Summary_Answers.json',answers)
        _manifest(args.output)
        return {'document':result['document'],'validation':result['validation']['status'],'fields':result['page_mapping']['summary']}
    if args.sas94_action == 'installation-distribution':
        from .installation_distribution import revise_distribution, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        answers = read_answers(args.answers)
        result = revise_distribution(bundle, args.base_document, args.output / args.base_document.name, manual_answers=answers)
        _json(args.output / 'collection.json', bundle)
        if answers:
            _json(args.output / 'Installation_Distribution_Answers.json', answers)
        _json(args.output / 'Installation_Distribution_Review.json', result)
        _json(args.output / 'Page_11_Mapping.json', result['page_mapping'])
        (args.output / 'Page_11_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document':result['document'], 'validation':result['validation']['status'], 'fields':result['page_mapping']['summary']}
    if args.sas94_action == 'installation-introductions':
        from .installation import revise_installation_introductions, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_installation_introductions(bundle, args.base_document, args.output / args.base_document.name,
                                                   manual_answers=read_answers(args.answers))
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Installation_Introductions_Review.json', result)
        _json(args.output / 'Page_10_Installation_Mapping.json', result['page_mapping'])
        (args.output / 'Page_10_Installation_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document':result['document'], 'validation':result['validation']['status']}
    if args.sas94_action == 'architecture':
        from .architecture import revise_architecture, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_architecture(bundle, args.base_document, args.output / args.base_document.name)
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Architecture_Review.json', result)
        _json(args.output / 'Page_10_Mapping.json', result['page_mapping'])
        (args.output / 'Page_10_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'validation': result['validation']['status'],
                'evidence_coverage': result['page_mapping']['status']}
    if args.sas94_action == 'licenses':
        from .licensing import revise_licenses, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        answers = read_answers(args.answers)
        result = revise_licenses(bundle, args.base_document, args.output / args.base_document.name, manual_answers=answers)
        _json(args.output / 'collection.json', bundle)
        if answers:
            _json(args.output / 'License_Answers.json', answers)
        _json(args.output / 'License_Review.json', result)
        _json(args.output / 'Page_09_Mapping.json', result['page_mapping'])
        (args.output / 'Page_09_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document':result['document'], 'fields':result['page_mapping']['summary'], 'validation':result['validation']['status']}
    if args.sas94_action == 'engagement':
        from .engagement import revise_engagement, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        answers = read_answers(args.answers)
        result = revise_engagement(bundle, args.base_document, args.output / args.base_document.name, manual_answers=answers)
        _json(args.output / 'collection.json', bundle)
        if answers:
            _json(args.output / 'Engagement_Answers.json', answers)
        _json(args.output / 'Engagement_Review.json', result)
        _json(args.output / 'Page_08_Mapping.json', result['page_mapping'])
        (args.output / 'Page_08_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'fields': result['page_mapping']['summary'], 'validation': result['validation']['status']}
    if args.sas94_action == 'document-history':
        from .document_history import revise_document_history, mapping_markdown, report_filename
        from .report import Resolver
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        answers = read_answers(args.answers)
        result = revise_document_history(bundle, args.base_document, args.output / report_filename(Resolver(bundle, answers)),
                                         manual_answers=answers)
        _json(args.output / 'collection.json', bundle)
        if answers:
            _json(args.output / 'Document_Control_Answers.json', answers)
        _json(args.output / 'Document_History_Review.json', result)
        _json(args.output / 'Page_06_Mapping.json', result['page_mapping'])
        (args.output / 'Page_06_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'section': '1 Document History', 'validation': result['validation']['status']}
    if args.sas94_action == 'software-order':
        from .software_order import revise_software_order, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        result = revise_software_order(bundle, args.base_document, args.output / args.base_document.name,
                                       manual_answers=read_answers(args.answers),
                                       installation_key_email=getattr(args, 'installation_key_email', None))
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Software_Order_Review.json', result)
        _json(args.output / 'Software_Order_Mapping.json', result['page_mapping'])
        (args.output / 'Software_Order_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'mapping': str((args.output / 'Software_Order_Mapping.md').resolve()),
                'fields': result['page_mapping']['summary'], 'validation': result['validation']['status']}
    if args.sas94_action == 'cover':
        from .cover import revise_cover, diagnostic_markdown, mapping_markdown
        if args.output.exists():
            raise ValueError('The output directory already exists; choose a new revision.')
        bundle = load_collection(args.collection)
        from .branding import prepare_branding
        bundle, logo = prepare_branding(bundle, website=args.customer_website, logo_manifest=args.logo_manifest)
        result = revise_cover(bundle, args.base_document, args.output / args.base_document.name, version=args.version, logo=logo)
        _json(args.output / 'collection.json', bundle)
        _json(args.output / 'Cover_Review.json', result)
        _json(args.output / 'Page_01_Mapping.json', result['page_mapping'])
        (args.output / 'Page_01_Mapping.md').write_text(mapping_markdown(result['page_mapping']), encoding='utf-8')
        (args.output / 'Cover_Diagnostics.md').write_text(diagnostic_markdown(result), encoding='utf-8')
        _manifest(args.output)
        return {'document': result['document'], 'diagnostic': str((args.output / 'Cover_Diagnostics.md').resolve()),
                'validation': result['validation']['status']}
    if args.sas94_action in {'analyze', 'review'}:
        bindings = json.loads(args.bindings.read_text(encoding='utf-8-sig')) if args.bindings else None
        bundle = analyze_sources(args.input, client=args.client, environment=args.environment, source_bindings=bindings)
        return publish(bundle, args.output, generate=args.sas94_action == 'review',
                       answers=read_answers(args.answers), template=args.template)
    if args.sas94_action == 'consolidate':
        from .processing import load_collections
        bundle = load_collections(args.packages)
        write_bundle(bundle, args.output)
        return {'output': str(args.output.resolve()), 'packages': len(args.packages), 'facts': len(bundle.get('facts', []))}
    from .processing import load_collections
    paths = [args.collection, *args.additional_collection]
    return publish(load_collections(paths), args.output, answers=read_answers(args.answers), template=args.template,
                   website=args.customer_website, logo_manifest=args.logo_manifest, source_paths=paths)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    configure_parser(parser)
    try:
        print(json.dumps(execute(parser.parse_args(argv)), indent=2, ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()

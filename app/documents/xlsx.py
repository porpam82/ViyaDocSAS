"""Excel serialization driven by an explicit questionnaire schema."""
from io import BytesIO
from zipfile import ZipFile, BadZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from ..provenance import GENERATED, origin
from ..questionnaire import WorkbookAnswers

UNKNOWN = {'não sei', 'nao sei', "i don't know", 'unknown', 'desconhecido'}


def add_choices(sheet, cells, options):
    validation = DataValidation(type='list', formula1='"' + ','.join(options) + '"', allow_blank=True)
    validation.showDropDown = False
    validation.showErrorMessage = False
    validation.showInputMessage = True
    validation.promptTitle = 'Suggested values'
    validation.prompt = 'Select an option or type another value. Leave blank if unknown.'
    sheet.add_data_validation(validation)
    validation.add(cells)


def has_value(value):
    return bool(str(value or '').strip()) and str(value).strip().casefold() not in UNKNOWN


def needs_information(key, answers, resolved, *, schema):
    if key in schema.source_only_fields:
        return False  # The platform obtains these fields from installation sources.
    answer = answers.get(key, {})
    if isinstance(answer, str):
        answer = {'value': answer}
    if has_value(answer.get('value')):
        return False
    record = resolved.get(key, {})
    candidates = [record, *record.get('alternatives', [])]
    return not any(has_value(r.get('value')) and origin(r.get('content_origin')) not in GENERATED for r in candidates)


def export_workbook(answers=None, resolved=None, *, schema, personnel_template):
    answers, resolved = answers or {}, resolved or {}
    FIELDS, ENGLISH, CHOICES = schema.fields, schema.labels, schema.choices
    SHEETS, TABLE_FIELDS = schema.sheets, schema.table_fields
    wb = Workbook()
    wb.properties.identifier = schema.format_id
    guide = wb.active
    guide.title = 'Instructions'
    for text in [
        schema.title,
        'Only missing information is requested. Previously supplied and collected data is kept with the report, outside this workbook.',
        'Blank cells leave the existing report information unchanged.',
        'Dropdowns suggest values; you may type another value directly in Answer.',
        'Use Notes for additional context. Do not include passwords or private keys.',
        'Personnel lists unfilled template roles. Enter a name to add a person to the report.',
        'Do not rename sheets or change the hidden field identifier column.',
    ]:
        guide.append([text])
    guide.column_dimensions['A'].width = 110
    guide['A1'].font = Font(size=18, bold=True, color='173D3B')
    for name, groups in SHEETS.items():
        fields = [f for f in FIELDS if f.group in groups and f.key not in TABLE_FIELDS
                  and needs_information(f.key, answers, resolved, schema=schema)]
        if not fields:
            continue
        sheet = wb.create_sheet(name)
        sheet.append(['Requested information', 'Answer', 'Notes', 'Field ID', 'Instructions'])
        for f in fields:
            label, hint = ENGLISH[f.key]
            sheet.append([label, '', '', f.key, hint])
            if f.key in CHOICES:
                add_choices(sheet, f'B{sheet.max_row}', CHOICES[f.key])
            if f.key in schema.whole_number_fields:
                numeric = DataValidation(type='whole', operator='greaterThanOrEqual', formula1=0, allow_blank=True)
                numeric.showErrorMessage = True
                numeric.error = 'Enter a non-negative whole number.'
                sheet.add_data_validation(numeric)
                numeric.add(f'B{sheet.max_row}')
        for col, width in [('A', 40), ('B', 52), ('C', 40), ('E', 64)]:
            sheet.column_dimensions[col].width = width
        sheet.column_dimensions['D'].hidden = True
        sheet.freeze_panes = 'B2'
        sheet.auto_filter.ref = sheet.dimensions
    template_people = personnel_template()
    missing_people = []
    for key, entity in [('engagement.customer_personnel', 'Customer'), ('engagement.sas_personnel', 'SAS')]:
        raw = answers.get(key, {})
        value = raw if isinstance(raw, str) else raw.get('value', '')
        supplied_roles = {row.split('|', 1)[1].strip().casefold() for row in value.splitlines()
                          if '|' in row and row.split('|', 1)[0].strip()}
        for row in template_people[entity]:
            if row['role'] and row['role'].casefold() not in supplied_roles:
                missing_people.append(['', entity, row['role']])
            elif not row['role'] and not has_value(value):
                missing_people.append(['', entity, ''])
    if missing_people:
        sheet = wb.create_sheet('Personnel')
        sheet.append(['Name', 'Entity (Customer or SAS)', 'Role'])
        for row in missing_people:
            sheet.append(row)
        add_choices(sheet, 'B2:B2000', ('Customer', 'SAS'))
    for name, key, headers in [('Support cases', 'engagement.support_cases', ['Date', 'Case number', 'Description', 'Status']),
                               ('Distribution', 'document.distribution', ['Customer', 'SAS', 'Partner'])]:
        if needs_information(key, answers, resolved, schema=schema):
            sheet = wb.create_sheet(name)
            sheet.append(headers)
            for _ in range(4):
                sheet.append([''] * len(headers))
    for sheet in wb:
        if sheet is guide:
            continue
        for row in sheet:
            for cell in row:
                if cell.value is not None:
                    cell.value = str(cell.value)
                    cell.data_type = 's'
                cell.alignment = Alignment(vertical='top', wrap_text=True)
                if cell.row == 1:
                    cell.fill = PatternFill('solid', fgColor='173D3B')
                    cell.font = Font(bold=True, color='FFFFFF')
                elif sheet.title not in SHEETS or cell.column in (2, 3):
                    cell.fill = PatternFill('solid', fgColor='EDF7F2')
            sheet.row_dimensions[row[0].row].height = 46 if sheet.title in SHEETS else 30
        if sheet.title not in SHEETS:
            sheet.freeze_panes = 'A2'
            for cell in sheet[1]:
                sheet.column_dimensions[cell.column_letter].width = 36
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def import_workbook(data, *, schema):
    SHEETS, BY_KEY = schema.sheets, schema.by_key
    try:
        with ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 30 * 1024 * 1024 or len(z.infolist()) > 2000:
                raise ValueError('O Excel excede o tamanho permitido.')
        wb = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    except (BadZipFile, KeyError, OSError) as exc:
        raise ValueError('O ficheiro não é um Excel válido. Utilize o modelo disponibilizado pelo site.') from exc
    answers = WorkbookAnswers()
    answers.incremental = wb.properties.identifier == schema.format_id
    recognized = 0
    try:
        for name in (*SHEETS, 'Collected data', 'Instalação', 'Incidentes e suporte', 'Configuração'):
            if name not in wb.sheetnames:
                continue
            sheet = wb[name]
            if sheet.max_row > 2000 or sheet.max_column > 30:
                raise ValueError('O Excel tem demasiadas linhas ou colunas.')
            for cells in sheet.iter_rows(min_row=2, max_col=10):
                key = cells[3].value
                if key not in BY_KEY and key not in schema.legacy_fields:
                    continue
                recognized += 1
                if cells[1].data_type == 'f' or cells[2].data_type == 'f':
                    raise ValueError('Use texto nas respostas e observações, em vez de fórmulas Excel.')
                value = '' if cells[1].value is None else str(cells[1].value).strip()
                note = '' if cells[2].value is None else str(cells[2].value).strip()
                original = '' if cells[9].value is None else str(cells[9].value).strip()
                if cells[9].data_type == 'f':
                    raise ValueError('Use texto, em vez de fórmulas Excel.')
                if not value and original and 'Collected data' not in wb.sheetnames:
                    value = original
                if len(value)>12000 or len(note)>4000:
                    raise ValueError('Uma resposta do Excel é demasiado longa.')
                if value or note:
                    answers[key] = {'value':value,'note':note}
                    if original:
                        answers[key]['original_response'] = original
        if not recognized and not answers.incremental:
            raise ValueError('Não reconhecemos os campos deste Excel. Descarregue e preencha o modelo do site.')
        def table_rows(sheet_name,width):
            if sheet_name not in wb.sheetnames:
                return []
            sheet=wb[sheet_name]
            if sheet.max_row>2000:
                raise ValueError('O Excel tem demasiadas linhas.')
            rows=[]
            for cells in sheet.iter_rows(min_row=2,max_col=width):
                if any(c.data_type=='f' for c in cells):
                    raise ValueError('Use texto, em vez de fórmulas, nas tabelas do Excel.')
                values=['' if c.value is None else str(c.value).strip() for c in cells]
                if any(len(v)>12000 or '|' in v or '\n' in v for v in values):
                    raise ValueError('Use uma única linha de texto por célula nas tabelas de pessoas e casos.')
                if any(values):
                    rows.append(values)
            return rows
        personnel_sheet = 'Personnel' if 'Personnel' in wb.sheetnames else 'Intervenientes'
        rows = [r for r in table_rows(personnel_sheet, 3) if r[0] or r[2]]
        customer = answers.get('customer.name', {}).get('value', '').casefold()
        customer_labels = {'cliente', 'customer'} | ({customer} if customer else set())
        if any(r[1].casefold() not in customer_labels | {'sas'} for r in rows):
            raise ValueError('Personnel entity must be Customer, SAS, or the supplied customer name.')
        for entity,key in [('customer','engagement.customer_personnel'),('sas','engagement.sas_personnel')]:
            selected = [r for r in rows if (r[1].casefold() in customer_labels) == (entity == 'customer')]
            if personnel_sheet in wb.sheetnames and (not answers.incremental or any(r[0] for r in selected)):
                answers[key] = {'value': '\n'.join(' | '.join([r[0],r[2]]) for r in selected if r[0]), 'note': '',
                                'original_rows': selected, 'template_seeded': 'Collected data' in wb.sheetnames}
        for english,legacy,key,width in [('Support cases','Casos de suporte','engagement.support_cases',4),
                                         ('Distribution','Distribuição','document.distribution',3)]:
            rows=table_rows(english if english in wb.sheetnames else legacy,width)
            if rows:
                answers[key]={'value':'\n'.join(' | '.join(r) for r in rows),'note':''}
        for row in table_rows('Preserved responses', 3):
            if row[0] in schema.preserved_response_keys:
                answers[schema.preserved_response_keys[row[0]]] = {'value': row[1], 'note': ''}
        return answers
    finally:
        wb.close()

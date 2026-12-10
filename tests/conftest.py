import io

import pytest

from .support import package_bytes


@pytest.fixture
def questionnaire():
    """Simulate a technician filling the currently offered blank questionnaire."""
    from openpyxl import load_workbook
    from app.platforms.viya4.questionnaire import export_workbook, SHEETS

    def filled(answers, legacy=False):
        wb = load_workbook(io.BytesIO(export_workbook()))
        if legacy:
            wb.properties.identifier = None
        for key, supplied in answers.items():
            supplied = {'value': supplied} if isinstance(supplied, str) else supplied
            found = False
            for sheet in wb:
                if sheet.title not in SHEETS:
                    continue
                for row in sheet.iter_rows(min_row=2):
                    if row[3].value == key:
                        row[1].value, row[2].value = supplied.get('value', ''), supplied.get('note', '')
                        row[1].data_type = row[2].data_type = 's'
                        if supplied.get('original_response'):
                            sheet.cell(row[0].row, 10, supplied['original_response'])
                        found = True
            if found:
                continue
            if key in {'engagement.customer_personnel', 'engagement.sas_personnel'}:
                entity = 'SAS' if key.endswith('sas_personnel') else 'Customer'
                for line in supplied['value'].splitlines():
                    name, role = (p.strip() for p in line.split('|', 1))
                    wb['Personnel'].append([name, entity, role])
            elif key in {'engagement.support_cases', 'document.distribution'}:
                sheet = wb['Support cases' if key == 'engagement.support_cases' else 'Distribution']
                for line in supplied['value'].splitlines():
                    sheet.append([p.strip() for p in line.split('|')])
            elif key == 'deployment.internal_accounts':
                sheet = wb.create_sheet('Preserved responses')
                sheet.append(['Field', 'Original response', 'Status'])
                sheet.append(['SAS Viya Internal Accounts', supplied['value'], ''])
        output = io.BytesIO()
        wb.save(output)
        return output.getvalue()
    return filled




@pytest.fixture
def package(tmp_path):
    def make(**kwargs):
        path=tmp_path/'input.tgz'
        path.write_bytes(package_bytes(**kwargs))
        return path
    return make


@pytest.fixture
def isolated_data(tmp_path,monkeypatch):
    import secrets
    from app import db, jobs, config, auth
    data=tmp_path/'data'
    for module in (db,jobs,config):
        monkeypatch.setattr(module,'DATA_DIR',data)
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    bootstrap = 'synthetic-bootstrap-' + secrets.token_urlsafe(16)
    password = 'synthetic-changed-' + secrets.token_urlsafe(16)
    monkeypatch.setenv('AUTH_BOOTSTRAP_PASSWORD', bootstrap)
    monkeypatch.setenv('VIYADOCSAS_TEST_PASSWORD', password)
    db.init()
    auth.bootstrap()
    with db.connect() as conn:
        user = conn.execute('SELECT id FROM users WHERE username=?', (config.AUTH_BOOTSTRAP_USERNAME,)).fetchone()
    assert auth.change_password(user['id'], bootstrap, password)
    return data

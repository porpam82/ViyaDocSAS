import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get('DATA_DIR', ROOT / 'app-state')).resolve()
TEMPLATE_PATH = Path(os.environ.get(
    'REPORT_TEMPLATE',
    ROOT / 'report-templates' / 'viya4' / 'SAS_Viya_Platform_Installation_Report_Template_v2.docx',
))
MAX_UPLOAD_BYTES = int(os.environ.get('MAX_UPLOAD_MB', '250')) * 1024 * 1024
MAX_EXPANDED_BYTES = int(os.environ.get('MAX_EXPANDED_MB', '2048')) * 1024 * 1024
MAX_ENTRIES = 60000
MAX_MEMBER_BYTES = 64 * 1024 * 1024
COOKIE_SECURE = os.environ.get('COOKIE_SECURE', 'false').lower() == 'true'

# Production must explicitly retain the existing persistent volume/database.
# Bootstrap secrets are read only by auth.bootstrap(), never copied into config.
REQUIRE_EXISTING_DATA = os.environ.get('REQUIRE_EXISTING_DATA', 'false').lower() == 'true'
AUTH_BOOTSTRAP_USERNAME = os.environ.get('AUTH_BOOTSTRAP_USERNAME', 'sas')
AUTH_SESSION_IDLE_SECONDS = int(os.environ.get('AUTH_SESSION_IDLE_SECONDS', '1800'))
AUTH_SESSION_ABSOLUTE_SECONDS = int(os.environ.get('AUTH_SESSION_ABSOLUTE_SECONDS', '28800'))
AUTH_LOGIN_MAX_ATTEMPTS = int(os.environ.get('AUTH_LOGIN_MAX_ATTEMPTS', '5'))
AUTH_LOGIN_WINDOW_SECONDS = int(os.environ.get('AUTH_LOGIN_WINDOW_SECONDS', '900'))
AUTH_LOGIN_BLOCK_SECONDS = int(os.environ.get('AUTH_LOGIN_BLOCK_SECONDS', '900'))
AUTH_PASSWORD_MIN_LENGTH = int(os.environ.get('AUTH_PASSWORD_MIN_LENGTH', '12'))
MAX_UPLOAD_FILES = int(os.environ.get('MAX_UPLOAD_FILES', '64'))
MAX_FORM_FIELDS = int(os.environ.get('MAX_FORM_FIELDS', '10000'))
MAX_STORAGE_BYTES = int(os.environ.get('MAX_STORAGE_MB', '20480')) * 1024 * 1024
MAX_JOB_DISK_BYTES = int(os.environ.get('MAX_JOB_DISK_MB', '512')) * 1024 * 1024

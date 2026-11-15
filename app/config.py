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

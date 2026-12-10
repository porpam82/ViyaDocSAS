"""Deterministic distribution of the unchanged bundled SAS94 Collector."""
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import re
import tarfile
from .config import ROOT


@lru_cache(maxsize=1)
def package():
    root = ROOT / 'collectors' / 'sas94'
    source = (root / 'collect_sas94.sh').read_text(encoding='utf-8')
    match = re.search(r'(?:COLLECTOR_)?VERSION=[\'\"]?([0-9]+\.[0-9]+\.[0-9]+)', source)
    if not match:
        raise ValueError('A versão do Collector não está identificada.')
    name = 'SAS94_Collector_v' + match.group(1)
    output = BytesIO()
    with gzip.GzipFile(filename='', fileobj=output, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w') as archive:
            for path in sorted(root.iterdir()):
                if not path.is_file() or path.is_symlink() or path.name.startswith('.'):
                    continue
                raw = path.read_bytes()
                info = tarfile.TarInfo(name + '/' + path.name)
                info.size, info.mtime = len(raw), 0
                info.mode = 0o755 if path.suffix in {'.sh','.py'} else 0o644
                archive.addfile(info, BytesIO(raw))
    content = output.getvalue()
    return name + '.tar.gz', content, hashlib.sha256(content).hexdigest()

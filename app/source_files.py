"""Bounded archive and attachment readers shared by source processors."""
import io
import tarfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from lxml import etree
from pypdf import PdfReader

from . import config
from .redaction import redact
from .documents.word import NS, W, PARSER, text_of


class PackageError(ValueError):
    pass


class Archive:
    def __init__(self, path, *, required_roots=(), layout_error='O pacote não contém a estrutura esperada.'):
        self.tar = None
        try:
            with open(path, 'rb') as f:
                if f.read(2) != b'\x1f\x8b':
                    raise PackageError('O ficheiro não é um TGZ (gzip). Confirme o ficheiro exportado pelo coletor.')
            self.tar = tarfile.open(path, 'r:gz')
            self.members = {}
            total = 0
            count = 0
            for member in self.tar:
                count += 1
                raw = PurePosixPath(member.name)
                if raw.is_absolute() or '..' in raw.parts or '\\' in member.name:
                    raise PackageError('O pacote contém caminhos inválidos.')
                if not (member.isfile() or member.isdir()):
                    raise PackageError('O pacote contém ligações ou entradas especiais não suportadas.')
                if count > config.MAX_ENTRIES:
                    raise PackageError('O pacote contém demasiados ficheiros.')
                if member.isfile():
                    total += member.size
                    if total > config.MAX_EXPANDED_BYTES:
                        raise PackageError('O conteúdo descomprimido excede o limite configurado.')
                    name = str(raw)
                    if name in self.members:
                        raise PackageError('O pacote contém caminhos de ficheiros duplicados.')
                    self.members[name] = member
            # Accept one enclosing directory, which some upload tools add.
            if required_roots and not any(n.startswith(required_roots) for n in self.members):
                first = {n.split('/')[0] for n in self.members}
                if len(first) == 1:
                    prefix = next(iter(first)) + '/'
                    self.members = {n[len(prefix):]: m for n,m in self.members.items()}
            if not all(any(n.startswith(prefix) for n in self.members) for prefix in required_roots):
                raise PackageError(layout_error)
            self.total = total
        except (tarfile.TarError, EOFError, OSError) as exc:
            self.close()
            raise PackageError('Não foi possível ler o TGZ. O ficheiro pode estar incompleto ou danificado.') from exc
        except Exception:
            self.close()
            raise

    def close(self):
        if self.tar:
            self.tar.close()

    def read(self, name, limit=None):
        member = self.members.get(name)
        if not member:
            return ''
        maximum = min(limit or config.MAX_MEMBER_BYTES, config.MAX_MEMBER_BYTES)
        if member.size > maximum:
            raise PackageError('Um ficheiro necessário excede o limite individual de leitura.')
        stream = self.tar.extractfile(member)
        return stream.read(maximum + 1).decode('utf-8', errors='replace') if stream else ''


def attachment_text(path):
    path = Path(path)
    suffix = path.suffix.lower()
    data = path.read_bytes()
    if suffix in {'.txt','.log','.md'}:
        result = data.decode('utf-8',errors='replace')
    elif suffix in {'.html','.htm'}:
        root = etree.HTML(data, parser=etree.HTMLParser(no_network=True))
        if root is None:
            raise ValueError('O relatório HTML está vazio.')
        for node in root.xpath('//script|//style'):
            node.getparent().remove(node)
        result = '\n'.join(t.strip() for t in root.itertext() if t.strip())
    elif suffix == '.docx':
        with ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 50*1024*1024:
                raise ValueError('O relatório Word é demasiado grande.')
            root = etree.fromstring(z.read('word/document.xml'),PARSER)
            result = '\n'.join(text_of(p) for p in root.findall('.//'+W+'p'))
    elif suffix == '.pdf':
        pdf = PdfReader(io.BytesIO(data))
        if len(pdf.pages)>500:
            raise ValueError('O PDF tem demasiadas páginas.')
        result = '\n'.join(p.extract_text() or '' for p in pdf.pages)
    else:
        raise ValueError('Formato do relatório de deployment não suportado.')
    return redact(result.strip())

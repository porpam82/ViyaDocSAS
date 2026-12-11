"""Bounded, lossless JSON persistence for large private evidence publications.

Small and historical JSON stays plain. Compression changes storage only; readers
receive the exact logical object and compressed payloads are checked before use.
"""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import re

from . import config

COMPRESSION_THRESHOLD_BYTES = 4 * 1024 * 1024
ENCODING_KEY = '__viyadocsas_json_encoding__'
ENCODING = 'gzip-json-v1'


class _CompressedJSONWriter:
    def __init__(self, stream):
        self.compressor = gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=0, compresslevel=6)
        self.pending = bytearray()
        self.plain = bytearray()
        self.size = 0
        self.digest = hashlib.sha256()

    def write(self, value):
        self.write_bytes(value.encode('utf-8'))
        return len(value)

    def write_bytes(self, value):
        self.pending.extend(value)
        if len(self.pending) >= 128 * 1024:
            self.flush()
        return len(value)

    def flush(self):
        if not self.pending:
            return
        self.size += len(self.pending)
        if self.size > config.MAX_EXPANDED_BYTES:
            raise ValueError('Stored JSON exceeds the permitted logical size.')
        self.digest.update(self.pending)
        if self.plain is not None:
            if self.size <= COMPRESSION_THRESHOLD_BYTES:
                self.plain.extend(self.pending)
            else:
                self.plain = None
        self.compressor.write(self.pending)
        self.pending.clear()

    def finish(self):
        self.flush()
        self.compressor.close()


class _JSONByteSink(io.RawIOBase):
    """Adapt the existing bounded compressor to standard buffered UTF-8 I/O."""

    def __init__(self, writer):
        self.writer = writer

    def writable(self):
        return True

    def write(self, data):
        return self.writer.write_bytes(data)


def _serialize(value, stream, *, default=None):
    writer = _CompressedJSONWriter(stream)
    try:
        # json.dump emits many tiny tokens. Buffer their encoding in the
        # standard I/O layer without materializing the complete JSON string or
        # changing JSON semantics, size limits, digest or compressed format.
        with io.TextIOWrapper(io.BufferedWriter(_JSONByteSink(writer), buffer_size=128 * 1024),
                              encoding='utf-8', newline='') as text:
            json.dump(value, text, ensure_ascii=False, separators=(',', ':'), default=default)
        writer.finish()
    finally:
        writer.compressor.close()
    return writer


def write_json_artifact(path, value, *, compress=True, default=None):
    """Stream a new JSON artifact, retaining gzip only above the small-file bound."""
    path = Path(path)
    compressed = path.with_name(path.name + '.gz')
    if path.exists() or compressed.exists():
        raise FileExistsError(path)
    if not compress:
        with path.open('x', encoding='utf-8') as stream:
            path.chmod(0o600)
            json.dump(value, stream, ensure_ascii=False, separators=(',', ':'), default=default)
            stream.write('\n')
        return path
    created = False
    try:
        with compressed.open('xb') as stream:
            created = True
            compressed.chmod(0o600)
            writer = _serialize(value, stream, default=default)
        if writer.plain is None:
            return compressed
        with path.open('xb') as stream:
            path.chmod(0o600)
            stream.write(writer.plain)
            stream.write(b'\n')
        compressed.unlink()
        return path
    except BaseException:
        # Only the new output created by this call is cleaned up.
        if created and compressed.exists():
            compressed.unlink()
        raise


def artifact_path(path):
    path = Path(path)
    if path.is_file():
        return path
    compressed = path.with_name(path.name + '.gz')
    return compressed if compressed.is_file() else path


def _decompress(raw, *, expected_size=None, expected_sha256=None):
    if expected_size is not None and (not isinstance(expected_size, int)
            or isinstance(expected_size, bool) or not 0 <= expected_size <= config.MAX_EXPANDED_BYTES):
        raise ValueError('Invalid stored JSON size.')
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode='rb') as stream:
        plain = stream.read((expected_size if expected_size is not None else config.MAX_EXPANDED_BYTES) + 1)
    if len(plain) > config.MAX_EXPANDED_BYTES or (expected_size is not None and len(plain) != expected_size):
        raise ValueError('Stored JSON expansion size mismatch.')
    if expected_sha256 is not None and hashlib.sha256(plain).hexdigest() != expected_sha256:
        raise ValueError('Stored JSON integrity mismatch.')
    return plain


def read_json_artifact(path):
    selected = artifact_path(path)
    if selected.is_symlink():
        raise ValueError('Stored JSON links are not permitted.')
    if selected.stat().st_size > config.MAX_EXPANDED_BYTES:
        raise ValueError('Stored JSON exceeds the permitted byte size.')
    raw = selected.read_bytes()
    if selected.suffix == '.gz':
        raw = _decompress(raw)
    return decode_database_json(raw)


def encode_database_json(value):
    """Return backward-compatible JSON text with a versioned large-value envelope."""
    stream = io.BytesIO()
    writer = _serialize(value, stream)
    if writer.plain is not None:
        return writer.plain.decode('utf-8')
    return json.dumps({ENCODING_KEY: ENCODING, 'bytes': writer.size,
                       'sha256': writer.digest.hexdigest(),
                       'payload': base64.b64encode(stream.getvalue()).decode('ascii')},
                      separators=(',', ':'))


def decode_database_json(value):
    record = json.loads(value)
    if not isinstance(record, dict) or ENCODING_KEY not in record:
        return record
    if (set(record) != {ENCODING_KEY, 'bytes', 'sha256', 'payload'}
            or not isinstance(record['bytes'], int) or isinstance(record['bytes'], bool)
            or not 0 <= record['bytes'] <= config.MAX_EXPANDED_BYTES
            or not isinstance(record['sha256'], str)
            or not re.fullmatch(r'[0-9a-f]{64}', record['sha256'])
            or not isinstance(record['payload'], str)):
        raise ValueError('Invalid stored JSON envelope.')
    if record[ENCODING_KEY] != ENCODING:
        raise ValueError('Unsupported stored JSON encoding.')
    try:
        raw = base64.b64decode(record['payload'], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError('Invalid stored JSON encoding.') from exc
    return json.loads(_decompress(raw, expected_size=record['bytes'], expected_sha256=record['sha256']))

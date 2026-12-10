"""Bounded transport reader for SAS94 collections delivered together in 7z.

The outer archive is a transport, never evidence of a server or a relationship.
Only collector envelopes pass to the existing manifest-verifying readers.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import gzip
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import py7zr
from py7zr.exceptions import ArchiveError, PasswordRequired
from py7zr.io import Py7zIO, WriterFactory

from ... import config
from . import shell_collection


PACKAGE_SUFFIXES = ('.tar', '.tar.gz', '.tgz', '.zip')
SCHEMAS = {shell_collection.SCHEMA, 'sas94-collection-v1', 'sas94-evidence-v1'}


def _name(value, *, directory=False):
    if not isinstance(value, str) or re.search(r'[\x00-\x1f\x7f\\:]', value):
        raise ValueError('Unsafe 7z member path')
    clean = value.rstrip('/') if directory else value
    path = PurePosixPath(clean)
    if (not clean or path.is_absolute() or '..' in path.parts or str(path) != clean
            or len(clean.encode('utf-8')) > 4096):
        raise ValueError('Unsafe 7z member path')
    return clean


class _Writer(Py7zIO):
    def __init__(self, path, expected, factory):
        self.path, self.expected, self.factory = path, expected, factory
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.stream = path.open('xb')
        path.chmod(0o600)
        self.written = 0

    def write(self, data):
        if self.written + len(data) > self.expected:
            raise ValueError('7z member exceeded its declared size')
        if self.factory.total + len(data) > self.factory.maximum:
            raise ValueError('7z expanded byte limit')
        size = self.stream.write(data)
        self.written += size
        self.factory.total += size
        return size

    def read(self, size=None):
        raise ValueError('7z writer cannot read uploaded content')

    def seek(self, offset, whence=0):
        # py7zr rewinds a completed writer before invoking close().
        return self.stream.seek(offset, whence)

    def flush(self):
        self.stream.flush()

    def size(self):
        return self.written

    def close(self):
        self.stream.close()
        if self.written != self.expected:
            raise ValueError('7z member size does not match the archive')


class _Factory(WriterFactory):
    def __init__(self, root, expected, maximum):
        self.root, self.expected, self.maximum = root, expected, maximum
        self.writers, self.total = {}, 0

    def create(self, filename):
        path = Path(filename)
        if not path.is_relative_to(self.root):
            raise ValueError('7z writer escaped its private directory')
        name = path.relative_to(self.root).as_posix()
        if name not in self.expected or name in self.writers:
            raise ValueError('Unexpected or duplicate 7z output')
        writer = _Writer(path, self.expected[name], self)
        self.writers[name] = writer
        return writer

    def complete(self):
        if self.writers.keys() != self.expected.keys():
            raise ValueError('7z extraction did not produce every declared file')
        if any(w.written != w.expected for w in self.writers.values()):
            raise ValueError('7z extraction size mismatch')

    def close(self):
        for writer in self.writers.values():
            writer.stream.close()


def _inventory(archive):
    maximum = min(config.MAX_EXPANDED_BYTES, config.MAX_JOB_DISK_BYTES)
    if archive.needs_password():
        raise ValueError('Encrypted 7z collections are not supported')
    if len(archive.files) > min(config.MAX_ENTRIES, shell_collection.MAX_FILES):
        raise ValueError('7z member count limit')
    names, expected, total = {}, {}, 0
    for entry in archive.files:
        name = _name(entry.filename, directory=entry.is_directory)
        if name in names:
            raise ValueError('Duplicate 7z member path')
        if (entry.is_symlink or entry.is_junction or entry.is_socket
                or entry.st_fmt not in {None, 0, stat.S_IFREG, stat.S_IFDIR}
                or not (entry.is_file or entry.is_directory)):
            raise ValueError('Links and special 7z members are forbidden')
        names[name] = entry.is_directory
        if entry.is_directory:
            continue
        limit = maximum if name.lower().endswith(PACKAGE_SUFFIXES) else config.MAX_MEMBER_BYTES
        size = entry.uncompressed
        if type(size) is not int or size < 0 or size > limit:
            raise ValueError('7z member byte limit')
        total += size
        if total > maximum:
            raise ValueError('7z expanded byte limit')
        expected[name] = size
    for name in names:
        if any(str(parent) in names and not names[str(parent)] for parent in PurePosixPath(name).parents):
            raise ValueError('7z file and directory paths conflict')
    return expected, maximum


def _discover(root, filenames):
    members, roots = [], []
    # Parent envelopes take precedence over similarly named originals inside them.
    for name in sorted(filenames, key=lambda value: (len(PurePosixPath(value).parts), value)):
        relative = PurePosixPath(name)
        if relative.name != 'collection.json' or any(relative.is_relative_to(parent) for parent in roots):
            continue
        path = root / name
        if path.stat().st_size > shell_collection.MAX_FILE_BYTES:
            raise ValueError('Collector envelope byte limit')
        try:
            envelope = json.loads(path.read_bytes())
        except (UnicodeError, ValueError) as exc:
            raise ValueError('Invalid collector envelope inside 7z') from exc
        if not isinstance(envelope, dict) or envelope.get('schema') not in SCHEMAS:
            raise ValueError('Unsupported collector envelope inside 7z')
        directory = relative.parent
        roots.append(directory)
        members.append((path.parent, directory.as_posix()))
    for name in sorted(filenames):
        relative = PurePosixPath(name)
        if any(relative.is_relative_to(parent) for parent in roots):
            continue
        if name.lower().endswith('.7z'):
            raise ValueError('Nested 7z transports are not supported')
        if name.lower().endswith(PACKAGE_SUFFIXES):
            members.append((root / name, name))
    if not members:
        raise ValueError('7z contains no supported SAS94 collector packages')
    return members


def _nested_budget(members, expanded, count):
    """Charge inner archive payloads to the same transport expansion budget."""
    for path, _ in members:
        if path.is_dir():
            continue  # These bytes were already counted by the bounded writer.
        if path.suffix.lower() == '.zip':
            with ZipFile(path) as archive:
                entries = archive.infolist()
                count += len(entries)
                expanded += sum(entry.file_size for entry in entries)
        else:
            with path.open('rb') as stream:
                magic = stream.read(2)
                stream.seek(0)
                source = gzip.GzipFile(fileobj=stream) if magic == b'\x1f\x8b' else stream
                bounded = shell_collection._BoundedStream(source, config.MAX_EXPANDED_BYTES)
                with tarfile.open(fileobj=bounded, mode='r|') as archive:
                    for entry in archive:
                        count += 1
                        expanded += entry.size
                        if count > config.MAX_ENTRIES or expanded > config.MAX_EXPANDED_BYTES:
                            raise ValueError('Nested collection expansion limit')
        if count > config.MAX_ENTRIES or expanded > config.MAX_EXPANDED_BYTES:
            raise ValueError('Nested collection expansion limit')


@contextmanager
def collection_members(path, *, temp_parent=None):
    """Yield (temporary directory/archive, stable member name) candidates.

    The caller must pass candidates through load_collection before trusting them.
    The identity reader can reuse this context after the installation was verified.
    """
    from .evidence import _check_local_path
    path = _check_local_path(path)
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > config.MAX_UPLOAD_BYTES:
        raise ValueError('Invalid or oversized 7z collection')
    with TemporaryDirectory(prefix='sas94-7z-', dir=temp_parent) as directory:
        root = Path(directory).resolve()
        factory = None
        try:
            # Passing an opened file also disables parallel extraction in py7zr.
            with path.open('rb') as stream, py7zr.SevenZipFile(
                    stream, max_extract_size=min(config.MAX_EXPANDED_BYTES, config.MAX_JOB_DISK_BYTES)) as archive:
                expected, maximum = _inventory(archive)
                member_count = len(archive.files)
                factory = _Factory(root, expected, maximum)
                archive.extract(path=root, targets=list(expected), factory=factory)
                factory.complete()
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('7z collection changed while reading')
            members = _discover(root, expected)
            _nested_budget(members, factory.total, member_count)
            yield members
        except (ArchiveError, PasswordRequired, EOFError, tarfile.TarError) as exc:
            raise ValueError('Invalid, encrypted or unsupported 7z collection') from exc
        finally:
            if factory:
                factory.close()


def load_sevenzip(path, *, temp_parent=None):
    from .evidence import load_collection, consolidate, _finish, _hash, _json, _verified_payloads
    path = Path(path).absolute()
    with path.open('rb') as stream:
        outer_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    bundles, seen, events = [], {}, []
    with collection_members(path, temp_parent=temp_parent) as members:
        for candidate, member in members:
            origin = {'path': str(path) + '!' + member,
                      'container': {'path': str(path), 'sha256': outer_hash, 'member': member}}
            bundle = load_collection(candidate, _package_origin=origin)
            packages = bundle.get('collection_packages', [])
            if len(packages) == 1 and packages[0].get('hash_basis') == 'received_payload_set_computed_on_analysis_machine':
                fingerprint = packages[0]['sha256']
            else:
                payloads = _verified_payloads(candidate)
                fingerprint = _hash(_json([(name, _hash(raw)) for name, raw in sorted(payloads.items())]).encode())
            event = {'kind': 'collection_transport', 'container': origin['container'],
                     'payload_sha256': fingerprint, 'source_ids': [s['id'] for s in bundle['sources']]}
            if fingerprint in seen:
                event['duplicate_of'] = seen[fingerprint]['member']
                event['source_ids'] = seen[fingerprint]['source_ids']
            else:
                seen[fingerprint] = {'member': member, 'source_ids': event['source_ids']}
                bundles.append(bundle)
            events.append(event)
    result = consolidate(bundles)
    result['events'].extend(events)
    _finish(result)
    return result

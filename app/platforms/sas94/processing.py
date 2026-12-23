"""Deterministic processing shared by the SAS94 CLI and web adapters.

Callers supply permitted archive paths. Paths recorded inside evidence are never
opened to recover original files from the report machine.
"""
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import stat
import tarfile
from zipfile import ZipFile


def baseline_comparison(paths):
    """Compare supported uploaded Collector bundles with the official baseline.

    The web workflow keeps the original upload immutable. Only native tar
    Collector bundles are eligible for this content comparison. Other valid
    SAS evidence formats remain processable and are explicitly marked as not
    comparable rather than silently using a historical inventory.
    """
    from .baseline import metadata
    info = metadata()
    paths = [Path(path).resolve() for path in paths]
    if not paths or any(not tarfile.is_tarfile(path) for path in paths):
        return {**info, 'status': 'NOT_RUN_UNSUPPORTED_FORMAT', 'bundles': [], 'rows': []}
    from .content_compare import compare
    rows = compare(info['root'], paths)
    active_paths = {row['logical_path'] for row in rows if row.get('status') != 'BASELINE_ONLY'}
    baseline_root = Path(info['root'])
    baseline_paths = {p.relative_to(baseline_root).as_posix() for p in baseline_root.rglob('*')
                      if p.is_file() and p.name != '.LOCKED'
                      and p.relative_to(baseline_root).parts[0] in {'sasconfig', 'sashome'}}
    baseline_without_active = sorted(baseline_paths - active_paths)
    bundle_records = []
    for path in paths:
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        bundle_records.append({'path': str(path), 'sha256': digest.hexdigest()})
    return {**info, 'status': 'COMPLETED', 'bundles': bundle_records, 'rows': rows,
            'active_without_baseline': [row for row in rows if row.get('status') == 'NO_BASELINE'],
            'baseline_without_active': baseline_without_active}


def load_collections(paths, *, temp_parent=None):
    from .evidence import load_collection, consolidate, validate_consolidation_identities
    bundles = [load_collection(path, temp_parent=temp_parent) for path in paths]
    if not bundles:
        raise ValueError('At least one collection is required.')
    validate_consolidation_identities(bundles)
    # These freshly loaded objects belong to this call. Avoid copying hundreds
    # of thousands of observations before handing them to the common engine.
    return bundles[0] if len(bundles) == 1 else consolidate(bundles, copy_inputs=False)


def validate_architecture_answer(key, value, note, bundle=None):
    from .architecture import ROLE_NAMES
    if key.startswith('architecture.roles@') and value:
        allowed = {name.casefold() for name in ROLE_NAMES} | {name.casefold() for name in ROLE_NAMES.values()}
        if any(part.strip().casefold() not in allowed for part in re.split('[,;\n]', value) if part.strip()):
            raise ValueError('Uma função não é reconhecida. Utilize as funções indicadas junto do campo.')
        if not note:
            raise ValueError('Indique a fonte ou justificação das funções declaradas.')
    if key.startswith('architecture.relationships@') and value:
        names = {str(name).casefold() for host in (bundle or {}).get('hosts', [])
                 for name in (host.get('hostname'), host.get('fqdn')) if name}
        for line in value.splitlines():
            parts = [part.strip() for part in line.split('|')]
            if len(parts) != 2 or parts[0].casefold() not in names or not parts[1]:
                raise ValueError('Cada ligação precisa de um servidor de destino identificado e de um tipo, separados por |.')
        if not note:
            raise ValueError('Indique a fonte ou justificação das ligações declaradas.')


def manual_topology(bundle, answers):
    from .architecture import ROLE_NAMES
    from .evidence import add_manual_answers
    roles = {name.casefold(): name for name in ROLE_NAMES}
    roles.update({label.casefold(): name for name, label in ROLE_NAMES.items()})
    result = bundle
    for key, answer in answers.items():
        if (not isinstance(answer, dict) or answer.get('scope_review_required')
                or answer.get('decision') in {'observed', 'unresolved'}):
            continue
        value = str(answer.get('value') or '')
        if not value:
            continue
        if key.startswith('architecture.roles@'):
            validate_architecture_answer(key, value, answer.get('note', ''), bundle)
            selected = list(dict.fromkeys(roles[part.strip().casefold()]
                for part in re.split('[,;\n]', value) if part.strip()))
            result = add_manual_answers(result, {'web.roles': {'value': selected, 'host': key.split('@', 1)[1],
                'status': 'confirmed', 'note': answer.get('note', '')}}, actor=answer.get('provided_by', 'operator'))
        elif key.startswith('architecture.relationships@'):
            validate_architecture_answer(key, value, answer.get('note', ''), bundle)
            for line in value.splitlines():
                target, kind = [part.strip() for part in line.split('|')]
                result = add_manual_answers(result, {'topology.relationship': {'value': {
                    'from': key.split('@', 1)[1], 'to': target, 'type': kind}, 'status': 'confirmed',
                    'note': answer.get('note', '')}}, actor=answer.get('provided_by', 'operator'))
    return result


def identity_sources(paths, extracted, scratch):
    """Recover exact identity originals from caller-selected, validated inputs."""
    from ... import config
    from .evidence import _valid_member
    wanted = {fact.get('source', {}).get('sha256') for fact in extracted.get('facts', [])
              if fact.get('key') in {'system.hostname', 'system.short_hostname', 'system.fqdn',
                                     'configuration.os.localhost.host.name'}} - {None, ''}
    matched = {}
    scratch = Path(scratch)
    scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
    expanded = 0

    def retain(stream, size):
        nonlocal expanded
        expanded += size
        if size > config.MAX_MEMBER_BYTES or expanded > config.MAX_EXPANDED_BYTES:
            raise ValueError('O conjunto excede o limite de expansão permitido.')
        raw = stream.read(size + 1)
        if len(raw) != size:
            raise ValueError('O tamanho de uma fonte não corresponde ao pacote.')
        checksum = hashlib.sha256(raw).hexdigest()
        if checksum in wanted:
            path = scratch / checksum
            path.write_bytes(raw)
            path.chmod(0o600)
            matched[checksum] = path

    def inspect(path):
        path = Path(path)
        if path.is_symlink():
            raise ValueError('Ligações e ficheiros especiais não são aceites nas recolhas.')
        if path.is_dir():
            for index, member in enumerate(path.rglob('*')):
                if index >= config.MAX_ENTRIES:
                    raise ValueError('O pacote contém demasiadas entradas.')
                info = member.lstat()
                if stat.S_ISDIR(info.st_mode):
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('Ligações e ficheiros especiais não são aceites nas recolhas.')
                with member.open('rb') as stream:
                    retain(stream, info.st_size)
        elif path.suffix.lower() == '.7z':
            from .sevenzip import collection_members
            with collection_members(path, temp_parent=scratch.parent) as members:
                for member, _ in members:
                    inspect(member)
        elif tarfile.is_tarfile(path):
            with tarfile.open(path, 'r:*') as archive:
                for index, member in enumerate(archive):
                    if index >= config.MAX_ENTRIES:
                        raise ValueError('O pacote contém demasiadas entradas.')
                    if not _valid_member(member.name) or not (member.isfile() or member.isdir()):
                        raise ValueError('Invalid archive identity member.')
                    if member.isfile():
                        with archive.extractfile(member) as stream:
                            retain(stream, member.size)
        elif path.suffix.lower() == '.zip':
            with ZipFile(path) as archive:
                if len(archive.infolist()) > config.MAX_ENTRIES:
                    raise ValueError('O pacote contém demasiadas entradas.')
                for member in archive.infolist():
                    mode = (member.external_attr >> 16) & 0o170000
                    if (not _valid_member(member.filename.rstrip('/'))
                            or mode not in {0, stat.S_IFREG, stat.S_IFDIR}):
                        raise ValueError('Invalid archive identity member.')
                    if not member.is_dir():
                        with archive.open(member) as stream:
                            retain(stream, member.file_size)
        # A standalone normalized JSON is not an original machine capture.
        # It remains a valid draft input; never follow its arbitrary source paths.

    for path in paths:
        inspect(path)
    return matched


def generate(bundle, target, *, answers=None, source_paths=(), template_path=None, logo=None, checkpoint=None, private_soi=None):
    """Apply the same answers, identities, diagram, Word and validation rules."""
    from .host_identity import build_identity_manifest
    from .report import generate_report
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    identity = {'status': 'incomplete', 'manifest': None,
                'gaps': [{'reason': 'Original identity captures not supplied.'}]}
    if source_paths:
        originals = identity_sources(source_paths, bundle, target.parent / 'identity-inputs')
        identity = build_identity_manifest(bundle, originals, target.parent / 'identity')
    manual = {key: deepcopy(value) for key, value in (answers or {}).items()
              if not isinstance(value, dict) or not value.get('scope_review_required')}
    effective = manual_topology(bundle, manual)
    rendered = generate_report(effective, target, manual_answers=manual, template_path=template_path,
        logo=logo, private_soi=private_soi, require_pagination=True, checkpoint=checkpoint, identity_manifest=identity['manifest'], identity_environment=bundle.get('environment'))
    rendered['identity_preparation'] = identity
    return rendered

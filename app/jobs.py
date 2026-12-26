"""Single-owner durable queue with fenced, bounded local report attempts."""
import fcntl
import errno
import json
import logging
import os
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from . import db, config
from .job_diagnostics import failure_fields, milliseconds, WORD_STEPS
from .config import DATA_DIR, ROOT
from .platform_service import automatic_catalogue, catalogue_labels, extract_installation, render_installation, digest

log = logging.getLogger(__name__)


def _failure_details(error, stage=None):
    """Bounded failure categories; never interpolate exception text or values."""
    preserved = ' As recolhas e as respostas foram conservadas.'
    # Check resource errors before importing report adapters: classification
    # must require as little new memory as possible after allocation failure.
    if isinstance(error, MemoryError):
        return ('worker_memory_limit',
                'O processamento atingiu o limite de memória. Reveja a capacidade de processamento antes de repetir.' + preserved)
    if isinstance(error, TimeoutError):
        return ('worker_timeout',
                'O processamento excedeu o tempo permitido. Reveja a capacidade e o limite de duração antes de repetir.' + preserved)
    if isinstance(error, OSError) and error.errno in {errno.ENOSPC, errno.EDQUOT}:
        return ('worker_disk_space',
                'O armazenamento disponível ou a quota de disco não permitem concluir o relatório. '
                'Verifique o espaço da aplicação antes de repetir.' + preserved)
    from .platforms import CollectionScopeError
    if isinstance(error, CollectionScopeError):
        return ('collection_scope', 'Confirme que as recolhas pertencem à mesma instalação e substitua as fontes incompatíveis.' + preserved)
    from .platforms.sas94.logo_acquisition import LogoUnavailable
    if isinstance(error, LogoUnavailable):
        return ('customer_logo', 'Falha ao obter ou validar o logótipo do site oficial.' + preserved)
    from .platforms.sas94.cover import CoverCapacityError
    if isinstance(error, CoverCapacityError):
        return ('cover_capacity',
                'A lista de produtos excede o espaço disponível na capa do modelo. '
                'Reveja o catálogo de capa ou o modelo aprovado antes de repetir.' + preserved)
    from .platforms.sas94.document_validation import DocumentValidationError
    from .documents.integrity import DocxIntegrityError
    if isinstance(error, DocxIntegrityError):
        return ('document_integrity',
                'O documento foi bloqueado pela validação de integridade DOCX: '
                + ', '.join(error.codes) + '. A versão anterior permanece disponível.' + preserved)
    if isinstance(error, DocumentValidationError):
        return ('document_validation',
                'O documento foi bloqueado pela validação automática: ' + ', '.join(error.codes)
                + '. Os originais e as respostas foram conservados; reveja as fontes e a validação.')
    stage_errors = {
        'starting': 'Falha ao preparar o processamento das recolhas.',
        'validation': 'Falha ao ler ou extrair as recolhas. Confirme a plataforma e a integridade dos arquivos.',
        'word': 'Falha ao gerar o documento Word.',
        'verification': 'Falha ao verificar a confidencialidade ou a integridade do documento Word.',
        'evidence': 'Falha ao guardar as evidências da versão.',
        'publication': 'Falha ao publicar a nova versão do relatório.',
    }
    if stage in stage_errors:
        return 'validation_or_generation', stage_errors[stage] + preserved
    return ('validation_or_generation',
            'A validação ou geração falhou. Os originais e as respostas foram conservados. '
            'Confirme a plataforma, a integridade e o cliente/ambiente das recolhas; pode corrigir as fontes e repetir.')


def _publication_paths(value, staging, final):
    """Persist paths of the immutable publication, never vanished attempt paths."""
    old, new, memo = str(staging), str(final), {}
    def visit(item):
        if isinstance(item, (dict, list)):
            identity = id(item)
            if identity in memo:
                return memo[identity]
            if isinstance(item, dict):
                changed = {key: visit(child) for key, child in item.items()}
                result = item if all(changed[key] is child for key, child in item.items()) else changed
            else:
                changed = [visit(child) for child in item]
                result = item if all(a is b for a, b in zip(item, changed)) else changed
            memo[identity] = result
            return result
        if isinstance(item, str) and (item == old or item.startswith(old + '/')):
            return new + item[len(old):]
        return item
    return visit(value)


def _write_json(path, value, *, compress=True):
    """Stream complete evidence instead of allocating a second huge JSON string."""
    from .json_storage import write_json_artifact
    return write_json_artifact(path, value, compress=compress)


def _claim(conn, ident, token):
    started = db.now()
    start = milliseconds()
    return conn.execute(
        """UPDATE installations SET job_token=?, state='extracting', stage='starting',
           progress=?, heartbeat=?, error=NULL WHERE id=? AND lifecycle='active'
           AND job_token IS NULL AND state NOT IN ('receiving','editing')""",
        (token, json.dumps({'started_at': started, 'start_ms': start, 'stage_ms': start}), started, ident)).rowcount == 1


def _stage(ident, token, stage):
    with db.connect() as conn:
        return conn.execute("""UPDATE installations SET stage=?,heartbeat=?,state=?,
            progress=json_remove(json_set(progress,'$.stage_ms',?),'$.substage','$.step_ms')
            WHERE id=? AND job_token=? AND lifecycle='active'""",
            (stage, db.now(), 'extracting' if stage == 'validation' else 'generating',
             milliseconds(), ident, token)).rowcount == 1


def _word_step(ident, token, step):
    if step not in WORD_STEPS:
        raise ValueError('Unknown worker substage')
    with db.connect() as conn:
        conn.execute("""UPDATE installations SET progress=json_set(progress,'$.substage',?,'$.step_ms',?)
            WHERE id=? AND job_token=? AND stage='word' AND lifecycle='active'""",
            (step, milliseconds(), ident, token))


def _publish(ident, token, directory, manifest, *, provenance=None):
    """Only the owner of the exact input revision may publish."""
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT * FROM installations WHERE id=?', (ident,)).fetchone()
        if (not row or row['job_token'] != token or row['revision'] != manifest['source_revision']
                or row['lifecycle'] != 'active' or row['generation'] >= manifest['number']):
            return False
        timestamp = manifest['created_at']
        from .json_storage import read_json_artifact, encode_database_json
        if provenance is None:
            provenance = read_json_artifact(directory / 'provenance.json')
        if row['platform'] == 'sas94':
            # Bind normal and crash-recovered publication to the exact package
            # that passed the generator's semantic and confidentiality checks.
            from .documents.integrity import DocxIntegrityError
            checked = provenance['validation'].get('document_validation', {})
            actual = digest(directory / 'report.docx')
            entries = [item for item in manifest['files'] if item['path'] == 'report.docx']
            if (checked.get('download_allowed') is not True or checked.get('document_sha256') != actual
                    or manifest['document_integrity']['document_sha256'] != actual
                    or len(entries) != 1 or entries[0]['sha256'] != actual):
                raise DocxIntegrityError([{'code': 'DOCX_CHANGED_DURING_VALIDATION'}])
            from .documents.pdf import validate_pdf
            pdf_path = directory / 'report.pdf'
            pdf_check = validate_pdf(pdf_path)
            pdf_entries = [item for item in manifest['files'] if item['path'] == 'report.pdf']
            if (len(pdf_entries) != 1 or pdf_entries[0].get('size') != pdf_path.stat().st_size
                    or pdf_entries[0].get('sha256') != pdf_check['pdf_sha256']):
                raise ValueError('PDF_CHANGED_DURING_VALIDATION')
        conn.execute('INSERT INTO versions (installation_id,number,created_at,filename,unresolved,answers,manifest,confidentiality_policy,source_revision) VALUES (?,?,?,?,?,?,?,?,?)',
            (ident, manifest['number'], timestamp, directory.name + '/report.docx', manifest['unresolved'],
             json.dumps(provenance['answers'], ensure_ascii=False), json.dumps(manifest, ensure_ascii=False),
             manifest.get('confidentiality_policy'), manifest['source_revision']))
        conn.execute("UPDATE installations SET state='ready',stage='complete',error=NULL,generation=?,updated_at=?,expires_at=?,extracted=?,heartbeat=?,job_token=NULL WHERE id=? AND job_token=?",
            (manifest['number'], timestamp, db.expiry(timestamp), encode_database_json(provenance['extracted']),
             timestamp, ident, token))
        if manifest.get('automatic_catalogue'):
            labels = catalogue_labels(row['platform'], provenance['extracted'], provenance['answers'])
            conn.execute('UPDATE installations SET customer=?,environment=?,topology=? WHERE id=?', (*labels, ident))
        db.audit('report.published', actor=row['owner_id'], installation_id=ident,
                 details={'version':manifest['number'],'revision':manifest['source_revision'],'policy':manifest.get('confidentiality_policy')},conn=conn)
    return True


def process(ident, token=None):
    """Run inside an isolated child; direct entry supports local tests."""
    if token is None:
        token = secrets.token_hex(16)
        with db.connect() as conn:
            if not _claim(conn, ident, token):
                return
    folder = DATA_DIR / ident
    staging = folder / 'attempts' / token
    final = None
    try:
        job = db.get(ident, include_extracted=False)
        if not job or job.get('job_token') != token or job.get('lifecycle') != 'active':
            return
        staging.mkdir(parents=True, exist_ok=False, mode=0o700)
        if not _stage(ident, token, 'validation'):
            return
        extracted = extract_installation(job, folder)
        if not _stage(ident, token, 'word'):
            return
        number = job['generation'] + 1
        final = folder / 'reports' / ('v' + str(number) + '-' + token)

        current_step = None

        def checkpoint(step):
            nonlocal current_step
            if step != current_step:
                _word_step(ident, token, step)
                current_step = step

        rendered = render_installation(job, extracted, staging / 'report.docx', number,
                                       source_folder=folder / 'input', checkpoint=checkpoint)
        checkpoint('publication_preparation')
        rendered = _publication_paths(rendered, staging, final)
        if not _stage(ident, token, 'verification'):
            return
        from .documents.confidentiality import validate_docx_confidentiality, POLICY_VERSION
        confidentiality = validate_docx_confidentiality(staging / 'report.docx')
        from .documents.integrity import validate_docx_integrity
        if job['platform'] == 'sas94':
            integrity = validate_docx_integrity(staging / 'report.docx', require_core_timestamps=True)
            from .documents.pdf import convert_docx_to_pdf
            rendered['validation']['pdf_conversion'] = convert_docx_to_pdf(
                staging / 'report.docx', staging / 'report.pdf')
            if rendered['validation']['pdf_conversion'].get('source_sha256') != integrity['document_sha256']:
                raise ValueError('PDF source does not match the validated DOCX')
        else:
            integrity = validate_docx_integrity(staging / 'report.docx')
        if not _stage(ident, token, 'evidence'):
            return
        provenance = {'schema': 'viyadocsas-version-v1', 'platform': job['platform'],
            'source_revision': job['revision'], 'extracted': rendered['extracted'], 'answers': job['answers'],
            'collections': job['collections'], 'attachments': job['attachments'], 'validation': rendered['validation'],
            'confidentiality': confidentiality, 'document_integrity': integrity}
        _write_json(staging / 'provenance.json', provenance)
        for name, value in rendered['artifacts'].items():
            _write_json(staging / ('engine-' + name + '.json'), value)
        manifest = {'schema': 'viyadocsas-publication-v1', 'installation_id': ident, 'number': number,
            'job_token': token, 'source_revision': job['revision'], 'created_at': db.now(),
            'automatic_catalogue': automatic_catalogue(job),
            'platform': job['platform'], 'unresolved': rendered['unresolved'], 'confidentiality_policy': POLICY_VERSION,
            'document_integrity': integrity,
            'identity_ready': rendered.get('validation', {}).get('machine_identity', {}).get('delivery_ready')
                if job['platform'] == 'sas94' else None,
            'files': [{'path': p.relative_to(staging).as_posix(), 'size': p.stat().st_size, 'sha256': digest(p)} for p in sorted(staging.rglob('*')) if p.is_file()]}
        _write_json(staging / 'manifest.json', manifest, compress=False)
        # Close the interval between the parent's sampling and atomic rename.
        # No publication may exceed the capacity reserved during admission.
        if sum(p.stat().st_size for p in staging.rglob('*') if p.is_file()) > config.MAX_JOB_DISK_BYTES:
            raise OSError(errno.EDQUOT, 'Generated publication exceeds the configured disk allowance.')
        for path in staging.rglob('*'):
            if path.is_file():
                path.chmod(0o600)
                with path.open('rb') as stream:
                    os.fsync(stream.fileno())
        if not _stage(ident, token, 'publication'):
            return
        final.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.replace(staging, final)
        fd = os.open(final.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        _publish(ident, token, final, manifest, provenance=provenance)
    except Exception as exc:
        # Parser exceptions may contain raw confidential input. Persist no raw exception.
        with db.connect() as conn:
            attempt = conn.execute('SELECT stage,progress,revision,owner_id FROM installations WHERE id=? AND job_token=?',
                                   (ident, token)).fetchone()
        if not attempt:
            return
        reason_code, message = _failure_details(exc, attempt['stage'])
        details = failure_fields(attempt, reason_code, error=exc)
        if reason_code in {'document_validation', 'document_integrity'}:
            if staging.is_dir():
                try:
                    _write_json(staging / 'document-validation-failed.json', exc.report)
                except (OSError, ValueError):
                    # A full attempt directory must not prevent the durable
                    # queue from recording that publication was blocked.
                    pass
        with db.connect() as conn:
            if final and (final / 'manifest.json').is_file() and reason_code != 'document_integrity':
                # Keep the fence until the parent/restart reconciles the fully
                # written publication. Clearing it would orphan a valid report.
                failed = conn.execute("UPDATE installations SET state='generating',stage='publication_recovery',error=?,heartbeat=? WHERE id=? AND job_token=? AND lifecycle='active'", (message, db.now(), ident, token))
            else:
                failed = conn.execute("UPDATE installations SET state='error',stage='failed',error=?,heartbeat=?,job_token=NULL WHERE id=? AND job_token=? AND lifecycle='active'", (message, db.now(), ident, token))
            if failed.rowcount:
                db.audit('report.failed', actor=attempt['owner_id'], installation_id=ident, details=details, conn=conn)


def _exit_failure(conn, ident, token, stage, message, reason, code):
    row = conn.execute('SELECT owner_id,stage,progress,revision FROM installations WHERE id=? AND job_token=?',
                       (ident, token)).fetchone()
    if not row:
        return
    changed = conn.execute("UPDATE installations SET state='error',stage=?,error=?,job_token=NULL WHERE id=? AND job_token=?",
                           (stage, message, ident, token))
    if changed.rowcount:
        db.audit('report.failed', actor=row['owner_id'], installation_id=ident, conn=conn,
                 details=failure_fields(row, reason, exit_status=code))


def recover_publications():
    """Reconcile crash between directory rename and database publication."""
    with db.connect() as conn:
        jobs = [dict(row) for row in conn.execute("SELECT id,job_token,platform FROM installations WHERE state IN ('extracting','generating') AND lifecycle='active'")]
    for job in jobs:
        if not job['job_token']:
            continue
        for path in (DATA_DIR / job['id'] / 'reports').glob('v*-' + job['job_token'] + '/manifest.json'):
            try:
                manifest = json.loads(path.read_text(encoding='utf-8'))
                if manifest['installation_id'] != job['id'] or manifest['job_token'] != job['job_token']:
                    continue
                root = path.parent
                if (len([row for row in manifest['files'] if row.get('path') == 'report.docx']) != 1
                        or (job['platform'] == 'sas94' and len([row for row in manifest['files'] if row.get('path') == 'report.pdf']) != 1)):
                    continue
                if any(not (root / row['path']).resolve().is_relative_to(root.resolve())
                       or (root / row['path']).stat().st_size != row['size']
                       or digest(root / row['path']) != row['sha256'] for row in manifest['files']):
                    continue
                from .documents.confidentiality import validate_docx_confidentiality
                from .documents.integrity import validate_docx_integrity
                validate_docx_integrity(root / 'report.docx', require_core_timestamps=job['platform'] == 'sas94')
                validate_docx_confidentiality(root / 'report.docx')
                if job['platform'] == 'sas94':
                    from .documents.pdf import validate_pdf
                    validate_pdf(root / 'report.pdf')
                _publish(job['id'], job['job_token'], root, manifest)
            except (OSError, ValueError, KeyError, TypeError):
                log.error('Publication recovery validation failed for %s', job['id'])


def cleanup():
    """Claim expiry atomically; edits and jobs require active lifecycle."""
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        claimed = conn.execute("UPDATE installations SET lifecycle='deleting',job_token=NULL WHERE expires_at<? AND state IN ('ready','error') AND lifecycle='active' AND owner_id IS NOT NULL AND retention_hold=0 RETURNING id,owner_id", (db.now(),)).fetchall()
        for row in claimed:
            db.audit('retention.claimed', actor=row['owner_id'], installation_id=row['id'],
                     details={'reason_code':'expired'}, conn=conn)
        pending = [row['id'] for row in conn.execute("SELECT id FROM installations WHERE lifecycle='deleting'")]
    # Interrupted deletion resumes from the tombstone, outside the DB lock.
    for ident in pending:
        folder, trash = DATA_DIR / ident, DATA_DIR / '.trash' / ident
        trash.parent.mkdir(mode=0o700, exist_ok=True)
        if folder.exists() and not trash.exists():
            os.replace(folder, trash)
        if trash.exists():
            shutil.rmtree(trash)
        with db.connect() as conn:
            conn.execute("DELETE FROM installations WHERE id=? AND lifecycle='deleting'", (ident,))


class Worker:
    def __init__(self):
        self.stop = threading.Event()
        self.thread = None
        self.child = None
        self.owner_lock = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.owner_lock = (DATA_DIR / '.worker.lock').open('a+')
        try:
            fcntl.flock(self.owner_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.owner_lock.close()
            self.owner_lock = None
            raise RuntimeError('Outro processo já controla a fila deste volume.')
        self.stop.clear()
        recover_publications()
        with db.connect() as conn:
            conn.execute("UPDATE installations SET state='queued',job_token=NULL,stage='queued' WHERE state IN ('extracting','generating') AND lifecycle='active'")
            conn.execute("UPDATE installations SET state='error',job_token=NULL,error='O envio foi interrompido. Os dados anteriores foram conservados.' WHERE state IN ('receiving','editing') AND lifecycle='active'")
        self.thread = threading.Thread(target=self.run, name='report-worker', daemon=True)
        self.thread.start()

    def _run_child(self, ident, token):
        env = {key: os.environ[key] for key in ('PATH', 'LANG', 'LC_ALL', 'TZ', 'VIYADOCSAS_PAGINATION_PYTHON',
            'MAX_UPLOAD_MB', 'MAX_EXPANDED_MB', 'REPORT_TEMPLATE', 'JOB_MEMORY_MB', 'JOB_TIMEOUT_SECONDS', 'MAX_JOB_DISK_MB') if key in os.environ}
        env.update(DATA_DIR=str(DATA_DIR), PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1')
        # This queue has a single owner. Only relay new, sanitised audit data,
        # never stdout/stderr from parsers or external rendering processes.
        with db.connect() as conn:
            before = conn.execute('SELECT coalesce(max(id),0) FROM audit_events').fetchone()[0]
        self.child = subprocess.Popen([sys.executable, '-m', 'app.job_runner', ident, token, str(os.getpid())], cwd=ROOT,
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        timeout_seconds = int(os.environ.get('JOB_TIMEOUT_SECONDS', '1800'))
        deadline = time.monotonic() + timeout_seconds
        timeout_message = (f'O processamento excedeu o limite de {timeout_seconds} segundos '
                           '(JOB_TIMEOUT_SECONDS). As fontes e versões anteriores foram conservadas.')
        while self.child.poll() is None:
            stopped = self.stop.wait(.25)
            attempt = DATA_DIR / ident / 'attempts' / token
            used = 0
            for path in attempt.rglob('*'):
                try:
                    if path.is_file() and not path.is_symlink():
                        used += path.stat().st_size
                except FileNotFoundError:
                    continue  # Publication may atomically rename the attempt.
            storage_full = (used > config.MAX_JOB_DISK_BYTES or
                shutil.disk_usage(DATA_DIR).free < int(os.environ.get('MIN_FREE_SPACE_MB','256')) * 1024**2)
            if stopped or time.monotonic() >= deadline or storage_full:
                os.killpg(self.child.pid, signal.SIGTERM)
                try:
                    self.child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(self.child.pid, signal.SIGKILL)
                    self.child.wait(timeout=3)
                recover_publications()
                message = ('O processamento foi interrompido; as fontes e versões anteriores foram conservadas.'
                           if stopped else 'O armazenamento disponível para o processamento é insuficiente.'
                           if storage_full else timeout_message)
                with db.connect() as conn:
                    if self.stop.is_set():
                        conn.execute("UPDATE installations SET state='queued',stage='queued',error=?,job_token=NULL WHERE id=? AND job_token=?",
                                     (message, ident, token))
                    else:
                        reason = 'resource_limit' if storage_full else 'timeout'
                        _exit_failure(conn, ident, token, reason, message, reason, self.child.returncode)
                break
            with db.connect() as conn:
                conn.execute('UPDATE installations SET heartbeat=? WHERE id=? AND job_token=?', (db.now(), ident, token))
        code = self.child.returncode
        self.child = None
        recover_publications()
        if code:
            with db.connect() as conn:
                cpu_timeout = code == -signal.SIGXCPU
                stage = 'timeout' if cpu_timeout else 'failed'
                message = timeout_message if cpu_timeout else 'O processo terminou inesperadamente; pode repetir sem perder as versões anteriores.'
                _exit_failure(conn, ident, token, stage, message, 'timeout' if cpu_timeout else 'unexpected_exit', code)
        with db.connect() as conn:
            event = conn.execute("""SELECT id,details FROM audit_events WHERE id>? AND installation_id=?
                AND event='report.failed' ORDER BY id DESC LIMIT 1""", (before, ident)).fetchone()
            if event:
                # A caught exception can exit normally. Only the parent knows the actual status.
                conn.execute("UPDATE audit_events SET details=json_set(details,'$.worker_exit_status',?) WHERE id=?",
                             (code, event['id']))
                log.error('Worker failure audit_id=%d exit=%s %s', event['id'], code, event['details'])

    def run(self):
        next_cleanup = 0
        while not self.stop.is_set():
            try:
                with db.connect() as conn:
                    conn.execute('BEGIN IMMEDIATE')
                    row = conn.execute("SELECT id FROM installations WHERE state IN ('queued','regenerate') AND job_token IS NULL AND lifecycle='active' ORDER BY updated_at LIMIT 1").fetchone()
                    token = secrets.token_hex(16)
                    claimed = row is not None and _claim(conn, row['id'], token)
                if claimed:
                    self._run_child(row['id'], token)
                if time.monotonic() >= next_cleanup:
                    cleanup()
                    next_cleanup = time.monotonic() + 3600
            except Exception as exc:
                log.error('Queue maintenance failed (%s)', type(exc).__name__)
            self.stop.wait(.25)

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=10)
        if self.thread and self.thread.is_alive():
            raise RuntimeError('Não foi possível terminar o controlador da fila em segurança.')
        if self.owner_lock:
            fcntl.flock(self.owner_lock, fcntl.LOCK_UN)
            self.owner_lock.close()
            self.owner_lock = None

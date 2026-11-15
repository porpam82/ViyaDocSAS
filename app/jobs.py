import json
import logging
import shutil
import threading
import time

from . import db
from .platforms.viya4.collector import extract, PackageError
from .config import DATA_DIR
from .workflows import prepare_deployment, render_report

log = logging.getLogger(__name__)


def process(ident):
    job=db.get(ident)
    folder=DATA_DIR / ident
    try:
        extracted=job['extracted']
        if extracted is None:
            extracted=extract(folder / 'input' / 'archive.tgz')
            db.update(ident,extracted=extracted,state='generating')
        attachment=job['attachments'].get('deployment')
        data_attachment=job['attachments'].get('deployment_data')
        deployment=prepare_deployment(
            extracted,
            report=folder/'input'/attachment['stored'] if attachment else None,
            data=folder/'input'/data_attachment['stored'] if data_attachment else None,
            report_name=attachment['name'] if attachment else None,
            data_name=data_attachment['name'] if data_attachment else None,
        )
        # Replace the previous attachment assessment; resolved warnings must
        # disappear on regeneration without changing the TGZ's observations.
        extracted['deployment']=deployment
        number=job['generation']+1
        out=folder/'reports'
        out.mkdir(parents=True,exist_ok=True,mode=0o700)
        name=f'installation-report-v{number}.docx'
        unresolved=render_report(extracted,job['answers'],out/name,number,job['versions'])
        # Immutable provenance for each version, including the answers and attachment used.
        (out/f'v{number}-provenance.json').write_text(json.dumps({'extracted':extracted,'answers':job['answers'],'attachments':job['attachments']},ensure_ascii=False,indent=2),encoding='utf-8')
        timestamp=db.now()
        with db.connect() as conn:
            conn.execute('INSERT INTO versions (installation_id,number,created_at,filename,unresolved,answers) VALUES (?,?,?,?,?,?)',
                         (ident,number,timestamp,name,unresolved,json.dumps(job['answers'],ensure_ascii=False)))
            conn.execute('UPDATE installations SET state=?,error=NULL,generation=?,updated_at=?,expires_at=?,extracted=? WHERE id=?',
                         ('ready',number,timestamp,db.expiry(timestamp),json.dumps(extracted,ensure_ascii=False),ident))
    except Exception as exc:
        message=str(exc) if isinstance(exc,PackageError) else 'O processamento não foi concluído. Os ficheiros foram conservados; pode voltar a tentar.'
        log.error('Installation %s failed: %s',ident,type(exc).__name__)
        db.update(ident,state='error',error=message)


def cleanup():
    with db.connect() as conn:
        rows=conn.execute("SELECT id FROM installations WHERE expires_at < ? AND state IN ('ready','error')",(db.now(),)).fetchall()
        for row in rows:
            folder=DATA_DIR/row['id']
            if folder.exists():
                shutil.rmtree(folder)
            conn.execute('DELETE FROM installations WHERE id=?',(row['id'],))


class Worker:
    def __init__(self):
        self.stop=threading.Event()
        self.thread=None

    def start(self):
        self.stop.clear()
        # One application process owns this durable queue (see deployment configuration).
        with db.connect() as conn:
            conn.execute("UPDATE installations SET state=CASE WHEN extracted IS NULL THEN 'queued' ELSE 'regenerate' END WHERE state IN ('extracting','generating')")
            conn.execute("UPDATE installations SET state='error',error='O envio foi interrompido. Volte a carregar os ficheiros.' WHERE state IN ('receiving','editing')")
        self.thread=threading.Thread(target=self.run,name='report-worker',daemon=True)
        self.thread.start()

    def run(self):
        next_cleanup=0
        while not self.stop.is_set():
            try:
                with db.connect() as conn:
                    conn.execute('BEGIN IMMEDIATE')
                    row=conn.execute("SELECT id,extracted FROM installations WHERE state IN ('queued','regenerate') ORDER BY updated_at LIMIT 1").fetchone()
                    if row:
                        conn.execute('UPDATE installations SET state=? WHERE id=?',('extracting' if row['extracted'] is None else 'generating',row['id']))
                if row:
                    process(row['id'])
                if time.monotonic()>=next_cleanup:
                    cleanup()
                    next_cleanup=time.monotonic()+3600
            except Exception as exc:
                log.error('Queue maintenance failed: %s',type(exc).__name__)
            self.stop.wait(1)

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=15)

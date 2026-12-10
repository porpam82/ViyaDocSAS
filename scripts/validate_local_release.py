#!/usr/bin/env python3
"""Real Compose/backup smoke on the explicitly isolated LOCAL test engine only.

Creates exclusively named synthetic volumes and keeps them for investigation.
Never uses the default Docker socket or touches an existing data volume. Secrets
exist only in a temporary mode-0600 environment file outside the repository.
"""
from __future__ import annotations
import argparse
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path('/home/porpam/.local/share/viyadocsas-test-tools')
SOCKET = TOOLS / 'docker.sock'
IMAGE = 'viyadocsas:implementation-local'
PORT = 18777
SERVICE = 'viya-reports'

SEED = r'''
from pathlib import Path
import json,sqlite3
from app.migrations import LEGACY_SCHEMA
p=Path('/data');db=p/'reports.sqlite3'
assert not db.exists(), 'Synthetic seed refuses an existing database'
c=sqlite3.connect(db)
for s in LEGACY_SCHEMA:c.execute(s)
a=json.dumps({'customer.name':{'value':'Synthetic legacy installation','note':'Preserve legacy note','metadata':{'nested':[1,2]},'source':'original synthetic evidence'}})
c.execute('INSERT INTO installations(id,workspace,name,archive_name,created_at,updated_at,expires_at,state,answers,attachments,generation) VALUES(?,?,?,?,?,?,?,?,?,?,?)',('synthetic-existing','release-test-workspace','Synthetic legacy installation','source.tgz','2026-01-01','2026-01-02','2099-01-01','ready',a,json.dumps({'excel':{'stored':'old.xlsx','name':'old.xlsx'}}),7))
c.execute('INSERT INTO versions VALUES(?,?,?,?,?,?)',('synthetic-existing',7,'2026-01-02','historical.docx',2,a));c.commit();c.close()
for name,value in {'synthetic-existing/input/archive.tgz':b'SYNTHETIC ORIGINAL COLLECTION', 'synthetic-existing/input/old.xlsx':b'SYNTHETIC IMPORTED EXCEL', 'synthetic-existing/reports/historical.docx':b'SYNTHETIC HISTORICAL WORD', 'synthetic-existing/reports/v7-provenance.json':b'{"synthetic":true,"evidence":"retained"}'}.items():
 f=p/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(value)
print('Synthetic legacy fixture created')
'''
INVENTORY = r'''
from pathlib import Path
import json,sqlite3,hashlib
p=Path('/data');c=sqlite3.connect(p/'reports.sqlite3');c.row_factory=sqlite3.Row
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert not c.execute('PRAGMA foreign_key_check').fetchall()
rows=[dict(r) for r in c.execute('SELECT id,workspace,answers,attachments,generation FROM installations ORDER BY id')]
versions=[dict(r) for r in c.execute('SELECT installation_id,number,filename,answers FROM versions ORDER BY installation_id,number')]
files={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and f.name not in {'reports.sqlite3','reports.sqlite3-wal','reports.sqlite3-shm','.migration.lock','.worker.lock'}}
print(json.dumps({'installations':rows,'versions':versions,'files':files},sort_keys=True))
'''
POST_WRITE = r'''
from pathlib import Path
import json
from app import db
j=db.get('synthetic-existing');a=j['answers'];a['customer.name']['note']='Synthetic accepted post-upgrade edit'
assert db.update_revision(j['id'],j['revision'],owner_id=j['owner_id'],actor='sas',answers=a)
p=Path('/data/synthetic-existing/reports/post-upgrade.docx');p.write_bytes(b'SYNTHETIC POST UPGRADE REPORT')
with db.connect() as c:c.execute('INSERT INTO versions(installation_id,number,created_at,filename,unresolved,answers) VALUES(?,?,?,?,?,?)',(j['id'],8,db.now(),p.name,0,json.dumps(a)))
print('Synthetic post-upgrade write accepted')
'''


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='Build with Compose; use after source freeze for final validation.')
    parser.add_argument('--label', default='initial', help='Non-secret artifact label.')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-z0-9-]+', args.label):
        raise SystemExit('Use a simple artifact label.')
    for name in ['DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH']:
        os.environ.pop(name, None)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', PORT))
    stamp = time.strftime('%Y%m%dT%H%M%S', time.gmtime()) + '-' + secrets.token_hex(3)
    project = 'viyadocsas-release-test-' + stamp.lower()
    destination = ROOT / 'diagnostics/implementation/docker' / (args.label + '-' + stamp)
    destination.mkdir(parents=True, exist_ok=False)
    destination.chmod(0o755)
    bootstrap = secrets.token_urlsafe(28)
    personal = secrets.token_urlsafe(32)
    credentials = [bootstrap, personal]
    reports = {'scope': 'isolated local Docker Compose; synthetic volumes only', 'production_tested': False,
               'socket': str(SOCKET), 'project': project, 'source_frozen_build': args.build, 'checks': {}, 'volumes': {},
               'validator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    docker = ['sudo', '-n', str(TOOLS / 'docker/docker'), '--host', 'unix://' + str(SOCKET)]
    log = destination / 'commands.log'

    def source_manifest():
        files = [ROOT / name for name in ['Dockerfile', '.dockerignore', 'compose.yaml', 'requirements/runtime.lock',
                 'report-templates/viya4/SAS_Viya_Platform_Installation_Report_Template_v2.docx',
                 'report-templates/sas94/SAS94_Installation_Report_Template.docx']]
        files += [path for path in (ROOT / 'app').rglob('*') if path.is_file()
                  and '__pycache__' not in path.parts and path.suffix != '.pyc']
        files += [path for path in (ROOT / 'collectors/sas94').iterdir() if path.is_file()
                  and path.suffix in {'.awk', '.sh', '.py', '.sas', '.ps1', '.md', '.tsv'}]
        return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(files)}

    source_before = source_manifest()
    source_record = json.dumps(source_before, sort_keys=True, indent=2)
    (destination / 'source-manifest.json').write_text(source_record)
    reports['source_manifest_sha256'] = hashlib.sha256(source_record.encode()).hexdigest()

    def run(command, *, good=True, timeout=120, input_text=None, log_output=True):
        result = subprocess.run(command, cwd=ROOT, text=True, input=input_text, capture_output=True, timeout=timeout)
        output = result.stdout + result.stderr
        safe = output
        for value in credentials:safe = safe.replace(value, '[REDACTED]')
        with log.open('a') as handle:
            handle.write(json.dumps({'command': command, 'exit_code': result.returncode}) + '\n')
            if log_output:handle.write(safe + '\n')
        if good and result.returncode:
            raise RuntimeError('Local smoke command failed; inspect redacted commands.log: ' + ' '.join(command[:5]))
        return result

    info = json.loads(run(docker + ['info', '--format', '{{json .}}'], log_output=False).stdout)
    if info['DockerRootDir'] != str(TOOLS / 'engine-data') or info['Driver'] != 'vfs':
        raise RuntimeError('Refusing an engine outside the explicitly isolated test data-root/vfs profile.')
    reports['engine'] = {'root': info['DockerRootDir'], 'driver': info['Driver'], 'version': info['ServerVersion']}
    compose_base = ['sudo', '-n', 'env', 'DOCKER_HOST=unix://' + str(SOCKET), 'DOCKER_BUILDKIT=0',
                    'PATH=' + str(TOOLS / 'docker') + ':' + os.environ['PATH'], str(TOOLS / 'docker-compose')]
    private = tempfile.TemporaryDirectory(prefix='viyadocsas-release-test-secret-')
    envfile = Path(private.name) / 'runtime.env'
    envfile.write_text('AUTH_BOOTSTRAP_USERNAME=sas\nAUTH_BOOTSTRAP_PASSWORD=' + bootstrap + '\nCOOKIE_SECURE=false\n')
    envfile.chmod(0o600)
    volume = project + '-data'; backup = project + '-backup'; restore = project + '-restore'; fresh = project + '-bootstrap'
    reports['volumes'] = {'data': volume, 'backup': backup, 'restore': restore, 'bootstrap': fresh}
    override = destination / 'compose.override.json'
    override.write_text(json.dumps({'services': {SERVICE: {
        'image': IMAGE, 'build': {'context': str(ROOT), 'network': 'host'}, 'restart': 'no', 'network_mode': 'host',
        'command': ['uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(PORT), '--workers', '1', '--proxy-headers'],
        'healthcheck': {'test': ['CMD', 'python', '-c', "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:18777/health'))['status']=='ok'"],
                        'interval': '2s', 'timeout': '3s', 'start_period': '3s', 'retries': 5},
        'environment': {'REQUIRE_EXISTING_DATA': 'true', 'COOKIE_SECURE': 'false', 'FORWARDED_ALLOW_IPS': '127.0.0.1'}
    }}, 'volumes': {'viya-reports-data': {'external': True, 'name': volume}}}, indent=2))

    def compose(*arguments, good=True, timeout=120, log_output=True):
        return run(compose_base + ['--project-name', project, '--env-file', str(envfile), '-f', str(ROOT / 'compose.yaml'),
                                   '-f', str(override), *arguments], good=good, timeout=timeout, log_output=log_output)

    # Compose still interpolates the base external name before applying override.
    with envfile.open('a') as stream:stream.write('DATA_VOLUME_NAME=' + volume + '\n')

    def container(vol, command, *, extra=(), stdin=None, good=True, user=None):
        cmd = docker + ['run', '--rm', '--network', 'host', '--env-file', str(envfile), '-e', 'DATA_DIR=/data',
                        '-e', 'REQUIRE_EXISTING_DATA=true', '-v', vol + ':/data']
        if user:cmd += ['--user', user]
        cmd += list(extra) + [IMAGE] + list(command)
        return run(cmd, input_text=stdin, good=good)

    def python(vol, code, **kwargs):
        return container(vol, ['python', '-'], extra=['-i', *kwargs.pop('extra', [])], stdin=code, **kwargs)

    def wait_state(wanted, timeout=30):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            cid = compose('ps', '-aq', log_output=False).stdout.strip()
            if cid:
                state = json.loads(run(docker + ['inspect', '--format', '{{json .State}}', cid], log_output=False).stdout)
                if state['Status'] == wanted or (wanted == 'healthy' and state.get('Health', {}).get('Status') == 'healthy'):
                    return state
            time.sleep(.5)
        raise RuntimeError('Timed out waiting for isolated test container: ' + wanted)

    try:
        config = json.loads(compose('config', '--format', 'json', log_output=False).stdout)
        service = config['services'][SERVICE]
        assert service['environment']['REQUIRE_EXISTING_DATA'] == 'true' and service['network_mode'] == 'host'
        assert config['volumes']['viya-reports-data']['external'] is True
        limit_keys = ['MAX_UPLOAD_MB', 'MAX_EXPANDED_MB', 'JOB_TIMEOUT_SECONDS', 'MAX_QUEUED_JOBS',
                      'MIN_FREE_SPACE_MB', 'MAX_STORAGE_MB', 'MAX_JOB_DISK_MB', 'JOB_MEMORY_MB']
        limits = {key: str(service['environment'][key]) for key in limit_keys}
        assert all(int(value) > 0 for value in limits.values())
        reports['resource_limits'] = limits
        reports['checks']['compose_config'] = True
        if args.build:
            compose('build', timeout=600)
            reports['checks']['compose_build'] = True
        reports['image_id'] = run(docker + ['image', 'inspect', IMAGE, '--format', '{{.Id}}']).stdout.strip()
        missing = compose('up', '-d', '--no-build', good=False)
        assert missing.returncode != 0 and 'external' in (missing.stdout + missing.stderr).lower()
        assert run(docker + ['volume', 'inspect', volume], good=False, log_output=False).returncode != 0
        reports['checks']['missing_external_volume_rejected'] = True
        for name in [volume, backup, restore, fresh]:
            if not name.startswith('viyadocsas-release-test-'):
                raise RuntimeError('Refusing a non-synthetic volume name.')
            assert run(docker + ['volume', 'inspect', name], good=False, log_output=False).returncode != 0
            run(docker + ['volume', 'create', '--label', 'viyadocsas.synthetic=true', name])
            container(name, ['python', '-c', "import os;os.chown('/data',10001,10001);os.chmod('/data',0o700)"], user='0')
        compose('up', '-d', '--no-build')
        wait_state('exited')
        logs = compose('logs', '--no-color').stdout
        assert 'reports.sqlite3 is missing' in logs
        python(volume, "from pathlib import Path; assert not Path('/data/reports.sqlite3').exists(); print('No replacement database created')")
        compose('down')
        reports['checks']['missing_database_rejected_without_creation'] = True
        # A separate explicitly fresh test volume proves opt-in initialization.
        container(fresh, ['python', '-c', 'from app import db; db.init()'], extra=['-e', 'REQUIRE_EXISTING_DATA=false'])
        container(fresh, ['python', '-m', 'app.auth', 'bootstrap'])
        reports['checks']['explicit_fresh_bootstrap'] = True
        python(volume, SEED)
        before = json.loads(python(volume, INVENTORY).stdout)
        (destination / 'legacy-inventory.json').write_text(json.dumps(before, indent=2))
        compose('up', '-d', '--no-build'); wait_state('exited')
        assert 'Database upgrade required' in compose('logs', '--no-color').stdout
        compose('down')
        reports['checks']['pending_schema_startup_rejected'] = True
        mount_backup = ['-v', backup + ':/backup']
        container(volume, ['python', '-m', 'app.migrations', '--data-dir', '/data', 'migrate', '--backup-dir', '/backup/pre-upgrade', '--writers-stopped'], extra=mount_backup)
        container(volume, ['python', '-m', 'app.migrations', 'verify-backup', '/backup/pre-upgrade'], extra=mount_backup)
        assert json.loads(python(volume, INVENTORY).stdout) == before
        reports['schema_versions'] = json.loads(python(volume, "import sqlite3,json; c=sqlite3.connect('/data/reports.sqlite3'); print(json.dumps([r[0] for r in c.execute('SELECT version FROM schema_migrations ORDER BY version')]))").stdout)
        reports['checks']['migration_preserved_legacy_records_and_hashes'] = True
        container(volume, ['python', '-m', 'app.auth', 'bootstrap'])
        python(volume, "from app import db; c=db.connect(); conn=c.__enter__(); assert conn.execute('SELECT owner_id FROM installations').fetchone()[0] is None; print('No automatic ownership assignment')")
        manifest = {'format': 'viyadocsas-ownership-v1', 'approved': True, 'workspaces': [
            {'workspace': 'release-test-workspace', 'username': 'sas', 'installation_ids': ['synthetic-existing']}]}
        (destination / 'synthetic-approved-ownership.json').write_text(json.dumps(manifest, indent=2))
        denied = {**manifest, 'approved': False}
        (destination / 'synthetic-unapproved-ownership.json').write_text(json.dumps(denied, indent=2))
        mounts = ['-v', str(destination) + ':/test-input:ro']
        rejected = container(volume, ['python', '-m', 'app.migrations', 'associate', '--manifest', '/test-input/synthetic-unapproved-ownership.json', '--writers-stopped'], extra=mounts, good=False)
        assert rejected.returncode != 0
        container(volume, ['python', '-m', 'app.migrations', 'associate', '--manifest', '/test-input/synthetic-approved-ownership.json', '--writers-stopped'], extra=mounts)
        python(volume, "import sqlite3; c=sqlite3.connect('/data/reports.sqlite3'); owner,held=c.execute('SELECT owner_id,retention_hold FROM installations').fetchone(); assert owner is not None and held == 1; print('Reviewed ownership preserves legacy retention hold')")
        reports['checks']['explicit_ownership_approval_gate'] = True
        compose('up', '-d', '--no-build'); wait_state('healthy')
        runtime_limits = compose('exec', '-T', SERVICE, 'python', '-c',
                                 'import os,json; print(json.dumps({key:os.environ[key] for key in ' + repr(limit_keys) + '}))')
        assert json.loads(runtime_limits.stdout) == limits
        reports['checks']['resource_limits_reach_runtime_environment'] = True
        base = f'http://127.0.0.1:{PORT}'
        jar = http.cookiejar.CookieJar(); opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        def request(path, form=None):
            data = urllib.parse.urlencode(form).encode() if form is not None else None
            req = urllib.request.Request(base + path, data=data, headers={'Origin': base} if form is not None else {})
            try:
                response = opener.open(req, timeout=10)
                return response.status, response.geturl(), response.read()
            except urllib.error.HTTPError as error:
                return error.code, error.geturl(), error.read()
        def csrf(body):
            match = re.search(rb'name="csrf"\s+value="([^"]+)"', body)
            if not match:raise RuntimeError('CSRF field not found in synthetic local form.')
            return match[1].decode()
        status, url, body = request('/login'); assert status == 200
        status, url, body = request('/login', {'csrf': csrf(body), 'username': 'sas', 'password': bootstrap})
        assert '/account/password' in url
        status, url, body = request('/account/password', {'csrf': csrf(body), 'current_password': bootstrap,
                                                          'new_password': personal, 'confirm_password': personal})
        assert '/login' in url
        status, url, body = request('/login', {'csrf': csrf(body), 'username': 'sas', 'password': personal})
        assert status == 200 and '/login' not in url
        status, _, body = request('/installations/synthetic-existing/reports/7')
        assert status == 200 and body == b'SYNTHETIC HISTORICAL WORD'
        reports['checks']['login_first_change_legacy_download'] = True
        cid = compose('ps', '-q').stdout.strip()
        mounts_before = run(docker + ['inspect', '--format', '{{json .Mounts}}', cid], log_output=False).stdout
        compose('restart'); wait_state('healthy')
        status, _, body = request('/installations/synthetic-existing/reports/7')
        assert status == 200 and body == b'SYNTHETIC HISTORICAL WORD'
        assert run(docker + ['inspect', '--format', '{{json .Mounts}}', cid], log_output=False).stdout == mounts_before
        reports['checks']['compose_restart_preserved_session_volume_and_history'] = True
        compose('down')
        python(volume, POST_WRITE)
        after = json.loads(python(volume, INVENTORY).stdout)
        assert len(after['versions']) == 2
        python(volume, "from app.migrations import backup_data; backup_data('/data','/backup/post-upgrade'); print('Post-upgrade writes safely preserved')", extra=mount_backup)
        container(volume, ['python', '-m', 'app.migrations', 'verify-backup', '/backup/post-upgrade'], extra=mount_backup)
        python(restore, "from pathlib import Path; import shutil; assert not list(Path('/data').iterdir()); shutil.copytree('/backup/pre-upgrade/data','/data',dirs_exist_ok=True); print('Backup restored to isolated synthetic volume')", extra=['-v', backup + ':/backup:ro'])
        assert json.loads(python(restore, INVENTORY).stdout) == before
        assert json.loads(python(volume, INVENTORY).stdout) == after
        container(volume, ['python', '-m', 'app.migrations', 'verify-backup', '/backup/pre-upgrade'], extra=['-v', backup + ':/backup:ro'])
        reports['checks']['backup_restore_exact_hashes_and_post_upgrade_preservation'] = True
        if args.build:
            assert source_manifest() == source_before, 'Source changed during final image validation; rebuild after freeze.'
            reports['checks']['source_unchanged_during_final_build_and_validation'] = True
        reports['checks']['production_or_coolify_actions'] = False
        reports['status'] = 'passed'
    except Exception as error:
        reports['status'] = 'failed'
        reports['error'] = str(error)
        raise
    finally:
        compose('down', good=False)
        reports['retained_synthetic_volumes'] = True
        reports['secrets_written_to_repository'] = False
        reports['elapsed_seconds'] = round(time.monotonic() - started, 2)
        reports['completed_at_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        (destination / 'result.json').write_text(json.dumps(reports, indent=2))
        artifacts = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in sorted(destination.iterdir()) if path.is_file()}
        (destination / 'artifact-manifest.json').write_text(json.dumps(artifacts, indent=2, sort_keys=True))
        private.cleanup()
        print(json.dumps({'status': reports.get('status'), 'result': str(destination / 'result.json')}), flush=True)


if __name__ == '__main__':
    main()

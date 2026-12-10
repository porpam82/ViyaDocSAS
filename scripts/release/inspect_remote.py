#!/usr/bin/env python3
"""Read-only remote Docker/SQLite inventory; never start the web application.

Run on the existing Coolify SERVER, not the developer workstation. --list shows
candidate service containers. --container requires an explicit operator choice.
The existing image reads only the existing /data mount through a read-only helper;
private inventory is saved outside Git. No password/session values are exported.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess


SAFE_ENV = {'COOKIE_SECURE', 'MAX_UPLOAD_MB', 'MAX_EXPANDED_MB', 'FORWARDED_ALLOW_IPS',
            'DATA_DIR', 'REQUIRE_EXISTING_DATA', 'AUTH_BOOTSTRAP_USERNAME',
            'SERVICE_URL_VIYA_REPORTS', 'SERVICE_FQDN_VIYA_REPORTS', 'JOB_TIMEOUT_SECONDS',
            'MAX_QUEUED_JOBS', 'MIN_FREE_SPACE_MB', 'MAX_STORAGE_MB', 'MAX_JOB_DISK_MB',
            'JOB_MEMORY_MB', 'AUTH_SESSION_IDLE_SECONDS', 'AUTH_SESSION_ABSOLUTE_SECONDS',
            'AUTH_LOGIN_MAX_ATTEMPTS', 'AUTH_LOGIN_WINDOW_SECONDS', 'AUTH_LOGIN_BLOCK_SECONDS',
            'AUTH_PASSWORD_MIN_LENGTH', 'MAX_UPLOAD_FILES', 'MAX_FORM_FIELDS'}

INVENTORY = r'''
import hashlib,json,os,shutil,sqlite3,stat
from pathlib import Path
root=Path('/data');database=root/'reports.sqlite3'
if not database.is_file():raise SystemExit('Existing /data/reports.sqlite3 missing; nothing created.')
conn=sqlite3.connect(database.as_uri()+'?mode=ro',uri=True,timeout=30)
conn.row_factory=sqlite3.Row
conn.execute('PRAGMA query_only=ON');conn.execute('BEGIN')
tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
if not {'installations','versions'}<=tables:raise SystemExit('Unexpected database schema; no change made.')
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
rows=[dict(r) for r in conn.execute('SELECT * FROM installations ORDER BY id')]
versions=[dict(r) for r in conn.execute('SELECT * FROM versions ORDER BY installation_id,number')]
legacy=['id','workspace','name','archive_name','created_at','updated_at','expires_at','state','error','extracted','answers','attachments','generation']
vkeys=['installation_id','number','created_at','filename','unresolved','answers']
records=[{'id':r['id'],'workspace':r['workspace'],'name':r['name'],'owner_id':r.get('owner_id'),
          'platform':r.get('platform','viya4'),'state':r['state'],
          'lifecycle':r.get('lifecycle'),'retention_hold':r.get('retention_hold'),
          'expires_at':r['expires_at'],
          'legacy_columns_sha256':digest({k:r[k] for k in legacy}),
          'answers_sha256':digest(r['answers']),'collections':json.loads(r.get('collections') or '[]')}
         for r in rows]
history=[{'installation_id':r['installation_id'],'number':r['number'],'filename':r['filename'],
          'original_columns_sha256':digest({k:r[k] for k in vkeys})} for r in versions]
schema=[dict(r) for r in conn.execute('SELECT version,name,checksum,applied_at FROM schema_migrations ORDER BY version')] if 'schema_migrations' in tables else []
owners=[dict(r) for r in conn.execute('SELECT * FROM workspace_ownership ORDER BY workspace')] if 'workspace_ownership' in tables else []
users=[dict(r) for r in conn.execute('SELECT id,username,must_change_password FROM users ORDER BY username')] if 'users' in tables else []
sessions_count=conn.execute('SELECT count(*) FROM sessions').fetchone()[0] if 'sessions' in tables else None
columns={r[1] for r in conn.execute('PRAGMA table_info(installations)')}
absent_columns=sorted({'lifecycle','retention_hold'}-columns)
integrity=[r[0] for r in conn.execute('PRAGMA integrity_check')]
foreign=[list(r) for r in conn.execute('PRAGMA foreign_key_check')]
conn.close()
entries=[]
for path in [root,*sorted(root.rglob('*'))]:
    info=path.lstat()
    entries.append({'path':str(path.relative_to(root)), 'uid':info.st_uid,'gid':info.st_gid,
                    'mode':oct(stat.S_IMODE(info.st_mode)), 'bytes':info.st_size,
                    'kind':'symlink' if path.is_symlink() else 'directory' if path.is_dir() else 'file'})
workspace={}
for r in rows:workspace.setdefault(r['workspace'],[]).append(r['id'])
draft={'format':'viyadocsas-ownership-v1','approved':False,
       'workspaces':[{'workspace':key,'username':'sas','installation_ids':ids} for key,ids in sorted(workspace.items())]}
print(json.dumps({'database':str(database),'sqlite_integrity':integrity,'foreign_key_violations':foreign,
 'schema_migrations':schema,'installations':records,'versions':history,'workspace_ownership':owners,
 'users_without_credentials':users,'sessions_count':sessions_count,
 'absent_installation_columns':absent_columns,
 'ownership_draft':draft,'file_metadata':entries,
 'disk':dict(zip(('total','used','free'),shutil.disk_usage(root))),
 'counts':{'installations':len(rows),'versions':len(versions),'workspaces':len(workspace),
           'files':sum(e['kind']=='file' for e in entries)},
 'consistency':'SQLite transaction snapshot; file metadata is a LIVE observation, not a quiesced backup'},indent=2))
'''


def run(arguments, *, source=None):
    result = subprocess.run(['docker', *arguments], input=source, text=True, capture_output=True)
    if result.returncode:
        raise SystemExit('Docker inspection failed. Check container/image access and read-only SQLite WAL availability; no fallback or database creation performed.')
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--container')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.list:
        identifiers = run(['ps','-aq','--filter','label=com.docker.compose.service=viya-reports']).split()
        for ident in identifiers:
            info = json.loads(run(['inspect',ident]))[0]
            print(json.dumps({'id':info['Id'], 'name':info['Name'], 'image_id':info['Image'],
                'status':info['State']['Status'], 'compose_project':info['Config'].get('Labels',{}).get('com.docker.compose.project'),
                'data_mounts':[{'type':m['Type'],'name':m.get('Name'),'source':m['Source'],'destination':m['Destination']}
                               for m in info['Mounts'] if m['Destination']=='/data']}))
        if not identifiers:print('No viya-reports service containers found. Inspect the existing Coolify application service name; do not select an unrelated container.')
        return
    if not args.container or not args.output:
        parser.error('Use --list, or explicit --container and a NEW protected --output directory.')
    info = json.loads(run(['inspect',args.container]))[0]
    mounts = [m for m in info['Mounts'] if m['Destination']=='/data']
    if len(mounts)!=1 or mounts[0]['Type'] not in {'volume','bind'}:
        raise SystemExit('Expected exactly one existing /data volume/bind mount; stop and inspect.')
    mount = mounts[0]
    source = mount.get('Name') if mount['Type']=='volume' else mount['Source']
    if not source or ',' in source:raise SystemExit('Unsupported mount source; inspect without automatic conversion.')
    os.umask(0o077)
    args.output.mkdir(parents=True,mode=0o700,exist_ok=False)
    env = dict(item.split('=',1) for item in info['Config'].get('Env',[]) if '=' in item)
    metadata = {'container_id':info['Id'],'container_name':info['Name'], 'state':info['State']['Status'],
        'previous_image_id':info['Image'],'previous_image_reference':info['Config']['Image'],
        'runtime_user':info['Config'].get('User'), 'mount':mount,
        'safe_environment':{key:env[key] for key in sorted(SAFE_ENV) if key in env},
        'sensitive_environment_presence':{key:bool(env.get(key)) for key in ('AUTH_BOOTSTRAP_PASSWORD','AUTH_RECOVERY_PASSWORD')},
        'compose_project':info['Config'].get('Labels',{}).get('com.docker.compose.project'),
        'compose_files':info['Config'].get('Labels',{}).get('com.docker.compose.project.config_files')}
    inventory = json.loads(run(['run','--rm','-i','--network','none','--read-only','--user','0',
        '--label','viyadocsas.release.inspection=true','--mount',f'type={mount["Type"]},src={source},dst=/data,readonly',
        '--entrypoint','python',info['Image'],'-'],source=INVENTORY))
    draft = inventory.pop('ownership_draft')
    for name,value in [('runtime.json',metadata),('inventory.json',inventory),('ownership-draft.json',draft)]:
        path=args.output/name
        path.write_text(json.dumps(value,indent=2)+'\n');path.chmod(0o600)
    print(json.dumps({'saved_to':str(args.output),'counts':inventory['counts'],
        'sqlite_integrity':inventory['sqlite_integrity'], 'foreign_key_violations':len(inventory['foreign_key_violations']),
        'ownership':'UNAPPROVED draft only; no database, credential or ownership changes'}))


if __name__=='__main__':main()

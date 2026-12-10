"""Legacy data preservation, transactional upgrades and verified offline backups."""
import hashlib
import json
import sqlite3
import shutil

import pytest

from app import auth, config, db, migrations


@pytest.fixture
def legacy(tmp_path, monkeypatch):
    data=tmp_path/'original-data'
    data.mkdir()
    monkeypatch.setattr(db,'DATA_DIR',data)
    monkeypatch.setattr(config,'DATA_DIR',data)
    monkeypatch.setattr(config,'REQUIRE_EXISTING_DATA',False)
    answers=json.dumps({'field':{'value':'unchanged','note':'important note','unknown':{'nested':[1,2]},'source':'existing evidence'}})
    conn=sqlite3.connect(data/'reports.sqlite3')
    conn.row_factory=sqlite3.Row
    for statement in migrations.LEGACY_SCHEMA:
        conn.execute(statement)
    conn.execute('INSERT INTO installations (id,workspace,name,archive_name,created_at,updated_at,expires_at,answers,attachments) VALUES (?,?,?,?,?,?,?,?,?)',
                 ('existing','old-workspace','Original','source.tgz','2026-01-01','2026-01-02','2027-01-01',answers,json.dumps({'excel':{'stored':'old.xlsx','name':'old.xlsx'}})))
    conn.execute('INSERT INTO versions VALUES (?,?,?,?,?,?)',('existing',7,'2026-01-02','historical.docx',2,answers))
    conn.commit()
    for relative,payload in {'existing/input/archive.tgz':b'original collection',
                             'existing/input/old.xlsx':b'imported answers',
                             'existing/reports/historical.docx':b'historical report',
                             'existing/reports/v7-provenance.json':b'{"untouched":true}'}.items():
        path=data/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(payload)
    yield data,conn,answers
    conn.close()


def test_upgrade_preserves_legacy_bytes_json_ids_and_is_idempotent(legacy):
    data,conn,answers=legacy
    original={str(p.relative_to(data)):p.read_bytes() for p in data.rglob('*') if p.is_file() and p.name!='reports.sqlite3'}
    assert migrations.apply(conn)==[1,2,3,4]
    row=dict(conn.execute('SELECT * FROM installations').fetchone())
    assert row['id']=='existing' and row['workspace']=='old-workspace' and row['answers']==answers
    assert row['owner_id'] is None and row['platform']=='viya4' and row['revision']==0
    assert row['retention_hold']==1
    assert conn.execute('SELECT number,filename,answers FROM versions').fetchone()[:]==(7,'historical.docx',answers)
    assert migrations.apply(conn)==[]
    assert {relative:(data/relative).read_bytes() for relative in original}==original


def test_upgrade_failure_rolls_back_all_added_schema(legacy,monkeypatch):
    _data,conn,_answers=legacy
    monkeypatch.setattr(migrations,'MIGRATIONS',migrations.MIGRATIONS+((5,'bad-step',('INVALID SQL',)),))
    with pytest.raises(sqlite3.OperationalError):
        migrations.apply(conn)
    assert conn.execute("SELECT name FROM sqlite_master WHERE name='users'").fetchone() is None
    assert 'owner_id' not in {r[1] for r in conn.execute('PRAGMA table_info(installations)')}
    assert conn.execute('SELECT count(*) FROM installations').fetchone()[0]==1


def test_journal_tamper_and_newer_schema_block_startup(legacy):
    _data,conn,_answers=legacy
    migrations.apply(conn)
    conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE version=1")
    conn.commit()
    with pytest.raises(RuntimeError,match='checksum'):
        migrations.apply(conn)
    conn.execute('UPDATE schema_migrations SET checksum=? WHERE version=1',(migrations._digest(migrations.MIGRATIONS[0][2]),))
    conn.execute("INSERT INTO schema_migrations VALUES (999,'future','x','now')")
    conn.commit()
    with pytest.raises(RuntimeError,match='newer'):
        migrations.pending(conn)


def test_production_refuses_missing_or_pending_database(legacy,monkeypatch,tmp_path):
    data,_conn,_answers=legacy
    monkeypatch.setattr(config,'REQUIRE_EXISTING_DATA',True)
    with pytest.raises(RuntimeError,match='upgrade required'):
        db.init()
    assert not (data/'.initialized').exists()
    missing=tmp_path/'wrong-volume'
    monkeypatch.setattr(db,'DATA_DIR',missing)
    with pytest.raises(RuntimeError,match='missing'):
        db.init()
    assert not missing.exists()


def test_backup_contains_database_and_every_blob_and_detects_tampering(legacy,tmp_path):
    data,conn,_answers=legacy
    conn.execute('PRAGMA journal_mode=WAL')
    backup=tmp_path/'backup'
    manifest=migrations.backup_data(data,backup)
    assert manifest['counts']=={'installations':1,'versions':1}
    assert 'existing/input/archive.tgz' in manifest['files']
    assert 'existing/input/old.xlsx' in manifest['files']
    assert not any(name.endswith(('-wal','-shm')) for name in manifest['files'])
    assert migrations.validate_backup(backup)==manifest
    rehearsal=tmp_path/'rehearsal'
    shutil.copytree(backup/'data',rehearsal)
    with sqlite3.connect(rehearsal/'reports.sqlite3') as restored:
        assert migrations.apply(restored)==[1,2,3,4]
        assert restored.execute('SELECT id FROM installations').fetchone()[0]=='existing'
    assert migrations.validate_backup(backup)==manifest
    (backup/'data/existing/input/archive.tgz').write_bytes(b'tampered')
    with pytest.raises(RuntimeError,match='checksum'):
        migrations.validate_backup(backup)


def test_backup_rejects_live_tree_destination_and_missing_published_file(legacy,tmp_path):
    data,_conn,_answers=legacy
    with pytest.raises(ValueError,match='separate storage'):
        migrations.backup_data(data,data/'backup')
    (data/'existing/reports/historical.docx').unlink()
    with pytest.raises(RuntimeError,match='published version'):
        migrations.backup_data(data,tmp_path/'incomplete-backup')
    assert (tmp_path/'incomplete-backup/INVALID').is_file()


def test_ownership_requires_explicit_complete_review_and_preserves_json(legacy,monkeypatch):
    _data,conn,answers=legacy
    migrations.apply(conn)
    monkeypatch.setenv('AUTH_BOOTSTRAP_PASSWORD','Synthetic bootstrap password 42')
    auth.bootstrap()
    user=conn.execute('SELECT id FROM users').fetchone()[0]
    manifest={'format':'viyadocsas-ownership-v1','approved':True,'workspaces':[
        {'workspace':'old-workspace','username':'sas','installation_ids':['existing']}]}
    with pytest.raises(ValueError,match='approved'):
        migrations.associate_workspaces(conn,{**manifest,'approved':False})
    broken={**manifest,'workspaces':[{**manifest['workspaces'][0],'installation_ids':[]}]}
    with pytest.raises(ValueError,match='inventory'):
        migrations.associate_workspaces(conn,broken)
    assert conn.execute('SELECT owner_id FROM installations').fetchone()[0] is None
    checksum=migrations.associate_workspaces(conn,manifest)
    assert migrations.associate_workspaces(conn,manifest)==checksum
    assert conn.execute('SELECT owner_id,answers FROM installations').fetchone()[:]==(user,answers)
    assert db.get_for_user('existing',user)['answers']['field']['unknown']=={'nested':[1,2]}
    assert db.get_for_user('existing','wrong-owner') is None


def test_cas_conflicts_do_not_erase_notes_and_revisions_are_immutable(legacy,monkeypatch):
    _data,conn,_answers=legacy
    migrations.apply(conn)
    first=db.get('existing')['answers']
    first['field']['value']='first tab'
    assert db.update_revision('existing',0,answers=first)
    assert not db.update_revision('existing',0,answers={'field':{'value':'stale second tab'}})
    current=db.get('existing')
    assert current['answers']['field']['note']=='important note'
    assert current['answers']['field']['unknown']=={'nested':[1,2]}
    assert current['revision']==1
    assert len(conn.execute('SELECT * FROM answer_revisions').fetchall())==1
    conn.execute("UPDATE installations SET lifecycle='deleting'")
    conn.commit()
    assert not db.update_revision('existing',1,name='must not revive deleting record')

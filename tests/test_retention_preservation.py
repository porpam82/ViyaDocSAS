"""Independent preservation gate for legacy/unassigned records after migration."""
from app import config, db, jobs


def test_cleanup_preserves_unassigned_and_review_held_legacy_sources(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    for module in (config, db, jobs):
        monkeypatch.setattr(module, 'DATA_DIR', data)
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    db.init()
    with db.connect() as conn:
        conn.execute('INSERT INTO users (id,username,password_hash,created_at) VALUES (?,?,?,?)',
                     ('synthetic-owner', 'synthetic', 'not-used-for-login', db.now()))
    unassigned = db.create('old-unknown', 'Unassigned legacy', 'source.tgz')
    held = db.create('old-mapped', 'Reviewed ownership, retention not approved', 'source.tgz', owner_id='synthetic-owner')
    eligible = db.create('new-owned', 'Ordinary owned installation', 'source.tgz', owner_id='synthetic-owner')
    with db.connect() as conn:
        conn.execute('UPDATE installations SET retention_hold=1 WHERE id=?', (held,))
        conn.execute("UPDATE installations SET state='ready',expires_at='2000-01-01T00:00:00+00:00'")
    for ident in (unassigned, held, eligible):
        source = data / ident / 'input' / 'archive.tgz'
        source.parent.mkdir(parents=True)
        source.write_bytes(b'synthetic preserved original')
    jobs.cleanup()
    for ident in (unassigned, held):
        assert db.get(ident) is not None
        assert (data / ident / 'input' / 'archive.tgz').read_bytes() == b'synthetic preserved original'
    assert db.get(eligible) is None
    assert not (data / eligible).exists()
    with db.connect() as conn:
        events = conn.execute("SELECT installation_id FROM audit_events WHERE event='retention.claimed'").fetchall()
    assert [row[0] for row in events] == [eligible]

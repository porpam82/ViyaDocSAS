# Independent F1/F2 security review — 2026-12-10

Scope: authentication, migrations, authenticated HTTP middleware, ownership and
revision updates, with directed checks of queue/retention integration. This is a
review of the local implementation, not production approval. No production data,
credentials or customer collections were accessed; no commit/push/deploy occurred.

## Findings and disposition

| ID | Finding | Disposition |
|---|---|---|
| IR-F1-01 | Login checked cooldowns before Argon2 but counted failures only after verification. Six concurrent calls entered verification with an attempt limit of one. Each real Argon2 invocation uses 64 MiB. | Corrected in `app/auth.py`: transactional attempt reservation before verification, two shared online KDF slots, immediate bounded retry when busy, release on every exit. Password changes use the same resource budget. Two independent concurrency regressions pass. |
| IR-F1-02 | Compose did not yet pass the bootstrap environment variables or the existing-database guard into the container; source defaults permit fresh development storage. Proxy trust also remains a deployment configuration requirement. | Root corrected Compose: secret environment references, production guard enabled, required external `DATA_VOLUME_NAME`, and loopback-only proxy trust default. Source review passes; the actual proxy network, existing volume identity and live HTTPS behavior still require separately authorized deployment validation. |
| IR-F2-01 | Retention claimed expired records without checking ownership. A synthetic unassigned legacy installation and its original collection were both deleted by `jobs.cleanup()`, contradicting the migration contract that unresolved ownership remains preserved and restricted. | Root added migration 3: every pre-existing record receives a retention hold, and ownership association does not clear it. Cleanup now requires an owner and no hold. The independent regression checks unassigned and mapped-but-held originals survive while a new eligible owned record expires. |

## Confirmed controls

- Bootstrap creates the initial account once and never resets an existing account
  from changed environment values. Argon2id hashes and session-token hashes are
  persisted; passwords and bearer tokens are not logged.
- First password change is enforced before confidential routes; session expiry,
  logout, password-change revocation, local recovery, CSRF and origin checks are
  exercised with synthetic HTTP/SQLite tests.
- The reviewed authentication surface has only login, static assets and minimal
  health as public exceptions. Uploaded originals are not served as application
  HTML. The old browser-workspace cookie is not replaced on external navigation.
- Migration SQL is numbered/checksummed and transactional; unexpected journal
  versions/checksums fail closed. Tests preserve legacy IDs, JSON metadata,
  version paths and source bytes, and verify rollback of a failed schema step.
- Production mode refuses a missing database or an unapplied schema. The runbook
  requires stopping all writers, identifying the actual persistent volume, and
  using maintenance during upgrade. A flag or mount pathname alone cannot prove
  which Coolify volume is mounted.
- Backup covers SQLite plus source/report files, uses SQLite's backup API,
  verifies hashes and references, and rejects an incomplete snapshot. Synthetic
  restore/migration succeeds without modifying the immutable backup.
- Workspace association requires an explicitly approved complete inventory and
  cannot take over an existing different owner. Stale or deleting-record CAS
  updates do not overwrite answer data.
- Rollback documentation preserves post-backup writes and does not expose an old
  unauthenticated image publicly. Restored sessions require revocation/recovery.

## Executed validation

Baseline focused author tests were rerun independently: **20 passed**.

After the concurrency correction:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_auth.py tests/test_auth_concurrency.py tests/test_migrations.py -q -p no:cacheprovider
```

Result: **22 passed in 7.81 s**. Two dependency deprecation warnings were emitted
by the current Starlette test client; no test failure was hidden or disabled.

After migration 3 and the retention correction, the expanded run reported
**22 passed / 1 failed**: a restore test still expected schema versions `[1,2]`
instead of `[1,2,3]`. The assertion was updated to the authorized schema; its
preservation checks remain intact. The final affected-area rerun was:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_migrations.py tests/test_retention_preservation.py -q -p no:cacheprovider
```

Result: **9 passed in 1.02 s**. The earlier 14 authentication/concurrency tests
also passed after the auth fix; no auth code changed during the retention fix.

The independent parallel probe initially measured six verifications for a limit
of one. The regression now proves that a pending attempt reserves the account
quota before verification and that simultaneous online KDF work is bounded across
login/password-change operations.

The independent retention reproduction initially returned:

```json
{"unassigned_installation_preserved": false, "original_bytes_preserved": false}
```

It used an isolated temporary database and synthetic bytes, never application
state or private customer inputs.

## Phase acceptance at this review point

- **F1 authentication core: PASS** for the reviewed source and focused tests after
  IR-F1-01. Compose configuration correction is reviewed. Full phase/deployment
  acceptance still requires the separate document-confidentiality integration
  review and validation of actual operational settings.
- **F2 migration, ownership, CAS and legacy retention preservation: PASS** for the
  reviewed source and focused tests after IR-F2-01. **Full F2 phase: NOT YET
  ACCEPTED** until queue/publication/recovery integration is independently
  validated; those tests belong to the ongoing root integration work.

No live HTTPS/proxy test, real-volume restore rehearsal, full application suite,
PowerShell test or production migration was executed by this reviewer. These
focused results must not be presented as completed deployment acceptance.

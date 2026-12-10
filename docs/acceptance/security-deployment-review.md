# Directed security and deployment acceptance review

2026-12-10 — local synthetic preview only. No runtime source changes, credential
reads, production requests, private input access, commits, push or deployment.

**Conclusion:** no concrete Compose/source-contract defect was found in the
reviewed scope. The configuration is suitable for the intended local HTTP preview,
subject to the remaining checks below. It is not a production deployment approval.
Both actual image/mount isolation and healthy running services were independently
verified after initialization. The coordinator's separate backup/restore evidence
was inspected; this reviewer did not execute that operation. Controlled restart
acceptance remains pending the coordinator's record.

## Scope and independence

Reviewed `diagnostics/acceptance/preview.compose.yaml`, `qa.compose.yaml`, their
merge with the production `compose.yaml`, the pinned image's Dockerfile contract,
and [auth-migration-coolify.md](auth-migration-coolify.md) against the current
auth, browser security, database and migration APIs.

The reviewer did not author the two Compose overrides, so that part is an
independent configuration review. The reviewer authored the auth/migration note
and parts of the underlying auth/migration implementation; checking those is
**self-review**, not independent security certification. Another agent separately
cross-validated the nine private test invocations and their risk description
using test definitions and the existing ledger, without reading private inputs.

## Checks performed

| Check | Result and practical limit |
|---|---|
| Real Compose merge/parser | Passed for both overrides using the installed Compose binary, `--env-file /dev/null`, a sanitized process environment and a nonexistent dummy volume name. This was `config` only; no container/volume was created. Full expanded configuration was neither displayed nor saved. |
| Image/build contract | Both resolve to corrected image `sha256:5e8cabca2a1cb46a9d6fc3e66035bbff14429d82f286145c4c5f4fa5617c4335`, `pull_policy: never`, with `build` removed by `!reset null`. No host application source mount is introduced. |
| Listen addresses | Main command binds `127.0.0.1:8000`; QA binds `127.0.0.2:8000`, one worker each. Both use host networking and no published ports. These are distinct loopback hosts on this Linux system; host networking does not provide a separate network namespace. |
| Healthchecks | Main inherits the image's `127.0.0.1` healthcheck. QA explicitly checks `127.0.0.2` and disables proxy discovery in its healthcheck client. A Compose-config result without a main healthcheck override does not mean the image healthcheck is missing. |
| Persistence guard | Both inherit external `/data` volume mounting and keep `REQUIRE_EXISTING_DATA=true`. The required interpolation still refuses an absent `DATA_VOLUME_NAME`. |
| Preview/QA separation | Narrow, read-only inspection of the two actual synthetic containers confirmed distinct `...-data` and `...-qa` named volumes at `/data`, the same pinned image, and `running`/`healthy` status for both. Separate project names alone would not establish separation because the external volume name comes from `DATA_VOLUME_NAME`. No environment field was requested during that inspection. |
| Local engine boundary | Read-only metadata inspection addressed only `/home/porpam/.local/share/viyadocsas-test-tools/docker.sock`. The separate `engine-data` root and `vfs` driver were verified. No system/production Docker daemon was addressed. No container environment or secret file was printed/read for review. |
| Cookie/proxy contract | Local overrides deliberately set `COOKIE_SECURE=false` for loopback HTTP and trust only `127.0.0.1` forwarded-header peers. This does not verify Secure cookies, TLS or the real Coolify/Cloudflare chain. Local processes remain within this preview's trust boundary. |
| Sessions/CSRF note | Matches source: random opaque bearer tokens, SHA-256 token hashes in SQLite, Argon2id passwords, idle/absolute expiry, credential epoch/revocation, pre-login CSRF cookie, constant-time form token check and exact scheme/authority Origin check when supplied. No invented session-signing environment variable. |
| Offline migration API | Supported CLI names/options are exactly `migrate --backup-dir ... --writers-stopped`, `verify-backup BACKUP`, and `associate --manifest ... --writers-stopped`, with top-level `--data-dir`. Auth CLI is `bootstrap` or `reset-password --username sas`; it reads protected environment secrets, not password arguments. |
| Documented snippets | All four Python heredocs parse. Inventory uses read-only SQLite; ownership draft remains unapproved. Standalone backup calls actual `backup_data`/`validate_backup` APIs under both locks. Restore copies only into a separate empty target and checks the complete payload hashes. Rollback displaces the stopped newer state before restoring the old database and matching files into the same original volume. Snippets were reviewed, not executed by this reviewer. |
| Coordinator's executed restore evidence | `diagnostics/acceptance/backup-restore-result.json` records a synthetic backup of 192 files, four installations and eight versions; restored payload hashes match, SQLite integrity is `ok`, foreign-key violations are zero, mandatory first change remains set and no session was created. This is review of the recorded result, not a second restore execution. |
| Preservation qualifications | The document distinguishes configured `/data/reports.sqlite3` from unknown production inventory, retains legacy retention holds after ownership association, preserves originals/history, and does not describe old reports as newly sanitized. It warns that the manifest checks completeness per listed workspace, not inclusion of every database workspace. |

## Readiness constraints and remaining checks

1. Actual image/mount separation and container health now pass the independent
   metadata check. The recorded restore retains the initial password-change flag
   and zero sessions. Browser QA must continue to use its separate volume/session
   and preserve the user's first-login experience on the main preview.
2. The coordinator has recorded the synthetic restore outcome above. The pending
   controlled restart must compare installation/version/source hashes and the
   account flag without consuming the main preview's first login. Keep accepted
   post-backup work separate. A syntax check alone is not a restore test.
3. Maintenance snippets require stopped writers, trusted protected backup storage,
   sufficient space, ordinary Python execution without optimization disabling
   `assert` checks, and appropriate permissions. Copy/displacement is not atomic
   across filesystems: on interruption keep writers stopped and reconcile both
   trees, as the document already instructs. Never run them on production under
   this local-preview authorization.
4. The local overrides are not Coolify production settings. Do not carry host
   networking, loopback binding or `COOKIE_SECURE=false` into the public release.
   Production still needs the actual volume/mount inventory, approved ownership,
   backup/restore rehearsal, proxy-peer trust and HTTPS/caching checks for
   `viyadocsas.porpamtech.com`. None was accessed or certified here.
5. The Compose `!reset` extension must be supported by the actual tool running
   these local overrides; the installed local Compose parser was confirmed to
   support it. Production's base Compose file does not use that extension.

The original acceptance ledger is unchanged: **1,662 passed, 18 PowerShell skips,
1 retained baseline failure and 9 private cases unexecuted**. This targeted review
adds no test passes and performs no broad audit/retesting.

## Reviewed snapshot

| File | SHA-256 |
|---|---|
| `diagnostics/acceptance/preview.compose.yaml` | `4bcd6c77773d97a243a242c0b892422006e1ba7c5df8570fddefaf2f09102f59` |
| `diagnostics/acceptance/qa.compose.yaml` | `6d4b2f7c0fb4495ea233c05b2065c711d1cd5b0257193a279077fc2279476941` |
| `docs/acceptance/auth-migration-coolify.md` | `ca1399917a89ef54fa2a39357e6f651a04af86b0bfb12959de2be42df0c6b78d` |

These hashes identify the reviewed documentation/configuration; later changes
need a scoped recheck and do not invalidate the separately pinned runtime image
unless runtime/image inputs change.

## Subsequent acceptance evidence — independent release reviewer

The separate release reviewer inspected `diagnostics/acceptance/restart-result.json`
after the above configuration review. The coordinator's controlled restart passed:
four installations, all eight Word hashes, all twelve original collection hashes,
SQLite integrity, answers/revision record digest and the untouched mandatory
password-change flag matched before and after. No main-preview session existed
at that check. This resolves the recorded pending restart item; it is inspection
of execution evidence, not a second restart by this reviewer.

`diagnostics/acceptance/preview-state.json` now records QA on the new
`viyadocsas-acceptance-20261210t134222-b1f00a-qa-retry` volume. The earlier QA volume
was retained after a browser-helper assertion read hidden hash text incorrectly.
The coordinator restored a fresh QA copy from the validated synthetic backup;
no runtime correction or main-account reset was needed. The initial independent
mount inspection above applies to the original QA volume at its stated time;
the updated QA state is separately recorded and must not be confused with that
earlier inspection. Frontend QA remains responsible for reporting its final run.

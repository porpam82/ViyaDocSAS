# Independent final release review

2026-12-10. This reviewer did not implement the release, prepare the Git index,
run the regression suite or operate production. The review is limited to the
final source identity, proposed publication evidence and the coordinated operator
procedures. It does not repeat the previous application audit or synthetic
report generation. No private customer input, credential or production database
was accessed.

**Current assessment: the final source passes the relevant regression gate with
the expressly retained historical exception. It is suitable for the authorized
local commit once the final staged secret scan and whitespace check pass.
Production publication remains blocked by missing operational prerequisites.**
GitHub write access is not sufficient authorization to update `main` while an
automatic Coolify deployment could start against unverified storage or schema.

## Independently checked

| Area | Finding and practical limit |
|---|---|
| Runtime/source identity | Rehashed all 159 files in the corrected image manifest against both the working tree and Git index: zero mismatches. Image reference is `sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`. This is source identity, not a production image/startup check. |
| Regression selection and outcomes | Independently parsed both completed XML files: 1,669 passed, 18 PowerShell-dependent skips and one retained historical SAS94 log-inventory failure, across 1,688 outcomes. The full suite contributed 1,668 passes and the separately executed browser E2E one pass. QA's exact selection preserves all previously covered cases and adds the seven acceptance-fix cases; nine private invocations remain unexecuted. No new failing case appears. |
| Both SAS platforms | The focused platform review confirms the tested runtime includes Viya and SAS94 Single Machine/Multi-Tier/Grid, native web editing, report versions, optional Viya Excel compatibility and the corrected seven-host Grid evidence. Collector and template binaries were not changed. Existing acceptance report hashes were checked; reports and mockups were not regenerated. |
| Git preparation | The recorded 116-file index scan used local Gitleaks 8.30.1 with verified distribution checksum, full staged-file content, redacted reporting, no external upload and zero findings. The inspector was subsequently corrected and release documents are still being added: the final index needs a fresh scan and whitespace check before commit. |
| Existing history | Git review records 47 baseline paths containing customer-specific metadata. No new original collection/report or matching real hostname was added by the reviewed release diff. The private repository's entire current/history contents cannot be called customer-data-free. The scan does not erase that limitation or justify a force-push/history rewrite. |
| Image/Compose contract | Baseline and new image both use UID/GID10001 and `0.0.0.0:8000`; no new host-port publication. The critical changes are mandatory exact external volume identity and the proxy fallback changing from `*` to `127.0.0.1`. Actual mount and trusted peer settings must be confirmed, not inferred from defaults. |
| Database/mapping | Numbered/checksummed migrations are transactional; startup refuses missing/pending data. The ownership manifest verifies complete IDs within each listed workspace and forbids takeover, but the operator must also reconcile omitted workspaces. A verified empty inventory needs no association command; an empty manifest is rejected. |
| Inspector safety | The remote helper requires explicit existing-container selection, uses that image and read-only mount with no network, and exports protected inventory without password/session hashes. Its corrected fields include lifecycle, retention, expiration and session counts, with missing legacy columns explicit. Recorded synthetic checks do not constitute a remote Docker execution. |
| Backup/restore | The documented procedure stops every writer, including old instances that ignore new locks; uses the SQLite backup API plus the matching full file tree; verifies hashes/references/integrity; and restores into a separate empty copy. Host paths are resolved to reject actual mount overlap, not merely different container path names. The normalized backup's UID/mode limitations are disclosed and require retaining the permission inventory. |
| Bootstrap ordering | Startup also starts recovery/retention work. Offline bootstrap from the verified protected Coolify runtime configuration is preferred. The first-start alternative needs an actual quiescent post-migration inventory, a verified maintenance/access restriction and stopped workers for association. No nonexistent worker-disable variable or unverified Coolify hook is assumed. |
| Proxy/TLS/upload | Existing public TLS/health/one-redirect evidence does not establish origin encryption, Tunnel routing, cookie/Origin behavior or the upload plan. HTTP inside Coolify is preserved. The complete request bound is primary MiB plus55 MiB; the proposed40 MiB value is conditional on a verified100,000,000-byte edge cap, not an asserted production setting. |
| Rollback | The procedure retains the old image/configuration and consistent DB/file generation, preserves later work before restoration, and does not reopen an old unauthenticated application merely because health is200. Actual production rollback feasibility remains unverified until the real backup and rehearsal exist. |

Independent source check: `diagnostics/release/independent-precommit-review.json`.
Specialist evidence is indexed in `git-readiness.md`, `qa-results.md`,
`migration-review.md`, `backup-recovery-review.md`, `coolify-deployment.md`,
`production-data-auth.md`, `platform-readiness.md` and `network-readiness.md`.

## Gates that remain real blockers

1. Finalize the index, rescan it locally and record the final local commit/source
   archive identities. Recheck remote `main` before any later publication.
2. Obtain authenticated access or the operator's actual read-only server results:
   container/image/commit/config, original `/data` mount, schema, IDs/workspaces,
   versions/files, permissions, capacity and recovery/retention states.
3. Confirm secure runtime variables, actual trusted proxy chain and effective
   upload limit; approve the concrete ownership mapping and maintenance window.
4. Make and validate the real full backup, restore/rehearse on an isolated copy,
   then migrate/associate under the agreed stopped-writer procedure. The local
   196-file rehearsal cannot substitute for the production backup.
5. Only then update `main`/deploy through the existing application and execute the
   non-destructive new-release checks, preserving the user's first successful
   login/password change. No synthetic installation belongs in production.

The user has already approved the design, functionality and conditional release;
no further general approval is needed. The missing access, concrete ownership and
window/backup confirmation are specific production prerequisites, not a new
planning or development phase.

The refreshed scan and final commit/archive comparison are recorded in the
ignored local independent-review diagnostics after the release documents are
staged. They must verify the actual index/commit, not assume that the earlier
116-file scan covers subsequently added files. Rehashing the runtime after the
completed regression again found zero working-tree or index mismatches across
all 159 corrected-image manifest paths.

## Remaining bounded limitations

The nine private cases leave real-input parser/inventory/controller and secret-
omission coverage unverified. This is material residual coverage risk, not nine
passed tests or evidence that a new vulnerability has been demonstrated. The
SAS94 cover-date pagination and cached TOC values are documented presentation
limits, not a demonstrated blocker to application deployment; final customer
document pagination/field refresh still requires review. Automated accessibility
checks do not establish complete WCAG certification.

Public health currently belongs to the existing release; the new login was404
in the identified read-only probe. Coolify API access was401 without credentials.
No deployment, production backup, migration, ownership association or successful
production authentication is certified by this review.

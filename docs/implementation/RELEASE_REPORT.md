# ViyaDocSAS local implementation and release evidence

Status: local implementation and all mandatory local acceptance gates completed,
with the explicitly retained historical log-inventory deviation. Production
deployment remains unauthorized. This record does not authorize or
claim a production deployment. Branch `implementation/enterprise-web-20261210`,
baseline `340c6c5368208d4a51391511fc5f9f7e2a840326`.

Acceptance addendum, 2026-12-10: subsequent personal-preview validation found
two defects not established by the earlier checks: the inherited Viya cover
`Status: Final` label with unresolved information, and missing observation/source
alternatives in the SAS94 Grid RAM conflict row. Narrow corrections and targeted
revalidation are recorded in [the acceptance handoff](../acceptance/PREPRODUCTION_ACCEPTANCE.md).
That later record governs the final readiness assessment; the historical test
counts below remain unchanged and are not retrospectively presented as coverage
of these findings.

## Implemented release

Both mandatory platforms use Collector → web review/editing → versioned Word.
SAS94 supports Linux Single Machine, Multi-Tier and Grid, multiple collections,
source-identified machines, attributed manual corrections and additional table
rows. Word architecture uses an overview and expandable server/tier panels;
there is no four-server cap. Viya retains existing diagrams and gains web access
to the existing project/licence/PROC evidence engines. Projects require explicit
context-validated selection. Licence payloads do not certify entitlement.

Option B supplies the approved palette, Light/Dark/System preferences,
responsive Portuguese navigation, keyboard-accessible forms/tables/tabs and
separate save/generate controls. Existing Excel remains only under advanced
compatibility options for Viya. JSON/web answers also work with the existing
Viya CLI. No SAS94 Excel, PowerShell installation, Windows Collector change,
external identity provider, RBAC or paid infrastructure was introduced.

SQLite authentication includes environment-only first bootstrap, Argon2id,
mandatory password change, revocable expiring sessions, CSRF/origin protection,
brute-force protection, secure-cookie support and local account recovery.
Ownership is checked for installations, APIs and confidential downloads. Only
login/static assets and minimal health are public. Deployments/restarts never
reset credentials.

New web/CLI Word reports use the shared sanitization policy, source IDs/hashes,
source dates when known and useful sanitized evidence. Whole-package validation
covers XML, properties/comments, relationships, embedded objects and media.
Originals are separate restricted downloads. Historical reports/archives are
not retrospectively labelled sanitized or silently rewritten. Identity readiness
is recorded per SAS94 version independently of confidentiality validation.

CAS revisions protect simultaneous browser edits. Answers, notes, unknown
metadata and prior source attribution survive edits/imports. Source replacement
requires review of old SAS94 answer scope. A single-owner bounded child queue
uses fenced publication, immutable versions, crash recovery and transactional
retention; all migrated installations retain a preservation hold. Queue,
upload/expansion, memory, CPU/wall time, staging and persistent-capacity limits
are explicit and configurable. Operational audit events exclude answer bodies,
filenames, secrets and session tokens.

## Original recommendation mapping

These IDs preserve the recovered 23-item mapping. They are implementation
traceability, not a new audit or additional scope.

| ID | Implemented result | Principal evidence |
|---|---|---|
| R01 | Structural Kubernetes and SAS94 secret sanitization; complete DOCX policy | confidentiality.md; adversarial output tests |
| R02 | SQLite identity, Argon2id, forced change, ownership, sessions, CSRF/throttling | auth-migration.md; review-f1-f2.md |
| R03 | Stable authenticated workspace/session continuity across navigation/restart | auth/proxy tests; real Compose restart |
| R04 | Revision CAS, explicit clearing, notes/metadata preservation, stale-tab comparison | web_platforms/frontend/web_rows tests |
| R05 | Transactional retention claim and immutable legacy hold | retention_preservation tests; migration3 |
| R06 | Invalid source replacement preserves originals and existing work | web_platforms replacement regression |
| R07 | Source IDs/hashes, visible alternatives, explicit observed/manual/unresolved decisions | review-f3.md; viya-web-parity.md |
| R08 | Responsive/keyboard/contrast/axe checks and accessible feedback | frontend.md; actual browser artifacts |
| R09 | Sanitized output replaces raw embedded originals; controlled template structures retained | confidentiality.md; template/output regression |
| R10 | Isolated bounded subprocess, fencing, publication reconciliation, restart recovery | independent_output_queue tests |
| R11 | Admission serialization, aggregate request limits and bounded resource use | review-proxy-resources-audit.md |
| R12 | Versioned conservative migrations, complete verified backup/restore and rollback | deployment-runbook.md; real local Compose artifacts |
| R13 | Cross-platform generation/publication/identity gates and regression results | regression.xml; release-examples |
| R14 | Authenticated complete Collector package, matching checksum and instructions | collector_download.py; collector HTTP test |
| R15 | Full native web catalogue, supplementary Viya context, extra SAS94 rows | web_rows tests; viya HTTP E2E |
| R16 | Unified searchable/paginated installation catalogue and platform context | routes/templates; frontend checks |
| R17 | Immutable report history, version-specific provenance and confidential downloads | web_platforms tests; manifest/identity checks |
| R18 | Visible retention policy/hold, settings and minimal safe operational audit | admission_audit tests; settings screenshot |
| R19 | Reusable Option B components and actual authenticated operator identity | frontend.md; screenshots |
| R20 | Mandatory SAS94 Linux Single/Multi-Tier/Grid web workflow | three authenticated topology E2Es |
| R21 | Honest gaps/draft identity states; declarations separate from source observations | sas94-diagrams.md; final F3 review |
| R22 | Bounded processing, paginated catalogues and measured local navigation | frontend.md; resource tests; local timings |
| R23 | Approved Light/Dark/System themes across responsive layouts | theme/contrast/browser tests |

## Migration, authentication and operational instructions

Read [auth-migration.md](auth-migration.md) for numbered migrations, secure
Coolify variables, mandatory first-password change and administrator recovery.
Read [deployment-runbook.md](deployment-runbook.md) for complete offline backup,
hash/integrity validation, restore, preservation of later work and rollback.
Migration 4 adds the bounded audit table; migrations1–3 preserve IDs, historic
JSON/file hashes, ownership boundaries and legacy retention holds.

Production uses the exact existing external volume and `/data/reports.sqlite3`.
Missing database/volume and pending schema stop startup. The migration command
backs up and validates before transactional upgrades. A concrete approved
workspace ownership manifest is mandatory; unknown owners are never guessed.
The initial secret is supplied only through protected Coolify environment
configuration and removed after bootstrap. It is not in source, Git, images,
command arguments or this documentation.

Production migration has **not** run. The concrete ownership mapping and
migration window cannot be finalized without the user's separately approved
production inventory. Preserve the old image/volume inventory and all later
accepted work before any rollback. An old unauthenticated image must never be
reopened publicly as a rollback shortcut.

## Test and artifact index

Final results are consolidated by exact pytest node ID; production validation
is not claimed. The initial full-run failures remain in the original log. Earlier directed
runs overlap and must not be added as unique totals.

- `diagnostics/implementation/regression.log` and `regression.xml`: complete
  synthetic regression, with private fixture exclusions made explicit.
- `diagnostics/implementation/frontend/index.html`: screenshots of the running
  application and browser/accessibility evidence, not regenerated mockups.
- `diagnostics/implementation/release-examples/`: final synthetic Viya4 and
  SAS94 Single/Multi-Tier/Grid Word files plus validation records.
- `diagnostics/implementation/sas94-word-reviewed-20261210/`: actual1/3/5/10host
  Word/PDF/SVG/PNG layouts, review boards and identity checks.
- `diagnostics/implementation/docker/`: actual isolated Docker Compose build,
  startup/refusal, migration, backup/restore and restart evidence.
- [review-f1-f2.md](review-f1-f2.md), [review-proxy-resources-audit.md](review-proxy-resources-audit.md),
  [review-f3.md](review-f3.md): findings and corrections. The author of native F3
  fixes does not claim independent sign-off of their own changes. The subsequent
  [independent final review](review-final-f3-f5.md) found no unresolved blocker
  within its reviewed local F3/F5 scope.

## Known boundaries and outstanding release gates

- One historical SAS94 operational-log inventory test still fails, reproduced
  unchanged on the baseline commit. See [known-deviations.md](known-deviations.md).
  Its assertion and Collector behavior remain unchanged as requested.
- PowerShell/Windows runtime tests, live SAS runtime operation and private
  customer collections are outside this local synthetic validation.
- Automated accessibility checks and keyboard/visual review do not constitute
  complete WCAG certification or testing with a real screen reader.
- Local navigation timings are loopback measurements, not production latency or
  load capacity guarantees.
- Missing/conflicting physical identity evidence produces an explicit SAS94
  draft. A manually named role, plan, licence or service alias never substitutes
  for original host identity evidence.
- The existing `word_review.py --architecture-reference` is a legacy fixed-
  bitmap editor; it does not edit the new generated multi-host panel set.
- Coolify, Cloudflare, live TLS and the actual production volume have not been
  tested or modified. Real local Docker testing does not certify those systems.
- No merge, push or deployment is authorized. Final production approval,
  ownership mapping and maintenance window remain required.

## Completed final local gates

- Frontend:64 actual browser/theme/viewport states and4 integrated interactions
  passed;25 axe states had zero automatic WCAG-tagged violations;12 contrast
  pairs passed.16 actual screenshots are in the gallery. The independent
  reviewer inspected presentation-only labels, read-only notes, row scoping
  and preservation of native keys. Local median navigation from five samples:
  Home 57.5 ms, Viya 102.3 ms, five-host Grid 447.1 ms, Settings 67.6 ms.
- Independent final F3/F5 review:45 focused tests passed,2 extra HTTP/adapter
  boundary regressions passed, and4 final Word cases covered1/3/5/10 hosts.
  These sets overlap other runs and are not added to the full suite count.
- Real Docker Compose:13 positive checks passed in 175.2 seconds, completed
  2026-12-10T12:38:10Z. Includes actual build, resource configuration reaching
  runtime, refusal guards, migrations 1–4, ownership/hold checks, login/change,
  history/session/mount persistence and complete verified backup/restore.
- Image: `sha256:5e8cabca2a1cb46a9d6fc3e66035bbff14429d82f286145c4c5f4fa5617c4335`.
- Frozen runtime source manifest:
  `2f4273fb1eac82812b96caf2d0cba9a4e8f80cde2d93ddd3ba2dc4b92fa7719d`.
- Docker artifacts: `diagnostics/implementation/docker/final-corrected-20261210T123515-1fa109/`.
  All 159 source hashes and 7 artifact hashes were independently rechecked. The
  test service is stopped, synthetic volumes retained and temporary secrets
  removed. No Coolify/Cloudflare or production actions occurred.
- Full modified-file inventory: [modified-files.md](modified-files.md).

## Final regression accounting

The initial full synthetic run completed in 1,799.93 seconds: **1,644 passed,
18 skipped, 2 failed**, with 10 deselected. It found a new provisional depot-size
highlight regression and the previously known Collector log-inventory failure.
The new regression was fixed without weakening the original test. Independent
Software Order review then passed 39 tests, including 10 new edge cases; a broader
corrected cross-platform/Word rerun passed 47 tests in 222.59 seconds. The image was
rebuilt and all 13 real Compose checks rerun successfully for the corrected code.
Only `report.py` and `software_order.py` changed in runtime since the first image.

The old browser E2E was adapted to the approved login/navigation contract and
executed separately: 1 passed in 17.78 seconds, including actual Word name/role,
ARK originals, first password change, mobile and no-JavaScript saving. Both
published Word hashes remain unchanged after a note-only save. Independent
review confirmed the original functional checks were not weakened.

Taking the latest outcome for each exact test ID across the recorded runs:

| Final unique outcome | Count | Meaning |
|---|---:|---|
| Passed |1662| Includes corrected original failure, new policy tests and real browser E2E |
| Skipped |18| PowerShell required; explicitly outside this release |
| Failed |1| Known operational-log inventory discrepancy, reproduced on unchanged baseline |
| Not executed |9| Private collection/laboratory fixtures; no private inputs accessed |

All **1,681 selected non-private cases** have a recorded final outcome; there are
no missing selected cases. This is a deduplicated outcome ledger, not a claim
that a single whole-suite invocation returned green. Overlapping directed runs
are never added as independent test totals. Machine-readable records:
`diagnostics/implementation/test-summary.json` and `test-case-outcomes.json`.
Original logs/XML remain available, including the initial failure, independent
review, corrected rerun and baseline reproduction. The remaining failure is the
user's explicitly preserved legacy exception; no new mandatory workflow blocker
remains identified in the tested local scope.

## Requested deliverables

| # | Deliverable | Durable record |
|---|---|---|
|1| Executive summary | Implemented release, above |
|2| Implemented functionality | This report and phase-acceptance.md |
|3| All 23 recommendations | Traceability table above |
|4| Remaining limitations | Known boundaries and known-deviations.md |
|5| Modified files/components | modified-files.md |
|6| Database migrations | auth-migration.md; migrations 1–4; validated preservation records |
|7| Coolify auth configuration | auth-migration.md and deployment-runbook.md; secret values omitted |
|8| Actual screenshots | diagnostics/implementation/frontend/index.html (16 screenshots) |
|9| Viya4 E2E | release-examples/viya4; HTTP+browser test records |
|10| SAS94 Single E2E | release-examples/sas94-single; corrected-regression.xml |
|11| SAS94 Multi-Tier E2E | release-examples/sas94-multi-tier; corrected-regression.xml |
|12| SAS94 Grid E2E | release-examples/sas94-grid; corrected-regression.xml |
|13| Multi-host diagrams | Each SAS94 example's diagrams directory and exact PNG/SVG hash evidence; reviewed 10-host examples |
|14| Synthetic Word examples | diagnostics/implementation/release-examples/README.md |
|15| Complete test outcomes | test-summary.json, test-case-outcomes.json and original logs/XML |
|16| Security validation | confidentiality.md; review-f1-f2.md; review-proxy-resources-audit.md; independent package tests |
|17| Accessibility validation | frontend.md; browser/axe/contrast JSON and screenshots |
|18| Backup/restore validation | Final corrected Docker result.json, manifests and commands.log |
|19| Deployment instructions | deployment-runbook.md; explicit production authorization required |
|20| Rollback instructions | deployment-runbook.md and auth-migration.md; preserve later work first |
|21| Independent conclusions | review-final-f3-f5.md including Software Order correction addendum |

Paths beginning with `release-examples/` or naming diagnostic XML/JSON above are
under `diagnostics/implementation/`. No push, merge, production migration,
production configuration change or deployment was performed. The concrete
ownership mapping, actual persistent volume/proxy checks and migration window
remain the separately authorized production preparation/approval gate.

## Actual report generation in the final container

The exact corrected image also generated all four report scenarios with no host
application source mounted: Viya4, SAS94 Single (1 host), Multi-Tier (3 hosts) and
Grid (5 hosts). All four passed in 38.122 seconds, completed 2026-12-10T12:42:14Z.
The container used a read-only root, network disabled and UID 10001. It verified
whole-DOCX confidentiality, absent embedded originals, expected manual answers,
unchanged source hashes, exact SAS host counts and final identity/architecture
checks. All PNG media decoded successfully using the image's bundled Pillow
font/runtime. LibreOffice and Node were absent; no dependency on either was
needed to generate Word/diagrams. This does not test PDF pagination in Docker.

Evidence and additional actual-container Word specimens:
`diagnostics/implementation/docker/container-workflows/20261210T124134Z/`.
All 95 artifact hashes and all 159 current runtime hashes were verified. An earlier
diagnostic export attempted an unsupported filesystem ownership change; that
harness-only failure is preserved separately. The corrected bounded run exited 0
without any application-source change. Intentional fixture gaps remain visible;
these tests certify the local workflow, not completeness of a customer report.

No mandatory local acceptance item remains unresolved. The retained Collector
log-inventory test is the explicitly approved historical exception, not hidden
or labelled passing. The production ownership mapping and maintenance window
still require the user's approval, followed by the documented real-volume,
proxy/HTTPS and deployment checks.

Final housekeeping: all synthetic application containers were stopped. The isolated
Docker test daemon was stopped gracefully at 2026-12-10T12:46:04Z; its images,
synthetic volumes and diagnostic artifacts remain preserved. No system or
production Docker daemon was targeted. Re-running the local Docker harness
requires starting that isolated test engine again.

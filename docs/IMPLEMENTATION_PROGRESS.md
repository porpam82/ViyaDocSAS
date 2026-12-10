# Approved enterprise web implementation

Started: 2026-12-10. Baseline: `340c6c5368208d4a51391511fc5f9f7e2a840326`.
Local branch: `implementation/enterprise-web-20261210`.

## Authorization and safety boundaries

The user approved local implementation of all 23 recommendations and the six
phases. Local branches, tests and commits are authorized. No merge into main,
push, deployment, production migration/configuration/data access or historical
artifact deletion is authorized. A push to main may trigger Coolify.

Both Viya 4 and SAS 9.4 Linux Single Machine/Multi-Tier/Grid are mandatory.
Keep FastAPI/Jinja/JavaScript/SQLite and the actual existing `/data` volume.
Preserve Collector behavior, CLI compatibility, Word template binaries, old
reports/collections and existing Excel capabilities. No new SAS94 Excel,
PowerShell/Windows work, RBAC, external identity service or paid infrastructure.

## Approved technical decisions

- Option B; recovered SAS-inspired palette; Light/Dark/System; responsive,
  accessible Home/Installations/Reports/Collectors/Help/Settings navigation.
- Collector -> web review/editing -> Word for both platforms. Existing Excel
  stays under advanced compatibility controls; Viya CLI review also accepts
  neutral JSON/web answers without requiring Excel.
- New Word from web AND CLI contains controlled sanitized evidence, source
  identifiers/hashes/dates and policy version, never unsanitized originals.
  Original bytes and historic reports remain separately restricted; old
  artifacts are not retroactively certified.
- SAS94 architecture uses evidenced overview and paginated server/tier panels,
  reusing the existing expandable renderer. No four-host ceiling, fabricated
  edges, or inference of complete Single Machine from one uploaded collection.
- Migrations are additive/versioned/repeatable. Verify volume identity and
  existing DB before production startup. Ownership is assigned only from a
  reviewed concrete manifest. Backup/restore covers matching SQLite and files.
- Initial user is bootstrapped once from secret environment variables; no
  credentials are recorded here. Argon2id, mandatory initial change, revocable
  sessions, CSRF, throttling and local administrative recovery are required.

## Component ownership

Shared checkout, disjoint edits; the coordinator integrates contracts.

| Owner | Components |
|---|---|
| Coordinator | HTTP installation routes, platform adapters, persistent jobs, integration/E2E |
| Auth/migration specialist | DB/schema, authentication, middleware, lifespan, configuration |
| Confidentiality/Viya specialist | output sanitization, Viya Word/validation, neutral CLI answers, metadata merges |
| SAS94 specialist | Word architecture, multi-host identities and diagram validation |
| Subsequent specialists | Option B frontend, DevOps/backup, independent QA/security review |

## Phase record

| Phase | State | Acceptance evidence |
|---|---|---|
| F1 Authentication and confidentiality | Complete locally | Argon2id/session/CSRF/throttling and whole-DOCX sanitization; independent security and output review passed. |
| F2 Integrity and reliability | Complete locally | Additive migrations1–4, explicit ownership/legacy holds, CAS, recoverable fenced jobs; real Compose backup/restore and restart passed. |
| F3 SAS94 Linux web | Complete locally | Single/Multi-Tier/Grid HTTP E2Es,14 added-row schemas, original/version preservation,1/3/5/10host Word/identity checks; provisional-order correction independently reviewed. |
| F4 Option B interface | Complete locally |64 browser states,25 axe states,12 contrast pairs,4 integrated interactions, native browser E2E;16 screenshots. |
| F5 Functional parity | Complete locally | Viya TGZ/ARK/project/JWT/PROC selection+Word, JSON CLI, advanced Excel, collector checksum, catalogue and evidence/history. |
| F6 Release validation | Complete locally with approved baseline exception | Latest exact-ID ledger:1662 passed,18 PowerShell skips,1 retained baseline log-inventory failure;9 private cases unexecuted. Corrected Docker13checks and4 actual-container Word workflows passed; independent final review complete. |

Parallel implementation does not imply a phase has passed its acceptance gate.

## Recommendation traceability

R01 structured secrets; R02 authentication/identity; R03 session continuity;
R04 answers/name/concurrency; R05 retention race; R06 invalid-source recovery;
R07 conflicts/provenance; R08 accessibility; R09 original/template policy;
R10 bounded recoverable jobs; R11 resource limits; R12 backup/restore/deploy;
R13 regression/publication gates; R14 versioned collector guidance;
R15 complete web forms/context; R16 installation organization;
R17 immutable report history/delivery; R18 retention/settings/audit;
R19 design components/real operator identity; R20 mandatory SAS94 web;
R21 honest completeness/identity; R22 measured performance;
R23 mandatory light/dark themes.

## Known baseline limitations

The historical SAS94 operational-log inventory test discrepancy remains a
documented inherited deviation. Do not hide it or change tests merely to get
green results. PowerShell-dependent tests are outside release scope. Tests,
builds and infrastructure checks not actually executed must be reported as such.

## Session log

- 2026-12-10: verified clean baseline and 352 tracked source files; created local
  implementation branch. Allocated three actual specialists with disjoint
  component ownership. No production operations performed.
- Auth/migration specialist: 20 directed tests passed; independent security
  review remains active. Reviewer reproduced a parallel-login throttling bypass
  and is implementing atomic reservation and a bounded password-KDF pool.
- Coordinator: 11 existing application/deployment tests passed after explicit
  authenticated login and revision setup. The old no-login contract is replaced
  by the approved authentication policy; assertions about originals/versions
  remain. No broad regression or production tests claimed.
- Persistent queue now uses an isolated bounded child, a volume ownership lock,
  publication fencing, immutable attempt artifacts and transactional retention
  claims. New cross-platform integration tests are still pending.

- Resumed coordinator: preserved existing implementation and agent work. Recent
  integrated run:44 passed,2 third-party deprecation warnings (101s); includes
  actual Word changes for all3 SAS94 topologies. Counts overlap earlier suites.
- Independent admission review reproduced no-upload generation bypass. Fixed
  with serialized HTTP mutations, aggregate upload-size reservation, bounded
  scratch reservation and worker disk monitoring;4 directed admission/audit
  checks passed. Parent resource/timeout/abnormal-exit errors emit safe audit
  reason codes, not confidential exception text.
- Added per-version identity readiness independently of confidentiality policy;
  historical/draft versions never inherit readiness of a later report.
- Native additional rows use ordinary versioned answers with stable manual row
  IDs. Existing observed rows and sources are immutable; adding a row preserves
  current edits through the same revision-protected request.

- Final frontend:64 responsive/theme browser states,25 axe states without
  automated violations,4 integrated workflows and7 focused tests passed;16
  actual screenshots retained. Source labels keep exact native keys unchanged.
- Independent final review:45 focused tests,2 new cross-boundary tests and4
  final multi-host Word cases passed (overlapping scopes; not summed). See
  docs/implementation/review-final-f3-f5.md. No unresolved blocker in that scope.
- Final real isolated Docker Compose smoke passed13 checks in162.68s at
  2026-12-10T12:09:53Z. Applied schema versions1–4 to synthetic legacy storage,
  verified exact inventory/hashes, ownership gate and preservation holds,
  login/forced change/history/restart, full backup/restore and preservation of
  subsequent work. Production/Coolify/Cloudflare were not accessed.
  Evidence: diagnostics/implementation/docker/final-20261210T120710-c877b7/.
  Runtime image sha256:c1850dfc0e3fd906ec3a0578cb4eaa8c4e9cdf93e4a1cc1177debaa6f4c5d69a.
- Full synthetic regression is running with marked private fixtures excluded,
  plus5 unmarked private-laboratory cases explicitly deselected. No test
  assertions were weakened to obtain passing results.
- Full regression exposed a genuine new regression in Software Order rendering:
  a provisional depot-size answer lost its required yellow highlight when the
  generic manual resolver bypassed native provisional rules. The original test
  remains intact. A narrow native correction and independent review are active;
  the prior final Docker image must be rebuilt/revalidated for the corrected
  source. Release acceptance remains open until that correction passes.

- Initial full regression finished:1,644 passed,18 PowerShell skips,2 failures,
 10 deselected,1,799.93s. The new Software Order provisional-highlight failure
 was corrected; the original assertion stayed intact.39 independent policy
 tests and47 broader corrected pipeline tests passed. The other failure was
 reproduced on untouched baseline340c6c5 and is the explicitly retained
 operational-log inventory exception (see known-deviations.md).
- Final native browser E2E passed1 in17.78s, including no-JS save and immutable
 v1/v2 hashes. Consolidated exact-ID ledger:1,662 passed,18 PowerShell skips,
 1 retained baseline failure;9 private cases not executed. All1,681 selected
 non-private cases have recorded outcomes; directed overlaps are deduplicated.
- Corrected image passed all13 real Compose checks in175.2s at
 2026-12-10T12:38:10Z. Current image:
 sha256:5e8cabca2a1cb46a9d6fc3e66035bbff14429d82f286145c4c5f4fa5617c4335.
 Current source manifest:
 2f4273fb1eac82812b96caf2d0cba9a4e8f80cde2d93ddd3ba2dc4b92fa7719d.
 Previous image evidence remains historical; runtime delta is exactly
 report.py and software_order.py. Direct four-workflow rendering inside the
 corrected container image is undergoing final specimen-export verification.

- FINAL LOCAL HANDOFF: four actual-container Word workflows passed in38.122s
  with network disabled/read-only root/no host app source. All95 specimen hashes
  and159 runtime hashes verified. Actual-container artifacts are under
  diagnostics/implementation/docker/container-workflows/20261210T124134Z/.
  Full phase acceptance and21 deliverables are indexed in RELEASE_REPORT.md.
  No mandatory local criterion remains unresolved; the explicitly requested
  baseline log-inventory exception remains visible. Production, ownership
  mapping and migration window are still subject to separate approval.

Final housekeeping: all synthetic application containers were stopped. The isolated
Docker test daemon was stopped gracefully at 2026-12-10T12:46:04Z; its images,
synthetic volumes and diagnostic artifacts remain preserved. No system or
production Docker daemon was targeted. Re-running the local Docker harness
requires starting that isolated test engine again.

## Final personal acceptance — 2026-12-10

Current authorization supersedes the earlier permission for local commits:
**no commit, push, merge or production action** during this acceptance handoff.
The isolated daemon and synthetic Docker preview were restarted for the user's
browser, using a new persistent volume and the final implementation image.
Four cases (Viya, SAS94 Single/Multi-Tier/Grid), eight Word versions and twelve
original archives were prepared; Grid includes seven hosts/two Grid Nodes.
Full synthetic backup/restore and controlled restart passed with original/report
hashes and first-login preserved. QA uses its own restored volume/account.

Targeted acceptance identified two genuine defects beyond the earlier test
coverage: generated Viya covers inherit `Status: Final` despite unresolved
fields; the Grid RAM conflict row omits alternative observations/source hashes.
Narrow corrections are authorized by the user's acceptance instructions and
are in progress, followed by independent review and affected-check reruns.
Do not treat the prior all-gates-completed statement as approval of these newly
identified behaviors. Original templates, reports and collections remain intact.
Durable handoff: `docs/acceptance/PREPRODUCTION_ACCEPTANCE.md`.

Acceptance closure: the third confirmed defect was source-table FQDN/roles
displayed as missing despite a resolved native mapping. All three defects now
have narrow fixes in four runtime files, independently reviewed. Author checks:
38 Word, 10 UI/evidence and 37 native SAS94 tests passed; seven new tests were
also rerun independently. These overlapping counts are separate from the
unchanged historical 1,662/18/1 ledger and nine unexecuted private cases.

Corrected local image:
`sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`.
All 159 runtime-manifest files verified. Existing Grid data now shows the exact
128/96 GiB conflict sources and seven evidenced server identities/roles without
regeneration. A new Viya v3 has `For review` in both Word cover representations
and its inspected PDF; the prior eight Word versions and twelve originals are
unchanged. Final browser review covered four installations/nine Word/twelve
originals and six axe states, zero automatic violations, two incomplete categories.
The final 196-file complete backup/restored copy and main-container restart
preserved nine report hashes, twelve original hashes, records and first login.

Human preview remains running at `http://127.0.0.1:8000` on the same isolated
synthetic volume. QA is stopped; temporary credential files were removed.
No commit/push/merge or production access occurred. Personal acceptance,
SAS94 cover/TOC presentation review, the real ownership/migration window and
Coolify/Cloudflare validation remain separate documented gates.

Additional affected-engine smoke: a NEW seven-host Grid Word was generated in
the corrected image with network disabled and no main/QA volumes or credentials.
It passed seven original-backed identities, two Grid Nodes, eight architecture
panels, whole-package confidentiality and the unresolved128/96GiB RAM conflict
with both hashes preserved.41output hashes verified in18.642s. Evidence:
`diagnostics/acceptance/corrected-grid-generation/result.json`. This does not
add a tenth report version to the running preview or rewrite any existing report.

# Independent pre-production acceptance review

2026-12-10. Scope: existing evidence, source/image identity and documented release
gates. This reviewer did not implement the reviewed application or acceptance
helpers. No broad audit or test rerun, runtime edit, private customer input,
production request, credential inspection, commit, push or deployment was made.

**Current assessment: ready for the user's isolated local acceptance testing.
The three demonstrated defects are corrected and verified in the rebuilt image;
production remains unapproved and untested.** The main preview uses the same
persistent volume, now with nine immutable report versions, and retains its
untouched first-login password-change requirement. The closure record at the end
of this document supersedes the earlier pending correction statements, which
remain as a record of the findings and how they were evaluated. Neither
confidentiality nor machine-identity validation establishes complete report-
content or visual acceptance; the SAS94 pagination/TOC and manual accessibility
limitations remain explicit.

## Evidence independently checked

| Evidence | Result and limit |
|---|---|
| Frozen runtime source manifest | Independently hashed all 159 listed files; zero mismatches. Manifest SHA-256 is `2f4273fb1eac82812b96caf2d0cba9a4e8f80cde2d93ddd3ba2dc4b92fa7719d`. This establishes that the listed source inputs still match the recorded final image build, not that all repository documentation is unchanged. |
| Final image provenance | Existing corrected-image Compose record identifies `sha256:5e8cabca2a1cb46a9d6fc3e66035bbff14429d82f286145c4c5f4fa5617c4335`, 13 successful local checks, schema versions 1–4 and `production_tested: false`. Actual preview image/mount checks are independently reported by the deployment reviewer. No rebuild or production image inspection was performed here. |
| Four seeded scenarios | Seed result is passed: Viya 4 plus SAS94 Single Machine, Multi-Tier and Grid, with two report versions each. SAS94 declared/verified host counts are 1, 3 and 7. Grid contains the deliberate RAM conflict; missing information remains visible in every case. Generation records all eight packages passing confidentiality validation. These are synthetic examples, not complete customer installation documentation. |
| Synthetic complete backup and restore | Recorded 192-file payload, four installations/eight versions, matching restored hashes, SQLite integrity `ok`, no foreign-key violations, initial password change preserved and zero sessions. This reviewer checked the record and helper behavior; the coordinator executed the operation. |
| Controlled main-preview restart | Before/after records match: four installations, eight Word hashes, twelve original hashes, logical installation/version/answer-revision digest, SQLite integrity, mandatory password change and zero sessions. The main preview's first-login experience was preserved at that check. |
| Existing migration/rollback rehearsal | Corrected-image result records missing-volume/missing-database rejection, pending-schema startup refusal, legacy row/hash preservation, explicit ownership approval, authenticated historical download, restart session/history continuity and backup/restore with post-upgrade work retained. These prior local checks are reused; the new seeded database alone would not prove migration from a legacy schema. |
| Migration and environment instructions | Reviewed the documented offline commands against actual migration/auth entry points. They correctly distinguish CLI operations from Python backup/restore snippets, require stopped writers, preserve the original volume and newer work, refuse invented ownership, and label the real production inventory unknown. No global session-signing environment secret exists in the implemented opaque-token architecture. |
| Regression accounting | `test-summary.json` reports latest unique outcomes by exact node ID: **1,662 passed, 18 PowerShell skips, 1 failure**, plus **9 private cases unexecuted**. Overlapping reruns are not added. The retained failure matches the documented baseline operational-log discrepancy. Acceptance observations are not extra regression passes. |
| Targeted browser acceptance | Independently inspected the final `diagnostics/acceptance/browser/results.json`: four cases, eight version downloads, twelve collection downloads, first-change page/API/download barriers, logout revocation and five axe states passed; no page errors or automated violations. Axe still reports incomplete `color-contrast` and `link-in-text-block` checks, which require human review. This reviewer did not rerun the browser helper. |

Source manifest: `diagnostics/implementation/docker/final-corrected-20261210T123515-1fa109/source-manifest.json`.
Acceptance records: `diagnostics/acceptance/preview-seed-result.json`,
`backup-restore-result.json`, `restart-result.json` and `preview-state.json`.

## Remaining risks and their practical effect

1. **Nine private cases are a material real-input coverage gap.** They cover one
   real Viya/OpenShift extraction/report case; three SAS94 original inventory,
   XML registry/plan and nonprogram-source cases; three parameterized laboratory
   controller-scope cases; one portable collection case; and one laboratory
   template-call case. Some explicitly check secret omission/export. Consequently
   both parser/inventory parity **and confidentiality for those particular input
   bytes** remain unverified. Synthetic security checks remain valid but cannot
   establish that those archives are safe. This does not block a synthetic local
   preview; it is meaningful residual production risk to disclose rather than
   classifying all nine as harmless skips or as passed. This review did not open
   or execute private fixtures.
2. **Operational-log inventory has a known incomplete case.** The existing
   `Portal.log` inventory assertion still fails on the unchanged baseline and
   release. It is the explicitly retained historical exception, not a newly
   successful test. Do not claim exhaustive automatic operational-log inventory.
3. **Accessibility remains bounded evidence.** Existing browser/axe and keyboard
   observations, plus the targeted review, support the stated objectives; they
   are not complete WCAG 2.2 AA certification or a substitute for assistive-
   technology/user evaluation. The user still needs to review actual appearance
   and the complete desired workflows in the running application.
4. **Production preservation cannot be certified from synthetic volumes.** Actual
   mount identity/type, SQLite contents, workspaces, installation inventory,
   owners, permissions, capacity and old-image rollback identity are unknown.
   Resolving them requires separately authorized inventory. Unknown ownership
   must stay restricted until the exact mapping is approved; assigning every
   legacy record to `sas` without that review is not acceptable.
5. **Local HTTP does not validate public HTTPS.** The loopback-only override has
   `COOKIE_SECURE=false` intentionally. The real Coolify/Cloudflare proxy peers,
   TLS path, redirects, cache behavior and upload limits remain untested. Keep
   port 8000 and `/data`; never promote the local host-network/HTTP override as
   production configuration. No request was made to the public domain.
6. **Viya's generated cover incorrectly claims final status.** After the Word
   specialist's finding, this reviewer independently opened only the synthetic
   demo DOCX and the bundled Viya template XML. Both contain the fixed
   `Status: Final` text in the cover's two Word representations. The seeded Viya
   installation still has 31 missing-information fields and has not undergone
   final human acceptance; no web `document.status` control sets that literal.
   This is an output-label defect, not evidence of a confidentiality failure.
   Its presence in the old template explains the origin but does not make an
   unconditional final claim accurate. The synthetic preview can remain open;
   an unconditional report/release-ready claim should wait for a scoped
   correction and validation or an explicit accepted exception. A neutral
   generated-for-review label would avoid introducing a new approval workflow or
   changing the Word structure. No code/template correction was performed by
   this reviewer.
7. **Additional Word presentation findings need bounded interpretation.** The
   specialist reports SAS94 cover-date spill to page 2 and retained TOC field
   placeholders in the host LibreOffice rendering. These are open output-quality
   observations, not established data-loss/security failures. This reviewer has
   not reproduced pagination in Microsoft Word and cannot claim that refreshing
   fields fixes it there, nor that it is a new regression. Preserve the exact
   examples and specialist evidence for user review. Passing DOCX package,
   provenance, diagram-identity and confidentiality checks does not close them.
8. **The original browser conflict assertion was too broad.** A later check
   restricted to `servers[grid-compute].summary.memory_ram` found the conflict
   badge but no 128 GiB/96 GiB alternatives or their source hashes. Numbers
   elsewhere in the evidence panel had allowed the broad helper to pass. This
   is a mandatory conflict-review presentation defect, distinct from the test
   harness's earlier hidden-text read issue. The native host-scoped picker drops
   candidate details in its conflict return, and the web adapter receives empty
   candidates. Correction must preserve the native source scope, display each
   unresolved alternative with its own provenance, and work for existing saved
   installations without rewriting historical reports. The exact-row failure
   remains authoritative until the scoped fix and renewed browser check pass.
9. **The sources table used incomplete raw host summaries.** The Grid UI showed
   seven machine rows but missing FQDN/role labels although the generated
   architecture mapping held source-backed resolved identity and role records.
   Server-count checks alone did not establish correct identification. The
   correction must reuse those scoped native records, retain configured/manual/
   detected distinctions and leave missing/conflicting identity unresolved. It
   must not invent FQDNs from service aliases or turn registry/configuration roles
   into proof of running services. Exact labels and per-record provenance need
   renewed targeted checks before this acceptance finding is closed.

## Approval gates, not newly requested features

- Keep the local preview running for personal login/password-change, visual and
  workflow acceptance. Publish the successful targeted browser results and Word
  review findings distinctly. Resolve the demonstrated cover-status defect before
  claiming unconditional report/release readiness; preserve any remaining Word
  presentation limits explicitly rather than reporting blanket visual success.
- Obtain the user's acceptance before production release, and explicit approval
  for production access, the concrete workspace-to-user mapping and maintenance
  window. The documented procedures are preparation, not that authorization.
- Under that later authorization, identify the real storage and legacy inventory,
  validate a full backup/isolated restore rehearsal, apply the reviewed migration
  and mapping, then validate actual HTTPS/proxy/download behavior. Preserve
  post-backup work and the matching DB/file generation for rollback.
- Do not commit, push, merge or deploy under the current acceptance authorization.
  A push to `main` can trigger the forbidden automatic Coolify deployment.

No additional application feature or general implementation approval is required
by this review. The user's acceptance authorization already permits correction
of demonstrated defects; the cover finding calls for that narrow treatment, not
a new feature or audit. Production readiness is conditional on the existing
approval/execution gates and accurate treatment of the open report findings; it
is not established merely by making the local preview pass.

## Scoped correction review — source and focused tests completed

The three findings above were retained and the coordinator authorized their
narrow correction under the user's existing acceptance instructions. This
reviewer independently inspected the four changed runtime files and executed
the two new regression files:

| Correction | Independent result |
|---|---|
| Viya cover status | `app/platforms/viya4/report.py` checks the controlled old label, replaces only `Final` with `For review` in the existing runs of both DrawingML/VML cover representations, and records explicit generation-not-approval metadata provenance. Template binary, media/header/footer structures and historical bytes are preserved. **4 tests passed in 3.64 s**; `diagnostics/acceptance/independent-viya-cover.xml`. |
| SAS94 conflict alternatives | `DistributionData.pick` retains the exact existing host/class-scoped observations as sanitized candidates, with source hashes/locators and no selected winner. The web adapter re-resolves legacy General Summary conflict rows through the native exact-field/host resolver, preserving persisted rows, notes and reports. |
| SAS94 source-table identity/roles | The adapter reuses saved native architecture records and explicit alias matching; ambiguous/missing matches stay unresolved. FQDN and each role display their recorded source and detected/configured/manual state. It does not infer connections or declare configured services running. |

The two SAS94 corrections passed **3 independent tests in 2.62 s** including an
authenticated exact-HTML-row check, rejected other-host/other-evidence-class
candidates, source-secret redaction, unchanged database contents on GET, and
ambiguous/missing identity plus configured/manual role distinctions.
`diagnostics/acceptance/independent-preview-evidence.xml` records those results;
two third-party TestClient deprecation warnings were emitted, with no failure
or skip. The reviewed file hashes are recorded in
`diagnostics/acceptance/independent-defect-review.json`.

These **7 focused passes are separate acceptance evidence**, overlap author
execution of the same new tests, and are not added to the historical 1,662-pass
ledger. No broader audit or Collector/template-binary change was made. Source
review and focused tests support the corrections; closure still requires the
rebuilt-image checks for the exact conflict row, all seven source-table labels,
new Viya output and preservation of the main preview's original volume/history.

## Current closure — rebuilt image and final preserved preview

The following final records were independently inspected after the source review
and seven focused tests. This reviewer also rehashed the current manifest and
reviewed deltas, read the exact new Word cover XML, visually inspected the exact
Grid RAM-row screenshot, and performed a narrow metadata-only inspection of the
main container. No secrets, production service or customer inputs were accessed.

| Final evidence | Independent conclusion |
|---|---|
| `corrected-image/result.json` and `source-manifest.json` | Current image is `sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`. All 159 manifest files match current source; zero mismatches. Manifest SHA-256: `0ac6f71a153996df76fbd447d96c80ac60b4898423596a4fcdc6fce2c57961e9`. Exactly four runtime files differ from the previous image, matching the reviewed corrections. |
| Main actual container and `main-image-upgrade-result.json` | Metadata inspection confirmed that exact image is running and healthy with `viyadocsas-acceptance-20261210t134222-b1f00a-data` still mounted at `/data`. The coordinator's before/after upgrade record preserves all eight earlier Word hashes, twelve original hashes, installation/answer/revision digest and the initial account state. |
| `browser/corrected-existing-grid.json` | The existing generation-2 Grid required no regeneration: the exact RAM row now presents both 128 GiB and 96 GiB with the original distinct source hashes/locators; all seven FQDNs, roles and source hashes match the saved native mapping. Status/revision/generation remain unchanged. The screenshot independently inspected here shows both values, lines, source IDs/hashes and collection dates under the still-unresolved conflict badge. |
| `browser-final/results.json` | Four scenarios, **nine Word downloads**, twelve collection downloads, six axe states, zero automated violations and no JavaScript errors. Authentication/logout/download barriers, Collector checksum, secondary Excel, Help and themes are recorded. First-password-change evidence is explicitly reused from the prior attempt on that same QA clone; it is not claimed as a fresh first login in the final helper retry. The two incomplete axe categories remain `color-contrast` and `link-in-text-block`. |
| Exact new `specimens/viya4-demo/report-v3.docx` | Independently verified SHA-256 `0ecbe397ce31346a9844e7e9b1b59ea08443c39bef814e05fe8ccc9938ba9b54` and `Status: For review` in both cover representations, with no `Status: Final` remaining in the new document text. The Word specialist's `word-review/viya4-demo-v3/review.json` separately records the same hash, complete-package confidentiality pass, unchanged master DOCX and visible/unclipped label in PDF page 1. |
| `preview-current-result.json` | Version 3 was added to the Viya demonstration; the eight historical versions and twelve original collections remain unchanged. Old Viya versions still retain their inherited cover label and are historical examples, not final approval. This is preservation, not failure of the new-output correction. |
| `final-backup-restore-result.json` | Final synthetic backup/restored payload has **196 files, four installations and nine versions**; hashes match, SQLite integrity is `ok`, foreign-key violations are zero, mandatory first change is retained and no main session was created. |
| `final-restart-result.json` | Before/after restart preserves all nine Word hashes, twelve original hashes and the complete checked installation/version/answer-revision digest, with four installations, SQLite integrity, mandatory first change and zero sessions. |

The exact inspected record hashes and closed pending flag are retained in
`diagnostics/acceptance/independent-defect-review.json`. These results close the
Viya new-cover label, Grid conflict-detail and source-table identity/role defects
for the corrected local preview. They do not erase the earlier failed assertions
or turn the historical 1,662-pass regression ledger into a newly executed suite.

Remaining production/user gates are unchanged: personal acceptance, approved real
inventory/ownership/window, production-copy backup/restore/migration, and actual
Coolify/Cloudflare/HTTPS validation. Nine private cases and the historical log-
inventory failure remain disclosed. SAS94 cover-date pagination and TOC caches
remain output-review limitations; Microsoft Word pagination/field refresh and
complete document acceptance have not been certified. The preview is available
for that review without claiming production readiness or full WCAG certification.

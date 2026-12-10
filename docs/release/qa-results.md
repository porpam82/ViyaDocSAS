# Final release QA and mandatory SAS platform assessment

2026-12-10. This workstream runs the complete relevant regression requested for
production release. It does not use production storage, customer input, Coolify
or Cloudflare. No PowerShell installation, test weakening, runtime edit, commit
or push is performed by this reviewer.

## Final execution result

**Complete relevant regression finished with no new failure.** The main suite
returned **1,668 passed, 18 skipped and one retained historical failure** in
**1,796.63 seconds (29m56s)**, exit code 1 because that real failure remains.
The separate browser E2E passed. Consolidated exact-node-ID outcomes are:

| Outcome | Count | Interpretation |
|---|---:|---|
| Passed | **1,669** | All previously covered passes plus the seven new correction tests; browser included exactly once. |
| Skipped | **18** | PowerShell-dependent cases; PowerShell was not installed. |
| Failed | **1** | The unchanged historical SAS94 operational-log inventory assertion. |
| Private cases not executed | **9** | Explicitly excluded, never presented as passing tests or PowerShell skips. |
| New regressions / execution errors | **0** | Compared by exact node ID against the prior ledger. |

Collection selected 1,687 main-suite tests, with ten deselected: the same nine
private invocations plus the browser E2E executed separately. All **1,688 unique
selected cases** have recorded outcomes; none is missing or duplicated. The
previous 1,681 exact IDs remain included, with seven added acceptance-defect
regressions. This is a new complete relevant run, not a sum of overlapping
historical targeted results.

The actual browser E2E passed: **1 passed in 20.71 seconds**. It exercises
the temporary first-login gate, mandatory password change, authenticated native
forms, generation, immutable Word versions, notes, desktop/mobile and no-JS
saving against a disposable localhost server. The test closes that temporary
server; it does not restart or depend on the retired acceptance Docker preview.

Runtime source was verified against all 159 entries in the corrected image's
manifest before and after execution; zero runtime differences. Image reference:
`sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`.
Manifest SHA-256:
`0ac6f71a153996df76fbd447d96c80ac60b4898423596a4fcdc6fce2c57961e9`.
The suite uses the existing local Python environment, not production or a
permanent local Docker installation.

Durable execution evidence:

- `diagnostics/release/full-regression.log` and `full-regression.xml`.
- `diagnostics/release/browser-e2e.log` and `browser-e2e.xml`.
- `diagnostics/release/selected-regression-cases.log`, `test-selection.json` and
  `runtime-source-manifest.json`.
- `diagnostics/release/test-summary.json` and `test-case-outcomes.json`: complete
  exact-ID coverage, final counts, seven added cases and no new failures.
- `diagnostics/release/baseline-failure-comparison.json`: same missing
  `CustomPortal/Portal.log` and `assert str(path) in inventory` assertion as the
  baseline reproduction. The historical test file is byte-for-byte identical
  to baseline commit `340c6c5368208d4a51391511fc5f9f7e2a840326`.
- `diagnostics/release/browser-server-cleanup.json`: graceful application
  shutdown logged; its process is no longer active. A final process check found
  no `uvicorn app.main:app` server remaining. No permanent preview was started.

The three warnings are two existing TestClient/dependency deprecations and the
intentional duplicate ZIP-name fixture warning; they do not replace failures
with skips. Main-suite XML SHA-256:
`60cc8aa9ff74a1e598c3694ca9c5d606012437fdc12a580d77a676e653fadf7b`.
Browser XML SHA-256:
`d138824fc690dced26fc031b731d28f14e39fffbf46239fc313119ecc9b55e29`.

Command, run from the repository with synthetic test fixtures only:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests \
  -m 'not e2e and not private_fixture' \
  --deselect=tests/test_sas94_startup_observations.py::test_supplied_laboratory_sources_keep_actual_function_scope \
  --deselect=tests/test_sas94_startup_observations.py::test_all_three_real_controllers_survive_portable_collection \
  --deselect=tests/test_sas94_service_configuration.py::test_original_lab_templates_are_reference_only_and_preserve_selected_calls \
  -q -p no:cacheprovider --junitxml=diagnostics/release/full-regression.xml

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/e2e/test_browser.py \
  -o addopts=--import-mode=importlib -m e2e -q -p no:cacheprovider \
  --junitxml=diagnostics/release/browser-e2e.xml
```

## Mandatory workflow coverage reused from completed acceptance

The approved implementation keeps Collector → web review/editing → versioned
Word for both platforms. Existing Excel compatibility stays optional/advanced
for Viya; no SAS94 Excel workflow is introduced. The final full suite includes
web platform, answer/metadata/concurrency, authentication, confidentiality,
migration/retention, native engine, CLI and Word/diagram tests.

| Workflow | Previously executed evidence retained without regenerating it |
|---|---|
| SAS Viya 4 | Native browser E2E plus TGZ/supplement/JSON-answer workflows, and corrected-image Viya v3 generation and whole-DOCX validation. |
| SAS94 Single Machine | One physical host with multiple functions, original-backed identity and Word/version checks; actual-container generation and authenticated acceptance downloads. |
| SAS94 Multi-Tier | Three separate Metadata/Compute/Midtier hosts and consolidated sources; original-backed diagrams, Word and history checks. |
| SAS94 Grid | Seven source-identified hosts including two Grid Nodes and shared infrastructure; actual corrected-image fresh Word generation, eight PNG/SVG panels, and the precise unresolved 128/96 GiB RAM conflict with both source hashes retained. |

The three acceptance defects were corrected and independently tested: a neutral
`For review` label for new Viya Word covers, preserved alternatives/provenance
in existing Grid conflict rows, and source-backed identities/roles in the server
table. Their seven new tests are included in this full-suite selection; no
historical documents or original collections were rewritten by those fixes.

Reference records: `diagnostics/acceptance/browser-final/results.json`,
`word-review/viya4-demo-v3/review.json`,
`corrected-grid-generation/result.json`, and
[the independent acceptance review](../acceptance/independent-release-review.md).
The existing 13 Docker checks, four earlier container generations, 25 automated
accessibility states, final 196-file backup/restore and restart remain correctly
attributed to their recorded executions; they are not extra pytest passes or
production validation.

## Word pagination and TOC assessment

The retained SAS94 template can put the cover date on a separate second page
when rendered with LibreOffice; some cached TOC page values display `?` in those
review PDFs. Microsoft Word field refresh/final pagination has not been executed
or certified. The exact observed pages and screenshots remain in
[the Word review](../acceptance/word-diagrams-review.md).

On the available evidence these are **document presentation/field-cache
limitations, not a demonstrated security, data-integrity or mandatory web
workflow regression**. They do not require a new implementation cycle or block
publishing the application under the user's release scope. They do prevent
claiming every generated Word/PDF is a finished customer delivery without the
normal final field/pagination review. No template binary change is proposed.

## Nine private invocations deliberately not executed

Only their test definitions and existing result ledger were consulted. No
private collection, laboratory controller, customer report or production
database was opened for this review.

| Coverage not executed | Cases | Residual risk |
|---|---:|---|
| Real Viya/OpenShift archive extraction, LDAP/report rows and secret omission | 1 | Exact real archive parsing and confidentiality remain unverified. |
| SAS94 original inventories, registry/hotfix/plan parity and nonprogram-source recognition/secret omission | 3 | Exact original inventory counts and parser/sanitization coverage remain unverified. |
| Supplied laboratory `sas.servers`, `.pre` and `.mid` function/control-flow observations | 3 | Particular controller semantics are not validated by the synthetic equivalents. |
| Portable collection of those three laboratory controllers | 1 | Real-controller collection/evidence parity remains untested. |
| Laboratory template calls treated as observations rather than confirmed services | 1 | Those template-specific classifications remain unverified. |

This is a material real-input compatibility/confidentiality coverage gap, not
proof of a new vulnerability and not nine passing/skipped PowerShell tests.
The earlier reported PowerShell skips remain outside this release's scope. The
historical operational-log inventory discrepancy is retained, not hidden or
fixed by changing its test; it is not a deployment blocker unless new evidence
shows impact on a mandatory workflow.

Production readiness still depends on the separate confirmed storage inventory,
approved ownership/window, actual complete backup, migration and public HTTPS
checks. This QA document cannot substitute synthetic evidence for those gates.

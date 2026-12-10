# Phase acceptance and regression risks

This is the durable per-phase handoff. Local implementation was explicitly
approved; production deployment remains a separate gate. Directed test counts
below overlap and are not a cumulative suite total. Final deduplicated outcomes are recorded in RELEASE_REPORT.md and the diagnostic
test ledger, including the retained baseline exception.

| Phase | Completed functionality and modified components | Tests and independent review | Residual risk / acceptance boundary |
|---|---|---|---|
| F1 | `auth.py`, auth routes/middleware, DB authentication tables, shared redaction and complete DOCX confidentiality policy, Viya/SAS94 Word validators and JSON CLI compatibility. Login/change/logout, revoked sessions, CSRF, throttling, protected downloads, source hashes/policy. | auth/concurrency/output policy tests, independent adversarial package tests and `review-f1-f2.md`; later proxy/resource review. | Existing historical artifacts are protected but not retroactively sanitized. Coolify secrets, trusted proxy peers and live HTTPS must be verified during approved deployment. Directed local criteria satisfied. |
| F2 | `migrations.py`, `db.py`, `jobs.py`, `job_runner.py`, route CAS/merge controls and resource admission. Four additive migrations, explicit ownership, preservation holds, full backup/restore, exact version snapshots, recovery/fencing and transactional retention. | Migration/retention/concurrent-tab/crash/timeout/publication tests; independent audit/admission/resource tests; final real Compose13 checks including exact restore and post-backup work preservation. | Concrete production ownership manifest and maintenance window require approval. No migration or file deletion in production. Local backup/restore criteria satisfied. |
| F3 | `platform_service.py`, authenticated platform routes, native SAS94 resolvers/table models, `web_editing.py`, architecture/identity/panel generation. Multiple uploads, Single/Multi-Tier/Grid, evidence-scoped edits,14 additional-row schemas, Word/history. | Three authenticated topology E2Es; native64 directed tests; root row-to-Word test; independent actual Word1/3/5/10 hosts and final F3/F5 review. | Missing physical identity sources remain draft gaps; manual rows cannot create machines. Real SAS operation and private customer data are not certified. Native fixed-template/registry-controlled fields stay read-only with editable notes. Directed criteria satisfied. |
| F4 | Jinja templates, shared CSS/icons/theme/JS and presentation labels. Approved Option B colors/navigation, Light/Dark/System, responsive layouts, keyboard tabs/menu,400/409 recovery, saved source notes and visible operator identity. | Final64 browser states,25 axe states without automatic violations,12 contrast pairs,4 integrated workflows,7 focused tests,16 real screenshots; independent bounded UI review. | No full screen-reader/manual WCAG certification. Dark and mobile states actually tested. Local objectives satisfied within documented test scope. |
| F5 | Unified catalogue/report pagination, Collector package/checksum/instructions, evidence/candidate displays, Viya supplementary adapter, Advanced Excel compatibility and neutral JSON responses. | Actual HTTP TGZ+project ZIP+JWT+PROC→explicit selection→Word v2, sentinels absent from full DOCX, originals/Word v1 preserved; independent retained-source hash rejection and CLI regressions. | JWT payload reading is not signature/entitlement verification; text URLs do not prove deployed endpoints. Excel remains optional and no SAS94 Excel was introduced. Directed criteria satisfied. |
| F6 | Full synthetic regression, final source/image manifests, actual Docker Compose validation, screenshots/report examples, runbooks and independent final conclusions. | Latest unique outcomes: 1662 passed, 18 PowerShell skips, 1 retained baseline failure; 9 private cases not executed. Corrected image matches 159 source hashes; 13 real Compose checks and 4 actual container report workflows passed; independent correction review passed. | Mandatory local criteria satisfied with the explicitly preserved baseline log-inventory exception. Production/Coolify/Cloudflare/live TLS remain separately approved deployment checks. |

Collector executable sources, Windows behavior and Word template binaries are
unchanged. Native rendering changes have documented reasons: the approved
multi-host layout removes the fixed server ceiling, attributed table edits make
web answers reach existing report structures, and confidentiality replaces raw
embedded originals with controlled evidence. These changes do not rewrite
historical reports automatically.

See modified-files.md for the complete file inventory, frontend.md for browser
scope/performance, confidentiality.md for output policy, and deployment-runbook.md
for the rehearsed migration/backup/restore/rollback sequence.

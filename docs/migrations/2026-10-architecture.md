# Architecture migration — 27 October 2026

The migration separates document mechanics, Viya rules, application interfaces, private cases, persistent state and diagnostics. Viya 4 generation, `app.main:app`, Docker `/data`, the supported template and existing delivery content are preserved. SAS 9.4 generation was not implemented.

## Final structure

This tree shows maintained files and representative private/runtime contents. The complete filesystem inventory, including local tooling and generated files, is recorded separately in the verification evidence.

```text
ViyaDocSAS/
├── README.md
├── HANDOVER.md
├── .env.example
├── .gitignore
├── .dockerignore
├── Dockerfile
├── compose.yaml
├── pytest.ini
├── app/
│   ├── __init__.py
│   ├── main.py                         # Stable app.main:app entry point
│   ├── config.py
│   ├── db.py
│   ├── jobs.py
│   ├── cli.py
│   ├── workflows.py
│   ├── provenance.py
│   ├── questionnaire.py
│   ├── redaction.py
│   ├── source_files.py
│   ├── documents/
│   │   ├── __init__.py
│   │   ├── word.py
│   │   ├── xlsx.py
│   │   ├── ole.py
│   │   └── assets/html-attachment.png
│   ├── platforms/
│   │   ├── __init__.py
│   │   └── viya4/
│   │       ├── __init__.py
│   │       ├── archive.py
│   │       ├── collector.py
│   │       ├── deployment.py
│   │       ├── documentation_links.py
│   │       ├── fields.py
│   │       ├── product_table.py
│   │       ├── questionnaire.py
│   │       ├── report.py
│   │       ├── resolution.py
│   │       ├── source_facts.py
│   │       ├── template.py
│   │       ├── template_fields.py
│   │       ├── url_presentation.py
│   │       ├── validation.py
│   │       └── assets/sas-documentation-catalog.json
│   └── web/
│       ├── __init__.py
│       ├── application.py
│       ├── routes.py
│       ├── security.py
│       ├── templates/{base,detail,error,index}.html
│       └── static/{app.js,favicon.svg,style.css}
├── report-templates/
│   ├── README.md
│   └── viya4/
│       ├── README.md
│       └── SAS_Viya_Platform_Installation_Report_Template_v2.docx
├── cases/
│   ├── README.md
│   ├── viya4/                          # Private
│   │   ├── source-comparison-01/
│   │   │   ├── input/
│   │   │   ├── reports/revisao-v23/     # Earlier deliveries also retained
│   │   │   ├── NOTAS.txt
│   │   │   └── notes.md
│   │   └── openshift-regression/
│   │       ├── input/CS0000000_20260623_011339.tgz
│   │       └── notes.md
│   └── sas94/instalacao-01/            # Private; no generator yet
│       ├── input/                     # Eight supplied XML files
│       ├── reference/                 # Supplied filled Word example
│       └── notes.md
├── app-state/                         # Private; application-managed
│   ├── reports.sqlite3                # WAL/SHM files when applicable
│   └── <installation-id>/{input,reports}/
├── diagnostics/                       # Private; generated evidence
│   ├── tests/<run>/
│   └── operations/<run>/
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── support.py
│   ├── test_architecture.py
│   ├── test_app.py
│   ├── test_collector.py
│   ├── test_command_examples.py
│   ├── test_deployment.py
│   ├── test_documentation_links.py
│   ├── test_documents.py
│   ├── test_embedded_html.py
│   ├── test_product_table.py
│   ├── test_questionnaire_mapping.py
│   ├── test_real_package.py
│   ├── test_report_field_substitutions.py
│   ├── test_strict_rules.py
│   ├── test_targeted_formatting.py
│   ├── test_template_v2.py
│   └── e2e/{__init__.py,test_browser.py}
├── scripts/fetch_documentation_catalog.py
├── requirements/
│   ├── runtime.txt
│   ├── runtime.lock
│   ├── dev.txt
│   ├── dev.lock
│   ├── browser.txt
│   └── browser.lock
└── docs/
    ├── ARCHITECTURE.md
    ├── STORAGE.md
    ├── DEVELOPMENT.md
    ├── DEPLOYMENT.md
    ├── REPORT_RULES.md
    ├── viya4/{REPORT_RULES,SECTION_4_3_REVIEW,TEMPLATE_REVIEW}.md
    ├── sas94/README.md
    └── migrations/2026-10-architecture.md

ViyaDocSAS-preservation/                # Outside the working repository
├── backups/architecture-migration-20261027T170946Z/
└── archive/architecture-migration-20261027T170946Z/
```

`.git/`, `.venv/` and tooling caches remain local repository/environment facilities, rather than application components. No empty SAS 9.4 package, template directory or fixture directory was added.

## Ownership

| Top-level directory | Belongs here | Must stay elsewhere |
| --- | --- | --- |
| `app/` | Executable application code and component-owned runtime assets | Private inputs, deliveries, tests, operational logs |
| `report-templates/` | Supported, reviewed Word templates with a matching renderer contract | Filled installation examples, unsupported versions, generated reports |
| `cases/` | Operator-owned inputs, references and complete versioned deliveries, grouped by platform and case | Service-owned database/queue, reusable runtime resources, portable synthetic fixtures |
| `app-state/` | SQLite, web uploads and immutable versions managed by the application | Operator cases, archives, debug screenshots |
| `diagnostics/` | Generated test/operational evidence and captured logs, grouped by run | Authoritative customer deliveries, historical backup bundles |
| `tests/` | Automated tests, fixture registration and reusable synthetic builders | Product workflows, private collections, generated evidence |
| `scripts/` | Maintainer-only catalogue refresh utility | Report generation, browser tests, runtime modules |
| `requirements/` | Dependency declarations and pinned runtime/dev/browser environments | Installed environments or duplicate dependency metadata |
| `docs/` | Current architecture, development, operation and platform reporting rules; migration record | Chronological private handovers, source evidence and generated reports |

Environment configuration remains at the root in `.env.example`, with loading/defaults in `app/config.py`; Docker and Compose remain at the root. External preservation has no application runtime dependency. See [storage ownership](../STORAGE.md) for retention and backup responsibilities.

## Moves and refactoring

Paths below describe the state immediately before this migration. `archive/` destinations are relative to the external preservation run shown above. `storage-migration.json` records the initial storage phase; `final-storage-map.json` resolves each original file to its final location, including the subsequently archived SAS94 case README, with SHA-256 values.

| Previous path | Final location | Reason |
| --- | --- | --- |
| `app/collector.py` | `app/platforms/viya4/collector.py`, platform `archive.py`, shared `app/source_files.py` and `app/redaction.py` | Separate Viya collection interpretation from bounded file reading and redaction |
| `app/fields.py` | Platform `fields.py` and `resolution.py`; shared `app/questionnaire.py` | Separate field definitions, resolution and reusable answer mechanics |
| `app/workbook.py` | `app/documents/xlsx.py` and platform `questionnaire.py` | Separate workbook serialization from Viya schema/compatibility policy |
| `app/report.py`, `app/validation.py` | Platform report/validation/template modules and `app/documents/word.py` | Shared Word primitives; platform mapping and rules retain ownership |
| `app/embedded_html.py` | `app/documents/ole.py` | Reusable embedding capability |
| `app/{deployment,documentation_links,product_table,source_facts,template_fields,url_presentation}.py` | Same module names under `app/platforms/viya4/` | These interpret Viya evidence or document semantics |
| `app/main.py` implementation | `app/web/{application,routes,security}.py`; entry point retained | Keep HTTP ownership explicit without changing execution contract |
| `app/templates/`, `app/static/` | `app/web/templates/`, `app/web/static/` | Keep presentation resources with their owner; seven files unchanged |
| `app/assets/html-attachment.png` | `app/documents/assets/html-attachment.png` | Embedding resource; bytes unchanged |
| `app/assets/sas-documentation-catalog.json` | Platform `assets/sas-documentation-catalog.json` | Viya documentation metadata; bytes unchanged |
| `scripts/generate_report.py`, `scripts/review_installation_sources.py` | `app/cli.py`, `app/workflows.py` | Product functionality callable with `python -m app.cli generate` or `review` |
| `scripts/check_browser.py` | `tests/e2e/test_browser.py` | An automated test, now collected explicitly with the e2e marker |
| Shared helpers in test modules/`conftest.py` | `tests/support.py` | Normal package imports; fixtures remain registered in `conftest.py` |
| `test-data/viya4/instalacao-01/` | `cases/viya4/source-comparison-01/` | Private, explicitly authorized source-comparison case; all deliveries retained |
| `test-data/sas94/instalacao-01/` | `cases/sas94/instalacao-01/` | Private XML inputs and filled reference, not an implemented test profile |
| `test-data/viya4/reference/` | `cases/viya4/openshift-regression/input/` | Private collection used by an optional real-package test |
| `test-data/viya4/modelos/`, `instalacao-02/` | `archive/legacy-questionnaires/`, `archive/empty-viya-case/` | Preserve old exports/placeholder notes without implying runtime ownership |
| `data/` | `app-state/` | Make persistent service ownership explicit; internal layout unchanged |
| `artifacts/test-results/` | `diagnostics/tests/baseline-20261027T170946Z/` | Generated test evidence |
| `artifacts/operations/project-organization-20261027/` | `diagnostics/operations/project-organization-20261027/` | Generated migration evidence |
| `artifacts/operations/network-access-20261014T163350Z/`, `artifacts/legacy/` | Equivalent external `archive/` bundles | Complete historical snapshots and ambiguous legacy material preserved intact |
| `report-templates/viya4/archive/`, `report-templates/sas94/` | `archive/unsupported-viya-template/`, `archive/previous-layout-guides/sas94-template-placeholder/` | Unsupported template and guide-only placeholder are not runtime templates |
| `docs/handovers/`, `docs/REORGANIZATION.md` | `archive/handover-history/`, `archive/previous-layout-report.md` | Preserve historical instructions separately from current documentation |
| Remaining old navigation guides, prior SAS94 case README | `archive/previous-layout-guides/` | Retain original text without leaving obsolete guidance in active folders |

`HANDOVER.md` was refreshed after retaining a separate pre-update copy. The original full repository backup also preserves every prior code/document version.

Removed working directories: `test-data/`, `data/`, `artifacts/`, old application resource directories and historical handover directories. Twelve obsolete root application modules and three former workflow/test scripts were removed after updating their consumers. No forwarding modules or `sys.path` mutations remain. Shared document code cannot import a platform implementation; a test enforces that direction. Four prior mutual dependency pairs were eliminated.

Retained top-level boundaries: `app/`, `report-templates/`, `tests/`, `scripts/`, `docs/`, `requirements/`. The supported DOCX, runtime dependency declarations/lock, `app/db.py`, `app/provenance.py`, `.env.example` and Compose configuration retain their original bytes. `app/jobs.py` now calls shared attachment/rendering workflow functions while retaining its persistence and queue behavior.

## Baseline, verification and evidence

Evidence root in this checkout: `diagnostics/operations/architecture-migration-20261027T170946Z/`. Full backup and original verification outputs: `/mnt/Lab/ViyaDocSAS-preservation/backups/architecture-migration-20261027T170946Z/`.

Before changes, a complete **958,842,880-byte** `repository.tar` was created, including Git metadata, virtual environment, private inputs, state and generated files. **3,915 files/symlinks** were verified against the originals. The repository tree, manifest, Git status/index/diffs and rollback instructions were saved alongside it.

Backup SHA-256: `db56505a94849c9f4349320aa8a97541c61625ec1b264070dc699fb566361ad7`.

| Check | Result | Evidence |
| --- | --- | --- |
| Baseline full pytest suite | 121 passed; two existing dependency deprecation warnings | `baseline-pytest.log` |
| Baseline standalone browser workflow | Passed | `baseline-browser.log` |
| After storage/path migration | 121 passed | `phase1-storage-tests.log` |
| After code/test migration | 122 passed, browser deselected; separate browser test passed | `phase2-code-tests.log`, `phase2-browser-tests.log` |
| Final clean dependency environment | **123 passed**, including browser and private collection; same two warnings | `final-tests.log`, `final-environment-install.log` |
| Original test assertions | All 431 original assertions retained; architecture guard added | Independent AST review |
| Viya comparison delivery | All **50 DOCX members byte-identical** | `phase2-comparison.json`; backup `validation/{before,after-code}/` |
| Questionnaire comparison | Only creation/modification timestamp metadata differs in `docProps/core.xml`; worksheet content unchanged | Same comparison |
| Provenance/evidence | 26 answers, collected facts, resolved values and contexts unchanged; complete provenance equal after normalizing generated timestamp and expected relocated paths | Same comparison |
| Existing v23 delivery | All nine original file hashes unchanged; ZIP preserved | `original-v23-hashes.json`; backup `validation/original-v23/` |
| Preserved resources/material | Nine resource files and 316 moved private/historical files verified | `ownership-paths-and-preservation.json` |
| Git ownership | Private/state/diagnostic files checked ignored; all 93 maintained files admitted; original index unchanged | `final-git-ownership.json`, `git-status.txt` |
| Obsolete-path audit | No unintended active references; historical/private references classified and retained | `repository-path-audit.json` |
| Docker | Baseline/final builds, full HTTP workflow, required resources, non-root UID, CLI and restart persistence passed | `docker-validation.json`, build/runtime logs |
| Docker context | Exactly 47 intended files admitted; private/state/diagnostics/tests/scripts/docs/Git absent | `docker-context-audit.json` |

The default pytest command intentionally excludes e2e. To reproduce the full final selection after installing `requirements/browser.lock` and Chromium, run `python -m pytest -q -o addopts=--import-mode=importlib`. The private collection must be available locally or through `VIYA_SAMPLE_TGZ`; otherwise its test reports a skip. Dev/browser locks were generated against the baseline installed versions; runtime dependencies were not upgraded.

The comparison regenerated the same v23 review inputs before and after refactoring, with the exact edited workbook, adjacent provenance and existing mixed-source authorization. Whole ZIP container hashes may vary with packaging timestamps. DOCX member equality includes XML, styles, relationships, embedded attachment and media. Validation outputs are evidence, not a new user delivery: the latest delivered revision remains v23.

Docker was actually built and run using an isolated, temporary official Docker 28.5.1 daemon; no system Docker service was installed. Final image: `sha256:2356135e6530cdadd875c7d7dff1d7300fbbde31741f8261eecacea9386787a1`. The exact audited image served upload, original download, questionnaire, report generation and regeneration. Both generated DOCX versions had all 48 internal members identical to the baseline container outputs; only XLSX timestamp metadata differed. Restart retained both versions with unchanged report bytes. Container `/data`, UID 10001, `/health`, static assets and `app.main:app` worked. Compose configuration is byte-unchanged; container validation used host networking on this environment rather than a Compose-managed network. Disposable containers, volumes and daemon were removed/stopped after evidence collection; the existing local state was not used for validation.

These checks establish content and runtime equivalence for the exercised cases. They do not constitute a new manual Microsoft Word pagination or Windows attachment-activation acceptance; the previous acceptance evidence and the embedded payload were preserved.

## Git and lifecycle exclusions

The repository had no committed HEAD and already contained intent-to-add and untracked work. No staging, reset or commit was performed, and the original Git index remains byte-equivalent in its recorded entries. The final working status contains 110 entries: 15 additions, one detected rename, 17 deletions and 77 untracked paths, including existing work. It is not a clean committed checkout. Exact before/after statuses are retained with the evidence.

`.gitignore` excludes private case contents, `app-state/`, `diagnostics/`, local environment secrets, virtual environments, bytecode, pytest/coverage outputs and packaging output. Only `cases/README.md` is admitted from the cases tree. Source templates, test code and runtime assets remain eligible for Git; document extensions are not globally ignored. External preservation is outside the repository.

`.dockerignore` starts from exclusion and admits only the Dockerfile, runtime lock, `app/` resources/code and the exact supported Word template, then excludes bytecode. Inspecting the actual build context caught a parent-directory re-inclusion issue; exact file rules fixed it. Required assets are demonstrably present in the tested image.

## Design adjustments and limits

- The flat `app/` package was retained. This application runs from a checkout/container and has no distribution requirement justifying `src/`, a new packaging layer or duplicate dependency declarations. Normal package imports and pytest importlib mode removed path hacks.
- Tests remain top-level: they verify application behavior across components and are not runtime resources. Shared synthetic builders need one `tests/support.py`; no empty fixture hierarchy was introduced. Private real-package coverage uses an explicitly identified case.
- `scripts/` remains for the one genuine maintainer utility. Generation/review are product workflows, so their implementations moved into the application. `app/jobs.py` shares rendering/preparation while continuing to own queue and persistence.
- No empty SAS 9.4 implementation, template placeholder or platform registry was added. Actual SAS94 extraction, field applicability, multi-server scope, template mapping and installation platform identity still require design when that feature is implemented.
- The established `deployment.py` name and viable application module locations were kept. Boundaries follow dependencies and responsibility, not a uniform visual layout.
- Review and simple generation intentionally keep different incremental-answer policies. Transferring review's provenance recovery into direct generation would change behavior beyond this restructuring.
- Serialized style/workbook identifiers and provenance rule references beginning with `app/product_table.py:`, `app/report.py:` or `app/collector.py:` remain compatibility values, not runtime paths. The existing `artifacts` dictionary key describes included report sources and is unrelated to the removed directory. Original private deliveries retain their recorded paths; migration mappings locate their current files.
- Historical snapshots and filled/unsupported documents moved to external preservation rather than becoming test fixtures or supported templates. Operator cases, service state and diagnostics each retain an independent lifecycle.

Current operational instructions are in [README](../../README.md), [architecture](../ARCHITECTURE.md), [storage](../STORAGE.md), [development](../DEVELOPMENT.md) and [deployment](../DEPLOYMENT.md). Rollback instructions accompany the verified external backup and restore into a separate directory to protect subsequent work.

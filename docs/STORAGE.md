# Storage ownership

| Area | Owner and lifecycle | Source control |
| --- | --- | --- |
| `report-templates/` | Supported controlled Word sources, paired with renderer validation | Reviewed resources only |
| `cases/<platform>/<case>/` | Technician/operator inputs, references, questionnaires and deliveries | Private; only `cases/README.md` is committed |
| `app-state/` | Local web application's database, uploads and immutable report versions | Excluded |
| `diagnostics/tests/<run>/` | Automated verification output, screenshots and captured server logs | Excluded |
| `diagnostics/operations/<run>/` | Operational evidence and migration verification | Excluded |
| External preservation store | Backups and historical original bundles | Outside repository/image |

## Operator-managed cases

A case may be a real installation, a private regression case, or an explicitly authorized source comparison. Its notes must describe that purpose; a directory name is not proof that every source describes one installation.

```text
cases/<platform>/<case>/
├── input/       # Original evidence, retaining original filenames
├── reference/   # Filled reference documents, when provided
├── reports/     # Versioned deliveries, associated Excel/provenance and ZIPs
└── notes.md     # Purpose and source ownership
```

The current Viya case is `cases/viya4/source-comparison-01/`. Its inputs intentionally represent several source contexts for a previously authorized filling-capability comparison. Preserve those contexts and every prior delivery. Its next questionnaire round uses the exact edited v23 workbook and adjacent provenance under `reports/revisao-v23/`.

The original SAS94 example and earlier reports remain in `cases/sas94/instalacao-01/`, with the filled reference under `reference/`. Current validation uses `cases/sas94/bic/`; the original source groups retain the paths supplied by the operator. New collections and versioned reports stay within their case. The controlled neutral resource is `report-templates/sas94/SAS94_Installation_Report_Template.docx`, consumed by the SAS94 CLI. Local case folders are not monitored by the web application.

Keep complete delivery directories together. A missing-fields Excel is incremental: removed/blank rows do not replace the answers retained in its adjacent provenance. Historical source paths in delivered documents/audits are preserved as evidence; migration maps locate their current files.

## Application-managed persistent state

`DATA_DIR` defaults to the project-root `app-state/`. Docker continues to use `/data` through its persistent volume. The internal storage layout is unchanged:

```text
app-state/
├── reports.sqlite3
├── reports.sqlite3-wal
├── reports.sqlite3-shm
└── <installation-id>/
    ├── input/
    └── reports/
```

The SQLite rows, originals and generated versions belong together. The six-month retention window is renewed on installation updates; hourly cleanup remains limited to installations managed by this state store. It must not clean operator cases, diagnostics or external archives. A SQLite backup must be consistent with the running database/WAL; merely copying filenames does not establish recoverability.

## Diagnostics and preservation

Diagnostics may contain private values and remain excluded even when they are screenshots or text logs. Keep them under a run identifier; they are not authoritative customer deliveries. Runtime logs normally go to the process stdout/stderr and deployment log collector. Temporary processing uses temporary directories.

This environment's preservation root is `/mnt/Lab/ViyaDocSAS-preservation/`. Verified full backups are under `backups/`; historical or unverified bundles are under `archive/`. The architecture migration preserved the complete previous repository before changes, including Git metadata, the Python environment, inputs, state, generated output and caches.

Unsupported Word templates, old questionnaire exports, complete old operational snapshots and chronological handovers were moved as intact preservation units. They are not silently promoted to test fixtures or supported runtime resources. Consult the migration record for exact old/new mappings. No historical/private material was discarded.

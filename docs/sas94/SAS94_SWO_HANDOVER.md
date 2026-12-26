# SAS 9.4 / SWO handover

## Scope and objective

ViyaDocSAS produces controlled SAS 9.4 installation reports from source-backed collections. The active work covers Linux multi-tier consolidation, deterministic interpretation, Word/PDF publication, services, Grid/LSF/Process Manager and the remaining SWO scope. Viya 4 is outside this handover and must not be changed by this work.

## Repository state

- Repository: `https://github.com/porpam82/ViyaDocSAS.git`
- Working directory: `/opt/viyadocsas`
- Branch: `main`
- HEAD before the current local changes: `b805a477501d6093163dd8e53621cd4736bda66f`
- Local changes are all under SAS 9.4 application, collector or SAS 9.4 tests. No `app/platforms/viya4` or `docs/viya4` file is part of the current change set.
- Pre-commit GitHub backup: `backup/sas94-swo-before-commit-20261223-014908`, commit `b805a477501d6093163dd8e53621cd4736bda66f`.

## Current local change set

The local change set contains 25 modified files. It adds server-side rules for component applicability, backup repository selection, service operands, licensing scope, ports, configuration presentation, document validation, architecture and collector entry-point behavior, together with focused SAS 9.4 regression tests. The changes must be reviewed and tested as one SAS 9.4/SWO unit before commit.

## Recovery work and artefacts

Private recovery material was reviewed from `/opt/recovery`. `RECOVERY_CONTEXT.md`, `RECOVERY_COMPARISON.md` and `RECOVERY_NEXT_ACTIONS.md` distinguish implementation present in Git from reports that only describe private work. ZIPs, XLSX, raw collections, generated reports and customer evidence remain private and are not copied to Git.

Important private locations include:

- `/opt/recovery`
- `/opt/sas94-multitier-validation`
- `/opt/sas94-multitier-validation/GENERATED_DOCUMENTS`
- `/opt/sas94-multitier-validation/audits`
- `/opt/sas94-multitier-validation/local-run`

The recovery reports state that no private `workspace_baseline.py`, patch, private test logs or complete production artefact was recovered. Those reports are context and do not prove that described code was implemented.

## Owner decisions and baseline

The current owner decisions are to prioritise the Collector and document generation, keep SWO as the last active work, keep logos/Windows/PowerShell/backups/browser review until the end, preserve source attribution and avoid activating candidate references without approval.

The official physical baseline is versioned at `resources/baseline/UNIVERSAL_BASELINE_CLOSED`. It contains the preserved `.LOCKED` marker and the SHA-256 manifest `UNIVERSAL_BASELINE_CLOSED.sha256`. The backend validates every manifest entry before processing SAS 9.4 configuration or comparing a native Collector bundle. `SAS94_BASELINE_ROOT` may point to an equivalent validated baseline at deployment time. When it is unset, the application-relative resource is used. The production path never falls back to `SIMPLE_BASELINE_COMPLETE` or `/opt/sas94-multitier-validation`.

The copied baseline was checked against `/opt/sas94-multitier-validation/UNIVERSAL_BASELINE_CLOSED` with 637 entries, 628 physical content files and 636 manifest records. The original directory was not modified. The repository copy is the only versioned baseline. The Docker build applies read permissions in the image because the source archive retained restrictive directory and file modes.

The deterministic comparator is `app/platforms/sas94/content_compare.py`, copied from the approved `/opt/sas94-multitier-validation/content_compare.py`. Native tar bundles are compared during extraction and the validated baseline root, manifest hash, bundle hashes and row-level results are retained in report provenance. Historical `BASELINE_MAPPING.csv`, `BASELINE_COMPARISON.csv` and `CONTENT_COMPARISON_ALL_HOSTS.csv` are not used as the final source.

The comparison rule is by normalized name, while preserving the original spelling, source, hash, host and context. Normalization is lexical and deterministic. It must not merge distinct contexts, hosts or products merely because labels look similar.

When original files are available, use `.orig` and `.unx.orig` candidates only when the file identity, path, source hash and owning context are verified. If no corresponding original exists, the active file may be used as the baseline only under an explicit, source-backed rule and with that fallback recorded. Never silently treat a retained copy or an unrelated backup as an original.

Comparison outcomes are:

- `IDENTICAL` when the normalized, source-bound contents match within the same applicable scope.
- `DIFFERENT` when both sides are verified and the normalized contents differ.
- `AMBIGUOUS` when more than one applicable source, host, context or original remains possible.
- `NO_MATCH` when no verified counterpart exists.

These labels describe evidence comparison. They do not prove runtime activation, service health or owner approval.

## Multi-tier collection and scope

Collect and consolidate machine by machine. Bind every fact, file, service, port, URL, account, licence and configuration row to its source host, physical tier, SAS context and original source path. Keep host identity, tier, context and file identity separate. A query host is not automatically the object host. Shared configuration must retain source ownership and must not be assigned to a tier by availability alone.

For every multi-tier environment, verify the host identity manifest before publication. Preserve conflicts instead of selecting a convenient alias. Reprocess existing evidence before recollection. The Collector keeps its existing argument interface for controlled fixtures and compatibility, while the normal read-only workflow should use `sh collect_sas94.sh` without arguments unless a documented option is required.

## Services, dependencies, ports and URLs

Service rows use the collected script, run-as identity, operands, dependency evidence and host scope. Start/stop/restart/status operands are shown only when supported by evidence or an owner-approved presentation rule. Dependencies remain separate from service names. Ports require an attributed source and target context. URLs require an evidenced product/application association and retain excluded or ambiguous candidates privately.

Current owner rules include the four lifecycle operands for the DIP Job Runner and the server-side handling of Environment Manager Agent actions. These rules must remain in the common implementation and be tested with focused fixtures.

## Grid, SWO, LSF and Process Manager

Grid purpose requires corroborated local context. LSF configuration paths, licences and runtime observations remain separate. Process Manager and LSF administrator identities require direct configuration evidence and must not be inferred from usernames. SWO remains the last active work item. No SWO implementation or validated private SWO result was recovered from `/opt/recovery`, so it must be scoped from new evidence before development.

## Word and PDF

SAS 9.4 publication generates `report.docx` first, then uses `scripts/render_sas94_pagination.py` with the existing LibreOffice Writer and `python3-uno` packages to create `report.pdf` without saving or modifying the DOCX. `app/documents/pdf.py` validates the PDF with `pypdf`, records its SHA-256 and page count in the publication validation, adds it to the immutable manifest and exposes `/installations/{id}/reports/{version}.pdf`. The portal lists both downloads. No new OS or Python dependency was required because the Dockerfile and `requirements/runtime.lock` already included the conversion stack. The DOCX SHA-256 and PDF SHA-256 are distinct hashes. `source_sha256` in the PDF conversion record must equal the SHA-256 of the DOCX input, while `pdf_sha256` must equal the SHA-256 of the generated PDF itself.

The approved SAS 9.4 Word template, controlled formatting, source provenance and confidentiality gates remain authoritative. Validate the final DOCX package, internal relationships, dynamic fields, hashes, source references and pagination where configured. PDF/PNG or LibreOffice success alone is not native Word acceptance. Open the exact final bytes in Microsoft Word and record the result separately. Generated reports under `/opt/sas94-multitier-validation` are private review artefacts, not source code.

## Tests actually run

The recovery documents contain declared historical test counts, but those were not treated as current proof. In the current consolidation session, the official baseline manifest validation passed, the four authoritative `live-sasinst-20261222` tar bundles were compared privately, and `tests/test_sas94_custom_configuration.py` plus the baseline tests passed 29 tests. The final private comparison had 960 rows: 745 `IDENTICAL_BYTES`, 151 `IDENTICAL_AFTER_NORMALIZATION`, 29 `DIFFERENT` and 35 `NO_BASELINE`. A Docker end-to-end run loaded all four bundles, validated the baseline, generated a 331108-byte DOCX and a PDF. The PDF conversion and authenticated route are covered by the SAS 9.4 multi-tier web regression. The public Coolify `/health` endpoint returned HTTP 200 after deployment. Native Microsoft Word acceptance and a portal-authenticated upload remain separate validations.

## Known limitations

- Private recovery ZIPs, raw collections, original files, customer evidence and generated reports remain outside Git. The owner explicitly authorised the complete physical baseline, which is now versioned under `resources/baseline/UNIVERSAL_BASELINE_CLOSED`.
- The private `workspace_baseline.py` and its private tests were not recovered.
- Native Microsoft Word acceptance requires a separate Windows/Word review.
- Runtime health, deployment state, service activation and Coolify configuration are not established by local tests.
- LSF/SWO/Process Manager completeness depends on host-specific read-only evidence.

## Next-session instructions

1. Read this file and `docs/sas94/SAS94_SWO_TODO.md`.
2. Confirm `git status`, `git branch -avv`, remote HEAD and the published backup branch.
3. Do not touch Viya 4 paths.
4. Review the current 25-file diff and run the focused SAS 9.4 tests first.
5. Reprocess existing private bundles and audit JSON before collecting again.
6. Close multi-tier host and baseline mappings with source hashes and explicit outcomes.
7. Generate the exact DOCX/PDF, run structural checks and arrange native Word review.
8. Leave logos, Windows/PowerShell, backup recovery, browser checks and SWO until the ordered work is complete.
9. Commit only confirmed SAS 9.4/SWO files to `main` after the owner-visible pre-commit review.

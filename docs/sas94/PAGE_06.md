# Original template page 6 — Document History

This page is **1 Document History**, containing T02 Document Details, T03
review history and T04 distribution history. The previous Software Order
review used the generated PDF page number by mistake. That separate work is
documented in [SOFTWARE_ORDER.md](SOFTWARE_ORDER.md) and belongs to original
template page 7. Previous deliveries remain preserved and are not acceptance
evidence for Document History.

The original compatible-font reference PDF places Document History on page 6.
The current single-machine reports place it on page 5. Page identity now uses
the original section title and table labels; each delivery records the actual
rendered page separately. This change does not add blank pages or alter the
contents/cover to force matching page numbers.

| Element | Source | Collection and validation rule |
|---|---|---|
| Document Name | Recorded customer and environment | SAS® 9.4 CustomerName - Environment - Post-Engagement Implementation Report v1.00; identical to the published .docx filename stem |
| Document Author | Collector question or attributed report-owner answer | Ask Document author during the initial collector dialogue; never infer from Linux/SAS accounts |
| Status | Document-generation workflow or explicit control record | Draft — for review; no claim of approval |
| Reviewed version | User-requested document default | Always 1.00 |
| Review date | Extraction UTC date / explicit date override | English month and year, yellow for visual verification; default does not prove review completion |
| Reviewed By | Same name and source as Document Author | User-requested mapping from document.author; missing/conflicting author remains unresolved |
| Distributed version | User-requested document default | Always 1.00 in both rows |
| Distribution date | Extraction UTC date / explicit date override | Same month/year default, yellow in both rows; no claim of actual delivery |
| Distributed To | User-requested standard list plus recorded customer | SAS Project Team and (Customer) Project Team, one row each; no messages sent |

The executable rules are in `app/platforms/sas94/document_history.py`. The
existing generator uses the same rules. `Page_06_Mapping.json` in each new
delivery records actual values, sources and attribution; the Markdown version
is a readable index. Missing data is rendered as **To be confirmed**, in yellow.
Extraction-month defaults also remain yellow with `validation_status=pending_visual_review`.
Document-name normalization handles characters forbidden in filenames identically
in both the title and filename. The ® symbol and spaces are retained; customer
and environment use hyphen separators, and the title ends in v1.00.

Collector 5.2.6 asks **Document author (full name; Enter if not yet confirmed)**
after the environment question. `--document-author` supplies the answer for
unattended use. The package records `document.author` as manual evidence with
operator-prompt provenance and no host scope, and `document.collection_date`
from the UTC collection start. No new dependency, server modification or extra
confirmation is introduced. Omitted authors remain unresolved; different
author declarations across packages require confirmation.

The generator uses the latest dated extraction in consolidated packages, retains
the date sources and renders the month/year in English, independent of locale.
It does not use source-file mtimes or the workstation analysis date. An explicit
`document.collection_date` answer overrides this default. For the current Lloyds
revision the user requested **2026-11-05**, rendered as **November 2026**.
These are document defaults; they do not certify review or distribution events.

```sh
.venv/bin/python -m app.platforms.sas94.cli document-history \
  /absolute/path/collection.json \
  /absolute/path/approved-report.docx \
  /absolute/path/new-delivery \
  --answers /absolute/path/document-control-answers.json
```

Answers for `document.author`, `document.status`
and `document.collection_date` contain `value` and optional `provided_by`,
`provided_at`, `note`. The existing loader adds answer-file hashes and locators.
Version and standard distribution-list rules are fixed by the user's current
instruction. The targeted command accepts one original distribution row or
the two standard rows and produces exactly those two rows; additional unrelated
history rows are rejected rather than silently erased.

The targeted revision preserves all DOCX ZIP members and all document.xml
bytes outside T02–T04. Original labels, styles, cell geometry and surrounding
headings remain unchanged. The distribution row is repeated with its original
properties. Current v8 Lloyds deliveries update the v7 Document History revision
only. Full generation uses the same rules and dynamic filename. The original
supplied template itself remains untouched.

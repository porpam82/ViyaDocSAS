# Final review and table of contents

Every new delivery must also pass the [machine identity gate](HOST_IDENTITY.md)
against the exact final Word and diagram SVG, followed by visual verification
of the embedded image and PDF. TOC and schema checks alone cannot establish
whether a server label is its machine FQDN or a SAS service alias. Identity
corrections precede final pagination; a failed identity audit blocks delivery.

The report retains the original template. Finalization updates existing TOC
labels from the report's bookmarked headings, then updates page caches from a
read-only render of that exact document. The report is not installation evidence.
No chapter prose, tables, reviewed values, deliberate highlights, styles, media,
headers, footers or section geometry may be changed by this step.

`app.platforms.sas94.toc` preserves hyperlinks, PAGEREF instructions, tabs and TOC
formatting. A lost bookmark is restored only for a unique, exact heading-label
match. Missing or ambiguous matches stop finalization rather than create a
guessed link. Repairs are recorded separately. Fresh report generation also
refreshes TOC labels after architecture rendering. Missing SAS94 report values
use `To be confirmed`; the shared Viya missing-value policy is unchanged.

## Workstation execution

These utilities belong to the report workstation. They add no dependency to
`sh collect_sas94.sh`. The client collector remains version 5.2.36, POSIX Shell.
Use the project Python environment for document edits and system Python/UNO with
LibreOffice for optional PDF pagination (already available on this workstation).

```sh
.venv/bin/python -m app.platforms.sas94.toc input.docx labels.docx --mapping labels.json
/usr/bin/python3 scripts/render_sas94_pagination.py labels.docx labels.pdf pagination-labels.json
.venv/bin/python -m app.platforms.sas94.toc labels.docx final.docx --pagination pagination-labels.json --mapping pages.json
/usr/bin/python3 scripts/render_sas94_pagination.py final.docx final.pdf pagination-final.json
```

Outputs must be new paths. Compare the bookmark-page mappings of both renders;
every TOC page cache must equal the final render's corresponding bookmark page.
If pagination shifts, repeat the page-cache update and render with new paths.
Do not publish stale measurements. The JSON source SHA-256 must match the input.
The exporter never saves the Word, executes macros, updates external links or
rebuilds Writer indexes. Final page numbers are verified for LibreOffice; another
Word renderer/font set can paginate differently. Dynamic PAGEREF fields remain.

## Remaining fields and explicit defaults

Inspect current Word highlights and missing text, not historical coverage totals.
An approved default is not automatically a machine observation. Keep source,
decision, review reason and next action separate. Do not remove all yellow in a
global operation. Do not equate complete document mapping with tested SAS runtime.

For Lloyds Pre-production v71:

| Item | Current evidence / action | Collector implication |
|---|---|---|
| Commercial Site Number and Contracts Site Number | Absent in supplied order email. Obtain commercial order/contract identifiers. Do not substitute technical-support site 70224307. | Existing order/SID collection remains useful; absent commercial records require operator/client input. |
| Customer and SAS engagement participants | Names and roles are not supplied. Author/reviewer attribution does not prove participation or role. | Existing optional customer/SAS participant prompts and CLI flags already collect these. |
| LASR monitor | `bihpgrdc.hpmc.url` is empty. Obtain actual URL/host or explicit non-applicability confirmation. | Existing Metadata query retrieves the property; an empty value is not a collection failure or permission to use the LASR host. |
| Library paths `Data` and `Data/valib` | Literal relative paths from DOCB. Obtain the associated context/working-directory evidence before making them absolute. | Existing Metadata associations and CFG/autoexec inventory help; never execute customer autoexec merely to resolve a path. |
| November 2026 dates | Extraction-month default, highlighted by owner instruction. | Already collected; final visual review. |
| SAS Authentication | Owner-requested default, still highlighted. | Requires explicit confirmation/evidence before removing this highlight. |
| Three Xmx/Xms cells | Keep yellow as instructed even where sourced. | Existing setenv.sh collection; final owner review. |

No new collector release is necessary for an index correction. The final mapping
index points to each chapter's existing source locators and enduring rules, while
the residual review describes the current document. Historical mappings retain
their own version-specific scope and are not a new automatic runtime validation.

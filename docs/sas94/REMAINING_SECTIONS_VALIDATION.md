# Remaining report sections — validation and review limits

The Lloyds v36 draft covers 4.1.7 through section 11/SAS Training in both
environments. Previous approved sections are preserved from v35. This record
does not certify operational SAS behavior or constitute the owner's page review.

## Actual Lloyds evidence and document checks

The input is each environment's v35 evidence bundle plus selected additional
properties and relationships from that environment's three `DocB_*_05NOV2026.xml`
files. The non-Lloyds Utilities reference is excluded. Original files are read
without modification; source IDs, hashes, XML paths and Note property lines
are retained in the final mapping. Existing confirmed/manual earlier fields
are carried forward without being reclassified as live observations.

The delivered tables contain, per environment:

- 19 product/port rows, including recorded enabled web-server ports.
- 15 application-to-web-server rows.
- Eight service rows with evidenced launch-script paths; 24 service cells remain
  unresolved because operands, runtime accounts or startup dependencies are absent.
- Eight Metadata libraries in Pre-production and seven in Production.
- Four configured account rows.
- 36 URL rows, with 30 product associations established; six product labels and
  one relative URL remain unresolved.
- Explicit backup vault, 30-day retention and installed tool version from that
  environment's evidence.

There are **54 pending/review cells in the new sections of each draft**. This
includes observed relative library paths, missing custom-change details, group
purpose/identity, LASR monitor/worker hosts, one spawner association and support
entitlement. It is not a statement that the earlier sections have no open gaps.

The independent validator checks:

- Byte-identical document XML before the actual 4.1.7 body heading, excluding
  TOC matches; all other DOCX ZIP members match v35.
- Exact values in each revised table, original table properties/grid/headers,
  and yellow highlighting only on unresolved or review-required dynamic cells.
- Source IDs/hashes and locators for confirmed/provided values; referenced fact
  IDs must exist in the delivered collection.
- Presence of populated cell values in the rendered PDF.
- Removal of the original example's support site numbers and example VA host.
- The final SAS Training paragraph remains present.

Final validation checked 555 source references in Pre-production and 552 in
Production. All nine original source files referenced in each environment's
new mappings were rehashed successfully; none was unavailable. The original
template SHA-256 remains unchanged. Each final delivery includes a file manifest
and SHA256SUMS covering the documents, mappings, collection and validation notes.

The full PDF has 42 pages for Pre-production and 41 for Production. Both new
review areas start on PDF page 30. The DOCX remains the controlled master:
LibreOffice reads it to create PDF but never saves changes back to Word.

## Visual review findings

Contact sheets of every newly revised PDF page were inspected. The original
blue headings/table design, fonts and source-derived values remain present.
The following presentation points are deliberately visible for owner review:

- Pre-production PDF page 33 is blank apart from its footer, under the retained
  template pagination/breaks.
- In Production, the web-applications table header is at the bottom of PDF page
  30 and the service-table header at the bottom of page 31; their rows continue
  on the next page. No new paragraph/table styles were introduced to change this.
- The TOC cache in the preserved earlier Word pages can require field/index
  refresh in Microsoft Word. It is not used as proof of actual page positions;
  `Review_Index.md` uses the independently rendered PDF.
- Long URLs and original narrow service columns wrap. Full-resolution rendered
  pages and the DOCX are supplied for the next page-by-page review.

These are draft review findings, not a claim of perfect final pagination.
Changing original page-break/header policies requires a specific formatting
decision during the joint review; the current revision retains the template.

## Tests and collector

The first complete default pytest run recorded 821 passes, two failures, 18
skips and one deselected browser test. Both failures were legacy assertions
expecting the earlier CPU/hardware display: the owner had already specified
processor Model Name, core count, English storage values and the DMI/vendor
fallback. Those tests were aligned with the approved rules without changing
General Summary behavior. The affected three-test module then passed.

The subsequent focused 21-test run passed after final source-property-line
annotations and context-root filtering. It covers source isolation, Metadata
cycles/conflicts, targeted/full rendering parity, custom URL contexts, secret
omission, manual row answers, and a real `/bin/sh` collection in a PATH without
Python. The final complete-suite result is retained in
`diagnostics/operations/sas94-remaining-sections-20261111/tests-full-final.txt`.

Final default suite: **824 passed, 18 skipped, 1 deselected**, in 411.94 seconds.
Two dependency deprecation warnings were emitted. Skipped and deselected tests
are not counted as successful validations; the browser test was not executed.

The extracted collector 5.2.17 package passed an actual POSIX Shell collection
with optional tools absent, safe Utilities field extraction, TAR import and
manifest verification. Its 12 members match the repository's current portable
runtime files and documentation; no Python, cases, archives, reports or
application state are bundled. The distribution and SHA-256 sidecar are in
`dist/`. Package checks are recorded in `collector-package-validation.json`.

The Metadata CSV regression cases are **simulated SAS output**. No SAS engine,
customer Metadata server or Grid control plane ran in this workspace. The
changed SAS query still needs actual compilation/authentication and visibility
validation on a suitably authorised installation. Bounds, omissions and missing
permissions remain explicit; successful local tests cannot close those gaps.

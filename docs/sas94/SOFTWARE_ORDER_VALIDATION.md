## Current release acceptance · 16 December 2026

The owner approved V10 with the Installation Key withheld. Preserve the
original order description and measured media usage. Derive technical sites,
site names and platforms from confirmed environment groups only.
Synthetic tests reject duplicate rows, altered sources, mismatched identities,
unrelated orders and repeats outside the value cell. Do not supply private
bindings through the normal application, CLI or upload workflow.

> Scope correction: this work addressed Software Order Information (original template page 7), not Document History (original template page 6). Previous delivery names reflect the generated PDF pagination and are retained as historical records.

# Software Order validation — original template page 7

Historical checks only. Current REPORT_RULES and SOFTWARE_ORDER govern key
confidentiality, measured Depot occupancy and the approved matching order.xml
calendar fallback. Earlier delivery decisions cannot override those rules.

## Requested key inclusion — 2026-11-06 (v14)

**25 tests passed in 5.62 seconds** across order-mail parsing and Software Order.
Tests verify explicit document inclusion, source provenance without diagnostic
value duplication, unchanged default evidence exports, and rejection of wrong
orders, technical sites and changed source hashes. Both real order e-mails
were used only for their respective reports under the owner's explicit request.

Per-delivery `Page_07_Validation.json` records the independent document checks:
only the Installation Key row changes, all remaining rows are canonically
identical, all bytes outside T05 and every other ZIP member are preserved, and
the complete original value appears in the PDF. Replacing that value with the
prior placeholder reproduces the previous page's extracted text exactly.
Page counts/dimensions stay unchanged. The actual value is not logged or copied
to JSON/Markdown sidecars. It is intentionally visible in the Word and PDF.

## Current order-mail review — 2026-11-06 (v13)

Both real Lloyds Outlook MSG files were parsed using their Unicode plain-body
streams. Order number and technical-support site match each environment's SID.
The explicit Order Summary Date (line 23) supplies 2026-10-07, and Space Required
for SAS Software Depot (line 21) supplies 18.7GB. These replace the missing date
and provisional size; the two commercial/contract site identifiers remain
unresolved. No transport Date header or raw mail is used as report content.

**46 tests passed in 10.49 seconds** across order-mail parsing, Software Order,
Document History and the SAS94 pipeline. After tightening MIME plain-body
selection, all **7 order-mail tests passed in 0.26 seconds**. Synthetic tests
exercise real CFB/MSG and MIME/EML decoding, exact body-line provenance, key/link
exclusion, provisional replacement, required versus occupied space, wrong
order/site rejection, incomplete multi-order coverage, ambiguous orders and
invalid dates. The existing olefile dependency is reused; no new dependency or
Linux collector change is required.

Only Order Date and Depot space change in the current reports. Independent DOCX
comparisons preserve every byte outside T05 and every other ZIP member. Rendered
PDF text changes only on physical page 6, with unchanged page counts/dimensions.
The per-delivery source review and final visual checks are recorded in
`Order_Email_Analysis.json` and `Page_07_Validation.json`. The original messages
remain in the private case inputs; the output contains selected fields only.

## Current mapping and collector revision — 2026-11-06 (v12 / 5.2.7)

The report-owner instruction now maps the customer slot to the existing
collector customer answer and allows complete Depot disk usage, explicitly
labelled occupied, in the unchanged space field. The supplied 20GB is a
case-specific provisional answer, highlighted yellow, not an observed value.

**56 focused tests passed in 17.60 seconds** across
`test_sas94_software_order.py`, `test_sas94_shell_system.py`,
`test_sas94_document_history.py` and `test_sas94_pipeline.py`. Coverage includes
customer versus licence-site provenance, provisional highlighting in targeted
and full generation, occupied-size mapping, multiple-depot conflicts, rejected
partial/offline measurements, human-readable output validation, and the actual
Shell entrypoint without Python using supported/unsupported `du -h` simulations.
An initial test run exposed empty strings instead of null for malformed human
sizes; this was corrected before the passing run.
After adding automatic replacement of a provisional size by a complete live
measurement, all **14 Software Order tests passed in 3.63 seconds**. Explicit
non-provisional answers still retain priority. Both current Lloyds mappings
were refreshed and verified to retain exactly the rendered values/highlights.

The distributed `SAS94_Collector_v5.2.7.tar.gz` was extracted and all internal
hashes verified. A separate smoke test executed its `/bin/sh` entrypoint with no
Python in PATH and real Linux `du` over a synthetic 1 MiB local Depot, including
a path with spaces and a symlink to an external file. Both numeric and human
values matched independent `du` results, the link target was not counted, the
result TAR imported successfully, and occupied size reached the report resolver.
This tests the shipped collector and local Linux measurement, not the customer
Depot or a live SAS session. Details are in
`diagnostics/operations/sas94-page07-v12-20261106/collector-distribution-validation.json`.

Both v12 Word documents change only the two requested cells in T05 relative to
v11. All document XML outside T05 and every other ZIP member remain identical.
PDF text changes only on physical page 6; page counts and dimensions are stable.
Both previews were inspected: three yellow missing values and the yellow 20GB
provisional value, complete English text and no clipping or overflow. Final
Word appearance with original fonts remains the visual acceptance boundary.

The five order-directory XML files in each environment were inspected again;
safe field/structure findings and hashes are recorded in each delivery's
`Order_Source_Review.json`. The generic order time and creation time do not
establish an explicitly labelled commercial order date. No separate commercial
or contract site number was found. Original order files and keys are not copied
into the collector distribution or analysis derivatives.

## Initial review — 2026-11-06 (v11)

The `preproducao-v11-page07` and `producao-v11-page07` deliveries use the
approved v10 Word files as their base. Referenced originals match their recorded
SHA-256 hashes. Fresh parsing of each environment's actual SID and order.xml
reproduced all eleven values/statuses: five confirmed, five missing and one
withheld. All six new DocB files were parsed and checked with the existing
Software Order resolver; none supplies this section's commercial fields.

The following focused tests passed **16 tests in 6.21 seconds**:

```sh
.venv/bin/python -m pytest -q \
  tests/test_sas94_software_order.py \
  tests/test_sas94_document_history.py
```

These cover field provenance, conflicting/multiple licences, rejected substitute
sources, missing-field highlighting, document preservation and Shell depot
collection/import without Python in the collector PATH. They do not validate a
live SAS session or replace the unresolved commercial evidence.

Per-delivery `Page_07_Validation.json` records the independent Word and PDF
checks. `Page_07_Mapping.json/md` identifies this page; the retained
`Page_06_Mapping.json/md` continues to describe Document History. The historical
results below retain their original delivery paths; their physical page 6 is
Software Order, original template page 7.

Both current section previews were visually inspected: complete English text,
five yellow gaps and no table overflow or clipping. All DOCX bytes outside T05
and every other ZIP member match v10. PDF text differs only on physical page 6;
page counts remain 37 for Pre-production and 38 for Production, with unchanged
page dimensions. Original document resources and table geometry pass the format
audit. Previews use the existing metric-compatible font substitutions; final
Word rendering with the original fonts remains the visual acceptance boundary.
Final delivery manifests include the previews, preserved page mappings and
source checks; all final SHA-256 entries were verified.

## Historical validation — 2026-11-05

Scope: the Software Order table (T05), its evidence mapping and safe depot-order
collection. No later report page was reviewed. No live SAS host or Metadata
session was used for this revision.

## Automated tests

The following focused regression command passed **108 tests** in 73.03 seconds:

```sh
.venv/bin/python -m pytest -q \
  tests/test_sas94_software_order.py \
  tests/test_sas94_pipeline.py \
  tests/test_sas94_cover.py \
  tests/test_sas94_shell_files.py \
  tests/test_sas94_catalog_coverage.py \
  tests/test_sas94_collection_report.py \
  tests/test_sas94_shell_entry.py
```

After extending the excluded-plan diagnostic to recognize both existing
`planned` and `planned_configuration` evidence classes, the **9 page 6 tests**
passed again in 3.04 seconds. No collector code changed after the distribution
test. This was a targeted regression run, not the full repository test suite.

Both shell entry files passed `/bin/sh -n`. The extracted
`dist/SAS94_Collector_v5.2.5.tar.gz` passed its internal SHA-256 checks and an
offline collection using a PATH without Python, jq, xmlstarlet or optional
tools. Synthetic SID and order.xml files were collected, the resulting TAR
imported successfully, order numbers reached the report resolver, and an
embedded test installation key did not leave the source. This proves the
tested Shell/parsing/package path, not production SAS connectivity.

## Actual supplied files

The respective Lloyds SID and order.xml files were parsed in isolated temporary
input directories. All five populated page 6 values matched the existing
normalized evidence in both environments. No template values were used. The
commercial date was deliberately not inferred from the order media timestamp.

The mapping now lists excluded plan observations explicitly. The supplied
pre-production plan refers to the production order/site; its conflicting
fields are not used for page 6. Plan SiteID placeholders are also excluded.

## Document and visual validation

- Original styles/resources were checked against the template contract.
- Table, row, cell and paragraph geometry matched the original template.
- All bytes outside T05 in `word/document.xml` and all other DOCX ZIP members
  were preserved. The approved cover was not re-generated.
- A PDF was rendered once per environment with the existing metric-compatible
  font configuration. Page 6 previews were visually inspected: original table
  arrangement, complete text, five yellow gaps, no overflow.
- PDF text changed on **page 6 only**. Page counts remained **37** for
  pre-production and **38** for production. All page dimensions matched the
  respective pre-revision PDFs.
- The master DOCX files were not re-saved by LibreOffice. Final Word rendering
  with the original fonts remains the user's acceptance environment.
- Final delivery SHA256SUMS were checked after adding previews and mappings.
  The initial delivery manifests were retained under diagnostics.

Detailed per-environment validation and source hashes are in:

```text
cases/sas94/LLoydsLex/reports/preproducao-v6-page06/
cases/sas94/LLoydsLex/reports/producao-v6-page06/
diagnostics/operations/sas94-page06/comparison.json
```

Each report has five confirmed fields, five unresolved commercial fields and
one intentionally withheld installation-key field. The unresolved fields
require the relevant Software Order E-mail or attributed customer answers;
they are not represented as automatically collected or validated.

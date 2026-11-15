# Current v17 validation — 2026-11-06

Added the mapped **Rev. 940_26w38** to both SAS-version references and removed
one extra space after the customer in the preparation paragraph only.

**45 focused tests passed in 17.45 seconds**, covering Engagement Summary,
Software Order and targeted formatting. Revision checks exercise real synthetic
order/registry parsing, exact field provenance, matching installed order and
maintenance, rejection of unrelated orders/invalid or conflicting revisions,
incomplete multi-order coverage, missing-only highlighting, and the existing
POSIX AWK export without the Installation Key. Earlier participant/date and
standard-template tests also pass.

Both actual order.xml sources retain their recorded hashes. They were re-parsed
and consolidated with existing evidence to expose the previously absent
`order.ship_event` fact. Pre-production order 9D4N6S and Production order 9D4N6R
match their respective installed registries and M9 maintenance. Source field:
`/order/@ship_event`, line 2. This maps the media revision; it does not infer a
runtime build date from the template or claim hotfix verification.

Final DOCX comparison against v16 verifies exactly three text changes:
deployment-summary revision, preparation spacing, and scope revision. All
other content in the reviewed region, all XML outside it, and every other ZIP
member remain unchanged. November 2026 and its yellow highlight are retained.
PDF counts remain 37 / 38, with identical dimensions and changes only on physical
page 7. Diagnostics: `diagnostics/operations/sas94-page08-v17-20261106/`.

No collector code change or live SAS test was required: the existing 5.2.9
collector already exports the order revision and supporting identifiers.

---

# Current v16 validation — 2026-11-06

The report owner requested the Document History date and designated section
3.3 as standard prose. This supersedes the v15 manual date/activity policy below.

**64 tests passed in 24.88 seconds**: engagement, Document History, evidence
pipeline, Software Order and targeted formatting. Checks cover date equality
with current-version Document History, yellow verification, exact standard
substitution, contact pairing/conflicts, legacy observation retention without
overriding standard prose, full/targeted generation and the shortened actual
interactive `/bin/sh` dialogue without Python in the child PATH.

Both final Lloyds DOCX files were independently compared against v15. Every
byte outside the reviewed Word XML range and every other ZIP member matches.
All five standard paragraphs were compared directly with the original supplied
Word: only customer, environment and the complete SAS version value differ.
Original spacing, punctuation, phrasing, hyperlink and formatting remain.
The date is November 2026, from each base report's Document History, and yellow.
Only the four participant name/role fields remain unresolved on this section.

Pre-production remains 37 pages; Production remains 38 pages, with unchanged
page dimensions. Section 3.3 fits on physical page 7. Its longer restored text
moves the beginning of 3.3.1 to page 8. PDF text changes are therefore on pages
7 and 8; licence data/content is unchanged. The reviewed preview contains
physical page 7. The original/controlled template files were not modified.

Collector 5.2.9 was packaged, extracted, compared against every source payload,
checked with `/bin/sh -n`, and executed offline using a PATH without Python,
jq or xmlstarlet. Its package imports successfully and preserves participant
answers. No SAS/Metadata query changes or live SAS test were involved.
Diagnostic records: `diagnostics/operations/sas94-page08-v16-20261106/`.

---

# Engagement Summary validation — 2026-11-06

Current deliveries: `preproducao-v15-page08` and `producao-v15-page08` under
`cases/sas94/LLoydsLex/reports/`. Both use the approved v14 Software Order reports
as their base. No source input or template was modified.

## Automated checks

An initial regression run completed **96 tests in 74.57 seconds**, covering
Engagement Summary, Document History, Software Order, cover, evidence pipeline,
collection/report integration and the interactive Shell entry point. After
the final formatting and language-only corrections, **45 focused tests passed
in 20.41 seconds**:

```sh
.venv/bin/python -m pytest -q \
  tests/test_sas94_engagement.py \
  tests/test_sas94_document_history.py \
  tests/test_sas94_software_order.py \
  tests/test_targeted_formatting.py
```

These tests cover no inferred engagement dates/participants, release
normalization and conflicting releases, exclusion of plan/licence substitutes,
multiple personnel with paired roles/provenance, missing roles, conflicting
environment declarations, targeted byte preservation, original formatting,
full generation, and actual POSIX-Shell prompting/answer collection with no
Python in the child PATH. The Word formatting audit now uses the document's
`w` namespace for empty inherited run properties, preventing a false mismatch
when highlighting an otherwise unformatted date run.

## Real supplied-report checks

Both Lloyds reports use their own `DeploymentRegistry.txt` / `registry.xml` and
customer/environment declarations. Each page-8 mapping has ten field rules:
two derived/provided records (customer and installed-release/environment
summary) and eight unresolved records. No engagement dates, attendees, roles
or activities were manufactured. Missing values are English and yellow.
Paulo Morgado remains the document author/reviewer on the previously approved
page, without assuming participation in the engagement.

The actual final DOCX files were independently compared against v14: all bytes
before and after the reviewed XML region match, and all other ZIP members
match. Earlier approved pages and the visible Installation Key remain intact.
The licence tables and subsequent report content are unchanged. Two existing
Portuguese texts visible at the bottom of the current rendered page were
translated only, with before/after text recorded in the mapping.

LibreOffice rendering used the previously configured metric-compatible fonts.
Pre-production remains **37 pages** and Production **38 pages**, with unchanged
page dimensions and text differences only on physical page **7**. The reviewed
content corresponds to original template page **8**. PDF text comparison is
separate from the DOCX byte/formatting checks. Page previews were rendered for
visual review; Microsoft Word with the original fonts remains the final human
layout acceptance environment.

Full diagnostic renders and check files are under
`diagnostics/operations/sas94-page08-v15-20261106/`. Delivery mappings, previews,
validation records and checksums are beside each final DOCX.

## Portable package

`dist/SAS94_Collector_v5.2.8.tar.gz` contains twelve files, including the Shell,
AWK and SAS resources, catalogue, quickstart and SHA-256 manifest. The archive
was extracted and every payload compared with its source; `/bin/sh -n` passed.
The extracted script executed in offline mode with a PATH without Python,
jq or xmlstarlet, generated an importable evidence package, and retained
engagement dates and participant declarations. The result is recorded in
`package-check/Release_Validation.json` in the diagnostics directory above.

This is not the full repository test suite or a live SAS/Metadata test. The
changed collection functionality is operator input and packaging; no new SAS
queries or operating-system probes were introduced. Actual engagement content
still needs confirmation from the project team.

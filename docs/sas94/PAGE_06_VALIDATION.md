# Document History — original template page 6 validation

## Reviewed By matches Document Author — v10, 2026-11-06

The user requested that Reviewed By use the author's name. The resolver now
maps `document.reviewers[].name` directly to `document.author`, retaining the
same source attribution and missing/conflicting state. Both Lloyds reports
show Paulo Morgado in both fields. No second collector question is needed.

Twenty-five focused Document History and pipeline tests passed. The actual v10
documents differ from v9 only in the Reviewers table; every document.xml byte
outside T03 and every other ZIP member were identical. PDF text changed only on
generated page 5; page counts and dimensions stayed unchanged. Dates remain
yellow and the reviewer name is populated without yellow highlighting. Final
delivery manifests and reviewer-to-author provenance equality were verified.

## Author and final name correction — v9

The user explicitly supplied **Paulo Morgado** as author for the Lloyds reports
and specified `SAS® 9.4 CustomerName - Environment - Post-Engagement Implementation Report v1.00`.
The v9 deliveries use that exact naming pattern in Document Name and the .docx
filename. The generic generator rule was corrected; the author remains a
case-specific attributed answer, not a hard-coded collector value.

Seven focused Document History tests passed. The archived collector 5.2.6 was
extracted, its hashes checked, and its actual interactive dialogue executed
under the existing test harness without Python in the child PATH. It asked for
Document author and imported the operator's answer with manual provenance.
No collector code change was needed for the already implemented question.

Both actual v9 documents were compared with v8: only Document Details changed.
All document.xml bytes outside T02 and all other ZIP members matched exactly.
The rendered PDFs changed only on generated page 5 (template page 6), with the
same counts and page sizes. The author is no longer yellow; the three November
2026 defaults stay yellow. Final delivery manifests were verified after adding
previews and mappings. These checks do not represent live SAS validation.

## Current defaults revision — collector 5.2.6

The user subsequently requested the dynamic report name, an author question in
the collector, extraction-month dates highlighted yellow, version 1.00 and two
standard distribution rows. These requirements supersede the earlier
missing-only defaults recorded below.

Current deliveries are `preproducao-v8-document-history` and
`producao-v8-document-history`. Their filename stems exactly match Document
Name: `SAS® 9.4 (Lloyds Banking Group) (Environment) Post-Engagement Implementation Report`.
The environments are Pre-production and Production. Both use November 2026 from
the explicit user-requested 2026-11-05 override. All three date cells are yellow;
all three version cells show 1.00. The distribution rows are SAS Project Team
and Lloyds Banking Group Project Team. Author and reviewer name remain yellow.

**80 focused regression tests passed in 77.83 seconds**, including the actual
interactive Shell dialogue, no-Python collection, author/date import, full and
targeted Word generation, named reports, two distribution rows and date highlights.
After retaining the package extraction timestamp and refining conflict/default
classification, **10 focused tests passed in 4.37 seconds**.

The extracted 5.2.6 archive was checked against its internal SHA-256 manifest and
executed with `/bin/sh` and a PATH without Python or optional tools. It collected
an explicitly supplied author and extraction date into an importable package.
The resulting date remained marked pending visual review. This was an offline
collection test, not a live SAS/Metadata validation.

Both actual v8 DOCX files passed name/filename equality, version/date/distribution
checks and byte comparison outside T02–T04 against v7. Their rendered PDFs
changed only on physical page 5 (original template page 6); page counts and
dimensions stayed unchanged. The pre-production page was visually inspected.
The original template, approved cover and master DOCX formatting resources were
preserved. Final manifests verify after adding previews and portable date answers.

## Previous section-identification correction

Scope correction, 2026-11-05: the prior revision incorrectly used the generated
PDF page number and addressed Software Order Information. The original template
reference places Document History on page 6 and Software Order on page 7.
The earlier work and outputs remain preserved; its validation record is now
`SOFTWARE_ORDER_VALIDATION.md` and does not validate Document History.

The corrected delivery uses the approved v5 cover revision as its base and
changes only T02 Document Details, T03 Reviewers and T04 Distribution. The
original supplied template has not been changed. Seven missing fields remain
yellow and the status is Draft — for review. No author, reviewer, recipient,
review date or distribution event was invented.

**55 focused tests passed in 10.56 seconds**, covering:

```sh
.venv/bin/python -m pytest -q \
  tests/test_sas94_document_history.py \
  tests/test_sas94_software_order.py \
  tests/test_sas94_cover.py \
  tests/test_sas94_pipeline.py \
  tests/test_sas94_collection_report.py
```

This includes manual attribution, missing document-control records, distinct
template-page identities, English output, yellow highlighting and byte
preservation outside the three history tables. It is not the full repository
suite and does not test a live SAS installation.

Both actual corrected Lloyds reports were rendered independently. Document
History remains at **generated page 5**, corresponding to **template page 6**.
PDF text changed only on generated page 5. Counts stayed 37 pages in
pre-production and 38 in production; page dimensions stayed unchanged.
The pre-production section preview was inspected visually. The master DOCX
was not resaved by the renderer, and there was no attempt to change global
pagination. The existing compatible-font configuration was reused.

For both actual DOCX files, every ZIP member other than document.xml and every
byte outside T02–T04 matched the approved base. Final delivery manifests were
regenerated after adding the PDFs and successfully verified through the existing
collection importer. Per-delivery `Document_History_Review.json` records the
template/generated page distinction, hashes and checks.

Corrected deliveries:

```text
cases/sas94/LLoydsLex/reports/preproducao-v7-document-history/
cases/sas94/LLoydsLex/reports/producao-v7-document-history/
```

Use `Document_History.pdf` for the section preview, `SAS94_Installation_Report.docx`
for the report and `Page_06_Mapping.md/json` for sources and remaining questions.
Document-control answers are collected at report preparation, not inferred by
the SAS server collector.

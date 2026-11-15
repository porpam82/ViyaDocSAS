# Session recovery — Lloyds Pre-production v72

Recovered on 2026-11-13 from
`/mnt/Lab/ViyaDocSAS/codex-session-01a17e0e-3c91-7842-b78f-2b306561e790.md`.
The transcript contains the SAS94 implementation, collector evolution and
page-by-page Lloyds review. Its last substantive request was the complete Word
technical/formatting review after v71, followed by requests to continue.

## Recovered delivery

The v72 Word and PDF already existed when this session resumed:

`/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/reports/preproducao-v72-word-reviewed/`

Both use the basename
`SAS® 9.4 Lloyds Banking Group - Pre-production - Post-Engagement Implementation Report v1.00`.
The folder revision v72 and the document's commercial version v1.00 are distinct.

| Artifact | SHA-256 |
|---|---|
| v72 Word | `7a9ecb3ba06f2bc9037415316a42bc4f5e49038522539cbfb49a4a43775044c3` |
| v72 PDF | `ece1ab60e1f8a997bc35f0dc865c9dd614039edbe852d67d83fa06e60b63e3a7` |
| Preserved v71 Word | `3a8a3c0818b1e27d51ea231725dce7a46bfecde431a2ba43b3f7f9444367637b` |

The recovery did not regenerate these documents. Their hashes match the previous
session's source and pagination evidence. The old HANDOVER still identified v71;
its complete contents were backed up before the new recovery entry was added.

## Work already implemented in v72

- Repaired five invalid run-property sequences and the invalid settings-property
  sequence identified by the Open XML validator. Balanced the unmatched section
  bookmark and removed an unrelated orphan bookmark end.
- Disabled automatic field updates on opening while retaining the TOC, PAGEREF,
  PAGE and NUMPAGES fields, internal links and 13 external hyperlinks.
- Normalized TOC levels, leaders, indents and spacing. The TOC occupies page 3;
  all 42 references match the recorded final pagination. The PDF has 42 pages.
- Kept version/date on the cover, normalized heading/body formatting, constrained
  wide tables and repeated table headers. The document retains 31 tables.
- Removed temporary highlights from the literal `Data` and `Data/valib` paths;
  no absolute base was invented.
- Reused `trnvapprd.onprem.cloud.test.group` for the LASR monitor under the user's
  explicit instruction, matching the existing root-node value and three SASIOLA
  library connections. The monitor URL and live service were not independently
  verified.
- Corrected the cover version from v1.04 to v1.00 using Document History.
- Kept the architecture image proportions, moved it into document flow and
  replaced its stale status caption with a reference to section 4.1.10. The
  previous session's `ready.json` records this image change and its hashes.

The two library paths are exactly `Data` and `Data/valib`; these remain relative.
Only the cover version and LASR monitor differ in the ordered non-TOC paragraph
text compared with v71. Image-caption, metadata and formatting changes are
recorded separately and must not be described as byte-identical preservation.

## Verification and limits

On recovery, ZIP CRC/XML parsing, bookmarks, field balance, source hashes, all
42 TOC label/page caches and PDF page count were checked. Open XML Microsoft365
schema validation was rerun with zero errors. The focused Word-review/TOC tests
were rerun: **18 passed**. There are no non-hyperlink external relationships.
The PDF has no page with fewer than 250 extracted characters; the saved overview
images for pages 28–42 were also inspected. The transcript records inspection of
the first three overview images, covering pages 1–27.

Microsoft Word desktop was not available for an opening test. The repaired
structural faults and disabled open-time update address concrete warning
suspects; zero schema errors does not prove that Word displays no warning.
Pagination was measured using LibreOffice and can differ in Microsoft Word.
No new complete technical audit of installation sources or live SAS test was
performed during recovery.

## Remaining state

There are seven `To be confirmed` occurrences: commercial Site Number,
Contracts Site Number (repeated in another table), and the names/roles of
customer and SAS participants. Do not replace commercial identifiers with
technical-support site 70224307 or infer participants from the document author.

There are 15 highlighted runs: those seven missing values, four November 2026
dates, the SAS Authentication default and three Xmx/Xms entries. Preserve the
intentional highlights until further user instruction. Section 5.1 has no yellow.
The relative library paths still lack an independently established absolute base.

The original pending work was the final delivery/review record and confirmation
of behavior in Microsoft Word. The recovered Word/PDF can now be reviewed at the
paths above. Final user acceptance and a desktop opening test are not recorded.

## Code, collector and project boundaries

- `app/platforms/sas94/word_review.py`: explicit document review and pagination
  helpers; this is existing code recovered from the prior session.
- `app/platforms/sas94/toc.py`: TOC label/page finalizer.
- `scripts/render_sas94_pagination.py`: workstation-only read-only PDF export.
- `collectors/sas94/collect_sas94.sh`: portable client collector, no Python
  requirement. Current package: `dist/SAS94_Collector_v5.2.36.tar.gz`.
- The latest Production folder found is `producao-v39-application-log-directories`;
  the subsequent Pre-production review must not be treated as applied to it.
- Viya 4 remains supported; its preserved comparison delivery is v23. Do not
  propagate SAS94 formatting changes into Viya.

Retain English report text, the controlled template and all generic content.
Installation values must come from evidence or attributed user instructions,
never the filled reference Word. Preserve earlier case-specific approvals,
cross-source exceptions and chapter/source mappings with their original scope.
The original inputs, previous deliveries and collector archives remain available.
Git has no committed HEAD and contains pre-existing staged/untracked work; do not
reset, clean or commit it as a recovery operation. No service restart is needed.

Previous review evidence:
`diagnostics/operations/sas94-word-repair-v72-20261113/`.
Recovery evidence and HANDOVER backup:
`diagnostics/operations/session-recovery-20261113T170011Z/`.

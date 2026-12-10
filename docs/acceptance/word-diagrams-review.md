# Synthetic preview Word and diagram review — 2026-12-10

This review uses only the four local preview installations and their synthetic
collections. It is not production approval or certification that the example
questionnaires are complete. The initial `sas` account was not used or changed
by the seeder or this review; the seed result confirms zero sessions and the
mandatory first password change remains set.

## Executed checks and visual evidence

The offline seeder used the ordinary database/CAS and publication engine to
create four installations and eight immutable Word versions. After the narrowly
authorized cover-label correction, the coordinator published a ninth report:
Viya version 3. The eight prior Word files and all twelve collections remain
unchanged, as recorded in `preview-current-result.json`. It verified the
original collection hashes, preserved version 1 while publishing version 2,
checked confidentiality on every Word, and checked the original-source machine
identity gate and architecture host count on every SAS 9.4 version. The exported
version-2 DOCX hashes match that seed result. Independent review conversion with
LibreOffice did not change any master DOCX.

| Preview | Hosts | Versions seeded | PDF review pages | Architecture pages inspected |
|---|---:|---:|---:|---|
| Viya 4 | Three synthetic Kubernetes workers | 2 | 25 | Cover 1, document information 7, cluster details 10; no new architecture diagram claimed |
| SAS 9.4 Single Machine | 1 | 2 | 24 | Overview 10; final host 11 |
| SAS 9.4 Multi-Tier | 3 | 2 | 35 | Overview 11; final host 14 |
| SAS 9.4 Grid | 7 | 2 | 55 | Overview 12; final shared host 19 |

SAS overview and host panels show the complete host identities without clipping
in the inspected pages. The Grid has Metadata, Compute/Object Spawner, Grid
Control, two independently identified Grid Nodes, Midtier, and separately
identified shared infrastructure/storage. Roles are labelled as operator
declarations; no network relationships are invented. Final embedded PNG hashes
and architecture validation were rechecked. Missing fields remain visible and
the provisional `20GB` depot answer remains yellow in all three SAS reports.

The Grid Compute RAM conflict has two original, independently hashed captures:
128 GiB and 96 GiB. The generated Word correctly leaves that host's RAM as
`To be confirmed`, highlighted yellow (Grid PDF page 26), without choosing a
winner. Other hosts retain their separate 128 GiB observations. The browser's
ability to show both alternatives is a separate acceptance check; it must not
be inferred from this Word behavior.

Evidence is under `diagnostics/acceptance/word-review/`:

- `REVIEW.json` and `visual-selection.json` record the exported hashes, validation
  and actual page selections. PDF resource image lists are not treated as proof
  that every listed image is drawn on every page.
- `diagram-overview-contact-sheet.png`, `diagram-last-host-contact-sheet.png`,
  `document-detail-contact-sheet.png` and `viya-cluster-contact-sheet.png` were
  visually inspected.
- `open-issues-and-conflict-contact-sheet.png` shows the three limitations below
  and the correctly unresolved Grid RAM row.
- `<slug>/report.pdf`, selected page PNGs and extracted page text remain available.
  These PDFs are review copies; published DOCX bytes were not rewritten.

## Findings and acceptance state

**Generation, confidentiality, immutable-history preservation and the inspected
SAS diagram placement passed. Full final-document acceptance is not claimed.**

1. **Viya review status — resolved for newly generated documents.** The
   original preview Word cover says `Status: Final` despite 31 unresolved fields.
   This is an inherited literal label, present in both textbox representations
   of the unchanged source template at baseline `340c6c5`. Baseline and current
   template SHA-256 both equal
   `7f69c0335297965d5db119bed856bcd96f5758700a02f58aa3c76511ee8c14e5`.
   See `template-status-evidence.json`, `viya4-demo/report.pdf` page 1 and
   `viya4-demo/cover-page-1.png`. A narrow authorized renderer correction now
   changes only new generated covers to `Status: For review`; template binaries
   and historical reports remain untouched. The focused regression passed 38
   tests and the independent cover review passed four tests. A rebuilt-image
   version-3 Word was then generated in the corrected preview image and visually
   checked in a separate PDF. Both OOXML cover representations and PDF page 1
   now say `Status: For review`, with the label legible and unclipped. Evidence:
   `word-review/viya4-demo-v3/review.json`, `report-v3.pdf` and `cover-page-1.png`.
   DOCX SHA-256 is
   `0ecbe397ce31346a9844e7e9b1b59ea08443c39bef814e05fe8ccc9938ba9b54`.
   The original preview version-2 file and before-correction screenshots remain
   untouched; their old `Final` label is historical, not approval. The new
   neutral label does not imply that the 31 unresolved fields are complete.
2. **SAS 9.4 cover pagination — open inherited rendering limitation.** The
   retained cover spacing moves the date alone onto the following page in
   LibreOffice. Concrete example: `sas94-single/report.pdf` page 2 and
   `sas94-single/cover-date-page-2.png`. The preview does not claim identical
   pagination across LibreOffice and Microsoft Word.
3. **SAS 9.4 TOC/page-field refresh — open output limitation.** TOC page caches
   display `?` in the review PDF, for example Single Machine pages 4–5
   (`sas94-single/toc-page-4.png`). The master sets field update on opening;
   Microsoft Word field refresh and final pagination review remain necessary
   before document delivery. The synthetic preview does not certify these caches.

The records intentionally contain missing information: Viya 31, Single Machine
124, Multi-Tier 190 and Grid 334 editable record statuses require completion or
review. These are field-state counts, not the report engine's unresolved count,
which uses its own required-field rules. No successful generation is described
as completed installation documentation.

## Directed generation after the native conflict correction

One additional seven-host Grid Word was generated from the same synthetic
collections inside corrected image
`sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`.
This was a separate direct-engine specimen, with networking disabled, a
read-only container root and runtime UID 10001. Neither main nor QA volumes or
credentials were supplied, and no database was created. It did not append a
report to, or otherwise modify, the nine-version preview history.

The check passed on 2026-12-10 at 14:10:10 UTC in 18.642 seconds. It checked the
whole new DOCX confidentiality policy, final original-source identity for all
seven hosts, two Grid Nodes, all eight PNG/SVG architecture panels, and the
absence of invented network relationships. The corrected native coverage and
web field projection retain both RAM candidates (128 GiB and 96 GiB), their
source paths, hashes, line numbers and fact IDs; neither is selected. The Word
RAM cell remains `To be confirmed` with yellow highlighting. Original collection
hashes and the runtime source manifest remained unchanged.

Evidence: `diagnostics/acceptance/corrected-grid-generation/result.json`,
`artifact-manifest.json` and `output/report.docx`; all 41 artifact hashes were
rechecked. The new specimen's SHA-256 is
`6ccbf5f33a4eb1d34d9d62596b32862f13a5e1ac177d467421b679e00c817ffa`.
This closes the actual new SAS report-generation check after the narrow conflict
serialization change; the documented Word pagination/TOC limitations still apply.

# DOCX integrity regression and acceptance

## Permanent SAS 9.4 core timestamp rule · 16 December 2026

Write one `dcterms:created` and one `dcterms:modified` in
`docProps/core.xml`. Keep the original `xsi:type="dcterms:W3CDTF"`.
Convert each timezone-aware instant to UTC, drop fractions without rounding
and emit exactly `YYYY-MM-DDTHH:MM:SSZ`. No numeric UTC offset, assumed
local time or invented date. This is a desktop Word compatibility constraint
on the generated package. Keep evidence, provenance, cover, engagement and
history dates under their existing rules.

`report.Resolver.__init__` records the generation instant. The previous
`report.generate_report` copied its full ISO string, including fractional
seconds and a numeric offset, directly into both core properties.
`word_integrity.core_timestamp` now formats those properties before the
normal XML serialisation. The optional `word_review.review` path preserves
the original creation instant and uses the current edit instant for
modification. Confidentiality projection, pagination and staged ZIP writing
must preserve both properties. The SAS 9.4 final package gate in
`document_validation._check_package` checks both values on the staged bytes
after measurement. Missing, duplicated, invalid or noncanonical timestamps
in the part block publication with `DOCX_CORE_TIMESTAMP_INVALID`.
Keep the existing required-part check and all other integrity gates.

Controls A through D triggered recovery in desktop Word. E changed only
the two timestamp strings relative to A, retaining the same UTC second.
All other 22 parts matched. The owner reported a field-update prompt on E
with no unreadable-content warning. This isolates timestamp representation
as the relevant difference. Fraction and offset notation changed together.
Neither was tested in isolation.

The field prompt is a separate observation. A and E retain 79 dirty
template fields. Generated reports keep the dynamic TOC and page fields,
clear dirty flags and leave updateFields false. Do not remove links or
suppress security prompts. The owner opened the original generated V10 in
native Microsoft Word without an unreadable-content warning, recovery,
field-update confirmation, manual repair or resaving. The owner accepted
the timestamp correction. The opening defect is resolved for V10.

### Mandatory checks on final bytes

* Web generation, regeneration and CLI publication use
  `processing.generate` and `report.generate_report`. Validate the saved
  package after all template, image, table, bookmark, TOC and page-cache
  work. The CLI delivery manifest must match the validated report digest.
* SAS 9.4 targeted revisions, optional review and review pagination use
  `word_integrity.write_docx`. Require the core timestamp check on the
  actual final ZIP in `staged_docx` before making it visible. Use the same
  `valid_core_timestamps` check as full generation. Never write raw
  `datetime.isoformat()` values to these properties.
* The worker checks integrity and confidentiality. Publication and crash
  recovery require the file SHA-256 to agree with the generator's successful
  document validation and the manifest. Recheck timestamps during recovery
  and download. Serve the verified byte snapshot. Reject missing validation
  data, changed files and invalid packages without logging customer values.
  Preserve previous versions. A failed gate must never publish a new version.
* Keep the synthetic regressions in `S94-DOCX-INTEGRITY-P0` mandatory for
  pushes and pull requests. They cover offsets, microseconds, malformed
  properties, late corruption, field state, bookmarks, page caches, paragraph
  IDs, confidentiality, web regeneration, recovery and download. The SDK
  gate includes paginated and separately reviewed packages. Preserve all
  existing template and integrity checks when changing infrastructure.

## Word paragraph versions · 16 December 2026

MS-DOCX §2.6.2.4 requires a local `w14:paraId` on any element with a
`w14:textId`. Both values must be positive and below 0x80000000.
Paragraphs and table rows may omit both. Multiple paragraphs can share
a text version. The Office 2010 and Microsoft 365 SDK runs accepted a
package with two orphan versions.

The controlled Order Date row contains valid pairs. When copying it for
Order Description, `software_order.prepare_order_table` formerly dropped
just the paragraph identifiers. Both resulting paragraphs were already
invalid before TOC or pagination processing. The constructor now clears
both attributes on the new row and its descendants. The SAS 9.4 identifier
check rejects broken pairs before reassignment and the final document
gate blocks publication if the error recurs. See
`test_sas94_word_integrity.py` and `test_sas94_document_validation.py`.
Native Word still requested recovery on V8 after both paragraph pairs were
corrected. Retain this regression protection. It did not clear the warning.

## Historical V8 investigation and Control A

V7 and V8 both triggered the unreadable-content dialog.
At the initial review no repair log or recovered package was available. Native opening of the raw template remains unverified.
Its known settings-order error is absent from both generated documents.

The shared report.generate_report path verifies the template digest, loads
parts, clones paragraphs, tables and rows, fills runs, headers and footers,
replaces cover artwork and embeds the architecture. It remaps bookmarks,
updates the live TOC and hyperlinks, validates identifiers and canonicalises
properties. Confidentiality screening and measured page caches precede
staged_docx packaging, checks on the final bytes and atomic publication.
The server writes the XML parts directly. Writer measures without resaving.

Inspection covered namespace and compatibility declarations, IDs, table
grids, merges, nesting, drawings and VML, media, styles, numbering, links,
section properties, fields and relationships. Repeated picture-local IDs
were inherited from the template. Global drawing IDs are distinct. A retained
unused image relationship is valid. No further causal defect was established.
Preserve the dynamic fields and both existing structural fixes.

Control A substitutes the original controlled word/document.xml bytes into
the failing V8 package. Every other part is byte-identical to V8, including
settings, images and relationships. Original template field flags are present.
The owner recovered A, refreshed its whole TOC and saved a copy which
reopened successfully. Direct comparison found matching table contents
and paragraph text changes only in the refreshed TOC. Updated anchors,
field flags, metadata and unused-part cleanup cannot individually establish
a repair. The independent single-change controls above provide stronger
evidence than the combined recovery, TOC update and save.

## Earlier settings-order investigation

The December 2026 investigation reproduced a Microsoft Open XML SDK 3.5.1
schema failure in `word/settings.xml`: `w:updateFields` followed properties
that must come after it. Both the unchanged controlled SAS 9.4 template and
the preserved original failing report produced
`Sch_UnexpectedElementContentExpectingComplex` under Office 2010 and Microsoft
365 validation. Private input hashes and detailed SDK output remain with the
restricted acceptance artifacts; they are not fixtures committed to the project.

The earlier correction documented in
[SESSION_RECOVERY_2026-11-13.md](SESSION_RECOVERY_2026-11-13.md) was in
`word_review.structural_repair`, a separately invoked utility. Normal SAS 9.4
generation fixed placement only when `updateFields` was absent, leaving an
inherited incorrectly placed element unchanged. Viya generation appended this
element at the end. The prior property-order check covered document/header/footer
formatting and omitted settings. Opening the ZIP or parsing XML did not detect
this schema violation.

Both generators now construct `updateFields` in its full schema position through
`app.documents.integrity.set_update_fields`. SAS 9.4 generation explicitly
sets the value to false and removes dirty flags. Preserve editable fields,
internal navigation and normal Word security. The historical settings-order
defect does not establish a cause for the V7 opening prompt. The approved template binary is unchanged.
Unrelated invalid settings are rejected rather than silently reordered.

The shared runtime integrity gate checks package paths, required parts, XML safety,
content types, relationship targets and references, settings ordering and singleton
properties, and body section ordering. It never repairs a serialized document.
All generators and targeted Word revision writers use it. SAS 9.4's existing
content, evidence, confidentiality and identity checks continue to run. Temporary
files remain private until validation finishes; publication is atomic. Interrupted
or rejected generation cannot replace an existing valid DOCX.

The focused tests are `tests/test_docx_integrity_gate.py`. They reproduce the
existing-element failure, protect both platform generators and template hashes,
check malformed packages, and exercise concurrency and interrupted publication.
The existing specification regression suite remains mandatory.

The additional CI gate builds `scripts/openxml/Validator.csproj` and runs
`scripts/openxml_regression.py`. It requires zero SDK errors for untouched
synthetic SAS 9.4 and Viya reports under Office 2010 and Microsoft 365, including
empty/large inventories, long paths, Unicode, repeated generation, multi-host
architecture images, template tables, headers/footers, sections and TOC fields.
No errors are suppressed. .NET is a development/CI dependency only.

### Service row flags: schema-aware regression

Standards-aware validation of the new service-pagination constructor found a
separate structural defect before acceptance: `w:cantSplit` and `w:tblHeader`
use `CT_OnOffOnly`. Their optional `w:val` permits `on` and `off`; the generic
boolean spellings `1`, `0`, `true` and `false` are invalid for these elements.
The Microsoft SDK rejected the untouched generated fixtures even though their
ZIP and XML syntax were valid. This was introduced by the row-property
construction stage, not by downloads or by the earlier `updateFields` defect.

The constructor now emits enabled flags with `w:val` omitted, using the schema
default. It constructs them directly in row-property order rather than repairing
serialized files. The shared runtime gate independently rejects unsupported
explicit values with `DOCX_ROW_FLAG_VALUE_INVALID`, reporting only the affected
part, element and attribute. `test_docx_row_flag_integrity.py` covers both flags,
valid omitted/on/off forms, invalid boolean/enumeration spellings, unchanged input
bytes and blocked publication. These mandatory tests complement actual SAS 9.4
and Viya SDK validation; no SDK error is suppressed and native Word acceptance
remains separate.

The same invalid numeric flag construction was also present in Viya's populated
product table, whose validator expected the same incorrect `1` spelling. Earlier
synthetic Viya SDK fixtures had no populated product catalogue, so they did not
execute that construction path. The product-table constructor and validator now
use the schema-valid forms. A populated Viya catalogue fixture and its untouched
generated DOCX are included in the shared regression and SDK corpus. All supplied
licence products remain included; avoiding the populated path or truncating the
catalogue cannot satisfy this integrity requirement.

That populated Viya path also constructed `CT_TblBorders` and `CT_TblCellMar`
children in `top,bottom,left,right` order. Microsoft SDK validation rejects
the misplaced left element. The constructor now follows `top,left,bottom,right`,
followed by `insideH,insideV` for borders. The populated-catalogue regression
checks the emitted order as well as the flags. This is a targeted construction
correction, not a runtime dependency on a complete external schema validator.
The lightweight gate also checks the pinned SDK particles for `tblBorders` and
`tblCellMar`: invalid ordering or duplicate known children produces
`DOCX_TABLE_PROPERTY_ORDER_INVALID` and blocks publication without changing the
package. `test_docx_table_property_integrity.py` covers the reproduced failures
and valid particle order. Unrecognized extension namespaces and markup
compatibility content remain subject to the comprehensive SDK gate; this narrow
runtime check does not claim to validate every possible Open XML extension or
suppress any SDK error.

Official references:

- [Microsoft: validate a Word processing document](https://learn.microsoft.com/en-us/office/open-xml/word/how-to-validate-a-word-processing-document)
- [Microsoft: OpenXmlValidator](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.validation.openxmlvalidator)
- [Microsoft SDK settings schema, pinned source](https://github.com/dotnet/Open-XML-SDK/blob/3139fdfd27414548a41555f7848d5728f6e71a42/data/schemas/schemas_openxmlformats_org_wordprocessingml_2006_main.json)

LibreOffice rendering and Microsoft Open XML SDK validation alone cannot
establish native Microsoft Word compatibility. Preserve the accepted V10
opening behaviour and record desktop results separately for future changes.

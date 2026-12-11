# Automatic SAS 9.4 document validation

The [approved reporting rules and 11 December 2026 amendment](REPORT_RULES.md)
are enforced by `app.platforms.sas94.document_validation.validate_document`.
`generate_report` invokes this gate on the final DOCX bytes before returning a
successful generation. Both CLI and web use that generator. The gate never
changes a technical value, infers an answer, edits a document or calls an AI
service.

## Publication result

The existing `validation.status = passed` interface remains compatible. Its
`document_validation` audit adds a separate `publication_status`:

| Status | Meaning | Download |
|---|---|---|
| `valid_draft` | Structurally valid and confidential; source-backed identity review, legitimate missing information or deliberate review highlights remain | Allowed |
| `valid_final` | The same checks pass, identity approval is bound to the exact bytes, and no mandatory missing/review fields remain in the supplied field contract | Allowed |
| `blocked` | At least one critical document rule failed | No successful publication |

Optional omitted inventory rows do not create fake mandatory fields. Their
exclusions remain in each section's mapping; empty optional sections remain in
coverage without a claim that their locations were recovered. Source completeness,
document validity and operational SAS validation are different claims.

Failures raise `DocumentValidationError`, a `ValueError` with `codes`, `findings`
and `report`. Findings contain bounded rule codes and numeric document coordinates,
not confidential cell values, source paths or raw parser exceptions. The web can
display these codes while retaining the unsuccessful attempt privately.

## Executable checks

| Rule family | What is checked in the final DOCX | Regression controls |
|---|---|---|
| `DOCX_*` | ZIP/CRC, required parts, safe XML, internal relationships, balanced bookmarks/fields, unique paragraph IDs and schema property order | Broken ZIP and relationships; generated-package integrity |
| `TEMPLATE_RESOURCE_CHANGED` | Exact controlled styles, numbering, theme and immutable artwork | Existing template/preservation suites and gate |
| `MANDATORY_CHAPTER_*` | Original required chapter labels and ordering | Deleted and moved chapter headings |
| `MANDATORY_TECHNICAL_TABLE_MISSING` | Installation-folder, configuration, repository and logging structures for each report host | Deleted technical table |
| `TECHNICAL_*` | Appropriate section-specific path syntax, columns, row counts, ordering and agreement with final field provenance | Relative repositories, bare log patterns, unresolved directory variables, changed values/owners |
| `DUPLICATE_TECHNICAL_ROW` | Identical meaningful rows within a host table; explicitly evidenced installed variants remain distinct | Duplicated folder, repository and log rows; multi-host/variant tests |
| `DIAGNOSTIC_IN_TECHNICAL_COLUMN` | Appender explanations, runtime verification messages and parser/collection prose cannot replace technical locations | Actual DOCX cell mutations with prohibited descriptions |
| `EVIDENCE_HIGHLIGHT_MISMATCH` | Actual character highlights/shading match evidence and the section's existing review rule | Verified path made yellow; inferred/missing value made plain; yellow cell shading |
| `FIELD_*_MISMATCH` / `FIELD_COORDINATE_MISSING` | All mapped generated paragraphs/cells retain final text and actual OOXML coordinates | Changed technical values and moved/removed content |
| `CONFIDENTIALITY_POLICY_FAILED` | Existing full-package confidentiality projection, including relationships and embedded artifacts | Password, bearer token, private key and embedded binary controls |
| `ARCHITECTURE_ASSOCIATION_FAILED` | Exact embedded architecture image bytes, host bindings, panel dimensions and source mapping | Replacement by a different valid PNG |
| `MACHINE_IDENTITY_*` | Existing original-evidence identity audit remains successful and bound to this exact DOCX | Failed or stale identity audit |

`tests/test_sas94_document_validation.py` deliberately corrupts actual generated
DOCX packages. It therefore proves that incorrect Word output is detected even
when preceding parsing or extraction succeeded. The section contract suites
separately test source selection, optional/mandatory information, deduplication,
variables, multiple hosts and contexts.

## Normal generation and pagination

Normal generation now orders OOXML property containers without changing their
values, styles, geometry or technical text. This previously depended on the
separate Word review utility. Source-format comparison still occurs before this
structural ordering, and immutable template resources remain byte checked.

Word page fields are retained, marked dirty and configured for automatic update
on opening. Cached page numbers are explicitly **not** certified by the gate.
Actual pagination depends on the renderer and installed fonts. A separate PDF
export can validate layout without modifying the generated master DOCX; no
LibreOffice or Microsoft Word runtime is required merely to generate the DOCX.
This is not a claim of Microsoft Word desktop testing.

The gate does not OCR pictures, establish live service health, prove that all
deployment servers were collected, or transform a draft specification into an
approved requirement. Exact architecture image bindings complement the required
visual review of the final Word/PDF.

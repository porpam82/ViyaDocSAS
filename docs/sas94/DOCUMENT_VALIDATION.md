# Automatic SAS 9.4 document validation

The [approved reporting rules and 11 December 2026 amendment](REPORT_RULES.md)
are enforced by `app.platforms.sas94.document_validation.validate_document`.
`generate_report` invokes this gate on the final DOCX bytes before returning a
successful generation. Both CLI and web use that generator. The gate never
changes a technical value, infers an answer, edits a document or calls an AI
service.

The shared non-repairing [DOCX integrity gate](DOCX_INTEGRITY.md) also validates
settings ordering, content types and relationships before atomic publication.
Web jobs retain a typed `document_integrity` failure and safe diagnostics;
regeneration failure preserves previous versions. Recovery revalidates the exact
package even when its manifest hashes match. Downloads check the published size,
SHA-256 and structure and refuse altered or truncated files. Require canonical
UTC seconds for both final core timestamps after pagination and review.
Serve the checked snapshot. Preserve the generator digest through the CLI
manifest and web publication. The owner confirmed native V10 opening
separately. Automated checks cannot establish desktop acceptance.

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
| `COVER_LICENCE_PRODUCTS_MISMATCH` / `COVER_PRODUCT_DUPLICATE` / `COVER_PRODUCT_STRUCTURE_INVALID` / `COVER_PRODUCT_HIGHLIGHT_MISMATCH` | Complete supplied-licence catalogue, source order, unique equivalent names, cover boundaries and source-based highlighting, independently of the emitted field mapping | Omitted, duplicated, summarized, reordered or wrongly classified names; renderer/mapping agreement on an incomplete list; incorrect missing-value highlighting |
| `MANDATORY_TECHNICAL_TABLE_MISSING` | Installation-folder, configuration, repository, logging and service structures for each report host; installation library and URL tables | Deleted technical table |
| `EMPTY_SERVICE_ROW` / `SERVICE_COVERAGE_*` | No wholly blank service rows; coverage evidence bound to the paragraph immediately before each host's service table; visible yellow notice for incomplete membership, independently of individual field certainty | Empty row insertion, deleted/displaced notice, lost highlight and missing provenance; explicit valid draft remains downloadable |
| `TECHNICAL_*` | Appropriate section-specific path syntax, columns, row counts, ordering and agreement with final field provenance | Relative repositories, bare log patterns, unresolved directory variables, changed values/owners |
| `DUPLICATE_TECHNICAL_ROW` | Identical meaningful rows within a host table; explicitly evidenced installed variants remain distinct | Duplicated folder, repository and log rows; multi-host/variant tests |
| `DIAGNOSTIC_IN_TECHNICAL_COLUMN` | Appender explanations, runtime verification messages and parser/collection prose cannot replace technical locations | Actual DOCX cell mutations with prohibited descriptions |
| `SERVICE_INTERNAL_EXPRESSION` / `SERVICE_SCRIPT_LOCATION_INVALID` | Service names, scripts and operands contain appropriate values without shell expressions, parser flow or internal tags | Actual generated service cell mutations |
| `PRODUCT_URL_INVALID` / `PRODUCT_NAME_NOT_CANONICAL` | URLs retain valid configured syntax and known aliases use the shared catalogue | Invalid endpoint and old internal product label mutations |
| `EVIDENCE_HIGHLIGHT_MISMATCH` | Actual character highlights/shading match evidence and the section's existing review rule at the field's exact occurrence | Verified path made yellow; inferred/missing value made plain; yellow cell shading; multiline review highlighting retained while missing fragments are formatted |
| `FIELD_*_MISMATCH` / `FIELD_COORDINATE_MISSING` / `FIELD_RANGE_*` | All mapped generated paragraphs/cells retain final text and actual OOXML coordinates, including the specific occurrence of repeated text; invalid or conflicting ranges are rejected | Changed technical values and moved/removed content; correct text at the wrong occurrence cannot mask a changed field or cause a false failure |
| `CONFIDENTIALITY_POLICY_FAILED` | Existing full-package confidentiality projection, including relationships and embedded artifacts | Password, bearer token, private key and embedded binary controls |
| `ARCHITECTURE_ASSOCIATION_FAILED` | Exact embedded architecture image bytes, host bindings, panel dimensions and source mapping | Replacement by a different valid PNG |
| `MACHINE_IDENTITY_*` | Existing original-evidence identity audit remains successful and bound to this exact DOCX | Failed or stale identity audit |

`tests/test_sas94_document_validation.py` deliberately corrupts actual generated
DOCX packages. It therefore proves that incorrect Word output is detected even
when preceding parsing or extraction succeeded. The section contract suites
separately test source selection, optional/mandatory information, deduplication,
variables, multiple hosts and contexts.

The final-table gate also detects duplicate library/service/URL rows. Configured
relative library paths remain valid configuration; their independent resolution
and field highlighting are tested against source evidence. URL audience and
availability do not override configuration validity. The source contract tests
separately exercise root-origin exclusion and Common/local-vault distinctions;
the gate never guesses these semantics from the spelling of a displayed path.

Repeated text does not make two fields interchangeable. A field's final rendered
occurrence is bound to its own value and evidence state; matching text elsewhere
is not a fallback. Positive and negative regressions cover equal-text occurrences
with different highlight requirements and changed intended values. Separate
multiline Custom Configuration cases check that approved review highlighting
survives missing-value formatting. Neither check relaxes the underlying evidence
rule to accommodate a generated document that failed validation.

Mixed-text fields require bound character ranges; missing or contradictory
bindings fail validation. A legacy whole-cell record remains unambiguous when its
complete text matches exactly. Highlighting retains existing Word tabs and break
attributes, including page and column breaks. Specialized installation fields and
numeric manual support-site values use the same exact-occurrence checks.

The shared generation engine also has deterministic regression checks for its
indexes and section-model reuse. They preserve evidence order and multiplicity,
host/capture boundaries, missing/conflicting values and current manual decisions,
including scoped Resolver copies. Multi-host generation must retain complete
configuration, repository and logging mappings. The lookup-work tests count
global scans instead of imposing a wall-clock benchmark; synthetic execution
does not establish the runtime of a real installation report.

`validate_cover_products(document_root, source_bundle, raise_on_error=True)`
compares the actual cover prefix directly with supplied-licence inventory.
Normal generation always supplies that source bundle to `validate_document`;
the argument remains optional for compatibility with independent callers that
only have a document and its field mapping. The independent cover regressions in
`tests/test_sas94_cover_independent_review.py` prove that a matching renderer and
mapping cannot conceal a shortened source catalogue. Explicit query-session,
registry and planned evidence classes do not become supplied-SID names; legacy
licensed-product rows without an explicit class remain compatible.

Accepted supplied names remain visible without uncertainty highlighting. If
supplied rows contain unvalidated or blank names, the valid draft retains the
known names and one yellow missing-information marker. A manual subset cannot
replace those source gaps or suppress accepted supplied names. This gate checks
source completeness of the cover; it does not assert that licensed products are
installed or running.

## Normal generation and pagination

Normal generation now orders OOXML property containers without changing their
values, styles, geometry or technical text. This previously depended on the
separate Word review utility. Source-format comparison still occurs before this
structural ordering, and immutable template resources remain byte checked.

The complete cover catalogue reuses the controlled product paragraphs with
adaptive one-page spacing. The shared generation path checks the first table
starts on page two. Keep all product names.

The SAS 9.4 generator retains editable fields and clears dirty flags with
automatic updates off. toc.measure_generated_pages checks the unchanged
source hash, records bookmark pages, updates caches and totals, then checks
another read-only measurement. Renderer and font differences can change the
page count. The private key path uses measure-only mode without PDF or field
presentation export. Check the exact native prompt and when it appears before
changing opening behaviour. Schema and Writer checks cannot certify Word.

The gate does not OCR pictures, establish live service health, prove that all
deployment servers were collected, or transform a draft specification into an
approved requirement. Exact architecture image bindings complement the required
visual review of the final Word/PDF.

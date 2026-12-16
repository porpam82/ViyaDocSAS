# SAS 9.4 — page 01 / cover

The cover uses the original Word layout. Installation values come from attributed evidence, never from the example template. The original reference and controlled template are not edited.

The permanent field/collection catalogue is [`page-01-mapping.json`](../../app/platforms/sas94/assets/page-01-mapping.json). Each generation exports `Page_01_Mapping.json` and `Page_01_Mapping.md` beside the document. They record the actual values, exact source file/command and locator/line, hash and its basis where available, source hosts, timestamps, evidence class, status, rendering rule and collector action. Mapping is kept outside the Word layout so it does not change the cover design. Future page reviews should extend this record page by page.

| Cover field | Authoritative input | Collection or generation action |
|---|---|---|
| Environment | `identity.environment` | Operator supplies `--environment`; recognised labels are expanded into English. |
| Deployment | Observed Linux identities + host-bound SAS evidence; optional attributed override | Automatically confirm Multi-Machine Deployment from two distinct evidenced SAS machines in the same environment. One machine yields a Single Machine suggestion requiring confirmation of complete scope. |
| Operating system | `system.os` from Linux | Read `/etc/os-release` without executing it; existing supplied release text is also usable. Retain the raw source value. |
| Products/solutions | All names from the environment groups in [3.3.1](PAGE_09.md); attributed cover catalogue or registry fallback only when supplied-licence product evidence is absent | Existing SID and registry rules in `file_catalog.tsv`; retain full names and individual source lines. Batch `PROC PRODUCT_STATUS` and SETINIT are separate session evidence. |
| Prepared for | `cover.prepared_for`, `identity.report_name`, `identity.client` | Operator/project identity; do not substitute a licence site name. |
| Customer logo | Official website recorded as `identity.customer_website` | The shell asks for the website and stores it without network access. The publication workflow acquires the declared header logo and preserves its source URL, selector, time and hashes. |
| Version / Date | Current report revision / UTC generation time | `--version`; English month and year. These are not installation facts. |
| Title, subtitle, branding and layout | Original template | Retain original static text, media, typography, geometry and spacing. |

Only `Single Machine Deployment` and `Multi-Machine Deployment` are accepted classifications. Automatic analysis merges explicitly associated hostname/FQDN aliases and counts only observed Linux identities with host-bound SAS evidence, within one identified environment. Two such machines prove Multi-Machine Deployment without requiring an exhaustive inventory. A bare hostname, registry label, Metadata endpoint, VIP or planned workstation does not count. Plan server roles can provide a suggestion, excluding client-only machines and conflicted plans.

A single observed SAS machine gives a Single Machine Deployment suggestion, not evidence that other machines do not exist. The field stays yellow until the environment scope is confirmed. Interactive menu option 7 (Single Machine / All in One) and named `--roles all-in-one` record a manual Single Machine declaration and skip the separate deployment question. `--deployment-type single|multi` remains an optional manual override; Enter/`auto` allows evidence analysis after consolidation. A manual Single Machine declaration conflicting with two observed SAS machines is flagged, not silently preferred.

The collector asks `Official customer website (HTTPS; Enter to skip)`, or accepts `--customer-website`. It records a manual environment-level fact without contacting the website from the SAS server. CLI generation and the web worker look for an explicitly labelled header logo on the declared public HTTPS site. They save the PNG and its provenance manifest before offline Word generation. A subsequent web revision reuses the saved asset for that site. For offline CLI replay, pass the saved manifest with `--logo-manifest`. If acquisition fails, the worker reports a branding failure. The optional multipart field `customer_logo` accepts a fallback image up to 4 MiB. The manifest identifies operator-supplied fallbacks separately.


SID products are **licensed products**, not proof of installation, activation or successful operation. Registry entries identify technical components; plan entries describe intent. These sources must retain their separate evidence classes.

**Permanent owner amendment after V8.** Use every distinct product selected
for the documented environment by LicenseData. Apply commercial priority
within each applicable group, including eligible renewals. Never pad the
cover with other groups on shared media or preserve a past product count.
This supersedes all earlier unfiltered supplied-file rules. This explicitly
supersedes the earlier thirteen-line hard stop. Names remain deduplicated in
first-occurrence order. The thirteen original product paragraphs are reused;
further names add paragraphs with the same original style. The v6 Word review
requires all cover content on one page. Do not truncate, substitute an umbrella label,
summarize the list or replace it with a reference to another section. Existing
archive/resource limits remain security/capacity controls, not product-count caps.

A manual/historical cover subset cannot replace supplied-licence names. Such
answers remain evidence but the displayed licence catalogue is source-controlled.
Only genuine absence of supplied-licence product evidence permits the documented
attributed-catalogue/registry fallback. Conflicted or unvalidated supplied product
rows retain an explicit missing marker, not a fallback subset. Runtime SETINIT
products are a last resort for an applicable group without commercial names. The separate,
complete section 3.3.1 licence inventories retain their existing source rules.
Historical no-licence technical-inventory inputs may include session-observed
product names; when present their fallback basis and source classes identify
them as technical/session observations, not registry entries or entitlements.

Logical template origins and product ordinals are independent from physical XML
positions; added cover paragraphs do not change body mappings or TOC targets.
Cloned paragraphs cannot reuse paragraph/bookmark identifiers. The original
product styles have no keep-with-next chain. Compact unused spacers and
scale product text within 9–11 pt and the inline logo proportionally. Keep
the complete closing block on page one. The first body table must start on
page two in the measured document. Flag overflow for review. Native Word
acceptance remains separate. The exact generated DOCX is checked
against the independently derived complete supplied-licence catalogue before
publication, including names, order, duplicates and highlighting.

For a distributed deployment, each tier may supply a different SID. Consolidate all tier packages for the **same customer and environment** before generating its report. The licensed-products cover list is the union of all supplied licence inventories, independent of site number or source tier. Duplicate names are compared ignoring case and repeated whitespace; the first source spelling/order is retained. Every contributing source file, product line, hash and fact ID remains attached to the displayed product. Distinct licences, sites and expiry dates remain separate in the technical inventories. Production and pre-production packages are not mixed.

The regression `test_cover_unions_three_tier_licenses_and_preserves_all_duplicate_sources` verifies three separate tier licence packages through consolidation and Word generation: six source product rows produce four cover lines, and Base SAS retains its three licence sources. This is a synthetic parsing/rendering check, not SAS-server execution.

To revise only the cover of an existing delivery:

```sh
.venv/bin/python -m app.cli sas94 cover \
  /path/previous-delivery/collection.json \
  /path/previous-delivery/SAS94_Installation_Report.docx \
  /path/new-cover-delivery \
  --version 1.02
```

The destination must be new. It contains the DOCX, `Cover_Review.json`, `Cover_Diagnostics.md`, both mapping formats and file hashes. `app/platforms/sas94/cover.py` is shared with normal generation through `report.py`; the CLI exports the same mapping in both flows.

Cover-only revision locates the first following table after any expanded cover,
and copies `document.xml` from that table onwards byte for byte. It can grow or
shrink an already expanded catalogue without changing body technical content.
The **cover-only customer-logo PNG** may receive a sourced asset or an English
placeholder fitted proportionally within the original frame. `word/settings.xml` may enable
automatic page-field updates for a legacy base; this exact exception is recorded
in `page_update_parts`, and the audit does not claim byte identity when it changes.
Body page-field XML/caches remain unchanged and are not certified as current.
Shared or unrecognised base images are rejected pending provenance review; a
previously inserted image is accepted when it matches the supplied asset. Original
SAS media, styles, headers and footers remain unchanged. Existing body content is
not translated during this cover review.

Targeted tests exercise the real `/bin/sh` entry point with no Python in its PATH, manual deployment provenance through the importer, SID name/line preservation, both deployment labels, absence/conflicts, English cover markers, formatting and non-cover byte preservation. These tests do not establish SAS production connectivity.

Physical pagination is separate from XML integrity. Use the original Calibri/Arial Narrow fonts or documented metric-compatible substitutes (Carlito/Liberation Sans Narrow). Do not save the master Word through LibreOffice. For fast mapping iterations, reuse existing normalized collections, revise the cover only and run focused tests; do not repeat full collection or body generation.

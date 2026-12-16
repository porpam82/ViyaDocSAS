> Scope correction: this work addressed Software Order Information (original template page 7), not Document History (original template page 6). Previous delivery names reflect the generated PDF pagination and are retained as historical records.

# Original template page 7 — Software Order Information

The reviewed area is original template table **T05, SAS Software Order**. Always
render the section and every approved visible field, even when evidence is
absent, incomplete or conflicting. Preserve yellow unresolved values. The semantic table
label, not a fixed XML index or page number, identifies it during revision.

T05 includes Order Description immediately after Order Date, using the
same verified installed-order descriptions as General Summary. Preserve each
order label when there are multiple orders. Unmatched media cannot supply a
description. This supersedes historical field counts below.

## Permanent T05 source split after V8

This supersedes the older site, cover and private key instructions below.
Keep labels, ordering, type and missing-value treatment unchanged.

| Fields | Source |
|---|---|
| Number, date, description and software expiration | Original contributing installation orders. Keep the literal commercial description even if it identifies another environment. Preserve the installation revision independently. |
| Site Name, Technical Support Site Number and Operating Systems | The environment groups used by 3.3.1. Use labels for differing values and multiple orders. List equivalent platforms once. |
| Installation Key | Withheld under the approved sanitisation rule. No private key binding for this work. |
| Depot Size and representative | Measured occupancy and the existing customer answer. |

A corroborated renewal can change site, products, platform, commercial
period and cover contents without changing the original order. A local SID
alone cannot reconstruct a missing original installation order.
See [environment applicability](PAGE_09.md). The optional original
or renewal email is never required. Preserve independent SOI, summary and
XML evidence. Never infer activation from supplied resources.

Resolve commercial fields independently. Match order or renewal, site,
platform, family and environment before ranking products. Use optional
authorised order or renewal mail, SOI, corroborated local SASHome SID
tletter.txt, Depot SID tletter.txt, then eligible SETINIT. A renewal can
carry a different order. Require verified local installation, host, capture,
site, platform, compatible name and session validity for the automatic
local renewal join. Preserve conflicting candidates without recency guesses.
Keep the installed order and measured occupancy in mandatory T05.

Keep each dated letter line and source hash. Deduplicate equivalent names
without losing punctuation. Present corroborated SAS Grid and LSF siblings
once only for the same commercial order, site, platform, compatible identity,
dated inventory and validity. Different inventories require a joint commercial
source accounting for all products. Preserve product-specific dates, conflicts,
separate SID references, technical families, authorisation and runtime records.
License_prod identifies the family. Commercial expiry never proves operational
LSF validity. Keep the approved site table and headings unchanged.

For each installed order, prefer an explicit matching commercial Order Date.
The matching order.xml root time is the sole approved fallback. Validate the
YYYYMMDD prefix, display DD/MM/YYYY, and retain the original source locator
and fallback classification. Leave invalid or missing dates unresolved.
Preserve all applicable XML and HTML sources independently. Email is optional.
This rule supersedes previous media timestamp exclusions.

The complete twelve-field mapping is maintained in
[`software-order-mapping.json`](../../app/platforms/sas94/assets/software-order-mapping.json).
It defines accepted evidence, excluded substitutes, collection methods and
the action needed for each missing field. Each delivery adds actual values,
source paths, SHA-256 hashes, line/XML locators, timestamps and licence contexts
in `Software_Order_Mapping.json`; `Software_Order_Mapping.md` provides a readable
source index. The current page-by-page deliveries also provide identical
`Page_07_Mapping.json/md` copies for navigation. `Page_06_Mapping.json/md` belongs
exclusively to Document History and is preserved from the approved delivery.

## Historical V7 owner amendment · 16 December 2026

T05 retains its labels, sequence and formatting. Show each technical support
site once per order. For one order, show the number alone. Use the site to
attribute differing names, platforms and site-specific expiries. Retain order
identifiers when more than one order contributes. Equal shared values may
appear once. Keep all records and sources. Section 3.3.1 remains unchanged.

For authorised private generation, use the trusted server input
`processing.generate(..., private_soi=PrivateSOI(...))` from private_order.py.
Bind the separately authorised original path, case client and environment,
imported screened source ID and independently verified original SHA-256.
Use the private case record, never a path from uploaded evidence, a public
setting or a manual key answer. Never search neighbouring directories.
The Collector still screens key rows and retains the original and derivative
digests. The ordinary parser imports labelled commercial facts only.

The server checks case identity, a single installed order, the corresponding
install_doc source and confirmed order fact, and reproduces the exact screened
hash with the Collector filter. Require one labelled key in the same table as
the matching order. Ambiguity or integrity failure stops private inclusion.
An absent value in verified private media gets a yellow gap. Ordinary reports
remain withheld. The explicit matching order-mail revision option remains
separate. No mail or repeat collection is required.

Only the controlled T05 value cell receives the private value. Bind it before
measuring pagination, check the exact cell and all package parts again after
measurement, and retain standard confidentiality and document validation.
Return only a document-only marker with source references. Never output the
value to diagnostic or review artifacts. Keep the original and Word private.
These decisions supersede older rules below.

## Requested Installation Key inclusion — 2026-11-06 (v14)

The report owner explicitly requested that the Installation Key be visible.
The v14 Lloyds reports therefore insert the original value from each matching
order e-mail into T05. This instruction supersedes the earlier withholding
choice for these reports. The remaining fields and pages are preserved.

The reusable targeted command now accepts
`--installation-key-from-order-email /absolute/path/order.msg` (also `.eml`).
It requires an already parsed source with an unchanged SHA-256 and matching
single order/technical-site context. The value goes directly into the Word
document and its PDF rendering. Diagnostic mappings retain the original source
path/hash/body-line locator with `value_storage=document_only`; they do not
duplicate the key. This was a case-specific delivery. The ordinary importer
withholds keys and the Collector preserves authorised sources with secrets
removed or withheld.

Each v14 delivery records the inclusion request and original e-mail path in
`Software_Order_Options.json`. This historical option grants no authority to
include keys in normal reports. Missing, changed or mismatched e-mail sources produce
an explicit error rather than importing another order's key.

## Order e-mail review — 2026-11-06 (v13)

Both supplied Outlook `.msg` files now provide two authoritative fields from
their **Order Summary** plain-text body:

| Field | Both environments | Source |
|---|---|---|
| Order Date | 2026-10-07 | Date: October 07, 2026; decoded body line 23 |
| Space Required for Software Depot | 18.7GB | Explicitly labelled requirement; decoded body line 21 |

The e-mails refer to the matching order and technical-support site in each
environment. They contain no separate commercial Site Number or Contracts Site
Number, so those two fields remain yellow. The customer remains the collector's
customer name. The actual SID continues to supply the licence expiration date.

This historical capacity decision has been superseded. Report measured
occupancy from `du -sh` with the existing numeric fallback. Recommended
storage capacity cannot supply Software Depot Size.

`order_email.py` imports `.msg` using the existing olefile dependency and `.eml`
using the standard library. Only selected labels from one Order Summary are
exported. Transport dates, installation keys, HTML, links and attachments are
excluded. MSG evidence cites its Unicode body stream, decoded line, original
file path and SHA-256. The original message is not copied to deliveries.
Unknown formats or ambiguous summaries are diagnosed instead of guessed.

Mail order/site identifiers must agree with the known licence context. Mail
for another order/site is excluded with a mapping diagnostic; multiple licensed
orders require coverage rather than applying one order's date to every tier.
These are workstation imports: collector 5.2.7 remains unchanged and does not
search a SAS host for mail or require Python there. Each delivery retains
`Order_Email_Analysis.json`, the normalized collection and the page mapping.

## Previous mapping update — 2026-11-06 (v12)

The report owner requested two explicit changes after the initial v11 review:

- **SAS Installation Representative (customer)** now reuses `identity.client`,
  the customer/project name entered in the collector, with the same provenance.
  It is an organisation label under the unchanged template heading; no personal
  contact is inferred. An attributed field-specific answer can override it.
- **Software Depot Size** uses complete occupied space from the selected
  live Depot (`du -sh`, numeric `du -sk` fallback). Show the yellow placeholder for absent usage.
  Keep conflicts for review. Order email is optional. Its recommended
  capacity cannot populate this field. Historical decisions below are
  retained for reference and do not override the current mapping.

For Lloyds only, the report owner supplied **20GB** provisionally for the current
revision. It is a manual answer marked `provisional: true`, highlighted yellow,
with attribution; it is not a measured fact or a reusable default. Both customer
reports now have five sourced fields, two provided fields, three unresolved
commercial fields and one withheld installation-key field. The deliveries are
`preproducao-v12-page07` and `producao-v12-page07`.
When a complete live Depot measurement arrives, it automatically supersedes
the provisional answer in future generation. An explicit non-provisional
manual answer still takes precedence. Conflicting measurements require selection
instead of silently retaining the temporary value.

Collector 5.2.7 runs the human-readable probe and keeps the existing numeric
probe, both bounded by `--command-timeout`. No Python or new question is added.
Each measurement carries host, source command and collection timestamp in
`collection/sas_installation/facts.jsonl`. Unsupported `-h`, permission failures
and timeouts are recorded; collection continues. The two scans may observe a
changing Depot at different moments. The approved original labels and all
document bytes outside T05 remain unchanged.

## Initial page review — 2026-11-06 (v11)

The Lloyds `preproducao-v11-page07` and `producao-v11-page07` deliveries start
from the approved v10 documents. Their original referenced sources were checked
against the recorded SHA-256 hashes, and the actual SID and order.xml files were
parsed afresh. All eleven value/status results match: five confirmed fields,
five missing commercial fields and one deliberately withheld key.
The sourced values are unchanged; the five Portuguese missing-value labels
still present in v10 now read **To be confirmed**, with yellow highlighting.
The key field reads **Withheld — confidential**. All dynamic text on this page
is now English, using the existing shared Software Order rules.

The six newly supplied DocB XML files were also tested against this page's
resolver. They contribute no Software Order fields: metadata libraries,
servers and software-component definitions do not establish a commercial order
date, contract identifier, required depot space or customer representative.
Their technical mapping is retained separately for later section reviews.

Open `Software_Order.pdf` for this section alone, or the complete customer-named
DOCX. Each delivery's `Page_07_Validation.json` records source checks and the
document/rendering comparisons. The cover and Document History retain their
approved values. No collector code change is needed for this page: existing
SID, order.xml and registry collection already supplies the supported fields;
the five commercial gaps still require attributed order/customer evidence.

## Current evidence

| Field | Pre-production | Production | Evidence |
|---|---|---|---|
| Order Number | 9D4N6S | 9D4N6R | Respective SID `Order`, line 6; matching order XML and registry |
| Software Expiration Date | 2026-12-14 | 2026-12-14 | Respective SID `EXPIRE`, line 21 |
| Site Name | LBG LEX PRE-PROD VA | LBG LEX PROD VA | Respective SID `SITEINFO NAME`, line 19; matching order description |
| Technical Support Site Number | 70224307 | 70224306 | Respective SID `SITE`, line 19; matching order `sid/@setnumid` |
| Operating Systems | LIN X64 | LIN X64 | Respective SID `OSNAME`, line 19 |
| Order Date | 2026-10-07 | 2026-10-07 | Matching order e-mail, Order Summary / Date, decoded body line 23 |
| Space Required for Software Depot | 18.7GB | 18.7GB | Matching order e-mail, explicit required-space label, decoded body line 21 |

This describes the supplied licence, not activation or support entitlement.
The pre-production plan refers to the production order/site and is excluded
from this table. No installation values come from the original example document.

## Current remaining fields and collection

| Field | Required source / action |
|---|---|
| Order Date | Resolved from the matching order email. The approved XML fallback applies only when an explicit date is absent. Exclude transport headers and SID birthday |
| Site Number | Explicit commercial Site Number from the order e-mail; do not duplicate the SID technical site or use plan SiteID=00 |
| Contracts Site Number | Explicit contract-site identifier from the order e-mail or customer contract contact |
| Space Required for Software Depot | Historical only. Current Software Depot Size requires measured occupancy. |
| SAS Installation Representative (customer) | Reuse the collector's customer/project name; no separate contact question or licence-site substitution. |
| SAS Installation Key | See the V7 private generation exception above. Collector copies stay screened. |

Missing fields display **To be confirmed** with yellow highlighting. The withheld
key displays **Withheld — confidential**, without treating it as missing evidence.
Explicitly provisional answers also retain yellow highlighting for verification.
Generic text, row labels, dimensions and formatting remain those of the template.

The 5.2.5 projection was historical. Normal collection preserves each
authorised source under the current confidentiality and scope rules.
The server interprets preserved evidence. Explicit workstation answers
retain their attribution.

## Reusable targeted command

Run on the report workstation (Python belongs to the generator, not the Shell collector):

```sh
.venv/bin/python -m app.platforms.sas94.cli software-order \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery
```

Optionally append `--answers /absolute/path/order-answers.json`. The JSON is keyed
by the field identifiers in the mapping. Each answer should contain `value`,
`provided_by`, `provided_at` and `note` identifying the source. Add
`"provisional": true` for temporary values that must remain yellow. The
existing answer loader adds the file hash and field locator. Do not put keys,
passwords or raw order e-mails in the answers file.

`software_order.py` supplies both targeted and future full-generation rules.
Different licence orders retain their associations; conflicting observations
within one order/site/platform context remain unresolved. Multiple technical
sites are attributed rather than silently choosing a primary one. Long lists
may require a layout review: the tool does not shrink fonts or truncate values.

The targeted command copies bytes before and after T05 unchanged and preserves
every other DOCX ZIP member. It checks the original styles/resources and audits
cell, row, paragraph and run properties against the template. It never runs
the original example values through a resolver. Separate PDF rendering verifies
physical pagination; it does not rewrite the master DOCX.

## Validation boundary

Tests cover SID/order provenance, withheld secrets, manual answers, multiple
orders, conflicting renewals, forbidden substitutes, byte preservation and
original table geometry. Collector tests run real `/bin/sh` with no Python in
the child PATH, using synthetic depot/SID inputs and both system and BusyBox AWK
when available. These are parsing/packaging tests, not live SAS validation.

The current PDF previews use the previously configured metric-compatible font
substitutes. Microsoft Word with the original fonts remains the final visual
acceptance environment. This work reviewed Software Order Information, not Document History.

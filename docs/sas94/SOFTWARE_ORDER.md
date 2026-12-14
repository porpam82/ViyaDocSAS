> Scope correction: this work addressed Software Order Information (original template page 7), not Document History (original template page 6). Previous delivery names reflect the generated PDF pagination and are retained as historical records.

# Original template page 7 — Software Order Information

The reviewed area is original template table **T05, SAS Software Order**. It
appears on physical page 6 in both current Lloyds reports. The semantic table
label, not a fixed XML index or page number, identifies it during revision.

T05 includes Order Description immediately after Order Date, using the
same verified installed-order descriptions as General Summary. Preserve each
order label when there are multiple orders. Unmatched media cannot supply a
description. This supersedes historical field counts below.

The complete twelve-field mapping is maintained in
[`software-order-mapping.json`](../../app/platforms/sas94/assets/software-order-mapping.json).
It defines accepted evidence, excluded substitutes, collection methods and
the action needed for each missing field. Each delivery adds actual values,
source paths, SHA-256 hashes, line/XML locators, timestamps and licence contexts
in `Software_Order_Mapping.json`; `Software_Order_Mapping.md` provides a readable
source index. The current page-by-page deliveries also provide identical
`Page_07_Mapping.json/md` copies for navigation. `Page_06_Mapping.json/md` belongs
exclusively to Document History and is preserved from the approved delivery.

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
duplicate the key. The ordinary evidence importer and Linux collector keep
their selected-field export behavior.

Each v14 delivery records the inclusion request and original e-mail path in
`Software_Order_Options.json`; retain that option in future revisions of this
page without asking the user to confirm again. Other clients' documents are
not implicitly changed. Missing, changed or mismatched e-mail sources produce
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

The documented 18.7GB requirement supersedes the provisional 20GB answer and
loses its provisional highlight. Actual `du` usage stays a separate measurement;
it does not replace a documented requirement. An explicit non-provisional manual
answer can override it; when no documented requirement exists, the earlier
occupied-size fallback remains available.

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
  live Depot (`du -sh`, numeric `du -sk` fallback). Omit absent usage.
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
| Order Date | Resolved from the matching order e-mail; media timestamps, transport headers and SID birthday remain excluded |
| Site Number | Explicit commercial Site Number from the order e-mail; do not duplicate the SID technical site or use plan SiteID=00 |
| Contracts Site Number | Explicit contract-site identifier from the order e-mail or customer contract contact |
| Space Required for Software Depot | Historical only. Documented 18.7GB requirement superseded provisional 20GB. Future Depot disk usage is retained separately; it is only a labelled fallback when no requirement is known. |
| SAS Installation Representative (customer) | Reuse the collector's customer/project name; no separate contact question or licence-site substitution. |
| SAS Installation Key | Intentionally withheld; do not request or collect it |

Missing fields display **To be confirmed** with yellow highlighting. The withheld
key displays **Withheld — confidential**, without treating it as missing evidence.
Explicitly provisional answers also retain yellow highlighting for verification.
Generic text, row labels, dimensions and formatting remain those of the template.

The Shell collector 5.2.5 adds safe `order.xml` projection using its existing
bounded XML parser and catalogue. It collects automatically from the selected
depot/additional roots, preserving file limits and omission diagnostics. It
inventories `order_ext.xml` and `platreq.xml` without guessing their semantics.
There is no new operator question: these commercial gaps normally cannot be
measured on a SAS host. Obtain the non-secret order fields once per order rather
than asking for them repeatedly on every tier. Existing workstation answers
support explicit human input with attribution.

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

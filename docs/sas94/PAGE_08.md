# Engagement Summary — original template page 8

## Current report-owner rules (v17 / collector 5.2.9)

The report owner explicitly designated **section 3.3 as standard text** and
requested **the same date as Document History**. These rules supersede v15's
manual activity/date fields. Both targeted revision and full generation use
`app/platforms/sas94/engagement.py`.

The five original paragraphs (deployment, preparation, collaboration/migration,
scope and knowledge transfer) retain their original phrasing and punctuation.
Only **customer, environment and SAS version including Rev.** change, plus the
explicitly requested removal of the extra space after the customer in the second
(preparation) paragraph. Other original spacing remains unchanged.
The standard text catalogue is
`app/platforms/sas94/assets/engagement-standard.json`; it records the original
Word SHA-256 and paragraph locators, with just those three dynamic slots.
The original and controlled Word templates remain unchanged.

| Field | Source / rule | Lloyds result |
|---|---|---|
| Dates of Engagement | Current-version Document History month/year; full generation uses the same date resolver | November 2026, yellow |
| Customer | Collector customer/project identity | Lloyds Banking Group |
| Environment | Collector project/environment identity | Pre-production / Production |
| SAS version | DeploymentRegistry.txt line 4 and registry.xml release Value/@data | SAS 9.4 TS1M9 |
| Revision | Matching order.xml /order/@ship_event, line 2; linked to registry last_order and maintenance | Rev. 940_26w38 in both environments |
| Customer participant names and roles | Optional collector questions / attributed answers | Unconfirmed, yellow |
| SAS participant names and roles | Optional collector questions / attributed answers | Unconfirmed, yellow |
| Section 3.3 prose | Exact original template text, designated standard by the report owner | Reinstated; only three dynamic values substituted |

The display now includes **SAS 9.4 TS1M9, Rev. 940_26w38** in both version
references. Maintenance comes from installed registry evidence. The revision
comes from the software media order's `ship_event`, after matching `number` to
registry `last_order` and `maint_level` to the installed SAS maintenance level.
It is a media revision, not a computed SYSVLONG4 build date or hotfix inventory.
A plan, licence or arbitrary depot order alone does not establish that match.
Conflicting revisions or missing coverage for an installed order stay yellow
as `Rev. To be confirmed` instead of disappearing from the standard text.

Actual sources:

- Pre-production: `/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/Collect_Info/Preprod/9D4N6S/order.xml`.
- Production: `/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/Collect_Info/Prod/9D4N6R/order.xml`.
- Both use `/order/@ship_event`, line 2; hashes match the unchanged files already
  catalogued in v16. The order sources were re-parsed into the evidence bundle
  so the previously absent fact is available to the renderer.

The POSIX collector already extracts `order.ship_event`, `order.number` and
`order.maintenance` from recognised `order.xml` files beneath the selected
Depot/additional roots. Registry collection already supplies `last_order`.
No new question, command, Python dependency or collector release is required.
The same existing AWK projection was tested, including exclusion of the
Installation Key from collected evidence. Only the report mapping was missing.

The standard prose is classified `template_standard`, separately from source-
backed dynamic substitutions. The original template does not supply installed
version/revision, customer, environment or people.

Targeted revision reads the month shown in the base report's current-version
(1.00) Reviewed By table. It records the base DOCX path, hash and date-cell XPath.
Full generation reuses the Document History date resolver. Conflicting/missing
history dates remain unresolved; an unrelated engagement-date answer cannot
silently replace the requested date. The yellow mark remains for visual review.

`Page_08_Mapping.json/md` beside each report records values and sources, including
per-variable evidence inside each standard paragraph. Static template prose
is not presented as a Linux/SAS measurement. Unknown participant roles remain
paired with their names; authors are not automatically engagement participants.

## Collector and generation

Collector 5.2.9 reduces the optional group to two questions: customer participants
and SAS participants. `--customer-contacts` / `--sas-contacts` accept
`Name | Role; Name | Role`; attributed JSON answers also accept lists of objects
with `name` and `role`. Unknown answers may be left blank. No Python is required
on the SAS host. Existing technical registry/runtime collection supplies version
evidence; client and environment already come from the initial questions.

Previous date/activity CLI options remain accepted and recorded for backwards
compatibility but no longer populate the date or standard prose. The collector
no longer prompts for those values or marks their absence as missing report data.

On the report workstation:

```sh
.venv/bin/python -m app.platforms.sas94.cli engagement \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery \
  --answers /absolute/path/participant-answers.json
```

`--answers` is optional. Customer/SAS participant answers use the keys
`engagement.customer_contacts` and `engagement.sas_contacts`, with `value`,
`provided_by` and optional source attribution. The existing loader adds file
hashes and locators. Standard prose cannot be replaced by legacy activity inputs.

## Preservation and review

Revision changes dates/personnel/section 3.3 in the existing layout. Knowledge
transfer is the final standard paragraph, before 3.3.1 Licensed Software
Components. The licence introduction and tables retain their previous content.
Every byte outside the reviewed Word XML range and every other DOCX member is
preserved, including earlier approved pages and the visible Installation Key.

Restored full-length prose can cause natural pagination changes. Rendering checks
record page counts and preview pages; no fonts, margins or spacing are altered
to force the longer text into its old placeholder footprint. The original-font
Word view remains the final human layout reference.

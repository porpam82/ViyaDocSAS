# Original template page 9 — Licensed Software Components

## Environment applicability · permanent V8 decision

This supersedes any previous mixed-environment presentation. A common Depot,
identical order, path, date or environment-like name alone cannot assign a
licence. Keep imported records unchanged. LicenseData.groups holds technical
candidates, runtime holds eligible session observations and media_groups
supports installation order fields. Only report_groups supplies commercial
tables. support_groups uses the same result.

1. environment_licences.applicable verifies case scope, source identity,
   path and hash. Establish host and configuration context first. Compare
   eligible SETINIT observations by scope. Conflicting observations for a
   context stay unresolved. Keep separate machine and configuration evidence.
2. Check SASHome/install.properties and sid.site.num with host and capture
   provenance. Match local letters to the registry and session, platform,
   name and period. A replacement site requires independent corroboration.
   A renewal can change the order. Never choose by latest expiry. A peer
   missing a letter can share a unique matching site, platform, name and
   period. Distinct supported platforms remain independent.
3. Without a local session, use a verified installation site with a unique
   compatible commercial identity, a verified selected file or an attributed
   offline host association. An older installation copy cannot reinstate a
   superseded commercial group for the same site and platform. Keep genuine
   technical paths and configured LSF locations separate.
4. Rank only applicable sources as below. Keep ambiguous and unrelated
   candidates available internally with hashes. Never infer a new commercial
   group from a technical LSF file. Keep the original media description intact.
   Reuse group platforms in the introduction, independently of machine OS.

Exercise with test_sas94_environment_licences.py, including shared media,
replacement sites, absent environment wording, conflicts and multiple levels.

## Current commercial presentation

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

The server implements these rules in commercial_licences.py and licensing.py.
Exercise them with test_sas94_renewal_letters and test_sas94_commercial_sources.
These rules supersede historical EXPIRE-only and Contracts Site guidance below.

## Historical implementation record


The reviewed section is **3.3.1 Licensed Software Components**. It appears on
physical page 8 in the current Lloyds reports. Section 3.4 remains outside this
review. The focused PDF preview shows only the licence section; `Page_09_Full.pdf`
retains the complete rendered page, and the named DOCX is the full report.

The reusable resolver/revision lives in `app/platforms/sas94/licensing.py`.
Full generation and targeted revision share the same grouping and field rules.
The original tables, merged product rows, headings, fonts and spacing are used.
The original standard introduction is populated with customer, environment and
licensed platform; no original example installation values are reused.

| Field | Source / transformation | Pre-production | Production |
|---|---|---|---|
| Introduction customer | Collector customer/project answer | Lloyds Banking Group | Lloyds Banking Group |
| Introduction environment | Collector environment answer | Pre-production | Production |
| Site Name | SID SITEINFO NAME | LBG LEX PRE-PROD VA | LBG LEX PROD VA |
| Tech Support Site Number | SID SITEINFO SITE | 70224307 | 70224306 |
| Contracts Site Number | Explicit contractual/commercial identifier; never SID SITE or plan SiteID | To be confirmed, yellow | To be confirmed, yellow |
| Expiration Date | SID EXPIRE; ISO date rendered with English DDMMMYYYY format | 14DEC2026 | 14DEC2026 |
| Operating System | SID OSNAME; recognised LIN X64 code expanded | Linux for x64 | Linux for x64 |
| Internal Reference | Installed registry release and matching order.xml ship_event | SAS 9.4 TS1M9, Rev. 940_26w38 | SAS 9.4 TS1M9, Rev. 940_26w38 |
| Product(s) | This SID's tletter.txt names, in source order | 8 products | 8 products |

The two supplied SID files are:

- `/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/Collect_Info/Preprod/SAS94_9D4N6S_70224307_LINUX_X86-64.txt`
- `/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/Collect_Info/Prod/SAS94_9D4N6R_70224306_LINUX_X86-64.txt`

Site/platform fields are on line 19 and expiry on line 21. Product names retain
their own tletter line locators. Full per-field paths, SHA-256 hashes, fact IDs,
line/XML locators and transformations are in `Page_09_Mapping.json/md` beside
each document. The respective `registry.xml` and order `9D4N6S/order.xml` or
`9D4N6R/order.xml` supply the internal reference; order ship_event is on line 2.

## Field distinctions and multiple tiers

Site Name is the name on the licence, separate from the report customer.
Operating System is the licensed platform, separate from measured RHEL release
or hardware. Expiration is the licence EXPIRE value, separate from order or
document dates. Ship-event revision is media information, not a runtime build
date or proof of later hotfix application. Supplied licences do not prove
activation or live operational status.

Tables are grouped by **order, technical-support site and licensed platform**.
Duplicate source files share one table while keeping their provenance.
Product names are deduplicated within that group, in first-occurrence order;
products from different tiers/sites are not mixed. Conflicting renewals stay
unresolved instead of selecting a date or combining incompatible product lists.
Internal Reference is bound to the installed registry source for that licence's
order; another tier's release/revision cannot silently fill it.

## Collector and the remaining gap

The current POSIX collector 5.2.9 already collects these inputs. No new Linux
command, SAS query, dependency or collector question is required for this page.
The reviewed existing catalogue covers:

- Selected Depot: `sid_files/*.txt`, `sid_files/*.sid`, `SAS94_*.txt`.
- Additional operator paths: recognised `SAS94_*.txt` and `*.sid` files.
- SASHome: `deploymntreg/registry.xml` or `SASDeploymentRegistry/9.4/registry.xml`,
  plus recognised DeploymentRegistry.txt locations.
- Recognised `order.xml` files beneath the selected Depot/additional roots:
  selected number, maintenance and ship_event attributes.

The existing SID projection exports SITEINFO, EXPIRE and product names without
copying activation data. Registry/order projections retain safe identifiers and
field provenance. Licence evidence stays separate from host hardware.

**Contracts Site Number is still unavailable in both environments.** The supplied
SID, order XML, registry and order e-mail were inspected. The e-mail provides
the technical-support site, site name and operating system, but no contract-site
identifier. There is no reliable Linux/SAS command to manufacture this commercial
identifier. Obtain the explicitly labelled value from the SAS order/contract
documentation or the authorised SAS commercial/account contact.

Use an attributed answer such as the key
`licenses[9D4N6S/70224307].contracts_site_number` for Pre-production or
`licenses[9D4N6R/70224306].contracts_site_number` for Production. Its value should
contain `value` and `provided_by`; the answer loader adds the file hash/locator.
No identifier is guessed or borrowed from another site. The missing field is
displayed as **To be confirmed**, highlighted yellow.

## Targeted command

On the report workstation:

```sh
.venv/bin/python -m app.platforms.sas94.cli licenses \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery \
  --answers /absolute/path/license-answers.json
```

`--answers` is optional. Existing outputs are never overwritten. Revision is
bounded by the Licensed Software Components and Deployed Physical Architecture
headings. Every byte outside that XML range and all other DOCX members remain
unchanged. Template and source files are not modified. Independent rendering
checks verify page counts, dimensions and the pages affected by the revision.

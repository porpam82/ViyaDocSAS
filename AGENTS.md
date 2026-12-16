# Permanent SAS 9.4 report rules

The original approved Word template and explicit owner amendments are authoritative.
Preserve C01–C29. Never invent or add titles, subtitles, headings, labels, sections,
chapters or other document content. Keep internal classifications and backend
terminology out of the report. Preserve approved fonts, styles, formatting, table
structures, layout and hierarchy. Every technical value and relationship needs
sufficient evidence. Never hardcode customer values. Report any proposed new
requirement or deviation and obtain explicit owner approval before implementation.

Use shared evidence rules across Single Machine, Multi-Tier, Grid (LSF and SWO),
additional nodes and combined roles. Private acceptance values belong only in
private validation. Resolve the installation site from the machine's SASHome
and determine Foundation applicability from local installation evidence.
Keep SID letters separate from runtime observations. Bind each WAS prerequisite
to the owning instance and a verified service endpoint, including remote targets.
Preserve all source references when displaying a service name once.

## Permanent source and interpretation boundary

Correct the generic defect across customers, OS installations, machine counts,
roles, products and environments. Derive roots, levels, accounts, orders,
licences, names and endpoints from evidence and approved SAS conventions.
Keep case values in private evidence or controlled fixtures only. Never add
a customer exception or weaken tests. Changes to accepted rules require
explicit owner approval.

Keep `sh collect_sas94.sh` sufficient. Discover current authorised sources,
preserve names, paths, structure, contents, read-only outputs, status and
hashes. Screen secrets, exclude retained copies, distinguish sanitised and
restricted evidence and explain omissions. Parser support cannot gate capture.
The deterministic server owns all report interpretation, baseline comparison,
cross-host joins, Word mapping and validation. Reprocess existing evidence
before considering a new collection. No runtime AI. Baseline work is deferred.

Preserve all four commercial sources independently under the applicable
Depot and Deployment Manager roots. Follow the Order Date precedence and
configured LSF licence rules in REPORT_RULES. Never infer installation from
media, runtime from an installation site or LSF validity from letter products.
Use only a verified local Foundation installation for local runtime requirements.
Preserve approved template content and all publication and confidentiality gates.

## Native V7 decisions · 16 December 2026

Keep approved V7 presentation and product selection, one-page cover, diagram,
licensing, resources, services, accounts, JVM highlighting and the original
3.3 hyperlink. Preserve the provisional yellow SAS Authentication default.
Use the local vault evidence in both the backup table and its path sentence.
List technical sites without echoing their own identifiers. Keep order and
site attribution wherever values differ.

Only an explicitly authorised private Word generation may use the matching
original SOI for the designated T05 Installation Key cell. Bind the customer,
environment, installed order, source ID and original and screened hashes.
Never accept a key as an answer. Keep it out of archives, metadata, logs,
diagnostics, PDF exports and all other fields. Preserve confidentiality gates.
See SOFTWARE_ORDER.md for the protected server input and missing-data rules.

## Permanent V8 owner amendment · environment licensing and native Word

This takes precedence over all older catalogue and mixed-environment approvals.
Use environment_licences.applicable through LicenseData for all licence consumers.
Keep installation order identity, literal description, date, revision, expiry
and measured media usage separate from environment sites, licensed platforms,
renewals and runtime components. Preserve excluded and ambiguous evidence
privately. Never promote a group from order, path, environment words or
recency alone. Apply commercial precedence only within corroborated scope.
Use the resulting groups for the cover, T05 site fields, 3.3.1 and support.
Respect per-machine evidence in summaries and resources. Keep the key withheld.

## Permanent native Word compatibility · V10 accepted

The owner opened the original V10 in native Word without recovery, field
confirmation, repair or resaving. Control A required recovery. Control E
changed only core timestamps and reached the separate field prompt. Preserve
the V10 fix. Use `word_integrity.core_timestamp` for both creation and
modification in `docProps/core.xml`. Require UTC `YYYY-MM-DDTHH:MM:SSZ`
with no fractions or numeric offsets. Preserve visible dates.

Validate final bytes after pagination, optional review and ZIP assembly.
Preserve the validated SHA-256 through publication, recovery and download.
Keep dynamic fields unlocked, clear dirty flags and disable automatic updates.
Retain existing settings, ID, template and confidentiality gates. Keep P0
tests mandatory in CI. LibreOffice and SDK success alone cannot establish
native Word acceptance. See docs/sas94/DOCX_INTEGRITY.md and HANDOVER.md.

## Permanent Word review decisions · 16 December 2026

These amendments supersede older presentation notes. Preserve every
other approved rule and the controlled template. Validate changes against
original sources and the corresponding Word fragments.

* Keep the entire cover on one page. Preserve product selection and all names.
  Adapt spacing, readable type and the proportional inline logo. Check the
  following table starts on page two and report overflow before delivery.
* Always render Software Order Information and every approved T05 field.
  Retain yellow gaps, including unmeasured Depot size. Keep all four media
  files independently. Screen real SOI prose and key rows without exposing
  secrets. Verify derivative hashes and the rendered fields after import.
* In 3.3.1 check applicability before ranking optional order or renewal mail,
  SOI, local SASHome SID tletter, Depot tletter and eligible SETINIT. Resolve
  fields independently. A corroborated renewal can have another order.
  Keep T05 and cover selection bound to the installation. Present matching
  SAS and LSF siblings once per commercial site under the safeguards in
  REPORT_RULES.md. Keep technical sources, inventories and validity separate.
  Preserve product-specific dates. Never infer activation from a letter.
* In 3.4 embed one legible installation diagram. Keep evidenced machine
  identities, combined roles and tiers. Keep evidence states internal.
  Follow the private visual reference described in docs/sas94/PAGE_10.md.
  Use white server columns, pale tiers and simple blue component blocks.
  Show functional roles without software or OS versions. Keep auxiliary
  application data services in inventory and retain independent database roles.
  Check the embedded image on its rendered page against the verified names.
  Flag overflow for review. Never invent links or split into host pictures.
* In 3.5.1 show the Depot only in Media. Deduplicate Plan and machine-specific
  licence paths in Resources. Never assign a shared inventory by availability.
* Resolve Object Spawner Grid purpose only with corroborated local context.
  Leave service operands blank when only argument forwarding is established.
* In 6.1 reconcile Metadata, installation and product configuration evidence
  by SAS Usage and User_ID. Preserve separate assignments and original
  attribution, including direct Grid and Process Manager administrator roles.
  Require OS membership evidence for 6.2. Never infer groups from user names.
  Never expose credentials or assume default identities. Limit additional
  read-only OS probes to deduplicated user candidates in current approved
  evidence. Exclude queue selectors and groups. Verify UID, primary and
  supplementary GIDs and local group names before reporting membership.

# Report identity checks

Before identifying a server or preparing a new report delivery, read
[the hostname policy](docs/sas94/HOST_IDENTITY.md). This applies to new sessions,
targeted Word edits and scripts under diagnostics as well as full generation.

- Search the original files before saying a hostname/FQDN is unavailable.
  A previous report, its Machine Name row and an earlier answer are not sources.
- Keep machine short name, machine FQDN and SAS service aliases distinct. A
  property named `fqdn` can contain a configured alias. Resolve its role using
  the other sources and the owner's recorded hostname/alias association.
- Use the evidenced machine FQDN consistently in server headings, TOC labels,
  installation narrative, Name, Machine Name and architecture labels. Preserve
  literal aliases/paths in configuration, certificates, connections and URLs.
  Never construct a machine FQDN from an alias's DNS suffix.
- Record each environment's identities with source path, SHA-256 and line in a
  case-local `host-identity.json`. If evidence is absent or conflicting, record
  the gap; do not silently substitute the alias or a shortened name.
- Before delivering, run the identity check documented below against the exact
  final Word and diagram SVG for each environment. A failed check blocks a
  claim that the delivery is ready. Also visually compare the embedded diagram
  and final PDF with the verified identities; the checker does not OCR images.

For Lloyds, use `cases/sas94/LLoydsLex/host-identity.json`. The Production machine
FQDN is evidenced in `Collect_Info/Prod/install.properties`, line 137. The
existing v80/v51 delivery predates this rule and still needs that FQDN correction
in Production; do not treat its old validation records as identity approval.

## Reuse accepted SAS 9.4 behaviour

Before replacing functionality, identify the existing implementation, tests,
historical decisions and accepted output in [Report Rules](docs/sas94/REPORT_RULES.md).
Use the Closed Single Machine report alongside the original template as a private
functional reference. Distinguish automatic extraction from attributed manual
confirmation. Never copy installation values. Preserve accepted behaviour across
all applicable architectures through the shared evidence and report code.

Keep SAS 9.4 Depot and Deployment Plan discovery optional and non-interactive.
Establish contributing orders from machine installation and configuration evidence
before joining commercial files. Keep runtime licensing independent of media.
Preserve the origin of shared resources and legacy explicit selections.

## SAS 9.4 acceptance maintenance

Read the normative [acceptance matrix](docs/sas94/ACCEPTANCE_MATRIX.md) with
REPORT_RULES.md and HANDOVER.md before report changes. Locate the shared
implementation, previous decisions and tests first. Preserve every applicable
criterion for single, distributed, Grid, additional nodes and combined roles.
Require owner approval for changes to accepted behaviour. Resolve obsolete
expectations in tests and documentation. Add focused regression cases for
affected IDs and update their implementation, validation and gaps in the matrix
and handover. Record automated checks, Word review and owner approval separately.
Never use customer constants, private baseline files, AI at runtime, fixed page
counts or weaker source ID and SHA-256 checks to satisfy a criterion.

For Word acceptance findings, reopen the affected matrix IDs. Trace original
bytes through import, resolution and the actual rendered Word cells, including
highlight, order, scoped answers and source hashes. A populated row, passing
parser or LibreOffice preview cannot close a Microsoft Word finding. Preserve
the old evidence and record any missing or unverified links explicitly.

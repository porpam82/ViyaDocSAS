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

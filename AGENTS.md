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

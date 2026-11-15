# Machine hostname, FQDN and SAS aliases

The machine's evidenced FQDN is the presentation name in server headings, the
table of contents, installation narrative, Name, Machine Name and architecture
labels. Literal service aliases remain in SAS configuration, certificates,
connection definitions and URLs. Apply the same policy to both environments.

## Establish the identity from original files

Before saying that a value is missing, search the supplied hostname captures,
`install.properties`, responsefiles, configuration and metadata exports. Record
machine short name, machine FQDN and configured service aliases separately,
with source path, SHA-256, line/property and the reason for classifying each.
Do not derive a machine FQDN from the service alias's DNS suffix. Reports,
previous mappings and previous assistant answers are not original evidence.

The key `os.localhost.fqdn.host.name` can contain either a machine FQDN or a
configured service alias. Cross-check the short hostname and other sources;
do not give the property or a filename unconditional priority. A matching IP
alone does not establish the role of a DNS name. Preserve an explicitly
recorded owner association when it identifies the machine and its aliases.
Unresolved identities or conflicting machine FQDNs block final delivery and
remain explicit gaps in drafts.

## Delivery gate

Create a case-local `host-identity.json` using schema `sas94-host-identity-v1`.
Each entry in `environments` has `environment`, `classification_reason`,
`machine_short_name`, `machine_fqdn` and `sas_aliases`. Each identity value has
`value` and a `source` containing `path` (relative to the manifest), `sha256`,
one-based `line` and, for a properties file, `property`. A plain hostname capture
uses the complete selected line without `property`. Empty alias lists are valid
when no separate service alias is used. Never add an alias merely to pass a check.

After all edits and TOC updates, check the exact final files for each environment:

```sh
.venv/bin/python -m app.platforms.sas94.host_identity \
  /path/to/case/host-identity.json 'Production' /path/to/final-report.docx \
  --diagram-svg /path/to/Physical_Architecture.svg \
  --output /path/to/new/Host_Identity_Review.json
```

Exit code 1 means the delivery is blocked. The checker verifies source hashes,
line values, duplicate property conflicts, the machine short/FQDN pair and
Word/SVG labels. It catches alias substitution, bare short names and known
identities from another environment. Every required label category must be
checked; an unrecognised document structure cannot silently pass. The current
command supports one machine per environment in the standard SAS 9.4 report;
extend its scope explicitly before using it for a multi-machine report.

Save the audit with the delivery. Rerun after changing the Word, identity
manifest or SVG, and check that its hashes still match the delivered files.
Visually verify the actual embedded diagram and final PDF against the manifest:
the text checker does not OCR bitmaps, prove that an SVG produced a PNG, or
validate live DNS. All existing layout, TOC and integrity checks still apply.
The command validates without changing reports or technical source values.

## Lloyds correction, 15 November 2026

The case manifest is `cases/sas94/LLoydsLex/host-identity.json`.

| Environment | Machine FQDN | SAS service alias |
| --- | --- | --- |
| Pre-production | `apptuv9f9f.onprem.cloud.test.group` | `trnvapprd.onprem.cloud.test.group` |
| Production | `appluva860.onprem.cloud.group` | `trnvaprd.onprem.cloud.group` |

Production `install.properties`, lines 137–138, records the complete machine
FQDN and short hostname. Its `hostname.txt` and configuration responsefile
contain the SAS alias. Pre-production `hostname.txt` records the machine FQDN;
its `install.properties` has the machine short name but the alias in the FQDN
property. These differences explain why no single-file priority rule is safe.

The previously delivered v80/v51 files remain historical. Production v51 uses
the short machine name and must fail this new identity gate. This prevention
change does not revise or reapprove that delivery.

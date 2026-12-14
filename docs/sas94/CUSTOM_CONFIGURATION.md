# 4.1.9 — Custom Configuration

Apply [C13–C18](ACCEPTANCE_MATRIX.md) over historical fixed widths and
blanket inclusion of observed settings. Use adaptive widths and retain the
highlighted heap exception specifically for configured SAS Web Application Servers.

Preserve the original introduction, five columns, fonts, borders and colours.
The user-approved widths are 11% Type, 36% File Directory, 13% Filename,
27% Change Text and 13% Reason, with total table width unchanged. Revise this
section only; a larger table may flow to additional pages without changing the
XML/content of other sections.

Automatically observed JVM options are labelled “Current setting”. An explicit
modification requires an attributed change record. A missing heap option is
qualified by the completeness of its source. The owner requires yellow highlighting across the JVM Change Text cell, including confirmed options and any source-qualified missing option.
Timestamped Environment Manager upgrade backups are excluded.

## User-authorized defaults — 2026-11-12

These reporting rules supersede the earlier request for change attribution.
They are authorized defaults, not observations or proof of a before/after change.
Explicit nonempty `report.custom_changes` fields take precedence. Missing Type
and Reason use these defaults; manual setenv change declarations retain their review highlight. Xmx/Xms stay in original units, for example `xmx 8192m`.

| Column/file | Rule | Provenance |
|---|---|---|
| Type, except automatically observed JVM settings | Modification | User reporting rule: defaults.type |
| setenv.sh Change Text | Only xmx then xms, one per line; original source value spelling/units; highlight manual changes for review | Individual JVM options and their source lines |
| setenv.sh Reason | Performance | User reporting rule: defaults.setenv.reason |
| sasv9_local.cfg Change Text | Selected actual file options, retaining order | Source key/value and line |
| sasv9_local.cfg Reason | Configuration | User reporting rule: defaults.sasv9_local.reason |
| sasenv_local Change Text | Actual permitted OpenSSL, ODBC, Oracle and other technical assignments | Literal source expressions; never expanded or executed |
| Metadata sasv9_usermods.cfg | Original option text with leading comment banner omitted from display; quotes/spacing preserved | Complete source text remains in evidence; never key content |
| sasauth.conf | Selected authentication methods/PAM service | File values; unused example LDAP defaults do not establish active LDAP authentication |
| /etc/pam.d/sasauth | PAM rules, bracket controls and permitted module arguments | Source lines; authentication is not tested |
| Other reasons | Configuration | User reporting rule: defaults.other.reason |

Missing or conflicting values remain yellow. Current settings are not evidence
that a change occurred during the engagement. Rule provenance and source value
provenance are retained separately in the mapping.

## File identity

Use the host and original absolute path from the collector's file inventory.
A copied filename alone never selects an original directory. Renamed setenv
copies require same-snapshot CATALINA_BASE and same-host original-file evidence.
Metadata usermods may use its own trustedPeers.xml reference plus the same-host
inventory to establish the MetadataServer directory. An explicit offline
`configuration_source_bindings` row must identify host, copy path, copy SHA-256,
original path and attributable evidence. Conflicting bindings remain unresolved.
A copied file is not byte-compared with a remote server solely because its name
matches. Do not bind Pre-production evidence to Production.

## Stable collector input (v5.2.24)

The established layout remains backward-compatible:

```text
<collection-id>/
  collection.json
  collection/sas_configuration/facts.jsonl
  evidence/files.jsonl
  evidence/configuration/000001-setenv.sh.jsonl
  evidence/configuration/000002-setenv.sh.jsonl
  manifest/files.jsonl
  manifest/SHA256SUMS
  validation/events.jsonl
  reports/collected-files.txt
  reports/configuration-input.txt
```

`evidence/files.jsonl` maps **host + original absolute path** to
`collected_content.path`. Each extract carries file/hash/line or XML locator.
Numeric filenames prevent basename collisions; they are not persistent IDs.
Consolidation identity is collection ID + host + original path + snapshot hash.
Send the intact tar package, not renamed loose files. This removes the ambiguity
of copies such as `setenv1_1.sh` or `sasv9_usermods.cfg`.

The catalogue covers Foundation root/bin sasenv files, every discovered web
instance's setenv.sh, level/context/Metadata sasv9 files, native and DBCS
sasauth.conf, and /etc/pam.d/sasauth. Known and custom CFG/CONF/XML/properties
files under authorized roots get bounded, allowlisted parsing. Unknown formats,
unsupported statements, permissions, symbolic links, excluded lifecycle paths,
size/count/depth/time limits and secrets remain explicitly diagnosed. No claim
of collecting all bytes or all runtime-effective settings is made.

Shell expressions use their own inventory category; they cannot become resolved
paths. Repeated assignments retain line order. Unrecognized variable references,
command substitution, credentials, key contents and arbitrary execution are
excluded. PAM arguments use an allowlist. A key path is not a key-content export.
No Python is needed on the target server.

## Review and validation

`remaining-sections --section custom` preserves other section XML and DOCX
resources. Tests cover reporting defaults, current values, source binding,
multiple hosts/instances, literal Shell expressions, PAM rules, no execution,
secret filtering and package import. Simulations do not validate live SAS/PAM.
Actual generated-DOCX regressions must also retain prescribed review highlighting
across multiline Change Text and subsequent missing-value formatting. An existing
`To be confirmed` fragment cannot clear review highlighting from the other
characters of an approved review value. Validation must inspect the exact rendered
field occurrence when equal text appears elsewhere, keeping known and unresolved
occurrences distinct. A passing synthetic suite alone does not establish that a
new real-environment report has passed this gate.
The cited SAS Note KB0036255 is a user-supplied implementation reference; article
content was not obtained from the JavaScript portal during this review. It is
not evidence of client configuration; the supplied PAM file is the evidence.

## Exact usermods text — revision 2026-11-12

For sasv9_usermods.cfg, retain the complete original text as a separate
`sas.configuration.source_text` record. Normalized option values remain separate.
The collector provides the actual source byte count to preserve the final newline
accurately; UTF-8 text, comments, spaces and quotes remain unchanged. Full text
is exported only within the 8192-byte scalar limit when parsing had no omissions,
unsupported syntax or detected secret patterns. Otherwise retain selected fields
and an explicit missing-full-text diagnostic; never label reconstructed text as
complete. No referenced private key is read.

Complete text is bound to the same host, path and snapshot hash as its normalized
settings. Full-file text takes precedence in Change Text; older packages without
this text stay visibly partial. New packages remain compatible with the existing
per-source index/manifest layout.

Lloyds Pre-production path confirmations are case-specific owner bindings, not
product defaults: SASHome/SASFoundation/9.4/sasv9_local.cfg and
SASHome/SASFoundation/9.4/bin/sasenv_local use its recorded SASHome. The earlier /opt/sasinside path for sasauth.conf was rejected by the user.
Use this environment SASHome/SASFoundation/9.4/utilities/bin/sasauth.conf
(/app/sas/sashome for Lloyds Pre-production), corroborated by its inventory.
The correction supersedes the earlier owner binding; retain that history in
prior deliveries and the correction record, not as an active report binding.

## Presentation revision — leading banner and column widths

The user requested omission of the original Metadata comment banner and more
Change Text space. Only leading standalone /* ... */ blocks and their surrounding
blank lines are removed from the report presentation. Remaining source text is
not reconstructed or normalized. Inline comment markers/quoted values are not
stripped. The mapping records how many leading source lines were omitted. The
collector and complete source evidence remain unchanged (collector 5.2.24).

Change Text now occupies 40% of the same total table width (previously about
15%). Both Word grid columns and preferred cell widths use the new proportions.
This explicit layout exception applies only to 4.1.9; the original template file
and all other report sections are preserved.

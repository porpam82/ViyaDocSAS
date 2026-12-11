# SAS Product Repositories — section 4.1.5

Preserve the exact original introduction (body node 354), blank paragraph and
two-column table (356). Use the original product labels from tables 356 and
507, plus the explicitly authorized SAS Metadata Server row documented below. The controlled template and original Word are unchanged. Neither example
paths nor the other tiers' example “no repositories” statement are evidence.
Single Machine combines the applicable product rows. Multi-Machine scopes
each row to its evidenced owning host. Do not advance to 4.1.6 in this revision.

The full generator and `sas94 product-repositories` share
`app/platforms/sas94/product_repositories.py`. Its original Word catalogue is
`assets/product-repositories-standard.json`. Targeted generation checks all
body XML outside this section and every other DOCX ZIP member byte-for-byte.
Extra rows can change pagination; that is not permission to alter other text.

## Authorized extension — Metadata backup directory (v33)

On 11 November 2026 the report owner explicitly requested adding the Metadata
backup directory to 4.1.5. Add a row labelled `SAS Metadata Server` using the
exact `iomsrv.metadatasrv.backup.dir` property. This is a documented exception
to the previous original-row catalogue; the original prose and two-column
format remain unchanged. Do not substitute the active Metadata repository or
the deployment shared vault, and do not assume `/app/sas` or a Lev number.

The property is stored on a Metadata `LogicalServer`, identified by
ClassIdentifier `0217E202-B560-11DB-AD91-001083FF6836`. Read its selected
`Notes/TextStore/@StoredText` value. The same host-scoped property from a local
configuration file may corroborate it. A logical server's `UsingComponents`
association to a typed Metadata `ServerComponent` and its explicit
`AssociatedMachine` DNSName/HostName can establish ownership. Unassigned
Multi-Machine objects stay unresolved; the query host is not the owning host.

For Lloyds the source is each environment's own
`DocB_SoftwareComponents_05NOV2026.xml`, at
`/GetMetadataObjects/Objects/LogicalServer[1]/Notes/TextStore[2]/@StoredText`,
internal property line 20:

- Pre-production: `/app/sas/backup/metadata/Lev2`.
- Production: `/app/sas/backup/metadata/Lev1`.

Deliveries `preproducao-v33-metadata-backup` and `producao-v33-metadata-backup`
contain eight sourced rows. The previous seven values and all content outside
4.1.5 are preserved. The v32 source explorer remains a historical snapshot.

Collector 5.2.14 queries this single allowlisted Metadata LogicalServer Note
property through the existing private SAS batch session. Its AWK adapter
checks the object type and Metadata class before accepting the path. No new
question, Python dependency or raw Note export is introduced. Existing local
properties extraction also collects this field if available. The SAS query has
not run on a real SAS engine here; query parsing is tested with simulated output,
while the local POSIX Shell collection/package/import is tested on fixtures.

## Source mapping

| Original product | Property | Source | Collection |
|---|---|---|---|
| SAS Deployment Backup and Recovery Tool | `svrbakupevm.shared.vault.dir` | SoftwareComponent `ClassIdentifier=svrbakupevm`, `Notes/TextStore/@StoredText`; or host-bound local configuration properties | Selected Metadata projection or existing properties parser |
| SAS Web Infrastructure Platform | `iomsrv.httpserver.repository.dir` | SoftwareComponent `ClassIdentifier=webinfpltfm`, same Note attribute; or host-bound response/configuration properties | Selected Metadata projection or existing properties parser |
| SAS Visual Analytics High-Performance Configuration | `bihpgrdc.autoload.dir` and `bihpgrdc.autoload.<name>.dir` | SoftwareComponent `ClassIdentifier=bihpgrdc`, same Note attribute; or host-bound local configuration properties | Selected Metadata projection or existing properties parser; custom names retained |

Only literal absolute Linux directories are accepted for these fields. Do not
substitute Metadata logical folder paths, licence directories, an active Metadata repository guessed from a backup directory, Autoload HTML configuration, or example template values.
The shared deployment backup vault is distinct from Metadata Server backups.
Recorded directory configuration does not prove current existence, access,
repository health or service availability.

Each property retains the source file/hash, XML XPath and physical line,
SoftwareComponent identity, TextStore identity and internal property line.
Collector results additionally retain query time, query host, object URI and
TextStore URI/internal line in the selected query-source field. Duplicate equal
values consolidate while retaining sources. Contradictory values for the same
owner/property remain unresolved and yellow. Separate configured instances
remain separate; an unowned local property can corroborate/contradict a unique
owner, but does not select between multiple instances.

An explicit AssociatedMachine DNSName/HostName can establish ownership.
Complete Single Machine scope plus a matching recorded deployment host (or
collector query host) permits the one-host join. Lloyds Pre-production uses
the already sourced local Metadata `hostknownby` identity under that constraint.
This shortcut is disabled for Multi-Machine. Unassigned objects remain in the
mapping and do not populate arbitrary hosts. Missing paths are yellow; an
installed product alone never proves where its repository was configured.

## Collector 5.2.13

No new operator question or target dependency is added. Run `sh collect_sas94.sh`
and supply the existing configuration roots and authorized Metadata connection.
Existing catalogue entries `utility_configuration`,
`utility_configuration_shared` and responsefile rules already project the
selected local properties when present. This was exercised using actual
`/bin/sh`, no Python in PATH, a synthetic configuration and a verified archive.

The previous Metadata query did not collect product Notes. It now reads Notes
only for the three allowlisted SoftwareComponent classes above, in memory.
It exports only supported directory properties through the existing
`metadata-attributes.csv` schema as `RepositoryPath:<property>` attributes.
`ClassIdentifier` is exported to verify the property owner. The AWK adapter
checks both the product class and path syntax before publishing the record.
Raw Notes, arbitrary property values, credentials and executable commands are
not exported. Report generation does not read Word as environment evidence.

Limits: at most 20 Notes per selected component; each StoredText must fit below
32,767 bytes; each selected property line below 4,096 bytes; normal collector
time/object/output limits still apply. SAS projection accepts literal `key=value`
Linux paths. Java escapes/continuations, variable expansion and unsupported or
truncated values remain partial rather than being guessed. No successful
repository path, missing visibility or read failure marks the query partial.
The offline XML parser also supports the existing bounded Java-properties
decoder. This distinction is intentional and documented.

The SAS program change has **not been compiled or run against a real SAS 9.4
Metadata server in this environment**. Tests simulate its selected CSV output,
exercise the real AWK adapter/importer and test failures/secret rejection.
Live SAS syntax/API/authorization and the new Note query require validation on
the client installation. Local configuration collection continues if Metadata
is unavailable; a successful Linux collection does not certify Metadata access.

## Lloyds v32 evidence

Both environments use their own
`Collect_Info/<Preprod|Prod>/DocB_SoftwareComponents_05NOV2026.xml`:

| SoftwareComponent position | Class | Property internal lines |
|---|---|---|
| 12 | `bihpgrdc` | 19, 26, 30, 38, 44 |
| 18 | `webinfpltfm` | 130 |
| 40 | `svrbakupevm` | 15 |

Each table has seven explicit paths: one deployment backup vault, five Visual
Analytics directories and one Content Server repository. Pre-production uses
Lev2; Production uses Lev1. Production's responsefile additionally corroborates
its Content Server path. All exact values, hosts and hashes are in each
delivery's `Product_Repositories_Mapping.md/json`. No pending path or inferred
default was needed for these seven rows. This is section coverage, not a claim
that the installation has no other repositories.

Deliveries are `cases/sas94/LLoydsLex/reports/preproducao-v32-product-repositories/`
and `producao-v32-product-repositories/`. Each includes the full Word/PDF, a
focused `Section_4.1.5_Product_Repositories.pdf`, mappings and preservation/PDF
validation. Focused PDFs include shared boundary pages; neighbouring sections
have not been revised. Review this section before proceeding to 4.1.6.

Tests and reproducible case checks are recorded in
`diagnostics/operations/sas94-product-repositories-v32-20261111/`. Tests cover
custom VA directories, exact sources, host isolation, missing/conflicting
properties, secret exclusion, full/targeted generation and preservation,
simulated SAS projection import and actual portable local collection.

Validation result: **100 targeted tests passed** (17.33s). A broader check had
150 passes and two legacy hardware-test failures. Both failures reproduce with
the saved pre-change modules; no hardware behavior/tests were changed here.
All seven paths were checked in each actual Word/PDF and visual previews. Both
DOCX preservation checks passed. See the diagnostic `VALIDATION.md` for exact
scope and the outstanding live SAS query validation.

V33 validation: 138 targeted tests passed in 20.63s. Both documents contain
eight sourced paths. The previous seven table rows/header and all unrelated
DOCX content are unchanged. Collector 5.2.14 package integrity and shell entry
were verified. Evidence: `diagnostics/operations/sas94-metadata-backup-v33-20261111/`.
Live SAS execution of the Note query remains untested here.

## Product correction approved on 11 December 2026

The report owner's new instruction changes the presentation policy for this
location inventory. The historical deliveries and their review records above
are retained; they do not authorize diagnostic prose or optional unresolved
rows in newly generated Word tables.

`RepositoryData.rows(host)` remains the complete evidence and editing model.
`RepositoryData.report_rows(host)` is the shared full/targeted Word projection:

- Display only a reliably established literal absolute Linux repository or
  backup location. Configuration establishes the configured location, without
  claiming filesystem existence, backup success or service health.
- Omit optional missing, conflicting, relative or variable-containing locations.
  Keep their values, candidates, reasons, answer keys and evidence in the
  mapping's `rows` and `omitted_rows`; omission is not recovery or completeness.
- Keep the introduction and table header even when no optional location can
  be displayed. Do not invent a row saying that no repositories exist.
- An explicitly required property supplied through the section contract's
  `required_properties` keeps its `To be confirmed` cell in yellow. The current
  discovered-location inventory has no unconditional mandatory product row.
  The required Common Vault Location in the separate backup section is
  unaffected by this presentation rule.
- Deduplicate equal normalized destinations for the same product and host,
  retaining every supporting source and merged editing key. Distinct paths and
  hosts remain distinct. An explicit valid manual correction remains attributed
  and preserves the prior observation.
- A Metadata backup row uses the product label `SAS Metadata Server`. Internal
  qualifiers such as `relative policy value; absolute destination unverified`
  remain diagnostics and never enter the Repository Location column.

### Authoritative relative Metadata backup resolution

The current Metadata backup manifest can establish the missing base directory;
neither the directory containing the policy nor an assumed installation layout
is a sufficient base. The bounded Collector projection uses the existing
`sas.metadata_backup` fact key and `file_configuration` evidence class:

| Original XML scope | Record type | Selected fields |
|---|---|---|
| `/MetadataServerBackupConfiguration/MetadataServer` | `policy_server` | `GUID` |
| `/MetadataServerBackupConfiguration/BackupConfiguration` | `policy` | Existing `BackupLocation` and retention fields |
| `/MetadataServerBackupManifest/MetadataServer` | `manifest_server` | `GUID`, `Pathname`, `BackupLocation` |
| `/MetadataServerBackupManifest/MetadataServer/Repositories/Repository` | `manifest_repository` | `Path`, optionally the repository name/identifier for diagnostic attribution |

Each selected field uses `property`, literal `value`, the original source SHA,
line and attribute locator. For example, a synthetic manifest record may have
`record_type=manifest_server`, `property=Pathname`, `value=/example/Metadata`,
with locator `/MetadataServerBackupManifest[1]/MetadataServer[1]/@Pathname`.
The repository contents, descendant `File` entries and historical `Backups`
subtree are not needed for this projection.

Resolution requires all of the following: an evidenced current local Metadata
component; the exact policy and current manifest filenames under that component;
the same host, package and capture; one manifest source hash; matching policy and
manifest GUIDs; manifest `Pathname` equal to the evidenced component root; and
identical literal `BackupLocation` values. A literal relative path without
variables or parent traversal is then joined to that base. All original values
and sources remain available in `metadata_backup_policy` and
`metadata_manifest_records`. A mismatch keeps the location unresolved.

Direct manifest repository paths remain attributed diagnostic observations.
They are not silently substituted for the previously approved Metadata backup
row, relabelled as live-verified repositories, or used as a shared deployment
vault. An explicitly empty shared-vault property is handled separately by
section 10 under [BACKUP.md](BACKUP.md); an absent or inaccessible property
remains a genuine gap.

### Local deployment backup vault

The report owner's 11 December backup requirement permits a separate optional
`SAS Deployment Backup and Recovery Tool — Local Vault` row in this existing
location inventory. Its only source is the source-backed, host-scoped
`backupserver.vault.dir` projection from current `Backup/BackupServer.ini`.
It establishes a configured local location, not existence or backup success.
Different configuration instances remain distinct; same-instance conflicts are
retained in the mapping and excluded from the optional Word projection.
No default is invented from a missing INI or an assumed configuration level.
This row never substitutes for the Common Vault or Metadata backup location.
The field allowlist and regression contract are documented in [BACKUP.md](BACKUP.md).

### Executable section contract

The synthetic regression suite is
`tests/test_sas94_repository_location_contract.py`. It covers absolute paths,
relative paths with and without a proven base, GUID/host/time/hash/source/root
mismatches, historical manifests, unsafe paths, optional and mandatory missing
locations, conflicts, normalized duplicates, distinct hosts, manual corrections
and confidential strings. Its full-generation test opens the actual generated
DOCX, checks ZIP integrity, exact repository rows and ordering, absence of
diagnostic text, and absence of unjustified yellow highlighting.

### Complete publication and aggregate provenance

The normal offline CLI acceptance exposed a publication failure after successful
DOCX generation: the repository Markdown mapping exporter required every
evidence item to have a single `source`. Normalized local-vault records instead
retain their supporting references in `sources[]`. Both forms are valid and must
be preserved by the shared exporter. It records each distinct path, locator,
line, source identity, hash and capture timestamp; identical references may be
deduplicated without merging different captures or dropping the repository row.
Absent source coordinates remain absent rather than being invented.

The provenance mapping is a normal publication artifact, so DOCX creation alone
does not establish a successful CLI workflow. The regression
`test_sas94_repository_markdown_provenance.py` reproduces raw and aggregate source
forms, missing and distinct coordinates, safe Markdown characters and complete
CLI publication through the final artifact manifest. This does not add technical
diagnostics to the Word location column or change the repository extraction rule.

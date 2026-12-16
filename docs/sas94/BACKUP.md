# Section 10 — Backing up SAS 9.4 content

Preserve the exact reference-template paragraphs, lists, styles and table headers.
Only its three dynamic Value cells are mapped to installation evidence.

| Field | Evidence | Validation and interpretation |
|---|---|---|
| Common Vault Location | SoftwareComponent with ClassIdentifier svrbakupevm; Notes property svrbakupevm.shared.vault.dir | Literal recorded shared vault. An explicitly empty, successfully read property means `Not configured — Local vaults are used`. Missing, inaccessible, truncated or conflicting properties remain unresolved. This is not a filesystem or backup-success check. |
| Retention Period(Days) | Same component; svrbakupevm.retention.period.days | Explicit configured retention; never silently use the template's example/default 30. |
| SAS Deployment Backup and Recovery Tool - Version | Installation registry record with this exact product name; display_version/version | Installed product version, not SAS Foundation version or Metadata configuration-object version. |

Implementation: RemainingData.backup(), deployment_backup.backup(),
report_metadata.Metadata and remaining_sections.render/revise_remaining. The
portable Collector selects the two class-scoped properties and the registry.
Missing Metadata access/registry evidence remains a gap; do not replace it
with template data. The 11 December correction below extends the existing
projection without adding an operator question or runtime dependency.

## Permanent correction — 11 December 2026

The prior SAS query sent an empty shared-vault property through the repository
path validator, which correctly rejected an empty path but lost its meaning as
an explicit configuration value. The offline XML projection also discarded
empty properties. The backup table therefore could not distinguish configured
absence from missing information. Existing positive tests covered paths but
did not inspect a generated DOCX for this valid empty configuration.

Only the exact property `svrbakupevm.shared.vault.dir`, owned by a
`SoftwareComponent` with `ClassIdentifier=svrbakupevm`, can produce confirmed
absence. The portable SAS query must successfully read the complete Note;
its selected `ReportProperty` record must have `status=ok` and return code 0.
The XML route applies the same class/property restriction. An absent key,
failed query, nonzero return code, truncated Note, unrelated owner, empty REST
collection, missing vault directory or documented default cannot establish
absence. Other empty report properties remain unavailable.

The Common Vault cell uses the wording above without yellow highlighting for
confirmed absence. A source-backed literal absolute central path also needs no
yellow. Conflicting empty/path observations or unresolved expressions retain
the genuine missing/conflict status. Retention must be an explicit nonnegative
integer number of days. The installed registry supplies the tool version;
Metadata object version and the template's example values are never substitutes.

### Local vault evidence and collection necessity

The existing repository section 4.1.5 may additionally contain the host-scoped
row `SAS Deployment Backup and Recovery Tool — Local Vault`. It is independent
of the Common Vault cell and the Metadata Server backup directory. A local
vault never fills the Common Vault field.

| Source | Selected information | Consumer / report use | Minimization |
|---|---|---|---|
| Current `Backup/BackupServer.ini` under a discovered configuration | `backupserver.vault.dir`, `backupserver.workspace.dir`, `backupserver.tier.name`, `backupserver.host.alias` | `deployment_backup` AWK projection; `deployment_backup.local_vaults`; optional local-vault repository row and evidence view | Four allowlisted configuration values only; no JDBC settings, database names, credentials, raw logs or backup contents |
| Existing class-bound Metadata Note | Shared-vault value, including explicit empty value; configured retention | Existing Metadata projection and section 10 | No raw Note export or additional service connection |
| Existing installation registry | Installed backup-tool version | Section 10 | Existing selected inventory |

Each local record retains host, original filename, SHA-256 and line. Only a
literal absolute path from the exact current `Backup/BackupServer.ini` source
is usable; known timestamped backup copies are excluded. Equal observations
consolidate, conflicts for one host/configuration remain diagnostic, and
different hosts/configurations remain distinct. No filesystem existence,
successful backup or effective runtime-access claim follows from configuration.
If the INI is absent, no default directory is fabricated. The Collector does
not create a directory or traverse backup payloads to determine the setting.

`BackupServer.ini` remains projection-only even with `--file-content original`.
This newly added source must not expand that compatibility mode to unrelated
database credentials. The native archive roundtrip is tested in both modes,
including absence of a secret sentinel from every archived payload.

### Official references and interpretation limits

Consulted during development:

- [SAS 9.4 Intelligence Platform: System Administration Guide](https://documentation.sas.com/api/docsets/bisag/9.4/content/bisag.pdf),
  "Specifying or Changing the Central Vault Location" (printed p. 401) and
  "Display the Deployment Backup Configuration (sas-display-backup-config)"
  (printed pp. 422–423). These distinguish local `Levn/Backup/Vault` defaults
  from the optional central vault and describe the read-only query's JSON output.
- [Overview of SAS Backup Manager](https://support.sas.com/documentation/cdl/en/evadmug/68379/HTML/default/n0h4wqjm8xujacn1qi0ed6qwu0ew.htm).

The guide records optional central vault support since SAS 9.4M2 and the
query's JSON output since M3. The installed M9 command help and GET-only
command definition were inspected before invoking the supported display query
privately. The installed product configuration still identifies
`svrbakupevm.shared.vault.dir` as a user-preference property, consistent with
this section's previously approved Metadata mapping.

A successful process exit with a `Configurations` response containing zero
items does **not** verify an absent central vault, current retention or an
effective policy. The development query returned that shape, so current REST
policy verification remains unavailable. No precedence between that empty
response and stored Metadata is invented. Section 10 reports the explicitly
sourced configured value; it does not certify current backup operations.
Raw query output and environment-specific evidence remain private and are
never injected into the production report. Normal collection and deterministic
processing must independently supply all final report values.

Regression coverage is in `tests/test_sas94_deployment_backup.py`: confirmed
absence and actual DOCX highlighting; missing/inaccessible/conflicting values;
retention syntax; class/return-code/status restrictions; real shell collection
on synthetic INI fixtures; secret exclusion; custom levels/paths; absent
directories; distinct host/configuration scopes; conflicts and historical copies.

## Lloyds Pre-production v68 — 2026-11-13

| Field | Value | Actual source |
|---|---|---|
| Common Vault Location | /app/sas/backup/vault/Lev2 | Collect_Info/Preprod/DocB_SoftwareComponents_05NOV2026.xml; /GetMetadataObjects/Objects/SoftwareComponent[40]/Notes/TextStore[1]/@StoredText; property line 15 |
| Retention Period(Days) | 30 | Same TextStore; property line 16 |
| Tool version | 9.47 | Collect_Info/Preprod/registry.xml; /Registry/Key/Key[2]/Key/Key[124]/Key |

Both 30 and 9.47 also appear in the reference template, but were independently
checked in the actual client files. Template values are not their evidence.
Source hashes, exact properties and registry values are recorded in the delivery.

The introductory/list paragraphs and statements beginning “By default” remain
the original standard guidance. They do not verify the client's active schedule,
completed backups or restore success. The 16 December 2026 V7 decision makes
the concrete local vault path in the existing sentence dynamic. The server
reuses the table's verified backupserver.vault.dir records from BackupServer.ini.
A shared local path needs complete host coverage. Distinct paths retain their
machine identities and, when needed, configuration directories. Missing or
conflicting coverage leaves a yellow gap. Never use a Common Vault, the
Metadata backup, a global level substitution or an assumed suffix. Preserve
the generic Levn reference and the original paragraph formatting.

The shared Deployment Backup vault is distinct from the Metadata Server's own
backup directory previously mapped in section 4.1.5. Do not interchange them.
Runtime validation would require authorized checks of actual backup jobs, their
logs and a restore test. These are outside this document/source review, and no
such commands were executed. Three sourced cells do not prove operational health.

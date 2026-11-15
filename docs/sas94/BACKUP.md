# Section 10 — Backing up SAS 9.4 content

Preserve the exact reference-template paragraphs, lists, styles and table headers.
Only its three dynamic Value cells are mapped to installation evidence.

| Field | Evidence | Validation and interpretation |
|---|---|---|
| Common Vault Location | SoftwareComponent with ClassIdentifier svrbakupevm; Notes property svrbakupevm.shared.vault.dir | Literal recorded shared vault. No path is copied from a different component or environment. Missing/conflicting values remain unresolved. This is not a filesystem or backup-success check. |
| Retention Period(Days) | Same component; svrbakupevm.retention.period.days | Explicit configured retention; never silently use the template's example/default 30. |
| SAS Deployment Backup and Recovery Tool - Version | Installation registry record with this exact product name; display_version/version | Installed product version, not SAS Foundation version or Metadata configuration-object version. |

Implementation: RemainingData.backup(), report_metadata.Metadata and
remaining_sections.render/revise_remaining. The portable collector already
selects the two class-scoped properties and the registry. No new collector
question, dependency or release is needed. Missing Metadata access/registry
evidence must remain a gap; do not replace it with template data.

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
completed backups or restore success. The illustrative
SAS-configuration-directory/Lev1/Backup/Vault belongs to that standard guidance;
the client-specific shared vault is the explicitly sourced table value above.
No new environment assertion or extra paragraph is added to the document.

The shared Deployment Backup vault is distinct from the Metadata Server's own
backup directory previously mapped in section 4.1.5. Do not interchange them.
Runtime validation would require authorized checks of actual backup jobs, their
logs and a restore test. These are outside this document/source review, and no
such commands were executed. Three sourced cells do not prove operational health.

# Section 8 — Load Balancing

The original table has five columns and the exact introductory sentence:
“The following table contains load balancing information.” Retain this structure;
do not add policy columns, runtime claims or sample server contexts.

| Column | Evidence and mapping | Missing/validation behavior |
|---|---|---|
| Host | ServerComponent.AssociatedMachine → Machine.DNSName/HostName; Machine.Name only when corroborated by this server's SourceConnections.HostName | Preserve registered alias. No OS-host substitution or live DNS claim. Ambiguous identity stays unresolved. |
| Spawner | ServerComponent.UsingComponents → ServerComponent with ClassIdentifier `IOM Spawner`; reciprocal Spawner.UsedByComponents also accepted | Require an explicit relationship and collected name. Preserve multiple associated spawners; do not assign by hostname alone. Metadata Server does not need a Spawner: keep original blank, mapped as not_applicable. Missing compute-spawner evidence remains a gap. |
| Server | Explicit ServerComponent.ClassIdentifier → original template label, below | Never identify a class from the display name alone. |
| Name | ServerComponent.Name | Literal environment-specific registered name. |
| Machine | Same explicit owning-machine identity used for Host | Both columns follow registered Metadata topology. Capitalization in template examples is not an independent source. |

| ClassIdentifier | Original table label |
|---|---|
| 0217E202-B560-11DB-AD91-001083FF6836 | Metadata Server |
| 620963ee-32bf-4128-bf5f-4b0df8ff90eb | SAS Pooled Workspace |
| 15931E31-667F-11D5-8804-00C04F35AC8C | SAS Stored Process |
| 440196D4-90F0-11D0-9F41-00A024BB830C | SAS Workspace |

Enumerate all evidenced objects in these classes across hosts and contexts. Do
not copy VaaR or other template example rows. A host with several contexts may
produce more rows; a client without those components produces fewer. Objects
without collected class identity cannot be classified reliably.

## Collector contract

The POSIX entry point generates/runs Collect-SAS94-Metadata.sas when an executable
and authorized connection are available. Existing query fields include Name,
ClassIdentifier, Machine DNSName/HostName and connection HostName. Existing edges
include AssociatedMachine, SourceConnections, UsingComponents, UsedByComponents.
parse_sas94_results.awk preserves these in structured Metadata results, imported
by report_metadata.Metadata. DOCB XML exports provide the equivalent records.
No new question, software dependency or service action is required for this table.
Metadata queries are read-only. Absent connection, insufficient permissions and
partial query results remain collection limitations, not proof of absent servers.

## Lloyds Pre-production review — v65, 2026-11-13

Sources: Collect_Info/Preprod/DocB_ServerComponents_05NOV2026.xml and
DocB_SoftwareComponents_05NOV2026.xml. Server IDs are A5S6V2DI.AZ000001,
AZ000006, AZ000007, AZ000008. All reference Machine A5S6V2DI.AW000001 and
trnvapprd.onprem.cloud.test.group; their connection HostName corroborates the
machine name. Three compute objects reference Spawner A5S6V2DI.AZ000003,
named Object Spawner - trnvapprd, with reciprocal edges in the exports.

19 cells are sourced and one is not applicable; no pending cells for the four
recorded rows. This is not proof of complete repository access, effective load
balancing, failover or service health. No live SAS validation was performed.
The physical OS hostname in hostname.txt remains apptuv9f9f.onprem.cloud.test.group.

Code: RemainingData.balancing() and remaining_sections.render().
Regression tests: tests/test_sas94_load_balancing.py (synthetic Metadata), existing
remaining-section and collector Metadata suites. Actual DOCB file hashes and
cell XML locators are verified separately in Load_Balancing_Source_Audit.json.
The section-only revision checks byte preservation outside its table/prose range.

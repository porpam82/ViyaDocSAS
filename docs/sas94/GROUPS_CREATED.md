# Section 6.2 — operating-system groups

The report owner explicitly clarified that Groups Created refers to OS groups
of the SAS Unix accounts, not SAS Metadata IdentityGroups. This supersedes the
v61 interpretation. Preserve the original heading, introduction and Name of Group /
Purpose table. Repository groups are documented separately in METADATA_GROUPS.md.

## Selection and mapping

Default account query targets are sas, sasdemo and sassrv. Their names do not prove
they exist on a particular host. --os-accounts changes the report account selection
for other clients; additional process owners remain system inventory. Use actual
NSS observations, preserving host and numeric GID. Never derive a group name from
a username, a default convention, Metadata membership or a file path.

| Field | Evidence | Rule |
|---|---|---|
| Primary group membership | id -g ACCOUNT; corroborating getent passwd ACCOUNT primary GID | Resolve the observed GID to its name using getent group GID. Conflicting GIDs remain unresolved. |
| Supplementary memberships | id -G ACCOUNT | Preserve all returned GIDs separately from the primary GID; resolve names through getent group. |
| Name of Group | NSS group name for the recorded GID | Deduplicate by host/GID. Missing or conflicting names stay yellow; GID retained in diagnostics. |
| Purpose | Primary group for / Supplementary group for the associated selected accounts | Describes observed membership, not permission grants or creation during the engagement. Multiple hosts are identified within the original Purpose cell. |
| Owner-supplied purpose | Existing report.group_purposes declaration | Explicit OS-group declaration with provenance; no inferred default. |

A user need not appear in getent group's member list to have that primary group.
Membership enumeration and name resolution are distinct checks. Missing id/getent,
unknown accounts, time/size bounds or inaccessible NSS leave coverage partial.
The renderer must not label the section complete merely because some names exist.
The original introduction is template text, not proof that observed groups were
created during this engagement.

## Collector 5.2.34

The collector queries the three defaults even when they have no running process.
It uses bounded getent passwd, id -u, id -g, id -G and getent group queries.
No sudo, account changes, shadow reads, login attempts or password columns.
NSS can resolve local or directory-backed memberships according to host setup.
Names with spaces in group results remain intact; GIDs are used for joining.

Outputs in collection/services/facts.jsonl:

- report.os_accounts: the requested report account list.
- system.account_groups.<account>: UID, primary GID, all GIDs and completeness.
- system.accounts: selected NSS account fields, password column excluded.
- system.groups: group names, GIDs and recorded members, password column excluded.

Each account uses a separate fact key, so distinct users cannot create a false
same-key conflict. Host/time/command provenance is retained. The stage caps 32
accounts, 256 IDs per account and 256 name lookups, with a 60-second budget checked
between commands plus existing command timeouts. Limit/failure events and missing
names remain visible. --os-accounts accepts supported comma-separated account
identifiers; no new mandatory interactive question is added. The client remains
POSIX sh without Python.

Implementation: os_groups.py and RemainingData.groups(); group_data.py and
RemainingData.metadata_groups() remain available for separate repository inventory.

## Lloyds Pre-production correction v63

No actual id/getent account/group output is present for sas, sasdemo or sassrv.
Registry, installation properties and DOCB identify accounts but no Linux primary
or supplementary group assignments. The inventory contains paths, not owners/GIDs.
The seven Metadata groups were removed from section 6.2 and retained separately.
The table remains visibly incomplete pending actual host evidence.

Quick read-only verification on the client host:

```sh
for u in sas sasdemo sassrv; do id "$u"; done
```

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v63-os-groups/.
The original template, section 6.1, section 7 and other reviewed content are
preserved. Fixture group names are never copied into this client report.

## Owner-provided default — Lloyds v64

The owner subsequently requested group sas with Purpose:
"Group for the SAS installation users." Both values are supplied defaults for
this report, stored in report.group_purposes with explicit host/environment
attribution. They do not constitute an id/getent observation or establish the
three accounts' primary/supplementary memberships. Use the existing manual-input
mechanism; do not turn this case declaration into an automatic group-name rule
for every installation. The actual collector queries remain enabled.

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v64-os-group-default/.

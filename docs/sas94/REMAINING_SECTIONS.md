# Remaining report sections: sources, rules and collection

Scope: 4.1.7 through section 11, including the final SAS Training paragraph.
The owner requested a complete draft of both Lloyds reports before resuming
page-by-page review. Earlier pages and the approved 4.1.4–4.1.6 mappings remain
unchanged in the targeted revision. This is a source-backed draft, not owner
approval or live validation of the installation.

The original reference is
`cases/sas94/instalacao-01/reference/SAS 9.4 Installation Report - TEMPLATE.docx`
(SHA-256 `67a4b0abafe7a0109850bf8dc0713c24e09b5d9f9d1b897e12bf2f18ed22d2b5`).
Its paragraphs, table headers, row formatting, styles and standard support/backup
guidance are retained. Dynamic cells are replaced from evidence. The template's
example machines, VA paths, versions and technical-support sites are not sources.
The separate non-Lloyds `cases/sas94/Utilities` files are structural references
only and must never enter a Lloyds evidence bundle.

## Section mapping and remaining collection requirements

| Section | Values and exact source fields | Collection / manual input | Validation and limits |
|---|---|---|---|
| 4.1.7 SAS Product port assignments | DocB connection objects, enabled Web instance Notes and selected component port properties; see [exact property catalogue](PORT_ASSIGNMENTS.md) | Collector 5.2.21 exports selected SoftwareComponent, ServerComponent and ServiceComponent Notes, endpoint hosts and enablement. Local `ss` remains separate evidence | Require host ownership and ports 1–65535; ignore disabled/conflicting definitions. Distinguish published endpoints, internal connectors and dependencies. Configured ports are not live tests. |
| 4.1.8 SAS Applications by Web Application Server | `globalroot` Notes: `webappsrv.<product>.server`; owning `webappsrv` Notes: name, enablement and host; product `DependsOnComponents`; registry product ID/display name. [Detailed rules](WEB_APPLICATION_ASSIGNMENTS.md) | Collector 5.2.21 already exports the selected properties, relationships, registry and separate WAR inventory | Require configured ownership and the host's installed product. Global defaults and individual WAR counts do not establish product assignments. Record installed candidates without configured ownership separately. |
| 4.1.9 Custom Configuration | Same-snapshot CATALINA_BASE plus explicit original-file inventory resolves renamed setenv copies; selected JVM and SAS CFG values are candidate observations. [Detailed rules](CUSTOM_CONFIGURATION.md) | Collector 5.2.22 retains current settings and original paths; optional `--report-custom-changes 'Type | Directory | Filename | Change | Reason; ...'` records owner attribution | Current settings do not prove historical changes or reasons. Keep them in review diagnostics until attributed. Missing Type/Change/Reason and ambiguous original paths stay yellow. |
| 4.1.10 Service Created | Confirmed sas.servers startup membership, plus Deployment Agent separately. [Detailed rules](SERVICE_CREATED.md) | Collector 5.2.26 prioritizes sas.servers and collects optional sas.servers.pre/mid; selected statements and direct-call mapping only | Metadata launchers and inventory paths do not establish membership. Indirect/dynamic controller logic, account changes and dependencies require source review. Missing controllers keep the section visibly incomplete. |
| 5 SAS Libraries Assigned in Metadata | `SASLibrary.Name`, `Engine`; `UsingPackages -> Directory.DirectoryName`; `LibraryConnection -> SASClientConnection.RemoteAddress/HostName/Port`; see [library mapping](LIBRARIES.md) | Existing Metadata library/directory/connection queries and DocB libraries XML | Keep each library's own edges. Relative paths remain yellow. An unresolved reference ID cannot supply a missing directory or connection. Local batch libraries are not the complete Metadata library list. |
| 6.1 User IDs assigned to SAS Products | [Detailed account mapping](USER_IDS.md); selected role and component account properties, including general-server, application and database users | Collector 5.2.31 projects selected SoftwareComponent, ServerComponent, LogicalServer and ServiceComponent Notes; existing permitted local properties | Report configured account names only. Do not query passwords or derive accounts from template values. Public Person names alone are not login identifiers. |
| 6.2 Groups Created | [OS group mapping](GROUPS_CREATED.md); primary/supplementary memberships for selected SAS Unix accounts, resolved by host/GID | Collector 5.2.34: id -u/-g/-G and getent passwd/group; --os-accounts selects account names | Metadata IdentityGroups are a separate inventory. Names/memberships do not prove permissions or creation during the engagement. Missing account/group resolution keeps coverage partial. |
| 7 SAS Solution Configuration Information | [Detailed solution mapping](SOLUTION_CONFIGURATION.md); bihpgrdc host/path/type/sigfiles/HPMC URL; SASIOLA Properties SMPMODE/INSTALL/PATH; VA endpoint protocol and exact registry versions | Collector 5.2.33 adds the selected Property values; existing Metadata/registry queries supply other fields; actual monitor URL or owner confirmation if absent | All recorded LASR servers must explicitly have SMPMODE=1 to mark workers non-applicable. Single Machine alone is insufficient. Configured paths are not filesystem checks; empty monitor URL is not proof of absence. |
| 8 Load Balancing | Typed server `Name`, `AssociatedMachine`, connection corroboration and explicit `UsingComponents` / reciprocal `UsedByComponents` edges. [Detailed rules](LOAD_BALANCING.md) | Collector 5.2.34 already queries the attributes/relationships for all five columns; no new release needed | Original labels and registered host aliases retained. Metadata Spawner is a blank not-applicable cell; compute gaps stay explicit. Configuration is not proof of enabled/healthy load balancing. |
| 9 SAS Product URLs | [Detailed mapping and audience rules](PRODUCT_URLS.md); interactive web applications for all profiles, including administration, login/preferences and editors | Collector 5.2.35 retains all endpoints and associations; presentation-only filtering records every exclusion. No extra query needed | Known APIs/resources remain in inventory; custom/unknown interfaces stay visible for review. Functional names may be inferred but are not confirmed ownership. No live HTTP/permissions check. |
| 10 Backing up SAS 9.4 content | [Detailed mapping](BACKUP.md); `svrbakupevm.shared.vault.dir`, `svrbakupevm.retention.period.days`; exact installed registry product version | Existing class-scoped Metadata/registry collection suffices for the three table fields; no new release | Preserve standard template guidance. Configured retention/vault/version do not validate backup schedules, filesystem access or successful recovery. Missing/conflicting evidence stays unresolved. |
| 11 Additional Support and SAS Training | [Detailed mapping](ADDITIONAL_SUPPORT.md); actual licence site(s) from SID/matching order; owner-approved support sentence and standard contacts/resources/training | Collector 5.2.36 removes the support confirmation question; optional legacy flag remains compatible | Support sentence is standard text without highlighting. Dynamic site numbers still need evidence; source conflicts remain in diagnostics. Standard text is not a live contract/link/training verification. |

## Shared implementation and traceability

`report_metadata.py` projects selected identities, relationships and properties
from supplied DocB XML and portable Metadata query records. `remaining_data.py`
resolves the source-backed table cells. `remaining_sections.py` renders original
template fragments and supports a targeted revision. Full generation uses the
same renderer and cell mappings. Data from one environment cannot be consolidated
with a different environment through the supported evidence workflow.

Each cell retains its value, status, source path/hash/XML locator, fact IDs and
derivation. The referenced `collection.json` preserves object IDs, relationship
records and Note property names/internal line numbers. Equal display rows retain
all contributing sources. Conflicting values remain unresolved. Original source
files and previous deliveries are never overwritten.

```sh
.venv/bin/python -m app.cli sas94 remaining-sections \
  /absolute/path/collection.json \
  '/absolute/path/current-report.docx' \
  /absolute/path/new-review-directory
```

Use `--answers /absolute/path/answers.json` for attributed cell answers keyed by
the exact `answer_key` in `Remaining_Sections_Mapping.json`. Answers remain
separate from automatic evidence. Full generation also accepts the existing
editable Gap Analysis workbook. Run the workstation generator with Python;
the client-side collector remains POSIX Shell and requires no Python.

## Collector 5.2.17

The new typed Metadata projections include deployed/service components,
descriptive/connection associations, context roots, enabled server assignments,
VA fields, backup retention and configured account names. Only selected values
leave the SAS session; raw TextStore contents and arbitrary command operands
do not. The optional initial report-details block records non-discoverable facts
as owner declarations and adds no questions after collection starts.

The current parser supports these report relationships. The local configuration
collector exports relevant Utilities settings even without Metadata, but the
new application-to-server mapping still requires sufficient product/host/instance
ownership evidence; it cannot infer that from a global property snapshot alone.
The query retains its object, association, time and output limits and its 32,767
byte Note limit. Escaped, unresolved, inaccessible or truncated fields may need
the local configuration files or a fuller authorised Metadata export.

No actual SAS engine or live Metadata service is available in this workspace.
CSV tests are simulations. Local Shell execution, parsing of the supplied Lloyds
files, source integrity, Word structure and PDF rendering can be verified here;
authentication, SAS compilation and live backup/service behavior cannot.

## Review deliveries and validation

The v36 delivery directories under `cases/sas94/LLoydsLex/reports/` contain the
complete Word/PDF, per-section sources and gaps, and retained mappings for the
previously reviewed pages. `Remaining_Sections.pdf` isolates the newly revised
pages; `Review_Index.md` connects each section to its rendered PDF pages.
This is the draft for the owner's next page-by-page review. Yellow cells remain
where evidence is absent, relative, conflicting or requires confirmation.

Reproducers, test logs and structural/visual checks are stored in
`diagnostics/operations/sas94-remaining-sections-20261111/`. Exact test counts and
PDF/source verification results belong to the generated validation report,
not to an assumed success statement in this design document.

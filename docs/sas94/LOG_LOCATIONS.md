## Permanent destination-column contract — December 2026 amendment

The December quality review also reproduced an executable-directory error:
the Collector's broad `*_log.*` pattern classified a Python log-replay utility
as an operational log, and directory summarization displayed its parent. This
was a filename classification defect, not a relative-path resolution error.
Filename-only discovery now accepts `.log`, `.out`, `_log`, numeric/date
rotations and recognized compression suffixes. It does not read their contents.
The previous broad content-safety guard remains in force so ambiguous names
cannot fall through to configuration-content collection.

For older collections, an ambiguous suffix observation remains in the complete
inventory and omission audit but cannot independently establish a report log
destination. A genuine log filename in the same directory remains usable;
explicit logging configuration takes precedence over filename heuristics.
No directory name is excluded: real configured files or observed console logs
under `bin` remain valid. Regression:
`tests/test_sas94_log_filename_classification.py` covers actual POSIX collection,
legacy evidence, mixed observations, configured exceptions and generated DOCX.

The current report-owner instruction supersedes the historical permission below
to print unresolved filenames, non-file appender explanations and inventory
qualifiers inside section 4.1.6. Existing evidence and review decisions remain
available; this amendment changes the reusable presentation contract.

`LogData.rows()` remains the complete host-scoped evidence/review inventory.
`LogData.report_projection()` returns report rows and explicitly reasoned
omissions. Both full generation and the targeted renderer use `report_rows()`.
The structured mapping includes `rows`, `report_rows` and `omitted_rows`.

- The Word column accepts an established absolute directory, file or path with
  dynamic filename tokens. Directory variables, standalone filenames,
  configuration-source paths and diagnostic descriptions do not qualify.
- Variable resolution uses accepted records for the same host, component and
  collection scope. An identified application context can resolve its own
  `config.lev.appservercontext.dir`; a Scheduling component cannot borrow a
  different context because an unused template mentions WorkspaceServer.
- PostgreSQL `log_filename` can use its explicitly recorded absolute
  `log_directory`. No universal source-file-directory or conventional `Logs`
  base is assumed for other relative settings.
- A same-component `logconfigloc` or `SAS_LOG_CONFIG` selection takes precedence
  over default configuration. Named alternatives such as trace/APM require an
  explicit selection. Merely collecting default `logconfig.xml` establishes a
  configuration observation, never proof of active logging.
- Non-file routes, unresolved values and selection conflicts remain internal.
  Omission does not claim that their original collection gaps were recovered.
- An observed log directory is useful without its individual filename pattern.
  Its activity/existence qualifications stay in evidence, not appended to the
  location column. Operational log contents are unnecessary.
- Identical product/destination rows on one host are merged for presentation;
  all evidence, original rows and edit keys are retained. Different products,
  hosts, directories and filename patterns remain distinct.

Executable regression contract:
`tests/test_sas94_log_destination_contract.py`, including positive/negative
location tests, source isolation, alternatives, variable/base resolution,
deduplication and inspection of the actual generated DOCX table and highlights.
`tests/test_sas94_observed_log_directories.py` retains the inventory provenance
checks and verifies that its diagnostic qualification remains internal.

The original template structure, introduction and table styles are unchanged.
Historical case-specific approvals below are records of those deliveries; they
are not defaults for new installations.

## v42 — logical application names

December 2026 naming amendment: `PRODUCT_NAMES.md` and the shared deterministic
catalogue replace the generic readable-identifier fallback described below.
Unknown/custom identifiers remain literal; verified component aliases use their
canonical names. The following delivery history does not override this rule.

The operator requested logical names instead of WAR identifiers, removal of
the `(SASServer...)` suffix, and explicitly allowed name inference. Only the
33 application-name cells changed from v41; all log paths, 61 rows and existing
operator assumptions are retained. WAR and instance identifiers remain in the
mapping, so display-name changes never change installation or logging evidence.

`assets/web-application-names.json` supplies reusable presentation aliases.
The resolver uses host-bound `webapp.<identifier>.legal.name` values first,
through the catalogue's explicit WAR/property associations. Otherwise it uses
a catalogue label supported by a recorded context root, or a readable known
identifier. Unknown applications receive a readable identifier with explicit
inferred status. No name is used to infer a product licence, runtime state or
individual log filename. Catalogue associations are not claimed as observed
deployment relationships. Conflicting source names are recorded, not discarded.

For this Pre-production delivery: 18 labels use recorded legal names, 11 use
recorded context roots and inferred logical labels, and 4 use catalogue-only
labels (Authorization Services, Identity Services, Principal Services and
Default Theme). The original identifiers, each naming basis, source hashes and
property locators are in `Logical_Application_Name_Changes.json`.

Delivery: `cases/sas94/LLoydsLex/reports/preproducao-v42-logical-application-names/`.
31 focused tests passed. No additional collector release is required; 5.2.20
already retains the Metadata legal-name and context-root properties. Production
remains at its own v39 review; no Pre-production inventory was transferred.

## v41 — every inventoried Web application, with explicit owner assumptions

The owner requested the individual application rows that were absent from the
product-level table. The Pre-production v41 report retains the original 28 rows
and inserts 33 additional rows under the corresponding Web application instance:
20 under SASServer1_1, 2 under SASServer2_1 and 11 under SASServer12_1. These are
exact WAR identifiers from the inventory, not guessed commercial product names
or individual log filenames. `LogData.web_application_rows` joins each full
instance root to its own host-bound setenv application-log property, including
custom names and replicas. Missing or conflicting destinations remain yellow.

The operator also explicitly accepted the 14 existing provisional paths for
this review. Their highlighting is removed and their mapping status is
provided/manual with verification_status=owner_assumption_pending_collection.
This does not convert assumptions into independent evidence or apply them to
other customers. The underlying collection is unchanged; owner acceptance is
recorded separately in `Owner_Log_Path_Assumptions.json` in the delivery.

Collector 5.2.20 adds explicit source rules for Scheduling configuration and
launchers, Remote Services launchers/wrapper, and WIP Data Server launchers.
The existing Metadata/Compute/Object Spawner XML rules are retained. Journal
data is inventoried only. Per-source technical extracts are stored under
`evidence/configuration/`; unsupported Shell expressions remain partial and
original credentials/scripts are never executed or exported indiscriminately.
Discovery separately exports WAR boundaries and log directories, independently
of the bounded component-detail arrays, and the report importer accepts both.

118 focused tests passed, including an actual /bin/sh run with no Python in
PATH, source extraction, WAR inventory, journal-content exclusion, host and
instance separation, and unchanged source files. This is fixture validation,
not a real SAS installation test. Delivery:
`cases/sas94/LLoydsLex/reports/preproducao-v41-all-web-applications/`.
Production remains v39 because the supplied WAR inventory is Preprod-bound.

## v40 — use sufficient inventory evidence before requesting more files

For a directory field, an explicit configured destination or an exact
host-bound inventory entry is sufficient. Logging XML is requested only for
a missing destination, conflicting sources or an unresolved individual-file
association. A blanket request for all logging configuration is unnecessary.

`parse_log_path_inventory` explicitly projects a supplied path inventory into
listed log directories and WAR-to-instance observations, retaining source lines
and hashes. The caller must establish host/environment ownership. The mapper
can now fill an otherwise missing SAS Web Server directory when its exact
component log directory is listed. It does not invent access/error filenames.

The Pre-production v40 review fills `/app/sas/config/Lev2/Web/WebServer/logs`
from inventory line 112802. Ten previously provisional directory prefixes are
also listed in that inventory. Their directory text is no longer yellow, but
their filename/pattern associations remain yellow and provisional. Three Remote
Services paths and the Metadata journal path remain fully yellow. The original
28 rows, static text, other cells and other sections are preserved.

The same inventory directly identifies 33 WAR directories: 20 in SASServer1_1,
2 in SASServer2_1 and 11 in SASServer12_1. These observations are supplied in
`Web_Application_Inventory.json` and `Inventory_Log_Mapping.md`; product mapping
still uses registry/DocB/setenv evidence. Similar names alone do not establish
individual Log4j-file ownership. No Production inventory or laboratory path
was substituted, and no current service state was inferred.

Delivery: `cases/sas94/LLoydsLex/reports/preproducao-v40-inventory-log-mapping/`.
35 focused tests passed. DOCX preservation and PDF visibility are checked by
the delivery validation. No collector package change is required for this
report-side inventory projection; the portable release remains 5.2.19.

## Individual Web log collection — collector 5.2.19

The logging configuration directory is evidenced by
`-Dcom.sas.log.config.url=file:////app/sas/config/Lev2/Web/Common/LogConfig`
on line 16 of each Lloyds Preprod `Collect_Info/Preprod/setenv*.sh`.
The three Production files independently specify Lev1. The collector retains
this local URL as structured configuration; it never sources the scripts.
`cases/sas94/inventario_sas.txt` lines 475-507 identify the corresponding
`*log4j*.xml` filenames. The directory reference and filename inventory do not
provide the actual XML contents or prove current file accessibility.

Within selected roots, the collector extracts supported Log4j 1 appender File
and rolling-policy patterns, plus Log4j 2 fileName/filePattern destinations.
Each record retains source file, line/XML locator, host, collection time and
hash when available. Variables and rotation tokens remain literal; no external
DTD or entity is loaded. Configured destinations have existence_verified=false.
Unsupported schemas remain partial. External configuration roots must still be
provided through the initial additional-path questions; URLs are not followed.

`Web/Logs/*/*` is inventoried within scan limits, including custom instances,
rotated and compressed files. Inventory records names, sizes and collection
provenance; it does not export file modification timestamps. Content analysis
of recognized logs defaults to 7 days, 2 MiB per log and 16 MiB total, recording
severity counts and source line numbers rather than raw lines. Old/oversized
files remain inventoried with omission reasons. Compressed files are not read
or decompressed. Inventory alone does not associate arbitrary log filenames
with products or establish installation health.

Validation: 127 focused tests passed; the released archive also passed actual
POSIX Shell collection with Python absent from PATH and import/integrity checks
using synthetic files. No real SAS/JVM or customer-server execution was performed.
The actual Lloyds logging XML contents remain to be collected. v39 reports were
not regenerated as part of this collector change.

Latest source review: [Utilities from a non-Lloyds installation](UTILITIES_REFERENCE_REVIEW.md).
Collector 5.2.16 retains additional log and web-assignment settings; no values
from that installation were applied to the Lloyds documents below.

## Verified Lloyds Web application log roots — 11 November 2026

### v39 — directories on the individual application rows

The owner clarified that application/product rows must display their own
assigned Web application-log directories, rather than leaving this information
only on generic SAS Web Application Server rows. `LogData.web_product_logs`
now reuses the installed-product/Metadata assignment resolver from 4.1.8 and
joins it to the host-bound local instance paths already parsed from setenv.

For the current Lloyds evidence, the six previously missing rows are:

| Product | Assigned local instance |
|---|---|
| SAS Deployment Backup and Recovery Tool | SASServer1_1 |
| SAS HTML Application Themes | SASServer1_1 |
| SAS Web Application Themes | SASServer1_1 |
| SAS Environment Manager Mid-Tier | SASServer2_1 |
| SAS Studio Mid-Tier | SASServer2_1 |
| SAS Visual Analytics Services | SASServer12_1 |

Each uses the corresponding explicit `/app/sas/config/Lev2/Web/Logs/<instance>`
or `/app/sas/config/Lev1/Web/Logs/<instance>` value from its own environment.
The source chain is registry product ID/name, DocB configured component and
DependsOnComponents edge, `webappsrv.<product>.server`, enabled server name,
same-host CATALINA_BASE and `config.lev.web.appserver.logs.dir`. No individual
log filename is created. Standard SASServerN_M replicas match the full logical
SASServerN name; custom names match exactly. All matching local replicas are
retained, and SASServer1 cannot match SASServer12 or a remote host. Existing
product-specific destinations take precedence over shared directories.

Both v39 reports change exactly these six cells from v38. Other rows, standard
text, table formatting and other sections remain unchanged. Fourteen existing
Utilities proposals remain yellow. SAS Web Server Configuration remains missing
because its Apache logs require independent evidence; it must not receive a
Web application directory. Source locators/hashes and all substitutions are in
each delivery's `Application_Log_Changes.json` and `Application_Log_Mapping.md`.

43 selected tests pass, including Metadata/registry joins, replicas, custom
names, disabled/missing assignments, host separation, full/targeted rendering
and existing Shell collection. This change needs no further collector release:
5.2.18 already exports the selected Metadata relationships and JVM log property.
The new work connects them on the report side. SAS runtime/appender behavior
and actual product log files remain outside the local validation.

The actual Lloyds `Collect_Info/Preprod/setenv1_1.sh`, `setenv2_1.sh` and
`setenv12_1.sh` each declare the following JVM property on line 16:
`-Dconfig.lev.web.appserver.logs.dir=/app/sas/config/Lev2/Web/Logs/<instance>`.
The corresponding three Production files declare their own `/app/sas/config/Lev1`
paths on line 16. Instances are SASServer1_1, SASServer2_1 and SASServer12_1.
These are explicit configuration values from each environment, not adaptations
from the non-Lloyds Utilities reference or inferred conventional paths.

The same line supplies `-Dcom.sas.log.config.url=file:////app/sas/config/LevN/Web/Common/LogConfig`.
The original files must be read as text, never sourced or executed. The shared
application-log root is distinct from the instance/container directory
`Web/WebAppServer/<instance>/logs`. The v35-v37 mapping of only the latter was
incomplete for Web application logs. Configured values do not prove current
directory existence or actual log creation. Individual product log filenames
and appender overrides still require the corresponding logging XML content.

The owner-bound Pre-production `cases/sas94/inventario_sas.txt` lists `Web/Logs`
at line 584 but no `Web/Logs/SASServer*` descendants. It lists the relevant
`Web/Common/LogConfig/*log4j.xml` filenames at lines 475-507, including
SASDeploymentBackup, SASEnvironmentMgrMidTier, SASStudio and SASVisualAnalytics.
That inventory is a fallback source for file existence, not for their contents.

Collector **5.2.18** retains this literal JVM property in structured configuration
alongside CATALINA_BASE. Both the offline source parser and the portable Shell
collector feed the same report resolver. The resolver joins the two properties
only within the same host, source path, hash and source group; no fixed instance
number or directory convention is assumed. Conflicting values remain unresolved.
Recorded application-log roots take precedence in the report's per-instance
row; any container-log inventory remains separately attributed in its mapping.

The v38 deliveries (`preproducao-v38-web-application-logs` and
`producao-v38-web-application-logs`) revise exactly three path cells from v37.
Those cells no longer need yellow highlighting; the 14 owner-authorized
Utilities proposals remain yellow and unchanged. Other body XML, table cells,
labels, table properties and DOCX ZIP members are preserved. The evidence bundle
remains Lloyds-only; the provisional display overlay remains separate.

Validation includes direct parsing of all six actual Lloyds setenv files,
77 passing focused tests, custom instance names, multiple host ownership,
conflicting snapshots, unsafe/unresolved paths and actual Shell collection
without Python. Additional regression and extracted-package results are recorded
under `diagnostics/operations/sas94-web-logs-v38-20261111/`. No customer SAS/JVM
runtime or actual log directory was accessed during these checks.

# 4.1.6 — Location of SAS log files

This implementation preserves the original introduction, two-column table,
product labels and styling. The original Word is only a presentation reference.
Only recorded destinations or filenames are populated. Single Machine combines
applicable products; Multi-Machine requires host ownership evidence. A query
host must never be treated as the owner of all returned Metadata objects.

`app/platforms/sas94/log_locations.py` implements both full generation and:

```sh
.venv/bin/python -m app.cli sas94 log-locations COLLECTION.json BASE.docx NEW_DIRECTORY
```

Targeted revision replaces only the body between the log-location heading and
the following port-assignment heading. Other body XML and all other ZIP members
are checked byte-for-byte. Existing outputs are not overwritten.

## Evidence rules

- Absolute configured destinations retain the exact value, including rotation
  tokens. These are configuration observations, not current filesystem tests.
- Relative filenames/patterns retain the exact recorded string and remain
  yellow because the absolute destination is unresolved. This does not mean
  the filename was guessed. No conventional directory is silently prepended.
- `To be confirmed` in yellow means no destination was supplied for that product
  or instance. Installation registry evidence selects applicable original rows;
  it does not supply runtime log paths.
- Web Application Server instances come from recorded `CATALINA_BASE` or local
  component discovery. No fixed list of SASServer numbers is used. An exact
  instance `logs` listing confirms that directory, without inventing `server.log`.
- Local appender evidence is assigned only through the owning configured
  component's original source path. Unassigned records remain in diagnostics.
- Notes are parsed through a key/class/type allowlist. Never export raw TextStore
  or interpret `Logon`, `LogConfig`, configuration-error HTML or licence files
  as runtime log destinations.
- Conflicting values for a component/property stay unresolved. Provenance
  includes source path/hash, XML locator, property name/internal line,
  component ID, host association and collection time when actually supplied.

## Sources and collection requirements

| Product / component | Selected source | Field or collection target | Remaining check |
|---|---|---|---|
| Metadata | LogicalServer Notes | `iomsrv.metadatasrv.{journal.log.file,log.file.name,console.log.file.name}` | Collect the component `logconfig*.xml`, OMA/configuration and launcher path references; do not assume a relative journal base |
| Object Spawner | ServerComponent Notes | `spawner.objectspawnr.{log.file.name,console.log.file.name}` | Collect local `logconfig*.xml` and startup configuration |
| Workspace | LogicalServer Notes | `iomsrv.workspacesrv.log.file.name` | Collect each context's Workspace `logconfig*.xml` |
| Pooled Workspace | LogicalServer Notes | `iomsrv.workspacpool.log.file.name` | Collect each context's Pooled Workspace `logconfig*.xml` |
| Stored Process | LogicalServer Notes | `iomsrv.storprocsrv.log.file.name` | Collect each context's Stored Process `logconfig*.xml` |
| DATA Step Batch | ServerComponent Properties | `LogDir` | An explicit directory is sufficient for this table; active batch use is a separate check |
| Scheduling | LogicalServer Notes | `iomsrv.ossrvsched.log.file.name` | Collect scheduling configuration and original log directory inventory |
| WIP Data Server | ServerComponent Notes | `iomsrv.webinfdsvrc.{log.file.name,console.log.file.name}` | Collect local logging and PostgreSQL configuration; retain actual leading underscores |
| Foundation Services | SoftwareComponent `jps` Notes | `services.rmi.{log.file.name,console.log.file.name,wrapper.log.file.name}` | Collect `wrapper.conf` and logging configuration for absolute destinations |
| Information Retrieval Studio | SoftwareComponent `txainfretsrv` Notes | `txainfretsrv.log.dir` | Explicit absolute directory; no live health claim |
| WIP / Content Server | SoftwareComponent `webinfpltfm` Notes | `webinfpltfm.jes.persistence.log.dir`, `iomsrv.httpserver.logs.dir` | Other application-specific destinations may still require their logging configuration |
| Web Application Server | Instance discovery and inventory | Each actual instance's `conf/`, logging configuration and `logs/` | A collected `setenv.sh` alone does not prove a `logs` directory or `server.log` |
| SAS Web Server | Local Apache configuration | `ErrorLog`, `CustomLog`, include references and original directory inventory | Interpret recorded paths; do not assume active HTTP service |
| Other installed original-table products | Own web/application logging configuration | `Web/Common/LogConfig/*log4j*.xml`, per-instance configuration and selected log observations | Do not copy versioned filenames from the template or assign a generic appender to an unproven product |

## Collector 5.2.15

The existing interactive questions suffice. No new prompt, Python requirement
or mandatory external tool is introduced. The Shell still runs as
`sh collect_sas94.sh`; the operator chooses the output directory and SAS paths.

The generated Metadata SAS program additionally projects the selected Note
properties as `LogLocation:<property>` and allows the Batch `LogDir` Property.
It retains bounded Note reads, query budgets, safe-value filtering and private
session cleanup. The AWK adapter checks property ownership/type/class before
accepting values. The report importer joins Batch Properties and server/machine
associations. Remote objects require their own host-scoped collection.

The local parser now exports `-log` and `LogDir` as structured destinations.
The mapper also consumes the existing selected Apache, Java wrapper and
PostgreSQL log fields. The local parser now accepts the SAS
`logging:configuration` root with the SAS logging 1.0 namespace and unqualified
appender/param children. Arbitrary namespaces, DTDs and unsupported schemas
remain explicit parser limitations. XML appender patterns were already present
but the SAS namespaced root was previously rejected; the new executable Shell
test exposed and verified this correction.

Collection remains bounded by existing file/depth/time/volume limits. Absence,
permissions and unsupported formats remain partial, and no log path is evidence
that a service is healthy. No raw log text or credentials are added to this flow.
Product attribution for unfamiliar logging schemas remains a report-side gap;
collection/export success must not be described as complete report coverage.

## Lloyds v35 verification

Each environment uses its own `Collect_Info/<environment>/DocB_SoftwareComponents_05NOV2026.xml`.
The owner-attributed `cases/sas94/inventario_sas.txt` additionally confirms the
three Pre-production instance log directories. Its collection timestamp was
not supplied. Earlier Production Lev1 confirmations applied only to the
approved 4.1.4 list, and are not extended to these new log destinations.

| Environment | Table rows | Absolute locations | Recorded relative names/patterns | Missing destinations |
|---|---:|---:|---:|---:|
| Pre-production | 28 | 7 | 14 | 7 |
| Production | 28 | 4 | 14 | 10 |

The 14 relative names/patterns are yellow for base-directory verification.
Missing product destinations include Deployment Backup/Recovery, Environment
Manager Mid-Tier, HTML Themes, Studio Mid-Tier, Visual Analytics Services,
Web Application Themes and Web Server. Production also needs the three Web
Application Server instance log directories independently recorded. These
counts measure table mapping, not exhaustive installed-product log coverage.

Deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v35-log-locations/` and
`producao-v35-log-locations/`. Each contains Word, full PDF, focused
`Log_Locations.pdf`, structured sources, source mapping and preservation checks.
Diagnostics and reproducible generation/validation scripts are in
`diagnostics/operations/sas94-log-locations-v35-20261111/`.

Validation includes source parsing, full and targeted generation, custom
instances, host isolation, conflicting values, secret omission, POSIX Shell
execution without Python and package import. Metadata CSV tests are simulated;
no SAS engine or live Metadata endpoint was available. The new SAS query must
still be checked on a real authorized SAS installation. Stop before 4.1.7.

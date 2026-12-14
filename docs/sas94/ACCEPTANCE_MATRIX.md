# SAS 9.4 consolidated acceptance matrix

Normative supplement to [Report Rules](REPORT_RULES.md), 13 December 2026.
IDs follow the owner's consolidated review. All rows apply to Single Machine,
Multi-Tier, Grid including additional nodes, and combined roles unless the
scope column restricts them. A component applies only on its evidenced owner.
Implementation names are under `app/platforms/sas94/`. Test names abbreviate
`tests/test_sas94_*.py`. A means `acceptance`. Coverage identifies relevant
fixtures, not a claim that every referenced suite ran. Checked means focused
synthetic or private field checks. Visual means implemented with Word review
pending. Retained means existing behaviour reused without fresh full validation.
Open and gap identify outstanding work and missing evidence respectively.
No row signifies final owner acceptance.

| ID | Required behaviour | Prior cause or classification | Shared implementation or correction | Scope | Coverage | Status and remaining limitation |
|---|---|---|---|---|---|---|
| C01 | Adapt original SAS template to the evidenced installation | Prior successful generation still had content defects | report, document_validation | All | document_validation | Retained, final replay pending |
| C02 | Keep IDs, historical decisions and shared tests across architectures | Older presentation assertions conflicted with owner review | AGENTS.md, REPORT_RULES.md, this matrix | All | Review affected IDs on every change | Documented, private Closed reference unavailable locally |
| C03 | Deterministic processing without AI or customer constants, preserve source identities | Existing evidence contract | evidence, report, shell_collection | All | A, architecture | Checked selected source references, full gate pending |
| C04 | Natural flow, readable widths, repeat headers, allow long rows, preserve fonts, numbering, TOC and page fields | Fixed widths, pagination and keep rules | report formatting audit, remaining_sections, cover, physical_diagram | All | A, service_presentation, document_validation | Visual, check long paths, URLs, headings and blank pages across renderers |
| C05 | All products before coherent Prepared for, name, optional logo, version and date block. Preserve proportions for wide, tall and square logos | Anchored artwork and reserved space | cover inline scaling and paragraph flow, original acquisition | All | cover, cover_catalogue, branding_deployment | Visual, check short and overflowing covers and absent logos |
| C06 | Resolve installed order first, then matching number, date, description, revision or ship event and Internal Reference | Commercial file gap in older captures | Existing commercial and order_summary parser, shell_collection, order evidence | All | A commercial projections | Checked XML and HTML synthetically. Gap for absent commercial metadata. Never derive from timestamps or maintenance |
| C07 | Distinguish installed order, active per-host SETINIT and supplied SID. Preserve distinct sites and products, never substitute unknown runtime products | Supplied inventory first and ambiguous summary | licensing report groups, general_summary, existing entitlement resolution | All | A, setinit_products, licensing | Checked site priority, missing runtime remains unproven |
| C08 | Metadata, Compute or controller, additional nodes, Middle Tier, others. One chapter per machine. Show evidenced roles and distinguish configured from running | Web database implied Middle Tier, separate forced pages | architecture component roles and order, physical_diagram, report | All | A, architecture, physical_diagram | Checked roles, visual for sparse and large panels. No inferred connections |
| C09 | Label historical Depot, Plan, supplied and applied SID separately. Share verified resources once with source ownership | Local-only SID display and unnamed gaps | installation_distribution, existing shared plan resolution | All | A, deployment_evidence | Checked three references. Gap for applied SID |
| C10 | Distinguish SASHome and local Foundation root, executable, configuration. Yellow only for uncertain values and C18 | Inconsistent applicability and provider status | general_summary, existing registry and field status | All | A | Checked. Inferred executable, hotfix and provider still require evidence |
| C11 | Bind installed bundle to unique local XML path, deduplicate and explain absent tables | Timestamp mismatch between current generation and capture | registry_details reuses verified receipt, product_folders, document_validation | All | A, product_folder_contract, product_folder_review | 444 current TXT associations verified against XML. See latest replay evidence for prior inventory discrepancy |
| C12 | Show distinct relevant component names and actual local paths including custom files, exclude binaries | Inventory path not joined to custom selection | key_configuration uses same-host inventory and source_selection | All | A | Checked 58 confirmed, no missing projected custom path |
| C13 | Separate vendor, generated, owner-confirmed, current and unknown. Never learn a default from edits | No verified original baseline | configuration_baseline snapshot, context_for, compare | All | A comparison | Checked synthetic only. No approved references bundled |
| C14 | Detect meaningful customisations on their original host | Missing projections for active instructions | shell_collection, remaining_data, custom_configuration | Applicable components | A, custom_configuration | See component register below |
| C15 | Exclude unchanged defaults from custom tables, retain observations | Populated options alone triggered display | custom_configuration, configuration_baseline | Applicable components | A, custom_configuration_snapshot_scope | Checked below. Future verified changes remain eligible |
| C16 | Compare safe active statements, ignore syntax-only noise, examples and empty assignments, never execute code | Missing syntax and comparison path | configuration_baseline, existing native parsers | All | A multiline, compatibility, changes | Checked supported subset. Open for arbitrary syntax, unbound generated values and original references |
| C17 | Type, File Directory, Filename, Change Text, Reason for Change. Group by file, redact secrets, preserve certificate paths. Use Modification only with proof, otherwise Current setting, no invented reason | Unfiltered settings and restrictive widths | custom_configuration, remaining_sections | All | A, custom_configuration | Checked content subset, visual for long groups |
| C18 | All configured WAS Xmx and Xms per instance, numeric order, yellow, no fabricated options | Preserve approved exception when filtering JVM defaults | custom_configuration, product_names, remaining_sections | WAS only | custom_configuration, A | Checked six pairs. Individual edits unproven |
| C19 | Five-column service contract below, no generic warning in Word | Technical evidence annotations leaked into display and stat expanded incorrectly | service_details, service_order, remaining_sections, existing inventory | All | A, service_quality, service_operand_review, service_coverage_document, service_presentation | Checked 28 services. Gaps for operands and accounts. Visual pending |
| C20 | Use verified Web Server logs directory, retain PostgreSQL filename, group WAS by instance, remove duplicates and binaries | Stale display_value retained the filename | log_locations.report_projection synchronises value and display_value, preserving configured_file and provenance | Applicable services | A web logs, log_destination_contract rendered cell, grouping and PostgreSQL | Corrected and checked on three rendered tables. Word review pending |
| C21 | Omit unconfigured WAS tables. Keep custom mappings and unknown WAR evidence without guessing. Numeric instances across configuration, services, ports, mappings, diagrams and logs | Lexical ordering in several projections | product_names.instance_key, existing log grouping and applicability | WAS only | A, report_applicability | Checked ordering examples, full mappings pending |
| C22 | Omit entire empty solution chapter and TOC entry. Require real VA deployment. Preserve later chapter numbering | Mandatory parent and placeholder even without solutions | remaining_sections, report, document_validation | All | report_applicability, document_validation | Checked positive and negative. Rebuild numbered document if a previously omitted chapter becomes applicable |
| C23 | Prefer verified external equivalents. Preserve distinct endpoints, unmatched internal URLs and Environment Manager host and port | Exact URL comparison missed equivalent interactive paths | url_audience and existing interactive path catalogue | Web applications | A external pairs | Checked two duplicate pairs, retain ambiguous mappings |
| C24 | Preserve all original requirements, saved answers, versions, diagnostics and strict source ID and digest gate | Existing contracts including LSF and architecture provenance | report, review, jobs and original checklist | All | A, document_validation, service_presentation | Retained. Selected projections checked, no new production processing |
| C25 | Defer platform detection, cancellation, concurrency and performance | Separate platform work | REPORT_RULES future processing requirements | Both platforms | Future integration | Deferred, no runtime changes |
| C26 | Use private read-only inputs, targeted tests and shared code | Cost and confidentiality controls | Local projections and synthetic fixtures | All | Handover run record | No complete private replay |
| C27 | Validate focused behaviours without page-count assertions | Renderer differences | Tests listed per row | All | Handover run record | Partial, Word and final replay pending |
| C28 | Maintain matrix and handover, separate evidence from approval | Historical decisions scattered | AGENTS.md, REPORT_RULES.md, HANDOVER.md | All | Documentation review | Updated, CI failure outstanding |
| C29 | Report changes, reuse, gaps, test status and Git state | Delivery control | HANDOVER.md and final summary | All | Git checks | Local only |

## C20 correction after the accepted replay

Always check the rendered Web Server destination cell against its verified
directory. Preserve the configured filename internally and honour manual
values. Four focused tests passed, including a regression that failed before
the correction. Re-rendering only the three log tables from saved evidence
changed exactly one destination among 56 rows. All six PostgreSQL filenames,
WAS grouping, remaining cells and sources matched. Publication blocker cleared.
The archived draft below predates the fix. Owner Word review remains pending.

## Final isolated replay · 13 December 2026

This status supersedes earlier component and replay results. One complete local
generation succeeded as a draft. C20 failed in this draft and was subsequently corrected above. No new
production or Microsoft Word acceptance. Page numbers below locate observations
in the local Writer output only.

| IDs | Final evidence and remaining limits |
|---|---|
| C01–C03, C24 | Original archives unchanged. Shared workflow completed with 114 file hashes verified, authenticated download identical, formatting and identity passed. Zero violations in 5,362 references for 2,466 confirmed fields. Existing answer and version history protections retained, no production revision exercised. |
| C04–C05 | Writer overview of 81 pages, 64 correct TOC links, no blank pages or visible overlaps found. 31 products on page 1, coherent identification and fallback logo on page 2. Reviewed table flow and repeated headers. Metadata service introduction on page 38 precedes the table on 39. Live logo and Word layout pending. |
| C06–C07 | Installed order confirmed. Two host runtime groups precede three separately labelled supplied groups. Redundant contracts site hidden. Exact commercial date absent, revision and Internal Reference incomplete. |
| C08–C10 | Architecture overview plus two panels on page 12 and third on 13. Metadata, Compute with Grid controller/node and database, then Middle Tier. Three independent installation and configuration chapters. Three Depot and Plan references, two shared SID references, application unverified. Middle Tier Foundation fields inapplicable. Two inferred executables still highlighted. |
| C11–C12 | All 444 rendered product/path pairs matched host, receipt, current membership and original XML location with matching hashes (188, 200, 56). All 58 key file rows matched their owners and paths (6, 38, 14). |
| C13–C18 | Four, ten and six current settings rows. Verified TLS, home creation, Spawner, DATESTYLE, logical OLAP, local Foundation and authentication entries. No listed unchanged defaults. Six highlighted WAS pairs match owner examples in numeric order. CONNECT Spawner and historical baseline limits remain as below. No candidate promotion. |
| C19 | 28 services (3, 11, 14), five columns, matching mapped cells, numeric WAS order, clean account and dependency labels, blank LSF dependency and no generic coverage warning. Accounts and operands remain incomplete where unverified. |
| C20 | Historical finding. PostgreSQL filenames retained. In 4.3.6 on page 65, the Web Server cell still displays ftp_error.log. log_locations.py:959 projects the parent into value while :1077 prefers stale display_value. Verify the actual rendered cell in the next focused check. |
| C21–C23 | 97 ports and 19 WAS mappings confined to applicable machines. Empty solution chapter absent, subsequent numbering intact. 30 distinct URLs including one Preferences and one Stored Process endpoint and retained Environment Manager host/port. |
| C25–C29 | Deferred work untouched. One replay, no full suite or further processing. Publication was withheld for this draft. No new Actions run. |
| Original 1–16 | 1–5 order, personnel, release, licence and media checked above with customer, environment and author present and author in SAS personnel. 6–8 summary, paths and ownership checked. 9 repository rows 1/0/2 with partial evidence. 10–12 application, service and port checks above. 13–14 account and group cells present. 15–16 solution and URL checks above. No blanket owner approval. |

## Focused follow-up to the failed replay · 13 December 2026

| IDs | Permanent check and latest status |
|---|---|
| C04, C17 | For the 4.x.9 File Directory cell use the catalogue prototype at original body index 372, never the last table sharing its headings. Keep centred vertical alignment at 25% for Change Text longer than 90 characters and 30% otherwise. Validate computed grid and column properties independently per table. Metadata and Compute fragments reproduced the former rejection. All 17 isolated section checks passed after correction. The custom_configuration test covers both widths and rejects wrong alignment, foreign widths and grid edits. |
| C05, C08, C19 | Expanded synthetic cover, inline architecture, service row pagination and forbidden formatting mutation checks passed. Final visual review pending. |
| C24 | Persist private formatting failure property, structural coordinates, prototype and rule only. No raw content or attributes. Verified through tests/test_worker_diagnostics.py. Strict provenance unchanged. |
| C27–C29 | Nine focused checks and one Grid integration test passed locally. Only the five-machine test uses 60 s per revision and still fails on error. Previous CI timed out during verification, with no evidence of a separate worker exception. No new CI or customer replay. All remaining end-to-end and original checklist gates remain open. |

## Historical failed consolidated replay evidence · 13 December 2026

This run supersedes pending-replay wording above. Prior checks remain component
evidence. The single authorised local run stopped at the formatting audit.
No final report exists. See HANDOVER.md for timing, traceback and CI details.

| IDs | Latest validation and limits |
|---|---|
| C01–C03, C24, C26–C29 | Three v5.2.58 archives matched by hash. Extraction and preparation completed. Internal validation failed in report.py:850 called from :1379. Strict source checks, final identity, pagination, verification, publication and download unreached. No completed report or owner approval. |
| C04–C05, C08 | Formatting property mismatch, exact property unknown. Offline logo unavailable. Cover, blank pages, architecture, machine order, independent chapters, headings and TOC cannot be judged visually. Local Writer and Microsoft Word review outstanding. |
| C06–C07, C09–C10, C12, C17–C23 | Earlier evidence and synthetic checks only. Order, licences, resources, Foundation, key files, custom table, highlighted heaps, service presentation, logs, mappings, solution omission and URL results unverified in a final document. |
| C11 | Independently read the current DeploymentRegistry.txt and hash-checked original registry.xml per archive. All 188, 200 and 56 platform/product/version identities matched a unique INSTALL version with one nonempty location. These are 444 product associations, with 30, 42 and 48 distinct path strings per host. No rendered row comparison was possible. The earlier 28 unresolved inventory observations cannot be counted as additional unmatched current TXT identities. |
| C13–C16 | All 8,670 private records still unverified, including 22 quarantined and 8,648 candidates. None promoted. Original-reference and CONNECT limitations remain. |
| C25 | Deferred unchanged. |
| Original 1–16 | All remain in force. No final-output acceptance for any of the sixteen. Earlier field and synthetic findings remain as recorded. |

## C13–C18 component register

Each row inherits C13–C18 implementation, topology and tests. The evidence
column records private field checks, never generic installation defaults.
Owner attribution for this case excludes files from baseline consideration.
Generic reports require an attributable declaration or a compatible verified
comparison before labelling a change. Retain all other evidence privately.

| ID | Component and requirement | Previous gap and shared correction | Validation and limit |
|---|---|---|---|
| C14.1a | Metadata sasv9_usermods.cfg TLS, encryption, certificate and private key paths, objectserverparms, trusted peers and known host | Partial field extraction, group selected active options | Checked four options and related references, no key contents |
| C14.1b | level_env_usermods.sh home creation | Missing shell projection, recognise active SASMAKEHOMEDIR | Checked on Metadata and Compute |
| C14.1c | Foundation utilities sasauth.conf and OS PAM sasauth | Reuse authentication and module parsing on each host | Both checked on Metadata and Compute, omitted arguments remain private |
| C14.2a | Object Spawner usermods certificate home, certificate, key, CA chain and USERMODS TLS arguments | Missing variable expressions, select active assignments | Checked five assignments. Comment present, original disabled instruction unproven |
| C14.2b | ObjectSpawner.sh SPWNNAME and CMD_OPTIONS including dnsmatch and sspi | Standard script needs an original for comparison | Current values verified, precise edits open |
| C14.2c | CONNECT Spawner and Server TLS, CA and USERMODS_OPTIONS | Usermods projection reused | Synthetic checked. Server configuration present, Spawner scripts absent from inspected captures |
| C14.2d | Workspace and other application autoexec usermods DATESTYLE | SAS options syntax lacked projection | Two observations checked |
| C14.2e | OLAP logical server objectserverparms | Preserve selected option independently of application name, level and identifier | Verified matching classfactory and servercomponent to server change by inspection. Automatic historical attribution open |
| C14.2f | Foundation sasenv_local OpenSSL, Oracle, ODBC, libraries and environment | Reuse selected expressions | Checked current settings, no blanket edit claim |
| C14.2g | Foundation sasv9_local.cfg WORK, UTILLOC, MEMSIZE and SORTSIZE | Reuse local option parser, separate from standard files | Checked all four |
| C14.2h | Compute authentication and PAM | Same rule as C14.1c | Checked both files |
| C14.3 | Middle Tier Web Application Server setenv.sh | Preserve C18 independently of change proof | Six instances individually checked, original values unavailable |
| C14.4 | Quarantine custom files, retain other candidates privately | No trusted original in captures | 22 excluded from broad inventory, no candidate promoted |
| C15.1 | Metadata agent wrapper heap, Metadata memory, standard Foundation WORK and memory | Retain standard observations outside changes | Verified omitted |
| C15.2 | Compute agent heap, OLAP standard and trace memory, standard Foundation WORK and memory | Same classification without value constants | Verified omitted |
| C15.3 | Middle Tier Remote Services heaps and Environment Manager agent, server wrapper and setenv heaps | Require evidence of change outside C18 | Verified omitted |

A baseline records release and maintenance, revision when available, OS,
product, component, role, relative path, provenance, SHA-256, classification and
normalisation version. Keep vendor defaults separate from installation-generated
references. Match one verified compatible reference automatically. Reject
incompatible, ambiguous or unverified inputs. Never accept uploaded claims of
baseline authority. Retain private source hashes and locations separately from
reviewed generic fingerprints. Compare additions, changes, removals and disabled
instructions. Suppress stock comments, empty assignments and formatting noise.
Use only verified substitutions for host, home, configuration, level, account,
application and generated ID. Preserve semantic values including ports and TLS.
Current projection covers bounded text inputs up to 256 KiB and selected syntax.
No arbitrary script execution, raw configuration dumps or secrets in Word.

## C19 service contract

Exactly Service Type, Script Location, Operands, Run As and Depends On. Use the
verified local script, supported literal operations, instance labels and only the
evidenced username. Preserve supported remote services. Display dependency names
without explanatory prefixes, OS details, unsupported placeholders or LSF
dependencies. Keep technical evidence internally. Honour evidenced dependencies
and attributed preferences before tie-breaking by Metadata, OLAP, Object Spawner,
CONNECT Spawner, Information Retrieval Studio, JMS, Cache Locator, DIP Job
Runner, applicable databases, Web Server, numeric Web Application Servers,
Environment Manager Server then Agent and Deployment Agent. Retain extra
services dynamically. Order establishes neither startup sequence nor liveness.

## Original checklist crosswalk and deferred work

Original 1, 3 and 4 map to C06–C07. Original 2 stays mandatory under C24,
including automatic customer metadata, author and evidenced personnel.
Original 5–8 map to C09, C10, C12 and C08. Original 9 retains repository
ownership and nonempty presentation under C24. Original 10–12 map to C21,
C19 and C21 including machine ports. Original 13–14 retain user and group
membership, exclusions and FQDN policy under C24. Original 15–16 map to
C22–C23. Retain licence site suppression, nonblocking logos, host-bound review,
answers, published versions, permanent diagnostics and verified original hashes.
Bind targeted revisions to the document's own heading identities regardless of
collection order. Reject ambiguous owners.

C25 preserves the detailed future processing requirements in REPORT_RULES.md.
Avoid duplicate extraction during pre-queue platform detection. Optimise
extraction and evidence processing only in separate work that preserves
correctness and integrity.

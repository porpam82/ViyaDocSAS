# 4.1.10 — Service Created

For current presentation apply [C19](ACCEPTANCE_MATRIX.md) over historical
examples. Keep evidence gaps in review, display only supported account and
service names and leave LSF dependencies empty.

## Configured services on every machine · 13 December 2026

This supersedes earlier controller-only membership rules. Preserve qualified
controller entries and explicit selections. For incomplete inventories use the
same host, capture and level to pair a recognised service control with separate
instance configuration. Bind shared locator settings by directory and port.
An inventory-only observation can confirm a path. Require captured script
identity for source-derived operands and account declarations. Distinguish
configured SERVERUSER from an effective account, and documented guidance from
a local unit requirement. Retain the coverage warning. Unresolved guards and
sourced effects limit startup claims without invalidating independent evidence
of configuration. No installed bundle, remote reference or session launcher
alone qualifies.

## Product correction — December 2026

The current owner instruction supersedes historical case-specific presentation
choices below. Service Type contains only the sourced service display name.
Conditional-flow diagnostics, external-source references and line numbers remain
in evidence, never in the Word cell. Verified script/name fields do not inherit
uncertainty from an unknown effective account or dependency.

The Collector now projects bounded literal public Usage declarations as
`sas.service.actions` with `scope=documented_public_usage`. It retains argument
dispatch labels separately. The shared consumer reconciles both using the exact
script, host, hash and capture; internal tags are never public operands.
Documented multiword arguments require explicit Usage evidence. Without Usage,
only recognized management arguments from the actual dispatch are presented;
completeness remains unproven. No script is sourced or executed for extraction.

Account declarations such as SERVERUSER remain configuration evidence unless
effective identity is independently established. Startup order does not establish
a dependency. Missing fields preserve their independent review status. These
rules are enforced by `test_sas94_service_quality.py` and
`test_sas94_service_usage_projection.py`, including generated DOCX cells and
highlighting. Historical owner-supplied values remain scoped to their own case.

An incomplete startup inventory must remain visible even when the known service
fields are confirmed. The existing paragraph immediately before the table displays
the highlighted standard notice, "Service inventory completeness requires
confirmation." This states that exhaustive coverage is unproven, rather than
asserting that a known service is absent. Detailed causes remain in evidence. Entirely empty coverage rows
are omitted after resolving manual answers; unknown individual fields in a real
service row still remain blank. A complete inventory does not acquire this notice
merely because an account or dependency is unknown. This corrects the interaction
between the historical blank-cell rule and the coverage placeholder; it does not
replace collection or parsing of available service information.

An explicitly operator-added empty row remains available for completion. Its
Service Type shows the existing highlighted `To be confirmed` marker, with the
other cells blank and all five fields still missing. This does not create a
configured service or restore automatic empty coverage rows. Read-only identity
fields and their review notes remain visible; only the computed coverage record
has `review_prompt=false` so it cannot become an ineffective answer prompt.

`test_sas94_service_coverage_document.py` verifies actual generated DOCX content,
preserved manual answers and field highlighting. The publication gate rejects
empty service rows, missing coverage provenance and a missing, misplaced or
incorrectly highlighted coverage notice. An explicit incomplete draft remains
downloadable; it cannot be certified as a complete inventory.

### Public operands and selected helper correction

The normal report acceptance exposed independent omissions: the Collector
rejected a complete label group when it contained a literal dash alias, and the
consumer treated an explicitly partial dispatcher as an exhaustive list. A
unique public Usage list from the exact captured script now remains authoritative
when every dispatcher record declares `complete:false`. Missing projected labels
remain diagnostics; they do not erase documented operands. Untyped legacy
records retain their earlier conservative corroboration rule. No supported
`complete:true` contract establishes exhaustive dispatch. Conflicting Usage,
foreign host, capture or hash evidence cannot enrich the service.

Literal dash arguments retain their exact spelling. A dispatcher-only projection
may present recognized management arguments and prefer an explicitly present
bare form, but cannot invent one from a dash-only label. Custom or multiword
arguments still require literal public documentation. Internal recursive tags
stay outside the Word table.

Closed unrelated multiline strings, continuations and heredocs no longer reject
an entire control file. The bounded lexer skips their contents and resumes only
at a proven boundary; embedded Usage-looking text is never parsed as code.
Unclosed or unsupported boundaries stop collection rather than resynchronize on
apparent declarations. A `#` inside a shell word, including after escaped
whitespace, is not a comment boundary. Public command tables require a complete
recognized literal help block, its own Usage and command headings and literal
rows. A generic `<command>` placeholder is insufficient. Descriptive shorthand
such as `[force-]reload` is not expanded into invented arguments. No help function,
shell expression, sourced script or service control is executed.

The Environment Manager agent wrapper has an explicit selected-bundle contract.
The selector is only the literal `set.HQ_AGENT_BUNDLE` value in the current
wrapper's sibling `conf/rollback.properties`. A missing, conflicting, dynamic,
traversing or ambiguously matched selector cannot choose a helper. A bundle is
never chosen by directory enumeration or its version-looking name. The captured
wrapper, selector and every used helper must share the same host and collection
capture, with exact source hashes and file inventory evidence.

Path resolution also requires the Collector's bounded filesystem observation:
the configured wrapper invocation is absolute, its regular file and ancestor
chain are symlink-free and searchable, and its path has no whitespace. This
observation is tied to the wrapper's source hash and delegate statement line.
Its `fingerprint_stable:true` result requires matching wrapper/ancestor
fingerprints before and after projection and a matching wrapper content rehash;
changing path metadata or bytes cannot establish the binding.
The parser's conditional source contract alone is not a filesystem observation.
Only then can the wrapper parent establish the selected bundle's helper paths.
The `set-property` branch uses `hq-agent-nowrapper.sh`; other arguments use
`hq-agent.sh`. A helper's Usage cannot supply an argument belonging to the other
branch. Missing branch evidence remains explicit partial coverage, not an
invented operand. Helpers enrich the already-qualified outer service; they do
not create extra rows, prove effective accounts or demonstrate service health.

Collection adds only the selected property, the typed wrapper/path contract and
the public technical projection of selected helpers. Original mode also uses
the sanitized property projection. No credentials, raw operational logs, PID
contents or broad helper bundle contents are needed. The normal fresh Collector
archive remains the acceptance source; diagnostic source replay cannot replace it.

| Additional source | Necessary projection and consumer | Scope and minimization |
| --- | --- | --- |
| Current outer agent control | Conditional delegate contract consumed by `service_delegates.py` for 4.1.10 Operands | Existing control read; no execution, new service row or effective-account inference |
| Wrapper path and ancestors | Source-line/hash-bound filesystem observation consumed by the same delegate resolver | Metadata only; requires regular readable file and searchable symlink-free chain |
| Exact sibling `conf/rollback.properties` | One literal `set.HQ_AGENT_BUNDLE` selector consumed by the same resolver | Selected property only in extracts and original modes; ambiguous matches rejected |
| Selected `bundles/<selector>/bin` helpers | Public Usage for the wrapper's corresponding argument branch | Bounded targeted helper reads; no broad backup/cache/bundle payload collection |

### Service names and row pagination

The shared naming catalogue has a separate service context. The qualified
controls display `SAS Web Server`, `SAS Environment Manager Server` and
`SAS Environment Manager Agent`, rather than their deployment configuration
component names. Original evidence values, product inventory names and persisted
manual-answer identities remain unchanged. Presentation normalization occurs
after resolving manual answers; an unrelated custom service name remains literal.
The publication gate rejects a known configuration-component alias reintroduced
into the service-name column.

Generated service tables repeat the existing header on subsequent pages and keep
each compact row together. `cantSplit` and `tblHeader` are constructed in the
WordprocessingML row-property order, without fixed row heights, template
replacement or post-generation XML repair. The formatting audit admits only the
exact header/body service-row prototypes; unrelated row styles remain rejected.
Its existing allowance for unchanged legacy styles remains valid for targeted
revisions that do not regenerate the service table.
These enabled `CT_OnOffOnly` flags omit `w:val`; numeric and generic boolean
spellings are invalid for their schema type. The shared integrity gate and
Microsoft SDK checks enforce this distinction, as recorded in
[DOCX_INTEGRITY.md](DOCX_INTEGRITY.md).

| Acceptance defect | Permanent behavioral regression |
| --- | --- |
| Partial dispatch hiding documented operands; exact dash spelling | `test_sas94_service_operand_precedence.py` |
| Opaque source boundaries, literal help tables and original/extracts archives | `test_sas94_service_operand_lexing.py` |
| Selected helper routing, path observation and capture/hash isolation | `test_sas94_service_delegate_resolution.py`, `test_sas94_service_delegate_collection.py` |
| Service display names, preserved edit keys, row properties and actual DOCX | `test_sas94_service_presentation.py` |

## Current v57 — owner-confirmed dependencies

The owner confirmed the six currently displayed Depends On lists and requested
removal of their yellow highlight. Host-scoped
`report.service_dependencies_confirmed` stores the exact service/name lists.
Only an exact match is confirmed: future changed lists, missing fields and
conflicts retain their review state. Confirmed cells use provided status and
highlight=false; source qualifications and prior review state remain in evidence.
This is explicit owner confirmation, not a new runtime test.

Current delivery: cases/sas94/LLoydsLex/reports/preproducao-v57-dependencies-confirmed/.
Only six dependency highlights and their empty run-property containers changed in
Word. All text, paths, operands, service ordering and other formatting match v56;
other body XML and ZIP resources are byte-identical. All eleven rows retained.
Collector remains 5.2.30; no source collection change is needed.

## Previous v56 operands and Deployment Agent administration

Owner instruction: temporarily use start, stop, status for the listed ordinary
services, and start, stop, stat up for Deployment Agent. The latter's report
control path is now SASHome/SASDeploymentAgent/9.4/agentadmin.sh, composed with the
recorded target SASHome. The previous agent.sh declaration remains in evidence,
with an explicit supersedes reference. No file existence or runtime check is
claimed for this owner correction.

`report.service_operands` is a host-scoped operator declaration. Exact service
values take precedence over a wildcard default; actual collected child dispatch
labels take precedence over these provisional declarations. Multiword stat up
is kept intact. Use component scope for each service/default to keep independent
records distinct in bundle validation. Conflicting declarations remain unresolved.
Do not assume all future services support these actions. The superseded reference
operands stay in previous_assessment with their original sources.

Collector 5.2.30 explicitly searches SASDeploymentAgent/*/agentadmin.sh and keeps
agent.sh when present. Both are read in service_control mode; the report prefers
agentadmin.sh for a same-directory pair to avoid duplicate service rows. All
existing Metadata, Object Spawner, Web instance, WIP Data Server, Environment
Manager, IRStudio, Geode, JMS and Web Server controls retain their collection
rules. Discovered startup/service controls now precede general configuration
reads within the existing budgets. This improves coverage without new prompts.
Scripts are never executed. Outputs are source-indexed selected settings and
argument-dispatch labels, not unrestricted source copies. A stat branch alone
does not prove an up argument; complex multi-argument/delegated syntax remains
partial and requires source review.

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v56-service-operands/.
Only 4.1.10 changed, still 11 rows and approved 22/35/13/8/22 column proportions.
Dependencies, service order and unhighlighted sas Run As values retained. All
operand cells are owner-provided; no live SAS validation. Three source gaps and
five blank displayed dependency cells remain. Collector distributable:
dist/SAS94_Collector_v5.2.30.tar.gz.

42 focused tests passed in 25.18s. They cover actual no-Python POSIX fixture
collection of both agent scripts, priority reads, same-installation de-duplication,
script non-execution, secret sentinel omission, owner scoping and actual-action
precedence. The extracted distributable additionally passed its restricted-PATH
collection/import/hash smoke test. These are local tests, not production SAS tests.

## Previous v55 startup membership and order

Only 4.1.10 changed. The host-scoped operator review excludes Operating System
Services Scheduling Server, SAS Foundation Services and SAS Deployment Tester
Server. Do not globally ban those services: a different customer controller may
explicitly invoke them. The technical inventory and excluded rows remain in the
mapping audit. Later collected membership contradicting an exclusion is reported
as a conflict. Deployment Agent remains the separately requested exception.

All three existing Lloyds Web instances now display Metadata Server, WIP Data
Server, JMS Broker and Web Server. The actual DOCB SoftwareComponent webappsrv
object records per-server JMS URLs and component-level DependsOnComponents
relationships to WIP Data Server and Web Server. Metadata is supplied-matrix
prerequisite guidance. These observations establish configuration/reference
prerequisites, not independently tested blocking dependencies for every JVM.
Cache Locator is recorded at Middle Tier scope; the matrix names it for the
WIP-hosting instance. It is retained on SASServer1_1, but not asserted as a direct
dependency of SASServer12_1 or SASServer2_1 without per-instance evidence.

`service_dependency_assessments` refines earlier guidance through a qualified
statement and a service-name display projection; it retains previous assessment,
source hashes and XML locators. Conflicting reviews are flagged rather than
silently selected. Explicit same-script systemd observations retain precedence.

`service_order.py` orders existing rows by displayed named prerequisites. A scoped
`report.service_order` supplies a source-backed tie-break order; this does not
create dependencies or missing members. Generic Web/Cache family names can order
matching local rows; no relationship between Web instances is inferred. Missing
prerequisite rows and cycles are reported without dropping rows. In this review,
pre/main/mid reference flow and the supplied matrix supply the preferred order.

Current delivery: `cases/sas94/LLoydsLex/reports/preproducao-v55-service-order/`.
11 rows; all sas Run As values unhighlighted; ten reference start/stop operand
cells. Deployment Agent actions remain unknown. Four missing source values and
six blank displayed cells; six yellow dependency assessments. Full PDF remains
45 pages; service review PDF covers 35–36. Approved 22/35/13/8/22 widths retained.

Operands still come from owner-approved laboratory controller child invocations,
not collected Lloyds child-script usage. Exact source lines are in
Operands_Sources.md and the JSON mapping. Do not infer restart/status from parent
controller usage. Future actual child dispatch labels override the reference.

JMS Broker and SAS Web Server have no current control-file rows. Do not invent
those executable paths to satisfy a dependency. Collector 5.2.29 already collects
Web/activemq/bin/activemq and Web/WebServer/bin/httpdctl without requiring an
extension, as well as the controllers and other service control files. The
collector package is unchanged. Metadata/configuration objects do not establish
startup membership on their own.

35 focused tests passed (mapping, exclusions, conflicts, cycles, multi-instance
order, POSIX collection/dispatch and rendering). PDF content/visual checks passed;
other body XML and ZIP resources are byte-identical to v54. No live SAS test or
service script execution. Original sources and previous reports are preserved.

## Previous v54 presentation

The owner confirmed the recorded installer account as the report's Run As value.
`report.run_as_installer_confirmed=yes` is a scoped operator confirmation: sas
remains source-backed and is no longer yellow. It is not a new runtime check;
explicit matching service-manager evidence still takes precedence.

For 4.1.10 only, empty fields render as empty cells instead of To be confirmed.
The evidence value/status/reason remains available in the source mapping. Depends
On uses a separate service-name projection, one explicit name per line; the full
qualified dependency statement and its source stay in `value` and `sources` while
`display_value` records what the Word actually shows. Do not convert generic
"configured prerequisites", "WIP services" or "services under test" into invented
specific names. If the supplied guidance names no service, display a blank cell.
Dependency guidance retains its existing review status; the owner removed yellow
from Run As, not from those dependency observations.

User-approved table proportions: Service Type 22%, Script Location 35%, Operands
13%, Run As 8%, Depends On 22%. Total width remains 10,584 twips; fonts, styles,
margins, static text and other sections are unchanged. Wider name/dependency
columns improve wrapping while all original source paths remain intact.

Current report: `cases/sas94/LLoydsLex/reports/preproducao-v54-service-layout/`.
14 rows; 60 visible values, ten blank cells, six visible yellow dependency cells.
The source mapping still retains 64 values and six unresolved fields. This is a
presentation and owner-confirmation update; collector 5.2.29 is unchanged.

## Previous v53 details and collection contract

The owner supplied the Deployment Agent location as
`SASHome/SASDeploymentAgent/9.4/agent.sh`. Resolve this explicit path declaration
against the unique same-host `sas.home` value. For Lloyds Pre-production this is
`/app/sas/sashome/SASDeploymentAgent/9.4/agent.sh`. It is an owner-provided path,
not a newly executed existence check. Collected exact paths take precedence.

The host-bound `registry.xml` installer user at line 7 is `sas`; the literal
`os.localhost.userid` in `install.properties` line 140 corroborates that name.
The owner's request is recorded as `report.run_as_from_installer=yes`: propose
this account for Run As, highlighted yellow as inferred. Do not relabel it as a
verified service account. Exact matching systemd User evidence overrides it.
Process observations already contain the Linux user; match a process to a
component using explicit path evidence before making further account claims.

The new owner-supplied dependency DOCX is evidence guidance, not the installation
report template. Ten cells have qualified English translations with table/row
references and the source hash. Preserve functional and conditional qualifiers,
and distinguish "No SAS prerequisite specified" from a verified absence of
dependencies. All guidance remains yellow because the document explicitly states
that it does not validate the installed configuration. IRStudio, Remote Services,
Cache Locator and Deployment Agent dependencies remain unresolved. The matrix's
Remote Services lifecycle concern is recorded in the review; membership is not
silently removed from the owner's confirmed list.

Collector 5.2.29 uses `service_control` for known component controllers. It keeps
selected environment settings and adds `sas.service.actions`: literal case labels
for `$1` or a recognized literal alias of `$1`, including original line and
dispatcher/alias lines. Nested unrelated cases do not add options. No scripts,
status/help actions, redirections or referenced executable code are executed.
Multiline/heredoc/dynamic/delegated logic may remain partial. Complete source
copies and complete supported-action coverage are not claimed.

The parser also records selected literal SERVERUSER/RUN_AS_USER/SAS_USER account
declarations as indications, not effective identity. The service registry and
discovery rules cover Metadata, Object Spawner, Scheduling Server, Deployment
Tester, IRStudio, Remote Services, WIP Data Server, Environment Manager, Web Server,
JMS broker, Geode and each discovered Web instance control, plus Deployment Agent.
Original path/read status/hash and linked extracts stay in evidence/files.jsonl;
service facts are under collection/services/facts.jsonl. An exact same-host script
action record takes precedence over reference-based operands. It never adds a
service to the startup list on its own.

Current output: `cases/sas94/LLoydsLex/reports/preproducao-v53-service-details/`.
14 rows, 64 populated cells, six missing, 30 yellow (24 populated proposals plus
six missing). The customer scripts for Scheduling Server and Deployment Agent
have not been supplied, so their operands remain missing. Other rows retain the
reference-derived start/stop operands until local script declarations are collected.
Only 4.1.10 changed; original source/reference files and v52 are preserved.

## Membership rules and history

Owner correction supersedes v49: this table lists services orchestrated by each
host's actual `sas.servers`, plus the separately evidenced SAS Deployment Agent.
Metadata `LaunchScript`, a registry product, a running session or a control-file
inventory alone does not establish membership in the startup list. Workspace,
Pooled Workspace, Stored Process, DATA Step Batch, JES, Workflow and VA Scheduled
Distribution are therefore not included just because their launchers exist.
A customer can customize the actual startup controller; do not use a fixed list.

For the earlier v51 review, the owner authorized using the laboratory
example provisionally. A host-bound manual `report.startup_candidate_review=yes`
may restore inventoried service-control candidates when no startup rows are yet
established. Their Service Type cells are yellow and membership is recorded as
assumed. Known original paths remain known; session/batch launchers are excluded.
This opt-in is not the default for another client/host. Actual controller rows
supersede the provisional fallback. No laboratory path or account is copied.

The owner subsequently confirmed that the common generated controller structure
applies to Lloyds, with more/fewer services according to that environment. V52
records `report.startup_reference_confirmed`, scoped to the target host and the
three approved reference source IDs. Membership is then selected only from that
host's already inventoried service-control files, excluding session launchers.
It is marked operator-confirmed, not automatically observed or merely provisional.
Actual target-controller membership still takes precedence when available.

`startup_reference.py` matches selected reference child-script/action statements
to those existing target paths using bounded literal substitution. Reference roots
and instance variables can match paths; they never create target paths or services.
The report preserves each command/variable source line and the owner confirmation.
Only observed child operands are mapped (currently start, stop). Run As and
dependencies are not supplied by this structural confirmation. The reference
membership list is accepted for this review; missing individual fields remain
yellow, and the overall section remains partial where values are unresolved.

Keep the template's original introduction, columns and formatting. Historical
v49 documents and their evidence remain preserved; they do not define the rule.

| Field | Source | Validation and limits |
|---|---|---|
| Service Type | Service explicitly invoked by sas.servers, or owner-confirmed common structure restricted to local service-control inventory | Preserve the distinction between collected and operator-confirmed membership. Deployment Agent is the explicit separate exception. |
| Script Location | Actual startup invocation and its literal path definitions | Retain controller host/path/hash, invocation line and definition lines. No copied template/customer paths. |
| Operands | Action explicitly passed by the controller; approved structural references may supply matching child actions | A start invocation proves that configured operand only, not every action supported by the child script. |
| Run As | Explicit same-host execution configuration or exactly matched systemd unit User | SERVERUSER or file ownership alone does not prove the identity used inside every child script. |
| Depends On | Explicit startup prerequisite or exactly matched systemd Requires/Wants/After | Preserve relation labels. Execution order is not automatically a dependency. |

## Collection

Run `sh collect_sas94.sh` as before; no additional question or dependency.

| File | Scope | Treatment |
|---|---|---|
| sas.servers | Each discovered configuration level | Priority bounded read; selected startup statements and direct invocation facts |
| sas.servers.pre | Same level, if present | Selected statements; the main controller's call must be established |
| sas.servers.mid | Same level, if present | Same; never assume every companion exists or is invoked |
| level_env.sh, manageservers.sh | Existing configured roots | Existing selected environment extraction; never sourced/executed |
| SASDeploymentAgent/*/agent.sh | SASHome | Separate original path/hash and selected settings; never run |
| Referenced component control scripts | Existing component catalogue/discovery | Selected technical settings; do not execute them or infer supported actions |
| Relevant systemd unit observations | Linux, optional tool | Existing selected Id/User/Group/Requires/Wants/After/executable fields |

`collection/services/facts.jsonl` contains startup statements, assessments and
proven direct memberships. `evidence/files.jsonl` records every original path,
read status, hash when available and link to `evidence/configuration/` extracts.
`reports/startup-services.txt` explains the contract. Existing size, time, count,
symlink and secret policies still apply. Raw whole-script copying is not enabled.
Unknown/sensitive lines are omitted with an explicit coverage assessment.

The implemented automatic subset recognizes an unconditional `start_servers()`
body containing literal path/action invocations, reached from `case "$1" in`
`start) start_servers;`. It resolves only selected literal variable definitions;
this is string substitution, not Shell execution. Uncalled functions, conditional
startup bodies, indirect function calls, companion traversal, external sourced
configuration, dynamic instance enumeration, heredocs and multiline constructs
are not automatically declared resolved. Selected statements support subsequent
source review; some unsupported syntax may require additional sanitized evidence.
A partial extract is never marked as a complete source or complete service list.

The renderer accepts proven main-controller memberships, explicit owner
startup-list declarations or the scoped owner-confirmed reference rule above,
and adds Deployment Agent independently. Ordinary
systemd rows only enrich an already identified member through an exact same-host
executable match. Unrelated services and aggregate sas.servers units are not
expanded into child services. Missing controller coverage leaves a yellow row.
A Deployment Agent registry record can establish its name; its script path still
needs evidence and is never constructed from the installation folder alone.

## Current Lloyds evidence

The supplied Pre-production inputs and owner-bound file inventory do not include
the actual `sas.servers`, `.pre` or `.mid` contents. The v49 list of 20 launchers
cannot be treated as the correct startup list. The v50 draft removed those entries too aggressively. Under the owner's subsequent
explicit reference assumption, v51 restores 13 service-control candidates with
yellow membership and their exact inventoried Lloyds paths, plus the separately
registry-backed Deployment Agent. Session/batch launchers remain excluded.
V52 retains those 14 rows, confirms the 13 service memberships through the owner's
new instruction, and maps 12 operand cells from matching reference calls.
Production is unchanged.

Future automatic collection still includes `/app/sas/config/Lev2/sas.servers`,
its companions and the actual Deployment Agent control file. Their absence does
not block this owner-confirmed mapping. Production uses its own collected
configuration level; never copy Pre-production membership into it.

The non-Lloyds `cases/sas94/Utilities/script_templates/` files are technical
references for collector parsing only. Their paths, components, accounts and
startup ordering must not populate a Lloyds report. On 2026-11-12 the owner also
supplied generated `cases/sas94/sas.servers`, `.pre` and `.mid`. These are laboratory
evidence, not the missing Lloyds controllers. V51 remains preserved. V52 uses
these files as explicitly approved structural references; it does not relabel
them as observations collected on the Lloyds host.

## Generated laboratory controller findings (5.2.27)

The main start routine enables and invokes pre/mid companions, with six explicit
local component branches between them. Preamble start_servers calls 20 optional
helpers; executable guards must be checked against that host's filesystem before
claiming these components exist. Mid-tier start_servers calls six helper groups;
Web applications and Geode instances are enumerated dynamically. Defined but
uncalled helpers (including Remote Services and Deployment Tester here) are not
startup members. Deployment Agent remains separately collected.

The parser now preserves selected flags (including NO), file guards, recognized
literal conditions, log/context paths, source references, controller identity
switches and bounded instance-enumeration syntax as observations. No condition is
evaluated, no substitution is executed, and no new membership is implied by these
records. Braces followed by comments preserve function scope; a bug in that
handling previously misattributed most mid-tier functions to the third helper.
Existing simple direct membership rules remain unchanged. Unknown syntax and
indirect/conditional flow continue to produce partial assessments.

Source-specific line mappings, hashes, extracted observations and validation:
`diagnostics/operations/sas94-startup-lab-20261112/`. The original laboratory
files and the latest Lloyds report remain unchanged.

Tests distinguish real reference-template parsing and actual no-Python Shell
execution on local fixtures from live SAS validation. No SAS service was started,
stopped or queried by executing these source scripts.

## Captured instances and effective accounts (December 2026)

Automatic rows now require a proved configured controller path. Direct legacy
startup claims pass through the same qualifier and cannot bypass known disabled
branches, mutations, returns or unknown source effects. Missing legacy proof
remains a coverage gap. The existing explicit owner-scoped rules and separate
Deployment Agent exception remain unchanged.

The bounded generated-controller grammar covers literal enable flags, exact
file guards, instance directory enumeration and guarded list construction. The
Collector records whether a captured file is executable by its collection
account; this is not a claim about another account's permissions. Source effects
are qualified from complete captured projections before their caller can qualify.
Uncalled functions, known false/else paths, commands after return, missing files,
unknown effects and conflicting capture/host/hash evidence cannot become rows.
Present script paths alone are insufficient.

Configured membership follows the supported successful-start path, independently
of observed runtime health. Typed same-service PID short circuits and the bounded
vendor readiness/return pattern preserve the configured services without running
startup commands or reading operational logs. An unrelated or overwritten command
status, unconditional failed return, unrelated PID/readiness path or unsupported
helper cannot establish later success-gated membership. Evidence records
`membership_basis=configured_successful_start_path` and `runtime_executed=false`.
Possible successful return and caller-variable safety are separate proofs.
Readiness parameters, PID/log-match variables and loop iterators remain shell
globals; a recognized readiness pattern cannot restore an inherited value it
changes. Each frame uses only statements before its call, so a later write
cannot supply or retroactively invalidate an already qualified invocation.
Startup order and successful-path qualification do not establish dependencies.
Overall list coverage remains distinct from each proved member and field.

Run As may use a stable live Java process tied to an exact captured Web Application
Server `catalina.base`, or the Environment Manager server's explicit engine base.
The Collector checks process start ticks and effective UID before and after
reading selected arguments and the effective username. PID reuse, identity
changes, timed-out queries, truncated names, multiple component bindings and
conflicting accounts cannot produce a confirmed Run As. The small sanitized
observation has a source hash and exact line/content validation on archive import.
The corresponding files and identity observations must belong to the same host,
archive and capture.

A generic SAS process `-config` filename in a service directory does not establish
launcher ownership; it cannot supply an account without an exact launch/config
relationship. Existing configuration-path discovery is preserved, but the added
identity projection collects only the supported Java bindings. Installer and
`SERVERUSER` declarations are not effective-account substitutes. A service-manager
account identifies the script caller and stays separate from an observed child
account. Stopped or inaccessible services can retain a genuine account gap without
highlighting their verified names, paths or operands.

The added identity collection contains seven scalar fields per selected binding:
PID, start ticks, effective UID/name, binding kind/path and process name.
`service_runtime.py` consumes these for section 4.1.10. It adds no full argument
vectors, operational logs, application data or backup contents. Identity lookup
uses the existing command timeout. Regression tests inspect actual DOCX fields,
configuration/control negatives, archive source integrity and normal Collector
archive import in both original and extracts modes. Source-effect and readiness
projections have separate negative tests and requirement traceability.

### Bounded vendor guards, PID names and helper bookkeeping

Generated controllers also use `level_env.sh` to declare a PID basename from the
first label of the kernel hostname. Only the exact supported hostname transform
and a quoted basename can be resolved, using consistent original `uname -n` and
`hostname -s` captures from the same package. This binding is restricted to PID
names: it cannot supply a machine FQDN or another controller variable. Opaque
scalars remain unavailable to path/condition expansion; their harmless assignment
does not invalidate unrelated configured membership. Shell state, selection
variables, list/loop variables and probe inputs remain protected.

Explicit controller guards are observed with bounded filesystem metadata probes,
never by executing their source. Absence requires a searchable, symlink-free
ancestor chain. A failed permission test by the Collector account cannot prove
that another service account would fail it. Every observation is tied to its
controller hash, physical statement line, path, test, host and capture; conflicting
observations remain unknown.

PostgreSQL first-line PID reads, output-only PID diagnostics and the bounded
same-service status pattern retain their literal source semantics. No PID file,
log contents or status command is read or run. Web helper log bookkeeping is
classified only for its effects. The complete helper, including statements after
uncertain returns, must contain understood operations and no inherited selection
mutation. Typed log values and return status stay unknown. This can preserve a
later unconditional service, but never prove a success-gated service. Command
overrides, unbound command macros, foreign paths, arbitrary calls/sources/eval and
loop transfers escaping into a caller remain barriers. A single-arm prefix case
uses only an instance captured from the same controller; it does not enumerate
instances by executing shell commands.

### Required control-file collection

OLAP and SAS/CONNECT controls were included in filename discovery but were not
classified as parsed service controls. An executable controller guard therefore
had no corresponding captured control hash, preventing reliable membership and
blocking later controller traversal. The referenced WIP Scheduling Services
`DIPJobRunner.sh` control had the same omission. Exact layout rules use the existing
`service_control` parser and normal archive workflow. A candidate filename or a
documented product default still cannot establish configured membership.
The existing extensionless `activemq` and `httpdctl` controls also require their
exact layout rules in fallback/native discovery when a collected root contains
a nested configuration level; catalogue-only direct-root tests missed this case.

| Source and scope | Necessary projection | Consumer and report field | Regression |
| --- | --- | --- | --- |
| Current `sas.servers` and invoked companions | Typed statements, exact guard metadata; no execution | `startup_declarations.py`, section 4.1.10 configured members | `test_sas94_service_guard_observations.py`, `test_sas94_service_readonly_effects.py` |
| Current `level_env.sh` plus original hostname captures | Complete safe assignment effects and bounded PID basename | `startup_source_effects.py`, same-service PID association | `test_sas94_service_source_effects.py`, `test_sas94_service_pid_filename.py` |
| `*/OLAPServer/OLAPServer.sh` in a configured application context | File hash, technical declarations and public operands | `service_control`, SAS OLAP Server path/operands in 4.1.10 | `test_sas94_service_olap_collection.py` |
| `ConnectSpawner/ConnectSpawner.sh` | File hash, technical declarations and public operands | `service_control`, SAS/CONNECT Spawner path/operands in 4.1.10 | `test_sas94_service_olap_collection.py` |
| `Web/Applications/SASWIPSchedulingServices*/dip/DIPJobRunner.sh` | File hash, technical declarations and public operands; no job content | `service_control`, WIP Scheduling Services DIP Job Runner in 4.1.10 | `test_sas94_service_olap_collection.py` |
| `Web/activemq/bin/activemq`, `Web/WebServer/bin/httpdctl` | Existing control projection retained for nested configuration roots | `service_control`, JMS Broker and Web Server paths/operands in 4.1.10 | `test_sas94_service_olap_collection.py` |

The added control-file rules do not collect arbitrary shell scripts, operational
logs, PID contents or application data. Synthetic normal-Collector tests cover
both original and extracts archives, use isolated process/root fixtures and
verify a never-executed sentinel. Diagnostic replay of selected original control
files is development evidence only; final acceptance requires a new complete
Collector archive processed through the normal workflow.

The standard `is_atypical_server_up` helper has a separate exact-source effects
contract. It checks the same service's declared PID/log parameters and the
captured literal GREP command binding, rejects modified bodies and command
overrides, and accounts for every written global. It never proves successful
startup or provides an effective filename/return value. These boundaries and
the distinction between unconditional and success-gated callers are exercised by
`test_sas94_service_atypical_effects.py`.

Generated ActiveMQ PID names and Environment Manager control selection use a
bounded two-arm `OSTYPE` choice, limited to `PIDFILE` or a technical `*_CMD`
path. The selector must be an earlier unambiguous literal, and the selected
assignment must remain within the same enclosing lexical conditions as its
use. Its source and selector evidence are retained. Exact generated `hostname`
and `uname -n` declarations can supply only a PID hostname binding, from
consistent original kernel/short-host captures; service aliases and report
headings cannot supply it. These values never enter ordinary path/condition
expansion. `test_sas94_service_platform_choice.py` covers Linux/z/OS branches,
missing/conflicting inputs, command overrides, escaped scope and forged typed
projection fields. No platform branch or hostname command is executed.

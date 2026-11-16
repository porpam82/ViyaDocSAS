# Referência histórica do Collector até 5.2.53

Este texto conserva os detalhes dos parsers e contratos anteriores. As instruções
de execução, exportação e privacidade foram substituídas pelo
[guia atual](../../collectors/sas94/README.md). Na v5.2.54 o default é copiar
originais e interpretar na aplicação; `--file-content extracts` mantém o modo
anterior de extração. Não usar os comandos antigos como contrato atual.

---

# Copy and start instructions — collector 5.2.53

Copy the single `SAS94_Collector_v5.2.53.tar.gz` archive. From its directory:

```sh
tar -xzf SAS94_Collector_v5.2.53.tar.gz &&
cd SAS94_Collector_v5.2.53 &&
sh collect_sas94.sh
```

The separate checksum file is optional; its absence does not indicate a
collector failure. The command sequence stops if extraction fails. At the
`Cliente:` prompt, answer the collector dialogue rather than pasting more shell
commands. [QUICKSTART.md](QUICKSTART.md) now matches the package version.

The final confirmation is `Iniciar a recolha? [S/n]:`: Enter starts collection;
`n` cancels. The summary names the Metadata server and omits its repository name,
which remains unchanged in the query settings. Log locations are obtained from
the collected logging configuration; operational log contents remain excluded.

Version 5.2.53 recognizes additional PostgreSQL data server instances by their
configuration markers, including custom names and multiple levels/roots. Known
AAC/Decision Manager directory names alone are candidates; observed configuration
or recognized launchers provide stronger evidence. The existing WIP component
keeps its distinct identity. This is filesystem/configuration discovery, not proof
of running services or a count of databases inside each PostgreSQL instance.
The readable report lists observed data-server instances and SASApp contexts.
Configuration/log-location report mappings retain each supported instance's name
and source path, including additional instances outside the original WIP example.
No SQL query or data-directory content read is added. Other database engines and
external databases remain dependent on the Metadata and SAS configuration evidence;
this does not claim to enumerate connections dynamically created by every job.

Version 5.2.53 focuses on implementation-report sources. It retains SAS
configuration, products/hotfixes, SID summaries, plan/response selections, logging
destinations, host/FQDN/IP, hardware, SAS services/accounts and authorized SAS
query results. It excludes operational log contents, generic JAR/library inventory,
Linux socket listings and certificate inspection. TLS/authentication configuration
paths remain available; referenced certificate files are not reopened. The existing
DeploymentRegistry.txt is read when found; no registry-generation utility is run.
Legacy --logs roots remain accepted for configuration discovery, but do not enable
operational log collection; the old log-size/time flags have no effect on this scope.

Open `reports/RELATORIO_RECOLHA.txt` for the result, failures and source-file index.
The `ficheiros/` tree mirrors each original absolute path, for example:

```text
ficheiros/opt/sas/SASConfig/Lev1/Web/WebAppServer/SASServer1_1/bin/setenv.sh.extrato.txt
ficheiros/opt/sas/SASConfig/Lev1/SASMeta/MetadataServer/sasv9_usermods.cfg
```

`.extrato.txt` contains selected readable fields, source lines and limitations.
The original filename is retained only for a complete safe source snapshot whose
bytes and SHA-256 match the source evidence. Most files remain partial extracts;
they must not be used to restore an installation. No-value extracts are labelled.
`evidence/source-tree.jsonl` binds every view to its original path and verified
projection. The report importer validates this index; JSONL remains the input to
report generation. No original configurations are reopened to create the tree.
Domain views are limited to 8 MiB each, the source tree to 64 MiB and readable
views collectively to 128 MiB; omissions are explicit in the human report/index.

Configuration facts roll over into facts-0002.jsonl and subsequent files at
16 MiB per stream, preserving complete source chunks and append order. A 256 MiB
structured-output budget and a 100,000-record ceiling remain; other limits still apply.
Projection content stays within 64 MiB even if the input-read budget is raised.
The readable tree uses at most 4,000 directories to keep the package importable.
This prevents a full first stream from silently starving later configurations.

A real 5.2.49 run exposed a final scope record appended beyond the 16 MiB facts
limit. The scope record now has its own bounded JSONL payload, supported by the
existing importer. This prevents that overflow in future runs; it does not
restore observations omitted by the existing collection limits in old packages.
Failed SAS runs now retain fixed diagnostic categories (for example invalid
option, licence, access or missing library) when recognised, without raw logs.
Unrecognised failures remain explicit; return code 17 alone is not a diagnosis.

Version 5.2.53 shows one compact collection summary with separate lines for
identity, tiers and paths, followed by the types of report evidence to collect.
The console no longer prints the full discovery tree or internal candidate/
unknown classifications. Detailed component records and reports/collected-files.txt
remain in the result package. File selection now follows the report scope above.
At the end, a readable status replaces the raw JSON. Failed status markers are
counted as records, not as unique failed operations. A partial result still needs
review in validation/report.json and validation/events.jsonl before reporting.

Version 5.2.53 keeps the environment menu inline in the existing terminal
dialogue, without switching screens or clearing previous questions. The default
output is `SAS94-RESULTADOS` inside the collector directory, even when launched
from elsewhere. Enter accepts that folder; type another absolute path to change
it. An explicit `--output-root /path/to/results` overrides the default suggestion.
The website prompt explains its use for the report logo; the author prompt
explains that it fills the report author field.

Version 5.2.53 keeps automatic SAS executable/batch selection silent in the
normal dialogue. Missing or ambiguous paths can still require a choice. The
Deployment Plan input accepts a directory containing plan.xml or the file path;
no recursive search or arbitrary XML-file selection is performed. A directory
without a readable plan.xml produces a specific retry message.

The tier selector now supports multiple mouse checkboxes in the same terminal,
without opening another window. Numbers 1-7, arrows and Space/x also mark or
unmark choices; Enter or Confirmar accepts them. Every combination uses the same
role parser as the plain numbered menu. 0 switches to comma-separated numeric
input; q exits. Unsupported/small terminals use the numbered menu. Mouse and
terminal modes are restored before path/password prompts and on interruption.

Interactive SASHome input must contain recognized installation markers: the
Foundation, Deployment Manager or Web product directories, or the deployment
registry. A configuration directory is no longer accepted just because it exists.
Web-only SASHome does not require a Foundation executable. SASConfig/SASCFG input
must contain a readable Lev<number> directory or name that level directly.
Empty directories and names such as Lev2backup do not establish a configuration
level. Existing advanced CLI/offline root inputs retain their partial-source
inventory behavior. Missing paths, wrong file types, permissions and symlinks
now have separate messages. The Foundation executable is still resolved from
the selected SASHome/SASFoundation/9.4/sas; no customer path is hardcoded.

The additional logs, configurations/certificates and extra-root questions are
removed from normal setup. Discovery within supplied SASHome/SASConfig paths
continues; --logs, --additional and repeated --sas-home/--config-root options
remain available for sources outside them. These sources can supply report
configuration and log locations. Operational log files remain excluded.

Metadata queries run only when the operator selects Metadata (including All in
One). The collector searches the supplied SASConfig root/Lev* directories for
*/MetadataServer/metaparms.sas. One readable file with literal OPTIONS supplies
the host, port, repository and credentials without connection questions. No
absolute installation path is hardcoded. The input is bounded to 64 KiB; extra
SAS statements, dynamic expressions, missing fields or conflicting values are
rejected. The installation file is parsed as data, never executed or included.
Its source and password stay outside the result package. A private snapshot is
revalidated before the secret is passed to the protected SAS driver.

Missing, unreadable, invalid or multiple metaparms files retain manual connection
fallback, using the existing bounded sasv9 configuration hints. Explicit
connection overrides never borrow credentials from a different source. Enter
at an empty Metadata user prompt or --skip-metadata skips the query. A valid
metaparms file also supports --non-interactive --yes on the Metadata tier.
Runtime collection still runs locally on each selected executable, independent
of the Metadata query. Other tiers have no Metadata connection questions.

Both bundled SAS programs are invoked automatically with -sysin and isolated
output/work directories. Their CSV/procedure outputs are parsed into JSONL and
included in the result archive. Missing outputs or failed queries are recorded;
local file collection continues. Log-location sources (Metadata properties,
setenv, Utilities properties, logging XML and directory inventory) are collected
within the selected roots without additional log questions. Unavailable or
external sources can still leave explicit gaps.

Optional paths say Enter para saltar when empty; a suggested path says Enter
aceita; - salta. --sas-executable and --sas-config retain explicit overrides;
--sas-config - uses SAS defaults, while --skip-sas disables SAS/Metadata execution.

After the output directory, version 5.2.53 asks which tiers are on this server.
Choose one or more numbers separated by commas: 1,2 selects Metadata and Compute
on the same server. The options contain names only; option 9 has been removed
and is rejected if entered. Option 7 remains Single Machine (All in One).
Selecting several tiers does not declare that the complete environment is on
this machine. There is no separate installation-layout question.

The collector records the explicitly selected roles for the report separately
from additional components found during discovery. Discovery remains active for
all tier choices. Internal labels such as custom no longer contaminate the
reported tier declaration. Generic Grid scope accompanying a selected Grid
controller/node stays in the collection policy, not in the tier declaration.
The existing JSONL importer/report generator reads these declarations without
an adapter change. Old collected packages retain their previous values.
Explicit --deployment-type values and legacy --roles CLI mappings remain
available for automation.

The server name is detected automatically and is displayed without a question.
The previous optional collection-reference prompt has been removed. Explicit
--server-label still records a separate reference for automation; it does not
replace the observed hostname.

The collector also lets the operator select one environment with a mouse click or
number: [x] marks the selection and Enter/Confirmar accepts it. Arrow keys plus
Space/x also work. No environment is selected by default. Other accepts an
organisation-specific name. The bundled select_environment.sh implements the
menu with POSIX shell, dd and optional stty; no dialog, whiptail or Python is
required. Compatible xterm-style terminals use mouse reporting after reporting
the cursor position; otherwise the inline menu still accepts keyboard selection.
A plain numbered menu is used for unsupported/small terminals, missing stty or
a resize during selection. Press 0 or Escape to use that numbered menu
explicitly. Existing --environment values bypass it.

The optional participants/custom-changes/group-purpose questions have been
removed from the collector dialogue. They can be completed at the report
workstation; existing CLI options still preserve explicitly supplied values.
Document author remains an input. Server identification and output directory
have separate headings. See [the current field guide](QUICKSTART.md#guia-dos-campos).

All yes/no questions still validate answers. Source collection, CLI flags,
JSONL schemas and credential safeguards are unchanged. The package now includes
13 files, including the environment selector. Keep them together. Earlier
archives retain their bytes/hashes; this is a new release.

# PAM authentication phases — collector 5.2.37

The PAM parser retains the literal `preauth`, `authfail` and `authsucc` arguments
for `pam_faillock.so`. These phases are necessary to interpret the supplied
Production authentication rules correctly. They are collected as configuration,
without executing PAM or testing authentication. The allowlist still excludes
unknown arguments and secret values; these phase flags are not accepted for
unrelated modules. No new prompt, privilege or Python dependency is required.

# Standard support wording — collector 5.2.36

The report owner defines “Technical support is included with this SAS software
license.” as standard template text, preserved without highlighting in every
report. The interactive report-details block no longer asks for contractual
support confirmation. The dynamic technical-support site still comes from the
collected licence/order evidence.

The legacy --support-entitlement yes|no|unknown flag remains accepted as an
optional recorded observation. It does not control the standard sentence or
create a contractual fact by default. No dependency or collection restriction
is added; execution remains sh collect_sas94.sh with no Python requirement.

# Product URLs — collector 5.2.35

Section 9 uses configured HTTP(S) endpoints and explicit product ownership.
The Metadata query now also exports `vfabrchyperc.server.url`, only from the
`vfabrchyperc` component, to identify the Environment Manager console independently
of its mid-tier application. Existing fields already include `webapp.*.contextroot`,
`.host`, `.port`, `.protocol`, `.url` and `.legal.name`, plus connection identities
and ownership edges. No extra operator question or dependency is introduced.

Retain `metadata-objects.csv`, `metadata-attributes.csv`,
`metadata-associations.csv`, and `metadata-status.csv` in the normal structured
package. A legacy GetTCPConnections.log containing only URLs cannot establish
ownership for every application. Full typed connection objects and their owning
DeployedComponent/ServiceComponent/SoftwareComponent associations are needed.
The collector already requests them; query permissions/limits may leave gaps.

The workstation mapper can assemble a URL from four explicit app-specific parts,
or resolve a root-relative URL using a unique evidenced origin for that app/context.
It never supplies a conventional port/path, repairs a malformed log URL by guessing,
or maps a product by port alone. It retains unresolved ownership. This is configured
information, not an HTTP availability/login test. The client remains POSIX Shell,
without Python, and no live SAS validation is claimed by fixture tests.

# Operating-system groups — collector 5.2.34

Report section 6.2 refers to OS groups of the SAS Unix accounts. Metadata groups
remain a separate inventory and must not populate this table. The default query
accounts are sas,sasdemo,sassrv; --os-accounts accepts a comma-separated replacement
list for other installations. Defaults are query targets, not existence claims.
Relevant process owners are also queried as supplementary system inventory.

For each selected account, the collector performs read-only getent passwd,
id -u, id -g and id -G queries. It resolves the observed numeric GIDs with getent
group. This includes idle accounts and supplementary memberships resolved by NSS,
including directory services configured on the host. It neither reads shadow nor
exports password columns. No user/group is created, modified or impersonated.

Output: collection/services/facts.jsonl, keys report.os_accounts,
system.account_groups.<account>, system.accounts and system.groups. Each account
has its own fact key, preventing false conflicts between different accounts.
Records include UID, primary GID, group IDs, completeness, host, commands and time.
Missing tools, unknown accounts, permission restrictions, unresolved names and
limits remain explicit gaps. Membership completeness requires successful id queries;
group-name resolution is checked separately. Maximum 32 accounts, 256 IDs per
account and 256 group-name lookups, with a 60-second stage budget checked between
commands plus the existing per-command timeout.

The report deduplicates by host and GID and distinguishes Primary group for from
Supplementary group for. A name does not establish permissions or prove creation
during the engagement. --report-group-purposes remains an optional owner-declared
OS group/purpose input. No additional mandatory question; the client stays POSIX
Shell with no Python dependency. Restricted-PATH tests use simulated NSS responses,
not the client's live groups.

Earlier Metadata-group release notes below describe repository inventory only;
their previous association with report section 6.2 is superseded by this correction.

# LASR solution-configuration properties — collector 5.2.33

The existing bounded Metadata Property query now requests the selected technical
values SMPMODE, INSTALL and PATH. The portable parser accepts only SMPMODE 0/1
and absolute literal INSTALL/PATH paths without substitutions or parent traversal.
Existing secret checks apply; arbitrary property defaults remain excluded.

The report associates these values only through an explicit SASIOLA
ServerComponent -> Properties relationship. SMPMODE=1 identifies a configured
non-distributed server. Mixed, distributed, missing or conflicting modes do not
establish the absence of workers. The overall Single Machine deployment answer
is not used as a substitute for LASR mode evidence.

The existing bihpgrdc.hpmc.url query supplies the monitor endpoint when present;
its hostname can fill the monitor row. Empty URLs do not prove non-applicability.
INSTALL and PATH are configured values, not filesystem existence checks. Existing
registry and VA configuration collection provides the remaining table values.
No SAS service is started and no LASR data is loaded. The client remains POSIX
Shell without Python; tests use fixtures, not a live SAS installation.

# Configured group names and descriptions — collector 5.2.32

The Metadata query now exports oma.identitygroup.<role>.group.name,
.display.name and .description, plus the legacy oma.group forms and selected
Visual Analytics group-reference properties. These are configured group names,
not proof of creation during the engagement or effective permissions. Repeated
references to the same literal name retain their source records.

IdentityGroup queries now include the explicit Desc attribute. This allows the
report to use an available description as Purpose; a name or group membership
alone cannot supply that purpose. Missing descriptions can use the existing
optional report-group-purposes owner input. The generated SAS/AWK selectors are
synchronized with the report workstation. Existing bounded read-only queries,
secret filtering and failure reporting apply; raw Notes are not exported.

No new mandatory question, runtime dependency or software installation. Run with
sh collect_sas94.sh. Offline XML and simulated Metadata CSV tests do not establish
successful SAS batch execution or complete visibility of the real repository.

# Product-account coverage — collector 5.2.31

Selected configured product account IDs are now collected from SoftwareComponent,
ServerComponent, LogicalServer and ServiceComponent Notes, including general
servers, WIP database, Search, Visual Analytics, Visual Data Builder and Environment
Manager. LogicalServer ReportProperty records now reach the portable result parser.
Class-owned custom database/service account properties are supported; unrelated
component properties and contact emails are not treated as login IDs. Short and
full Environment Manager account forms retain their exact source values.

SAS and AWK selectors share a generated catalogue used by the report workstation.
The client package remains POSIX sh without Python or additional installations.
No raw Notes or password fields are exported. The query is read-only and requires
authorized Metadata connectivity. Failure leaves local results available.
These configured IDs are not a complete Person/Login or OS account inventory and
do not prove current permissions or successful authentication. Current portable
value filters may exclude unusual identifier characters; do not interpret a
filtered result as proof that no further accounts exist. Local fixture checks
and offline DOCB validation do not validate execution on a real SAS server.

# Service administration scripts — collector 5.2.30

Deployment Agent collection now includes SASHome/SASDeploymentAgent/*/agentadmin.sh.
The companion agent.sh remains collected when present. Report mapping prefers
agentadmin.sh when both controls belong to the same installation directory.

Discovered startup and service-control scripts are read before general
configuration, within the existing file/count/byte limits. Coverage includes
Metadata, Object Spawner, every custom Web instance tcruntime-ctl.sh, WIP Data
Server, Environment Manager server/agent, Cache Locator, IRStudio, JMS Broker
(activemq) and Web Server (httpdctl), including extensionless launchers.

These files are read, never executed (including status or stat up). Outputs retain
original path, hostname, timestamp, SHA-256 when available, selected technical
settings and literal argument-dispatch labels. Arbitrary source bodies and secret
lines are not copied. Multi-argument/delegated dispatch remains partial: a stat
label alone does not establish the additional up argument. Report-owner values
are recorded separately from observations extracted from scripts.

The Lloyds review temporarily uses start, stop, status for the listed services
and start, stop, stat up for Deployment Agent by explicit owner instruction. This
is report evidence only, never a collector-wide assumption about supported actions.

# Service control options — collector 5.2.29

The collector reads known component control scripts in service_control mode,
preserving the previous selected environment extraction and adding literal
argument-dispatch case labels. These feed Operands from the actual script rather
than assuming every service supports the same commands. Deployment Agent is
covered by SASHome/SASDeploymentAgent/*/agent.sh (including 9.4/agent.sh).

Covered controls include Metadata, Object Spawner, Scheduling Server, Deployment
Tester, IRStudio, Remote Services, WIP Data Server, Environment Manager server/agent,
Web Server, JMS broker, Geode locators and every discovered Web instance control.
The scripts are read, never executed, including status/help. Credential lines and
arbitrary bodies are omitted. Heredocs, multiline syntax and dynamic dispatch can
leave actions unresolved; extracts explicitly remain partial. A case label is a
declared option, not proof that running that option will succeed.

Outputs: sas.service.actions under collection/services/facts.jsonl plus the
existing evidence/files.jsonl original-path index and filtered configuration
extracts. Literal SERVERUSER/RUN_AS_USER/SAS_USER declarations are retained as
account indications; effective child identity is not asserted. Existing process
observations include the Linux user; exact systemd User evidence takes precedence
in report mapping. An installer account may be an owner-requested yellow proposal.
The supplied dependency matrix is report guidance, not input used by the collector.

# Web startup action references — collector 5.2.28

Selected script/action extraction now also recognizes a bounded technical log
redirection used by Web instance controllers. Only the script/action is retained;
no redirect is performed, no output target is read, and substitutions or extra
arguments are rejected. This makes start/stop calls available for dynamic Web
instances with the same source-line and secret protections as other controllers.

Report mapping may use an explicitly owner-confirmed common controller structure
against the target host's inventoried service-control files. This approval lives
in report evidence, not a default assumption made by this collector. Actual
collected startup membership takes precedence. Reference-only services, paths,
accounts and dependencies are not inserted into a customer's report.

# Startup controller reference analysis — collector 5.2.27

The three supplied generated laboratory controllers confirmed why all of
sas.servers, sas.servers.pre and sas.servers.mid belong in collection. The rules
already existed; extraction now retains selected companion enablement flags,
path/log/context assignments, file guards, literal conditions, nonzero returns,
controller account-switch intent, sourced-file references and recognized dynamic
instance-enumeration expressions. Comments after braces no longer corrupt function
attribution. The records remain in sas.startup.statements, with distinct kinds,
source lines and hashes; existing input consumers remain compatible.

These are source observations, not evaluated conditions. Main startup calls,
optional preamble definitions, dynamic Web/Geode instance discovery and dormant
functions remain distinct. A generated script alone cannot prove which optional
components or instances exist. Use the same host's collected filesystem evidence
and review unresolved control flow. This release does not automatically expand
complex controller logic into a complete report service list. It never follows
source references by executing them. No new prompt or runtime dependency.

Real-file parser checks, gawk POSIX/BusyBox checks and restricted-PATH collection
are development validations; no live SAS service operation was performed.

# Startup controllers — collector 5.2.26

Section 4.1.10 now follows the owner's corrected scope: services orchestrated by
sas.servers, plus the separately evidenced Deployment Agent. A Metadata
LaunchScript or a matching filename is insufficient to add a report row.

Each discovered configuration level is checked for sas.servers, sas.servers.pre
and sas.servers.mid. Discovered controllers have priority over general file
reads, within existing discovery/read/byte limits. Deployment Agent retains its
separate SASHome/SASDeploymentAgent/*/agent.sh rule. No service script is executed,
including status; no services, configuration or user sessions are changed.

The startup parser exports selected technical assignments, function definitions,
call/control markers and script/action references, with original line numbers and
hashes. Secret/unknown lines are omitted. These are filtered structured extracts,
not full original copies. Simple direct start_servers invocations reached from
its main start dispatcher can feed the report automatically. Dormant functions,
standalone companion files, indirect/conditional calls, dynamically discovered
instances, sourced configuration, heredocs and multiline syntax are not silently
promoted to confirmed service membership. Their coverage remains partial and
requires source review. No arbitrary Shell interpreter has been introduced.

Outputs: collection/services/facts.jsonl, evidence/files.jsonl and the linked
per-file extracts under evidence/configuration/. Read reports/startup-services.txt.
Missing or unsupported controllers remain explicit; their absence never means
that there are no services. Run As and dependencies need separate explicit
configuration. SERVERUSER alone and startup order are not substitutes.

The earlier v5.2.25 description below concerns control-file collection coverage;
its use of file presence as report service membership is superseded.

# Service control file coverage — collector 5.2.25

Section 4.1.10 now consumes host-bound control-file inventory as well as Metadata
LaunchScript and existing systemd observations. Explicit collection rules cover
Environment Manager agent/server, cache locators, Deployment Agent/Tester,
Information Retrieval Studio, extensionless activemq/httpdctl, manageservers.sh
and custom Web instance control paths. Existing Metadata, Spawner, Workspace,
Remote Services and WIP Data Server rules remain.

These scripts are never executed. Only selected literal environment settings and
original-path/size/hash/read-status evidence are exported, not complete script
bodies. Supported actions, effective accounts and startup dependencies are NOT
inferred from filenames, file ownership, process names or Metadata associations.
Systemd observations preserve configured User and distinct Requires/Wants/After;
arbitrary ExecStart arguments remain excluded. Non-systemd/dynamic script actions,
accounts and dependencies may still require a separate source review.

# Exact configuration text — collector 5.2.24

The bounded sasv9_usermods.cfg source-text record preserves comments, whitespace,
quotes and the final newline. It is emitted only when all settings parse without
omissions and the whole text passes the size/secret checks. Otherwise selected
settings and an explicit incomplete-text diagnostic remain. No script or
referenced private key is executed/read.

Report defaults: Modification; Performance for setenv.sh; Configuration for all
other reasons not provided. setenv Xmx/Xms retain source units and always require
yellow visual review. Original paths come from the package or explicit owner
bindings, never a hardcoded customer root.

# Configuration input — collector 5.2.23

Run `sh collect_sas94.sh`. The package preserves a stable original-path index
in `evidence/files.jsonl` and sanitized per-file extracts in
`evidence/configuration/`. Read `reports/configuration-input.txt` in each output;
send the intact archive without flattening filenames. Same-named files from
different instances/hosts stay distinct.

This version retains selected OpenSSL/ODBC/Oracle assignments and literal path
expressions, Metadata TLS/server settings and PAM bracket controls/allowed
arguments. Unknown CFG/CONF/XML/properties configurations under authorized roots
are interpreted through bounded selected-field parsers. Unsupported/secret fields
remain omitted and diagnosed; no configuration, script or PAM rule is executed.
Only private-key locations may be recorded, never their contents.

Section 4.1.9 uses user-authorized report defaults: Type Modification,
setenv.sh reason Performance, sasv9_local.cfg reason Configuration. It displays
current file settings with provenance, not an invented change-history record.
Optional explicit change declarations override these report defaults.
See docs/sas94/CUSTOM_CONFIGURATION.md in the project.

# Component port properties — collector 5.2.21

The read-only Metadata query and portable AWK importer now retain selected port
properties from SoftwareComponent, ServerComponent and ServiceComponent Notes.
Coverage includes Object Spawner port banks, Remote Services, Environment Manager
and its agent, JMS, cache locator, WIP Data Server, Deployment Tester, LASR,
AutoLoad, Information Retrieval Studio and published Web application ports.
Endpoint host, enablement, object/Note identity and property line are retained.
No port numbers are supplied as defaults. This does not test listening ports.

The report distinguishes internal connectors, published Web endpoints, multicast
and external dependencies, and resolves ownership across hosts before rendering.
See docs/sas94/PORT_ASSIGNMENTS.md in the project for exact keys and rules.
The generated SAS/AWK allowlists share the report's property catalogue; a test
detects drift. Raw Notes, credentials and arbitrary properties remain excluded.
Run `sh collect_sas94.sh` as before: no new question or dependency is needed.
Live SAS compilation/authentication still needs validation on a SAS server;
workstation parser and Shell tests do not establish live service availability.

# Complete per-instance application inventory — collector 5.2.20

Scheduling logconfig*.xml, sasv9*.cfg and SchedulingServer*.sh now have explicit
catalogue rules, alongside RemoteServices*.sh, its wrapper.conf, and
WebInfrastructurePlatformDataServer/webinfdsvrc*.sh. Metadata, Object Spawner,
Workspace, Pooled Workspace and Stored Process logging configuration and launcher
rules remain included. The corresponding SAS config roots are discovered or
provided by the operator; paths are not fixed to any customer or Lev number.

These configuration files produce filtered per-source technical extracts under
`evidence/configuration/`, referenced by `evidence/files.jsonl`. The extracts are not
unrestricted copies of the original scripts/XML: passwords and unknown fields
are omitted, and unsupported or dynamic Shell expressions remain explicitly
partial. Scripts are never executed. MetadataJournal.dat is inventoried by path
and size only; its repository contents are never read.

`collection/sas_configuration/web-inventory.jsonl` now exports each observed WAR
boundary and log directory separately, preserving host, time, original path and
scan status. It covers exploded and packed WAR names, arbitrary instance names,
and replicas without depending on the per-component array limit. Discovery
bounds still apply and running state is never inferred from a WAR directory.

The report can list every inventoried application under its exact instance and
join it to that instance's explicit setenv application-log directory. Recorded
WAR names are retained; no commercial product labels or individual .log filenames
are guessed. Missing/ambiguous directories remain incomplete. Additional log
filenames and rotated files are excluded since 5.2.53; configured log paths remain.

Run `sh collect_sas94.sh` as before. There is no new dependency or question.

# Application log file inventory and logging XML — collector 5.2.19

The collector originally inventoried files under Web/Logs/<instance>, including custom
names, rotated files and compressed archives. Inventory records retain source
path, host, collection time and any omission reason. Since 5.2.53, operational
log contents and rotated-log inventory are excluded. The report needs configured
destinations, not severity counts or application messages.

The XML parser now extracts Log4j 1 appender File/rolling-policy patterns and
Log4j 2 File/RollingFile/RandomAccessFile/RollingRandomAccessFile fileName and
filePattern attributes or child text. The standard log4j namespace and literal
SYSTEM "log4j.dtd" declaration are recognized without loading any DTD. Other
DTDs, entity definitions, arbitrary namespaces and CDATA remain unsupported and
explicitly partial/unavailable. Variables and rotation tokens remain literal;
the configuration does not prove a file exists or a service is running.

setenv.sh provides `config.lev.web.appserver.logs.dir` and local
`com.sas.log.config.url` references. The source directory and original logging
XML filenames determine what to inspect; never derive a product log filename
from its display name. Absolute references outside the selected scan roots must
be included through the initial additional-path/log-path inputs. URLs are not
fetched. The collector does not automatically associate every arbitrary log
filename with a product; unresolved associations remain for report analysis.

Outputs: evidence/files.jsonl (inventory), collection/sas_configuration/facts*.jsonl
and per-source extracts (configured log paths/patterns). File/depth/time/byte bounds
apply. No Python, new prompt, installation or SAS configuration change is needed.

# Web application log directories — collector 5.2.18

The static setenv.sh parser now retains the literal JVM property
`-Dconfig.lev.web.appserver.logs.dir` as structured configuration, with its source
path, line and hash. No source script is executed or variable expanded. The
report associates it with CATALINA_BASE in the same host/file snapshot, including
custom instance names and paths. It distinguishes application logs from container
logs under Web/WebAppServer/<instance>/logs. Conflicting or dynamic destinations
remain unresolved; a configured path does not prove current filesystem access.
No new prompt or target dependency is required.

# Remaining installation-report sections — collector 5.2.17

The Metadata query now includes DeployedComponent and ServiceComponent identities,
DescriptiveComponent/ProviderConnections relationships and narrowly selected
ReportProperty values. These include web application context roots, assignment
and enablement, component labels/URLs, VA paths, backup retention and configured
account names. All retain object/Note/property-line provenance. No raw Notes,
passwords or arbitrary Property/Command values are exported. The existing
32,767-byte Note, time, object and output limits still apply; limits or omissions
remain explicit. The revised query is tested with simulated CSV output; execution
on an actual SAS 9.4 server remains a required field check.

The optional initial report-details block can record custom changes/reasons and
group purposes as owner declarations. See QUICKSTART.md
for the exact formats and unattended flags. Local systemd collection already
records executable, User, Requires, Wants and After; the report keeps their
semantics distinct and does not infer command operands or execution success.

# Utilities snapshot fields — collector 5.2.16

The Utilities catalogue already collects shared/per-component configuration
properties, Metadata connection properties, dated plans and configBundle.xml.
This revision retains AutoLoad logfile names, Web Application Server enablement
flags (including false/no), server names and product-to-server references.
These are recorded snapshot settings: available definitions and enabled flags
do not prove installed products, local instance counts or live service status.
Invalid/dynamic values remain omitted with partial diagnostics. Collect every
relevant level/context; never flatten SASApp and custom application contexts.
No new question, target dependency or execution of vendor scripts is introduced.

# Log destination collection — collector 5.2.15

Adds selected Metadata log properties and Batch LogDir, structured local log
options, and support for the standard SAS logging XML namespace. It preserves
filename patterns and does not invent missing directories. Existing prompts,
limits, read-only behavior and credential protection remain. The Metadata query
is tested through simulated output; live SAS validation remains outstanding.
No Python or new target dependency is added. See docs/sas94/LOG_LOCATIONS.md in
the project for report mapping rules; this package contains the runtime files.

# Metadata backup directory — collector 5.2.14

Section 4.1.5 now includes the owner-authorized Metadata backup directory.
Read only `iomsrv.metadatasrv.backup.dir` from Notes of a Metadata LogicalServer
(ClassIdentifier 0217E202-B560-11DB-AD91-001083FF6836). The existing private SAS
session exports that selected path with Note URI/property-line provenance.
The AWK adapter checks type, class and path. It never exports raw Notes.
Existing local configuration properties extraction also supports this field.
No new prompt or target dependency is added. Do not assume a fixed path or Lev.
The Metadata backup path does not identify the active Metadata repository or
the deployment shared vault. Live SAS validation of the changed query remains
outstanding; local Shell collection and simulated query import are tested.

# Product repository collection — collector 5.2.13

Section 4.1.5 now uses selected product repository directories from local
configuration properties and Metadata SoftwareComponent Notes. The existing
Metadata connection questions are sufficient; no new dependency is introduced.

For `svrbakupevm`, `webinfpltfm` and `bihpgrdc`, the SAS query reads at most
20 Notes per component in private session memory. It exports only the shared
backup vault, Content Server repository and VA autoload/application directory
properties. Source records retain component URI, TextStore URI, property and
internal line. Raw TextStore content and arbitrary values are never exported.
Normal time/output limits apply; Notes reaching 32,767 bytes, selected lines
reaching 4,096 bytes, Java escapes, continuations, variables and missing or
inaccessible values remain partial. Existing local properties collection still
works when Metadata is unavailable. No repository contents are collected.

Recorded paths do not prove live directory availability. Local POSIX Shell
collection and simulated SAS-output import have been tested. The changed SAS
Metadata query still requires execution/validation on an actual SAS 9.4 server.
See [section 4.1.5 mapping](../../docs/sas94/PRODUCT_REPOSITORIES.md).

# General Summary collection — collector 5.2.12

The report's [section 4.1.3 hotfix mapping](../../docs/sas94/HOTFIXES.md) uses
the existing `registry_xml` and `registry_xml_variant` rules. Preserve both
product and maintenance projections from each host: the report joins names
and individual hotfix IDs within their original registry snapshot. No new
collector question, executable change or dependency is required for this review.
Downloaded hotfix packages do not establish installed hotfixes.

Optional, bounded `lscpu` collection now records Model name and Hypervisor vendor.
The existing `df` parser retains usage percentage as well as every device,
mount, size, used and available value. No filesystem rows are filtered out.
The collector also checks Foundation `sasv9.cfg` and `nls/en/sasv9.cfg` under
each selected SASHome. A selected batch configuration takes precedence in the
report; an unverified conventional path is yellow and marked inferred.
No extra questions or mandatory dependencies are added. The report's CPU Count
shows cores only; Processor Speed uses the complete CPU Model name.

# General Summary collection — collector 5.2.11

The [General Summary mapping](../../docs/sas94/GENERAL_SUMMARY.md) records all
fields and their exact sources. This version exports the existing optional
batch configuration selection as `sas.paths.batch_config`, with its readability
status, and checks `<SASHome>/InstallMisc/HotFixes` for each selected installation.
The selected executable availability is recorded even with `--skip-sas`; this
does not certify that SAS ran. Offline staging paths are not installed paths.

DMI model, CPU frequency, memory, filesystems and network continue to use the
existing local Linux probes. No new questions or dependencies are required.
Missing permissions or observations remain explicit; values are not guessed.

# Selected Plan collection — collector 5.2.10

The existing `Deployment Plan` question (or `--plan /absolute/path/file.xml`)
defines the report's Plan pathname. The answer is saved as `sas.paths.plan`
with host, time, operator origin and availability status. Historical responsefile
`CUSTOMIZED_PLAN_PATH` values are retained separately. The report generator may
use these as recorded installation evidence when no collector selection was
supplied, without claiming current file availability. Offline input paths are
recorded only as staging locations.

The explicitly selected file is processed before the general scan, including
custom filenames. Its sanitized technical content is delivered as
`evidence/configuration/<id>-<filename>.jsonl`; `evidence/files.jsonl` and
`reports/collected-files.txt` link that extract to the selected source path,
source hash when available, and read/parse/export status. This is not a raw XML
copy. Size/access/parser limits still apply and failures remain explicit.
No additional prompt or dependency has been introduced.

# Architecture report mapping — collector 5.2.9

The [page 11 installation-distribution mapping](../../docs/sas94/PAGE_11.md)
uses existing host identities, selected Depot paths, installation responsefile
paths and host-bound registry names. Keep the actual Depot path selection in
each package; do not substitute a SID parent directory or an unbound
`install.properties` value. No additional collector question is required.

The [page 10 standard-text correction](../../docs/sas94/PAGE_10_TEXT.md) also uses
the existing registry `install_user` projection (`sas.installer_recorded`) for
the installation-account field. The collecting Linux user must not substitute
that value. No additional prompt or collection command is required.

The page 10 review maps existing hostname/Linux, registry and literal web
configuration outputs to the architecture diagram. No additional collector
dependency or prompt is required. For exact input paths, missing service
associations and current report-mapping limits, see
[PAGE_10.md](../../docs/sas94/PAGE_10.md). The collector remains POSIX Shell;
diagram rendering occurs only on the report workstation.

# Engagement Summary — collector 5.2.9

The report owner confirmed section 3.3 as standard template text: only the
customer, environment and SAS version vary. The engagement date now reuses
Document History and remains yellow. The historical optional dialogue asked customer
and SAS participant names/roles; that block was removed in 5.2.42. It no longer asks engagement dates, planning,
collaboration or scope. Legacy CLI options still preserve explicitly supplied
observations, but those observations do not replace the approved standard prose
or Document History date. See [PAGE_08.md](../../docs/sas94/PAGE_08.md).

## Previous 5.2.8 behavior (superseded)

The wizard now offers one optional group of six engagement questions after
Document Author: dates/period, customer participants, SAS participants,
planning/preparation, collaboration/migration and scope. Unknown answers can
be left blank. Confirmed answers are environment-scoped `engagement.*` facts
with manual operator provenance, not technical observations. See
[QUICKSTART.md](QUICKSTART.md) for the dialogue and CLI options, and
[page 8 mapping](../../docs/sas94/PAGE_08.md) for field sources and exclusions.
The technical discovery/collection remains unchanged and requires no Python.

# Depot usage and customer mapping — collector 5.2.7

After the initial configuration and confirmation, the collector measures the
selected full SAS Software Depot with bounded `du -sh`, followed by the existing
`du -sk` numeric probe. This retains exact allocated KiB and supports tools
without `-h`. Each command has its own timeout; errors remain explicit and do
not stop other collection. Separate scans can differ if the Depot changes.
The results, host, timestamp and commands are in
`collection/sas_installation/facts.jsonl` as `sas.paths.depot_size_human` and
`sas.paths.depot_size_bytes`. Directory symlinks are not traversed.

The report owner requested that the existing Software Order customer slot use
the customer/project answer, and that the depot-space slot accept measured
**occupied** space. These rules are shared by targeted and full generation.
The template labels remain unchanged; an occupied size is not a vendor minimum
requirement. Offline copies do not establish the SAS host's Depot size. Multiple
host/depot observations require attribution rather than summation. Provisional
report answers are highlighted; the collector has no customer-specific size
default and does not request the customer name twice.

# Document History inputs — collector 5.2.6

The initial wizard now asks for the report author after the environment.
`--document-author 'Name'` supports unattended use. An omitted author is recorded
as unavailable rather than inferred from a Linux/SAS account. `document.author`
retains operator-prompt attribution; `document.collection_date` records the UTC
collection start. Both have document scope rather than host scope.

The generator uses the extraction month/year as a yellow review/distribution
date default, version 1.00, and two distribution rows: SAS Project Team and
(Customer) Project Team. The customer/environment form both Document Name and
the final filename. See [page 6 rules](../../docs/sas94/PAGE_06.md) and the
[current quick start](QUICKSTART.md). No Python is required on the SAS host.

# Software Order evidence — collector 5.2.5

The collector now projects selected attributes from `order_data/*/order.xml`
under the selected depot, `order.xml` at an explicitly selected depot/order root,
and `*order.xml` copies under the additional input root. It exports order number,
description, SID site identifiers, release and media metadata with file/hash/line
provenance. Installation keys and other unlisted attributes are not exported.
`order_ext.xml` and `platreq.xml` under `order_data/*/` are inventoried only.
Existing SID and registry collection is retained. No new dependency or prompt
is needed to collect these files.

The media timestamp is not a confirmed commercial **Order Date**. SID birthday,
depot creation user and `du`/`df` output cannot establish order date, customer
representative or **required** depot space. The current mapping above uses the
operator's customer name and distinguishes occupied space. Commercial order date
and commercial/contract site numbers still need the order e-mail or explicit,
attributed answers; the workstation report command accepts `--answers`.
Never supply the installation key. Detailed rules:
[Software Order mapping, original template page 7](../../docs/sas94/SOFTWARE_ORDER.md).

# Single Machine menu — collector 5.2.4

The current menu is documented in [QUICKSTART.md](QUICKSTART.md). The following describes the historical menu, replaced in 5.2.42. Position 7 was **Single Machine (All in One)** and position 5 is **Grid Node**. Selecting 7 declares environment-wide `Single Machine Deployment`, records the selection as manual evidence and skips the separate deployment question. Additional component discovery remains enabled, including LASR. This selection is not proof that every selected product is installed.

The Other option has been removed from the interactive menu. Custom/unlisted components remain discoverable. Automatic detection (9) discovers without predefined roles. All local components (A) explicitly includes everything discovered locally; currently 9/A have the same inclusive scope. Neither 9, A nor a combination of local tier roles automatically proves a complete single-machine environment. Named CLI roles preserve unattended compatibility.

# Official website and automatic deployment — collector 5.2.2

The initial dialogue asks for the official customer HTTPS website, stored as `identity.customer_website` with manual provenance and no host scope. `--customer-website https://www.example.com/` supplies it without the question. The collector does not contact the site. Logo lookup and conversion are performed at the report workstation, with source URL, selector, timestamps and hashes retained.

Leave deployment blank or use `--deployment-type auto` for automatic analysis of the consolidated evidence. At least two distinct observed Linux machines with host-bound SAS evidence in the same environment establish Multi-Machine Deployment. One observed machine can suggest Single Machine Deployment, but complete environment scope still needs confirmation. Metadata aliases, endpoints and planned client machines are not physical host counts. Existing single/multi overrides remain supported and their provenance is retained.

See [current quick start](QUICKSTART.md) and [page 01 rules](../../docs/sas94/COVER.md). The older notes below describe the earlier declaration-only stage; automatic analysis now supersedes that restriction.

# Page 01 report mapping — collector 5.2.1

Run `sh collect_sas94.sh` with the supplied companion files. The initial dialogue now asks for the deployment of the **complete environment**, independently of the roles on the current machine:

```text
Deployment of the COMPLETE environment (independent of local server roles):
1) Single Machine Deployment | 2) Multi-Machine Deployment
Deployment (1/2; Enter if not yet confirmed):
```

For unattended execution use `--deployment-type single` or `--deployment-type multi`. The package records `deployment.type` as an environment-wide operator assertion (`method=manual`, `evidence_class=manual_user`, no host scope). If the answer is unknown/omitted, collection continues with an explicit missing-field event. Never select a value simply because this invocation observes one machine.

The other cover inputs already collected are customer/project name, environment, Linux release, SID product names and registry product names. The Linux release comes from `/etc/os-release`; SID summaries retain each product line and omit authorisation secrets. Supply the actual Depot or an additional directory containing the SID. Licensing is not proof that a product is installed or running. Version/date are generated at reporting time; obtain the approved customer logo separately at the report workstation.

See [page 01 mapping](../../docs/sas94/COVER.md) for field ownership, precise collection rules and the generated source map. This release adds no target-server dependencies.



# Recolha SAS 9.4 — Shell portátil v5.2

Estas instruções descrevem a versão histórica v5.2. Para os comandos e perguntas
atuais, siga o início deste ficheiro e [QUICKSTART.md](QUICKSTART.md).

Executar `sh collect_sas94.sh` no servidor Linux, sem Python, jq, xmlstarlet ou instalação de software. Manter junto do script a biblioteca `discovery_sas94.sh`, os cinco ficheiros AWK, o catálogo TSV e os dois programas SAS incluídos. Os coletores Python/PowerShell anteriores continuam disponíveis separadamente.

## Executar

```sh
tar -xf SAS94_Collector_v5.2.tar
cd SAS94_Collector_v5.2
sh collect_sas94.sh
```

O utilizador escolhe a pasta de resultados, por exemplo `/var/tmp/sas94-resultados-sessao`. Pode antecipar esse valor sem desativar o diálogo:

```sh
sh collect_sas94.sh --output-root /var/tmp/sas94-resultados-sessao
```

Cada execução cria uma pasta nova e um TAR; gzip é opcional. O coletor não transfere o pacote pela rede.

## Perguntas e sequência

1. Cliente, website, ambiente e autor. O servidor é identificado automaticamente; a pasta de resultados pode ser alterada.
2. Um ou vários tiers deste servidor, por rato/teclado ou números. A opção 7 declara Single Machine (All in One).
3. SASHome e SASConfig/SASCFG. O executável/configuração batch são identificados automaticamente quando possível. Depot, plano e Grid/LSF são opcionais; fontes adicionais continuam disponíveis por flags.
4. No tier Metadata/All in One, ligação automática a partir de um único metaparms.sas válido. Se necessário, pede os dados em falta; a password não aparece no ecrã.
5. Descoberta limitada de ficheiros, processos e serviços. A consulta Metadata, quando aplicável, ocorre nesta fase e é reutilizada. Não são lançadas sessões Workspace remotas.
6. Se forem encontrados componentes além da seleção, pergunta `Incluir também esses ficheiros? [S/n]:`. Recusar preserva o inventário e assinala a extração não autorizada como parcial.
7. Um resumo curto mostra servidor, tiers, caminhos e informação prevista. `Iniciar a recolha? [S/n]:` inicia a extração local, sondas Linux, SAS batch, configurações de logs e consultas Grid aplicáveis.
8. No final, mostra o estado legível, o número de registos com falha quando existem e os caminhos do pacote/pasta. Os detalhes permanecem em JSONL/JSON para análise e importação. Não há mais perguntas durante a recolha normal.

Cancelar na revisão remove os resultados de prévia desta execução. Consultas de leitura já efetuadas não são apresentadas como se nunca tivessem ocorrido. Configurações SAS, serviços, Metadata e Grid não são alterados.

## Executável SAS e links de instalação — correção v5.1.1

Após indicar SASHome, o diálogo procura `<SASHome>/SASFoundation/9.4/sas` e propõe o lançador quando é um ficheiro legível e executável. Basta Enter para aceitar; continua a ser possível escolher outro executável ou `-` para omitir. Em modo não interativo, `--sas-home` também permite esta deteção quando não se fornece `--sas-executable`; não escolhe silenciosamente uma instalação diferente no PATH.

O lançador `sas` pode ser um link simbólico legítimo, incluindo um link relativo. A v5.1 rejeitava esses links tanto na sugestão como na introdução manual. A v5.1.1 permite-os **apenas no executável SAS selecionado**, verifica leitura/execução e mantém o caminho original ao executar, pois o lançador pode depender da sua localização. Não usa `readlink` como requisito. O caminho verificado fica em `sas.paths.executable`, com origem e data; isso não prova que as consultas tenham tido sucesso.

Um link quebrado/circular, um diretório ou um ficheiro sem permissão de execução não é aceite. O diálogo explica a falha e permite corrigir ou omitir; sem executável válido a recolha Linux continua e as consultas SAS ficam por executar. As regras de não seguir links durante a pesquisa, leitura de configurações, validação de resultados SAS e escrita do pacote permanecem em vigor.

Ver [validação da correção do executável](../../docs/sas94/EXECUTABLE_VALIDATION.md). A validação usa lançadores Shell simulados; autenticação e consultas SAS reais continuam a exigir execução no servidor de destino.

## Conteúdo recolhido por ficheiro — v5.2

O pacote inclui agora `evidence/configuration/<id>-<nome>.jsonl`, um extrato técnico por fonte interpretada, e `reports/collected-files.txt`, o índice que liga cada caminho original ao conteúdo entregue e ao seu estado. Cada registo conserva valor, ficheiro/hash de origem, linha ou localizador XML, host e data. `evidence/files.jsonl` distingue `content_status=sanitized_fields` de `not_exported`; inventariar um nome não significa ter extraído o conteúdo.

`registry.xml`, `sasv9.cfg` e `sasv9_local.cfg` conservam os parsers existentes. A v5.2 acrescenta as propriedades técnicas reconhecidas de `install.properties`, atribuições literais de `sasenv*`, `setenv.sh`, `level_env*` e scripts SAS de arranque/configuração reconhecidos, bem como parâmetros permitidos de `wrapper.conf`. O catálogo e a descoberta por nome abrangem níveis/contextos personalizados. Os scripts são lidos, nunca executados. Valores dinâmicos não são expandidos nem apresentados como configuração efetiva; omissões ficam identificadas com a sua linha.

Os extratos são JSONL com campos técnicos selecionados; **não são cópias integrais dos originais XML/CFG/Shell**. Chaves privadas, credenciais, bases de dados dos repositórios e outros conteúdos excluídos conservam apenas inventário. Não se promete remoção segura de segredos em cópias cegas de ficheiros arbitrários. São permitidos até 2 000 extratos, 16 MiB por extrato e, no conjunto, o orçamento `--max-total-bytes` (64 MiB por omissão); se ultrapassados, é registado estado parcial, mantendo as evidências já obtidas.

Ver [validação da recolha de conteúdo](../../docs/sas94/COLLECTION_CONTENT_VALIDATION.md) e o [inventário completo por função](../../docs/sas94/SHELL_FILE_INVENTORY.md).

## Descoberta independente dos Tiers

A seleção manual é uma orientação; nunca filtra a descoberta inicial. O motor combina o [catálogo de ficheiros conhecidos](file_catalog.tsv), assinaturas de componentes em qualquer nível/contexto, processos e propriedades de serviços, além das relações Metadata acessíveis. Ficheiros/diretórios não classificados são conservados como componentes adicionais, com limitações explícitas.

Ver [revisão All-in-One e validação v5.1](../../docs/sas94/ALLINONE_INVENTORY_VALIDATION.md), [componentes e critérios](../../docs/sas94/DISCOVERY_COMPONENTS.md), [projeção Metadata](../../docs/sas94/METADATA_DISCOVERY.md) e [inventário dos ficheiros conhecidos](../../docs/sas94/SHELL_FILE_INVENTORY.md).

A v5.1 alterna a pesquisa entre raízes e diretórios para chegar a configurações pequenas mesmo quando existem muitos recursos web. O catálogo tem 202 regras, incluindo fragmentos Apache em TXT, AutoLoad, Environment Manager, ActiveMQ/Geode, PostgreSQL, limites Linux e resolução de identidades. Sampleplans/templates e variantes históricas reconhecidas conservam inventário sem fornecer configuração ativa.

Nomes de pastas são indícios, não provas de serviços ativos. SAS Foundation não prova um Compute configurado. `lsf.conf` não identifica, por si só, Control versus Execution. VAAR/LASR reconhecidos apenas pelo nome permanecem candidatos. As associações usam caminhos observados ou relações Metadata explícitas, nunca proximidade de nomes.

Objetos Metadata remotos continuam no pacote. **Nenhum caminho Metadata alimenta a pesquisa local**, mesmo quando também existe um caminho igual nesta máquina. Componentes locais sem correspondência Metadata mantêm-se independentes. Serviços/processos SAS candidatos sem caminho identificável são registados com caminhos nulos e estado parcial.

## Raízes múltiplas e automação

No diálogo, fornecer uma raiz que contenha vários níveis ou acrescentar outras raízes. Nomes diferentes de Lev1/Lev2 e contextos diferentes de SASApp são aceites. Na CLI, `--sas-home`, `--config-root`, `--additional` e `--logs` são repetíveis:

```sh
sh collect_sas94.sh --non-interactive --yes --offline \
  --client EXEMPLO --environment TEST --roles metadata \
  --config-root /copia/instalacao-a --config-root /copia/instalacao-b \
  --output-root /var/tmp/sas94-recolha-offline
```

Mesmo com `--roles metadata`, este exemplo descobre outros componentes nas duas raízes e inclui-os por omissão. `--include-additional no` conserva a descoberta mas restringe a extração aos componentes autorizados. Os aliases numéricos antigos de `--roles` mantêm compatibilidade com a v4; para automação nova, usar nomes como `metadata,grid-control` ou `auto`. A numeração do menu interativo é a nova lista apresentada no ecrã.

`--offline` lê cópias sem recolher hardware/processos locais ou executar SAS/LSF. `--skip-sas` conserva Linux/ficheiros, sem batch/Metadata. No tier Metadata, uma ligação literal válida de `metaparms.sas` é automática; sem ela, as credenciais exigem diálogo interativo. Não existe parâmetro de password. A primeira SASHome/configuração/executável selecionados definem a sessão batch: outras instalações são inventariadas, mas não recebem automaticamente sessões batch adicionais.

## Segurança e ferramentas

São usados `/bin/sh`, AWK POSIX e comandos Linux básicos: sed, grep, cat, wc, mkdir, chmod, rm, rmdir, cp, mv, date, uname, tr, sort, dirname, dd, ls, sleep, find e env. Terminal/stty são necessários para entrada oculta. Ferramentas de rede, serviços, SHA-256, gzip e LSF são opcionais e verificadas antes do uso. Sem TAR conserva-se a pasta estruturada; sem SHA-256 a falta de verificação criptográfica é declarada.

Aplica `umask 077` e verifica modos 0700/0600, incluindo ACLs herdadas, antes de escrever credenciais. Não muda as permissões da pasta de saída já existente do operador. O arquivo é construído numa área privada e só depois publicado. Passwords não passam em argv/ambiente SAS e não são incluídas nos resultados.

Não executa autoexecs/scripts encontrados, não usa eval, não lê shadow, não copia chaves/keystores e não exporta logs operacionais. Exporta campos permitidos e, apenas quando verificado, texto integral seguro de configuração; ficheiros irrelevantes são excluídos. Fontes desconhecidas e XML não suportado permanecem parciais.

Root/a própria conta, SIGKILL e falha de energia podem ultrapassar as garantias de privacidade/limpeza. Não se promete apagamento físico em snapshots/journaling. Sem setsid, a limpeza pode não alcançar descendentes reparentados. A sessão SAS usa WORK/SASUSER privados, tracing e autoexec desativados; LOGCONFIGLOC/PRINTTO e autenticação reais exigem aceitação no SAS de destino.

## Limites e significado de completude

Por omissão: 64 raízes, 5000 diretórios/ficheiros candidatos ao relatório, profundidade 8, 60 segundos de pesquisa ativa por raiz, 8 MiB por ficheiro e 64 MiB de leitura total. Processos: 512; unidades de serviços: 256; sondas: 6 segundos; batch SAS: 900 segundos. Logs operacionais excluídos. Cada facts*.jsonl tem até 16 MiB. Opções ajustáveis constam de `--help`.

Em instalações extensas, o limite de pesquisa pode produzir um pacote parcial mesmo quando os principais ficheiros já foram encontrados. Para permitir mais tempo por raiz, mantendo o diálogo interativo e os restantes limites:

```sh
sh collect_sas94.sh --scan-seconds 180
```

O tempo total inclui ainda parsing/exportação e pode exceder esse valor. Aumentar o orçamento não resolve falta de permissões, formatos desconhecidos ou conteúdos inacessíveis; verificar sempre os estados e eventos no pacote.

A pesquisa usa uma fila por níveis, alternando cada diretoria após 128 entradas. São adiados recursos reconhecidos dentro de `.war` em `WebAppServer/.../sas_webapps` (`resources`, `html`, `scripts`, `images`, `WEB-INF/lib`) e temporários `temp`/`work` do Web Application Server, `Web/Temp` e `SASStudioSessions`. `conf`, `META-INF`, `WEB-INF/classes` e `WEB-INF/web.xml` continuam elegíveis. Cada árvore adiada produz um evento parcial, sem inventar contagens dos seus descendentes. Outros diretórios com estes nomes, por exemplo o `work` do Information Retrieval Studio, não são excluídos por uma regra genérica.

`WebServer/conf/original` é referência; `WebServer/conf/Backup`, `WebServer/ssl/Old` e snapshots datados `Backup/Results/<data>T...` são candidatos históricos. A presença do nome não prova atividade/idade. Configurações técnicas sem parser ou não interpretadas em componentes conhecidos ficam `unparsed_configuration` e parciais; o simples inventário não as transforma em recolha completa.

O classificador limita componentes/associações e regista omissões. Endpoints de configuração têm orçamento de 2000 ligações/2 MiB; consultas Metadata têm limites próprios. Não há afirmação de descoberta exaustiva de todo o filesystem: componentes fora das raízes fornecidas/identificadas e sem sinais locais podem não ser encontrados. Permissões, limites, exclusões e candidatos não resolvidos impedem declarar recolha completa.

`identification_status` distingue identified/candidate/unknown. `collection_status` descreve a recolha de evidências desse componente, não saúde operacional. Hardware deriva do Linux local; CPUCOUNT/licenças não substituem medições. A sessão batch local pode ter opções/bibliotecas diferentes de um Workspace habitual.

## Output e consolidação

```text
sas94-<host>-<UTC>-<id>/
  collection.json
  collection/
    sas_configuration/components.jsonl  # componentes do filesystem
    metadata/components.jsonl           # objetos Metadata, quando disponíveis
    metadata/endpoints.jsonl
    services/components.jsonl           # candidatos sem caminho, quando existirem
    system/ hardware/ network/ services/ sas_installation/
    sas_session/ grid/ logs/ security/    # facts.jsonl em cada área
  evidence/files.jsonl
  evidence/configuration/*.jsonl      # extratos técnicos por fonte
  evidence/source-tree.jsonl          # ligação entre origem e vista legível
  ficheiros/<caminho-original>        # cópia verificada ou .extrato.txt
  manifest/files.jsonl
  manifest/SHA256SUMS                    # se a ferramenta existir
  validation/report.json
  validation/events.jsonl
  reports/RELATORIO_RECOLHA.txt
  reports/collection-report.txt
  reports/collected-files.txt          # índice de conteúdo entregue
```

Os componentes conservam identidade, tipo, host/localidade, caminhos, ficheiros/logs, processos/serviços/endpoints, origens e estados. Seleção inicial e âmbito autorizado ficam em `collection.discovery.policy`. Pacotes v4/v5 continuam importáveis. O ciclo de vida de referências, históricos e recursos adiados fica explícito no inventário/eventos, sem os promover a configuração ativa.

Na máquina de análise, com o ambiente habitual da aplicação:

```sh
.venv/bin/python -m app.cli sas94 consolidate /caminho/consolidado \
  /caminho/servidor-a.tar.gz /caminho/servidor-b.tar
.venv/bin/python -m app.cli sas94 generate /caminho/consolidado /caminho/entrega
```

Python só é usado aqui na aplicação. O Word não participa na recolha nem fornece valores da instalação. Validação atual: [ALLINONE_INVENTORY_VALIDATION.md](../../docs/sas94/ALLINONE_INVENTORY_VALIDATION.md). Os resultados v4/v5 anteriores e os respetivos pacotes permanecem como histórico no repositório.

<!-- legacy collectors -->

## Compatibilidade: coletores anteriores

`collect_sas94.py` continua disponível para utilizadores da versão 3, com `python3 collect_sas94.py`. A entrada recomendada em Linux e a distribuição v5.1 usam exclusivamente Shell. As instruções seguintes descrevem a alternativa Windows e a execução manual opcional em sessões existentes.

## 1. Recolha Windows em cada servidor

Copiar esta pasta para uma localização local, por exemplo `C:\Temp\SAS94-Collector`. Usar Windows PowerShell 5.1 ou PowerShell 7 no Windows, com uma conta autorizada a consultar serviços, registo e diretórios SAS. Falhas de acesso ficam registadas; não são interpretadas como ausência de informação.

```powershell
Set-Location 'C:\Temp\SAS94-Collector'
.\Collect-SAS94.ps1 -OutputRoot 'C:\Temp\SAS94-Recolha' | Format-List
```

O coletor tenta descobrir os diretórios a partir do registo Windows e da configuração dos serviços. Se não os encontrar, ou para limitar a recolha às instalações certas, fornecer os caminhos reais da máquina:

```powershell
.\Collect-SAS94.ps1 `
  -OutputRoot 'C:\Temp\SAS94-Recolha' `
  -SasHome 'D:\sasbin' `
  -ConfigRoot 'D:\sascfg\Lev1' | Format-List
```

Os caminhos do segundo exemplo devem ser ajustados à instalação. Podem ser fornecidos vários SASHome/ConfigRoot como arrays PowerShell. Não colocar `OutputRoot` dentro dos diretórios de origem. O coletor cria uma pasta nova com hostname, data UTC e identificador aleatório; não substitui recolhas anteriores.

Executar em cada servidor Windows do ambiente. As secções manuais seguintes aplicam-se ao PowerShell e a consultas numa sessão já existente. O novo fluxo Linux executa os programas automaticamente.

## 2. Execução manual opcional — runtime/licenciamento SAS

Usar uma sessão SAS 9.4 com a configuração da instalação que se pretende documentar. Em Enterprise Guide, o programa corre no servidor da sessão Workspace, que pode ser diferente do computador do utilizador; o output é gravado nesse servidor. Uma máquina que não tenha Base SAS não deve receber uma recolha de runtime de outra máquina como se fosse sua.

Criar previamente a pasta de saída, por exemplo com o PowerShell acima. Numa sessão SAS configurada, executar:

```sas
%let SAS94_OUTPUT_DIR=C:\Temp\SAS94-Recolha;
%include "C:\Temp\SAS94-Collector\Collect-SAS94-Runtime.sas";
```

O programa cria um subdiretório exclusivo e mostra a sua localização no log. A variável de ambiente `SAS94_OUTPUT_DIR` também pode ser usada; a macrovariável explícita tem precedência.

`PROC PRODUCT_STATUS` descreve produtos/versões na instalação dessa sessão. `PROC SETINIT NOALIAS` consulta a licença aplicada: não aplica nem renova uma licença e não estabelece direitos contratuais de suporte. Eventuais referências a CPU/modelo no SETINIT são dados de licenciamento; o hardware observado vem das consultas Linux/Windows.

Para recolher os logs destas duas consultas, o programa usa temporariamente `PROC PRINTTO`, regressando depois ao log normal da sessão. Executar numa sessão sem um redirecionamento `PRINTTO` personalizado pré-existente, ou numa sessão batch configurada para esta recolha. Não existe uma forma genérica de recuperar automaticamente o destino personalizado anterior.

## 3. Execução manual opcional — metadados SAS

Usar uma sessão que já tenha uma ligação válida ao SAS Metadata Server e ao repositório pretendido. Não colocar palavras-passe nestes scripts. As permissões Windows e SAS são independentes: acesso administrativo ao Windows não garante visibilidade completa dos objetos SAS.

```sas
%let SAS94_OUTPUT_DIR=C:\Temp\SAS94-Recolha;
%include "C:\Temp\SAS94-Collector\Collect-SAS94-Metadata.sas";
```

O programa usa a ligação e o repositório ativos, sem os alterar. Para exigir um repositório específico, indicar o seu nome antes do `%include`:

```sas
%let SAS94_METADATA_REPOSITORY=Foundation;
```

Se o repositório ativo não corresponder ao pedido, corrigir a ligação na sessão e repetir a recolha. O script não muda silenciosamente de repositório. Não assumir `Foundation` se a instalação usa outro repositório.

Uma consulta completa ao repositório relevante pode ser feita uma vez por ambiente, desde que o utilizador tenha a visibilidade necessária. Executar também nos restantes repositórios relevantes, se existirem. As recolhas de runtime são específicas de cada instalação/contexto.

## 4. O que devolver

Guardar as pastas produzidas pelos três scripts, sem misturar os ficheiros de hosts/contextos diferentes. Em cada recolha Windows, consultar primeiro:

- `host.json`: identidade, data e versão do coletor.
- `probes.json`: hardware, SO, volumes, IPs, dependências, tarefas e estado de cada consulta Windows.
- `status.json` e `events.json`: falhas de acesso, limites, diretórios não determinados e limitações.
- `files.json`: caminhos, hashes dos ficheiros analisados e estado de leitura.
- `configuration.json` e `deployment-registry.json`: propriedades e relações extraídas.
- `services.json`, `processes.json` e `listeners.json`: estado observado no instante da recolha.
- `manifest.json` e `SHA256SUMS`: integridade dos outputs.

O programa de runtime produz `runtime-context.csv`, `runtime-options.csv`, `runtime-libraries.csv`, `runtime-status.csv`, `product-status.log` e `setinit.log`. O programa de metadados produz `metadata-context.csv`, `metadata-objects.csv`, `metadata-attributes.csv`, `metadata-associations.csv` e `metadata-status.csv`. Conservar todo o subdiretório indicado no log, incluindo resultados parciais e erros.

Podem ser comprimidas as pastas de resultados para transferência. Neste caso, colocar os resultados em:

```text
cases/sas94/<cliente-ou-caso>/input/recolha-direta/
```

Para o cliente BIC, a raiz fornecida é `/mnt/Lab/ViyaDocSAS/cases/sas94/bic/`. Manter os inputs e resultados desse cliente separados de `instalacao-01/`, que contém o caso anterior. Os servidores SAS BIC identificados nas fontes são Linux; usar o coletor Linux para esses hosts.

Esta pasta de destino é uma instrução de organização para a cópia dos resultados; não existe qualquer envio automático pela rede. Não incluir outros logs/configurações brutos na transferência por iniciativa do coletor.

## Limites e interpretação

O PowerShell só consulta configuração e escreve na sua pasta de saída. Não usa `Win32_Product`, não executa instaladores, não inicia/para serviços, não executa os scripts/autoexec encontrados e não faz testes ativos de conectividade ou restauro.

São extraídos apenas valores e argumentos permitidos. Valores secretos e propriedades/argumentos não compreendidos são omitidos; os comandos completos e os ficheiros brutos não são copiados. Um argumento omitido continua por determinar. Os inputs e outputs contêm informação privada da instalação, como nomes de máquina, contas, caminhos e dados de licença.

A pesquisa de ficheiros tem limites: por omissão 3 000 entradas de ficheiro, profundidade 8, 8 MiB por ficheiro e 128 MiB de leitura total. Diretórios/ficheiros com reparse points, junctions ou links simbólicos não são seguidos; as raízes devem ser caminhos locais absolutos. Os limites podem ser ajustados pelos parâmetros `MaxFiles`, `MaxDepth`, `MaxFileBytes` e `MaxTotalBytes`; verificar sempre se a recolha ficou parcial. `SkipWindowsQueries` existe para testes/revisão offline, não substitui a recolha real no Windows.

A recolha de metadados limita-se a 1 500 candidatos por tipo, 5 000 objetos distintos, 200 destinos por associação/objeto, 30 000 ligações no total e 300 segundos entre chamadas à API. Uma chamada já em curso depende do timeout da ligação SAS. O estado final cobre apenas as consultas permitidas e os objetos visíveis nessa sessão; não comprova ausência de objetos ocultos nem permissões efetivas.

As relações encontradas entre serviço, configuração, ficheiro e componente são evidência; um nome de pasta, por si só, não identifica um produto. Includes/macros e valores não resolvidos são conservados como referências, sem executar código. Configurações partilhadas podem não ter um único produto proprietário. O inventário Windows numa VM descreve os recursos apresentados à VM, não o hardware físico do hipervisor.

O estado atual e os ficheiros encontrados não comprovam toda a história da instalação. Uma cópia antiga de `registry.xml` encontrada no disco não fica automaticamente autenticada como inventário da instalação local. O manifesto regista onde e quando o ficheiro foi lido e permite avaliar a sua origem.

Continuam a exigir outra evidência ou confirmação: autor/revisor/contactos, âmbito e datas da intervenção, motivo das customizações, contratos/direito de suporte, logótipo autorizado, aprovação de arquitetura e resultados de testes que nunca foram executados. Campos sem evidência continuam por confirmar no relatório.

## Validação disponível

Os testes dos coletores anteriores cobrem parsing, menu, ficheiros sintéticos, consultas simuladas, segredos, XML inseguro, links, limites, hashes e preservação de inputs. A recolha Linux também foi executada na máquina de desenvolvimento, identificada separadamente dos servidores BIC. O coletor Python v3 preservado usa apenas a biblioteca padrão e sintaxe compatível com Python 3.6+; o runtime local de teste é Python 3.12. Esta dependência pertence à alternativa v3; a entrada Shell v5.1 descrita no início deste guia não usa Python. Windows PowerShell 5.1, versões antigas de Python, LSF/SAS Grid real e uma sessão SAS 9.4 ainda requerem validação no ambiente de destino. A orquestração automática foi testada com processos simulados, incluindo credenciais, falhas, timeout e limpeza. Os programas `.sas` têm revisão estática; nenhum teste local é apresentado como execução num servidor SAS do cliente.

Para os testes PowerShell num posto de desenvolvimento, definir `PWSH` com o executável disponível e executar `python -m pytest tests/test_sas94_collectors.py`. O coletor não adiciona dependências à aplicação Python nem é incluído na imagem Docker.

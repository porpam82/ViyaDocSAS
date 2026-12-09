# Tier-aware Collector delivery — 5.2.58, 7 December 2026

Completed the requested full release, preserving all v5.2.57 fixes. The portable
archive has 20 files and an adjacent checksum; source under collectors/sas94.
Archive: `dist/SAS94_Collector_v5.2.58.tar.gz`.
SHA-256: `0ae3b4c5693f5c82d21311bb6e94bbda1e3aafa5e6192ba3d57500d20a02122e`.

Selection policy runs before discovery: tiers precede environment and identity;
client/website/author and Depot/Plan only on Metadata/Single Machine. Grid prompts
are independent. Pure Middle Tier and Grid Control do not request/run Foundation.
Default result directories and package names use canonical selected-tier labels;
manual output overrides and hostname/time/PID/sequence uniqueness remain.
Events/file records add outcome without removing technical status or exit codes.
The summary counts top-level operations and separates evidence findings. Definite
collection errors and ERROR in the current SAS batch log remain FAILED.

The project importer verifies explicit identity applicability/selected roles and
accepts null client on the other tiers. Consolidation preserves Metadata identity
in either input order; incompatible nonempty identities still fail. Older generators
requiring a client in every package need the updated importer. No generator is
required on SAS hosts; no separate generator distribution was requested or built.

Final suites: 218 core/UI/workflow + 422 integration tests passed, zero failures,
errors or skips; 640 distinct cases. Exact extracted archive: 25 workflow repeats
plus 15 directed checks passed. 12 shell syntax checks, 17 Python AST checks,
all dependencies and source/archive equality verified. Ten support files match
the released v5.2.57 byte for byte. Earlier archives and received 7z are unchanged.
Evidence and reproducible scripts: diagnostics/operations/sas94-release-5.2.58-20261207/.
The portable package includes CHANGELOG.md, CAUSAS.md, MATRIZ_PERGUNTAS.md and
VALIDACAO.md. Do not silently rebuild the published archive after editing sources.

The received 1660 failures are still accounted for: 1657 readlink failures and
3 systemctl failures, not presumed false positives. Live SAS M9/LSF/PM testing is
pending; local SAS/PM command responses were simulated. No real customer Word
report was generated or delivered in this task.

# Pre-Production collector fixes — 5.2.57, 7 December 2026

The user requested correction of the bugs identified in the received three-host
Pre-Production collection. Changes are in the collector and the workstation
importer; no site configuration, historical collection or previous release was
changed. The normal entry remains `sh collect_sas94.sh`.

- SAS: literal @ marker PRX compatible with M9, plain GETOPTION for boolean
  options, DATA-step error tracking, no 1500-candidate per-type cap, 20000-object
  global budget. Global time and association bounds remain explicit.
- SAS log ERROR diagnostics are checked even after exit 0. Workstation validation
  binds the verified batch.log to the same command, host, cwd and timestamp;
  partial query state also reaches components and endpoints.
- Metadata parser: 128 MiB output, 1 MiB records including provenance, 500000
  records, 600-second package budget. Shell extracts split large query facts at
  record boundaries into importer-compatible 16 MiB streams.
- Discovery: prioritize relevant processes including jfd, skip unreadable proc
  executables, omit systemd templates, inspect units in batches and retry failed
  batches individually. Raise the bounded scan/export capacities coherently.
- PM: find js.conf via environment, LSF sibling or observed jfd installation;
  collect selected JS parameters and classify the component. Run jadmin -V/-h;
  query showstatus only when advertised by the installed help. Offline skips PM.

All three real collections passed import, normalization and validate_bundle.
Metadata now imports 40603 sas.metadata records and all 128 Metadata components,
including SASApp and Web Infra Platfrm ClntAccss 9.4; 108 endpoints retained.
Input/normalized totals: Metadata 53550/58975, Grid 21607/33027, Mid 29517/43319.
A final parser-only check reproduced the exact 40918 SAS query records, values
and source coordinates from the validated Metadata import. Original error and
truncation evidence remains partial. Recollection is needed for the 2295 Property
candidates absent from the old package and for actual SAS M9/PM validation.

422 distinct local cases passed across the focused suite and targeted reruns;
14 extracted-package checks passed. Two older discovery fixtures also failed on
v5.2.56: they charged excluded .txt files to the entry budget and expected a
.cfg.old file excluded by the candidate filter. Fixtures now exercise selected
.cfg files and assert excluded/historical values never become current facts.
No live SAS engine or Process Manager was available; simulations are explicit.

Release: `dist/SAS94_Collector_v5.2.57.tar.gz` and `.sha256`.
SHA-256: `b6cb3cf4b75d36da8ac3dcf404eb7b77aa5f6bba701ea2c2e5bc92a663ee904e`.
Validation and reproducible scripts:
`diagnostics/operations/sas94-release-5.2.57-20261207/`.
The received 7z hash remains
`3628665dd957fd1445bf23bef9342475d67c65e2cb754c4c69d1c102548ddf19`.

# Real v55 audit and two Collector fixes — 5.2.56, 16 November 2026

The user supplied a new TAR for analysis. Integrity was independently verified:
`cases/sas94/sas94-sasserver.demo.sas.com-20261116T140227Z-864698-1.tar.gz`,
SHA-256 c4a3d441873cc7f27df58329e23d4de10ba6a3d9a35d7bec4e1ace90641449d9.
Envelope: Collector 5.2.55, dewe / Production, collected 2026-11-16T14:01:37Z.
2,375 files / 35,523,789 expanded bytes; 2,373 manifest entries / 2,374 checksums;
2,341 original payloads / 30,816,100 bytes. All match. 720 file copies comprise
715 SAS/configuration sources and five system sources. Customer TAR unchanged.
The case-local host identity manifest is under cases/sas94/audits/<collection-id>/;
raw hostname -f and install.properties confirm sasserver.demo.sas.com / sasserver.
No separate alias was invented. Sources and identity manifest retain private modes.

Runtime succeeded (rc0): six complete query outputs, 134 runtime facts and one
license fact, 48 libraries assigned in the batch session. Metadata also returned
rc0 but queried zero objects: GETOPTION returned METAREPOSITORY with literal
quotes ('Foundation'), while expected_repository was Foundation. The guard used
STRIP only, so stopped with not_run_repository_mismatch. Empty inventory CSVs
contained only headers. The application correctly validates Runtime completed and
Metadata partial. The prior syntax errors no longer occur; rc0 is not a Metadata
inventory success claim. This run cannot establish authentication/connectivity.

v5.2.56 normalizes repository option quoting with DEQUOTE for guard comparisons
and emptiness checks only, retaining the exact raw context. Genuinely different
repository names still stop before querying. The guard is not generated by the
account-rule synchronization script. Live SAS confirmation remains outstanding.

797 of 798 commands retained both streams; the 6,306-character systemctl show
command exceeded the generic 4,096-character source validator, so its two raw
streams were not exported. v5.2.56 permits command source descriptions up to the
application's existing 8,192-character bound, rejects control characters, and keeps
file/path/client validation unchanged. Beyond the bound emits an explicit limit
event. Regression tests cover 6,306 and 8,192 characters with nonempty stdout/stderr,
exit1, exact argv/cwd/hash, human index and import, plus the excessive-size case.

The 415 failed events are 414 readlink /proc/PID/exe failures and one service
property query, not 415 SAS/service failures. Discovery reached 5,000 entries and
256 services; these coverage limits remain explicit. Three configured contexts
have 58/24/13 originals (SASApp, SASAppFM, simstudioconfig); nine additional displayed
candidates are dtest/templates and must not count as configured SASApps. Three
PostgreSQL service components have 19 config/controller files. Both Registry
commands returned zero with four complete TXT/HTML artifacts; each TXT contains
359 product and 163 hotfix entries, equivalent sets in different order, not additive.

Real import: 109.44s parsing; 331.35s including normalization/validation. 84,966
input facts, 152,665 normalized; structural integrity passed. There are 104 conflict
groups / 4,698 facts requiring scope resolution, not operational failure counts.
Audit: diagnostics/operations/sas94-audit-20261116T140227Z/ANALISE_RECOLHA.md,
SAS_AUDIT.md/json, COLLECTION_AUDIT.md, INTEGRITY.json and application-import.json.
No received script was executed; trusted application parsers handled the inputs.

Validation: 42 Metadata guard/account/parser tests and 31 raw-capture/original-export
tests passed. This covers source contracts and simulated outputs; no local SAS engine
is available to execute the corrected guard. Shell syntax, account-rule sync and Git
whitespace checks passed. No unrelated application logic or Word report changed.
Release: dist/SAS94_Collector_v5.2.56.tar.gz
SHA-256: 6cfd9db821016ca8ec78c18e2c9573e6d6e898747feeb1c22435225bbea35f95
All 16 archive members match sources. Extracted-package checks passed exact long
command capture/import at 6,306 and 8,192 characters, explicit oversized rejection,
raw success/failure outputs, default original mode, repository guard source contract
and simple SAS invocation. Earlier release archives remain unchanged.
Release verification record: diagnostics/operations/sas94-release-5.2.56-20261116/Validation.json.

# Whole raw technical collection and workstation parsing — 5.2.55, 16 November 2026

The operator required complete inputs throughout the Collector, including command
outputs and SAS query outputs. Default `original` now preserves selected technical
source bytes, stdout/stderr (including empty streams), SAS CSV/procedure logs and
batch logs, and Registry TXT/HTML even on failed executions. Commands retain quoted
argv, cwd, probe, execution status and exit code. SAS result provenance includes
the original absolute output path. Configuration originals retain their names.
`reports/COMANDOS.txt` is a human index of commands and output paths; it does not
replace or print the raw bodies. Discovery preserves its TSV control observations,
NUL-delimited enumerated paths and process readlink/cmdline inputs.

The workstation verifies originals before using the trusted file/system/SAS AWK
parsers. Default collection no longer runs report-value SYSTEM/FILES/RESULTS
parsers on the SAS host. Discovery still interprets necessary control information
to locate/select sources, and exports its component/control inventory with the
underlying observations preserved. Manual declarations remain explicit.
`--file-content extracts` and old collection envelopes remain compatible.
Raw does not remove the existing technical scope or limits: business tables,
operational log payloads, general JAR contents, metaparms/private drivers and
credential stores remain excluded; config originals and process outputs can
contain sensitive values and retain private modes. Limit/missing/failure events
remain explicit. Uncollected oversized sources are not called complete originals.

Raw command parsing reconstructs Linux/hardware/network/services/accounts/Grid
observations in the application, retaining all input provenance for multi-input
facts in normalized sources and references. Raw SAS groups are validated/parsed
there with original file/hash/line provenance. Observed hostname -f evidence is
passed to the Metadata locality resolver, without inventing DNS suffixes. Conflicting
FQDN captures are not silently selected. Failed/partial generated Registry values
are not promoted to confirmed. Oversized parser records/captures are isolated so
other valid sources survive, with partial events. Docker includes the trusted
system/results AWKs alongside the file parser. Parser subprocesses remain bounded;
collected scripts are never executed by the importer.

The simple SAS launch remains `sas driver.sas -log batch.log`, inheriting the site
environment; explicit config/CA overrides remain available. In original mode,
Runtime runs once on the selected executable, and Metadata once when configured,
after collection confirmation. Outputs remain raw on both success and failure;
exit zero alone does not establish usable query results.

Latest received v5.2.54 archive remains unchanged:
`cases/sas94/sas94-sasserver.demo.sas.com-20261116T031930Z-497770-1.tar.gz`.
SHA-256: b781a690225d4f7e56ae77bafffc473457eec2ca4047bce9968d48ab99564a41.
Envelope: sadsa / Development, collected 2026-11-16T03:18:27Z. Runtime succeeded
(rc 0), validated six outputs, 134 runtime records and one license record. Metadata
failed (rc 2): DATA-step IN contained CATS expressions (22-322/76-322), and a %put
semicolon exposed prose as code (180-322). Both source and generating account-rule
code are corrected; a separate status-header step now survives inventory compile
failure. No live SAS compilation of the corrected program was possible locally.

The archive had 715 complete sources + 5 generated artifacts (27,916,221 bytes),
756 manifest entries / 757 checksums verified. sasv9_local.cfg and sasenv_local
were complete. Both Registry generations succeeded; their equivalent 359 product
and 163 hotfix records are not additive. There are three identified PostgreSQL
service components, distinct from internal databases. Nine of 12 context candidates
were test/template directories: do not report 12 configured SASApps.
Actual application import/normalization completed in 331 seconds with structural
validation; 104 conflict groups (4698 facts) require scope review. Discovery limits
and service/PAM-source gaps remain. Audit artifacts:
`diagnostics/operations/sas94-audit-20261116T031930Z/ANALISE_RECOLHA.md`,
`SAS_AUDIT.md`, `SAS_EVIDENCE.json` and `application-import.json`.

Release: `dist/SAS94_Collector_v5.2.55.tar.gz`.
SHA-256: 214ece5438ea86f3f1b3903c63c2aba43d8dbe46fa35f2850a51a305d192260e.
Validation: 214 application tests passed (206 combined raw/original/package tests
plus 8 Metadata evidence tests). The initial focused compatibility run had 136
passes and three old expectations for host parsing; those expectations were
updated to assert raw preservation and workstation validation. The subsequent
Registry/invocation/raw run passed 20 tests; after the final stdout/stderr source
identity fix, 12 raw/invocation tests passed. The latter includes real procfs bytes
over 64 KiB, preserving the complete raw stream while bounding only the private
control read. Shell syntax, account-rule synchronization and Git whitespace checks
passed. No live SAS/vendor Java or Docker build was possible here.
The extracted final archive passed UI, originals, raw-command/SAS/Registry, failure,
manifest and import checks; all 16 members match sources and prior release archive
hashes are unchanged.
Release verification record: `diagnostics/operations/sas94-raw-collector-20261116/Validation.json`.

The general architecture/identity/Word issues in CHECKPOINT remain outside this
change. No Word report or original customer archive was changed.

# Original sources, automatic Registry and simple SAS invocation — 5.2.54, 16 November 2026

The user requested full original configuration files, parsing on the application
workstation, current ViewRegistry generation, analysis of the latest collection,
and SAS invocation in the form `sas file.sas -log path`.

Default `file_content=original` preserves bounded source bytes at
`ficheiros/<absolute source path without initial slash>`. The new
`evidence/original-files.jsonl` binds payload/hash/bytes/parser/host to file or
command provenance. `original_content` records the inventory link. Even zero-field
sources such as sasv9_local.cfg and sasenv_local remain available. Scripts, config
credentials and unknown fields are preserved in these originals; this is an
intentional change requested by the user, not an assertion that raw files are
sanitized. Dedicated credential stores, metaparms.sas, private query drivers,
keys/keystores, data tables, operational logs and general JAR inventory remain
outside this export. Files/directories retain private 0600/0700 modes.

The application verifies the entire envelope/index before interpreting originals
with the existing trusted AWK parser in a bounded subprocess (stdin data, isolated
environment, output/time budgets). No collected script is executed by the parser.
Docker includes mawk and the two trusted parsers. Existing packages and explicit
`--file-content extracts` retain their previous import path. Query-output
validation and discovery still run on the collector; this migration concerns
configuration/source-file parsing. New historical/generation rows normalize as
inventories instead of conflicting scalar facts.

ViewRegistry runs after confirmation once per distinct recognized SASHome/scope,
from deploymntreg, using SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java and
sas.tools.viewregistry.jar. The documented `-out` option creates private TXT/HTML
outputs without overwriting installation reports. A default invocation supplies
current registry versions; a separate `-all` invocation retains history. Raw
outputs go to gerados/registry-NNNN-{current,all}/. Old TXT and registry product/
hotfix/maintenance XML records are historical in live mode, including custom
*registry.xml copies. Other XML path facts remain usable. Java timeout is 60s unless
--command-timeout is explicit. Output limits and cleanup apply per invocation;
missing/failing tools never label old files freshly generated. Vendor options were
confirmed in SAS Usage Note 35968/KB0036131; actual Java execution was simulated.

SAS now receives the positional driver plus -log, without env-i or automatic
-config/-autoexec/-logconfigloc/-encoding/-work/-sasuser options. Explicit batch
configuration and CA overrides still apply. The driver suppresses source/tracing
before setting private Metadata credentials and includes the relevant query once.
The previous hardcoded basic:INFO startup guard was removed with those flags.
The usual installation startup configuration now applies; do not repeat old claims
that installation autoexec cannot run. On failed/incomplete validation (including
exit 0 without expected results), original startup stdout/stderr/batch.log are
retained under gerados/sas-{metadata,runtime}/ when available. The driver itself
is never exported. Raw diagnostics can contain installation/configuration values;
the human summary lists their paths rather than printing their content.

Latest received source archive (v5.2.52) remains unchanged:
cases/sas94/sas94-sasserver.demo.sas.com-20261116T024106Z-323293-1.tar.gz
SHA-256: 7327846fd1767ee5172d18ba243fa56fcfd9a410f686a7199e891ed2353e6b1f.
It records sasdas/Development at 02:40:02Z. Both Metadata and Runtime failed with
exit 17 and no query outputs. Only an unidentified diagnostic category was retained;
no cause can be established. sasv9_local.cfg was read (826 bytes,
SHA-256: 5e61abcca364f65f7fa817ba83e7fbd17b5786ff33a464b03166dc3b532a07b4)
but produced zero recognized fields, so the old collector did not export it.
This does not prove useful options were lost: its raw content is unavailable.
The audit also records the SASHome discovery entry limit, systemd limits/failure,
three identified PostgreSQL service components and separate XML/TXT inventories.
Audit: diagnostics/operations/latest-collection-audit-20261116/ANALISE.md,
findings.json and verification.json.812 manifest entries/813 checksums verified.

Release: dist/SAS94_Collector_v5.2.54.tar.gz
SHA-256: d83ef7d7c5b91d6a9bd5f82f1955861428e3168c7d8c04b8d36e9fcc9c8ecbaf
All 16 members match sources. Earlier archives/checksums are unchanged. A pre-final,
unshipped v54 build was retained under the release diagnostics/intermediate-build.
Final extracted-package acceptance passed default originals, byte/hash identity,
application parsing, generated current/historical Registry, menus, Enter confirmation,
Metadata/Compute scopes, simple SAS arguments, code 17/no-output diagnostics and
manifest import. Diagnostics: diagnostics/operations/sas94-originals-registry-20261116/
verify_release.py and Validation.json. Focused suites passed: 178 compatibility/
Registry/parser tests; 63 new importer tests; 21 original-export tests; 40 shell/SAS
invocation tests after the clean-success fixture update; 36 Metadata/path tests.
Shell syntax, Python compilation and Git whitespace checks passed. No live SAS or
vendor Java validation was possible; Docker changes were reviewed but not built
because Docker is unavailable. Code 17 remains unresolved until the new server run.

The short README/QUICKSTART now describe the current contract. The prior detailed
reference is preserved at docs/sas94/COLLECTOR_REFERENCE_BEFORE_5_2_54.md, explicitly
historical. No Word, customer source or prior report was changed.

# Clear confirmation and Enter defaults to Yes — 5.2.53, 16 November 2026

The operator requested a simpler collection confirmation: the Foundation
repository line was confusing, log locations appeared to be a separate probe,
and Enter should start collection. The summary now labels the query target as
Servidor Metadata and omits the repository line. The actual selected repository
and Metadata query settings are unchanged. The evidence bullet explicitly says
configuration of logs; its examples are sasv9*.cfg, setenv.sh and logconfig*.xml.
Log destinations still come from collected configurations, without operational
log collection. No discovery, parsing or SAS invocation policy changed.

The final prompt is Iniciar a recolha? [S/n]: with default yes. Enter/s starts;
n cancels; invalid answers reprompt. The unchanged read-error/signal handling
must not interpret EOF or interruption as acceptance. Noninteractive mode still
requires --yes. Metadata discovery, if authorized, still runs before this final
confirmation, as in previous releases.

Release: dist/SAS94_Collector_v5.2.53.tar.gz
SHA-256: a2b3f9b830edae25f79b30ec427cdc1f6f6aed24943ce79bf3809d8e042d9444
Extracted-package validation passed actual Enter confirmation with simulated SAS,
new summary wording, menus/path validation, query credential exclusion, archive
integrity/import, Compute runtime, manual Metadata fallback and final-status cases.
All 16 archive members match sources; prior archives/checksums remain unchanged.
Diagnostics: diagnostics/operations/sas94-confirmation-20261116/Validation.json
and verify_release.py. Target harness PATH excludes Python; no live SAS test.
Six focused interaction tests passed: Enter starts, explicit n cancels, invalid
answers reprompt, custom Metadata values remain unchanged, and EOF/SIGTERM do not
accept the default. On interruption the existing preliminary diagnostic directory
may remain; no runtime or completed package is produced and private credentials
are cleaned up. Shell syntax and Git whitespace checks passed. The prior customer's SAS code 17
is still unresolved; this release changes the confirmation UI only.

# PostgreSQL data servers beyond WIP — 5.2.52, 16 November 2026

The operator pointed out AdvancedAnalyticsCommonDataServer and asked whether
other database instances with different names in other environments are detected.
The v5.2.49 inventory contained AAC/Decision Manager postgresql.conf and pg_hba.conf
extracts, but their parent components were unknown and launchers only inventoried.
This was a component-classification gap, not proof that no other data servers existed.

The classifier now identifies postgresql_data_server from PostgreSQL configuration
markers or known aacmndbsvrc/dcmcomdsvrc launchers, including shared/usermods variants.
Known directory names alone and HBA/ident-only evidence remain candidates. Arbitrary
instance names, multiple levels/roots and overlapping selected roots are covered.
WIP keeps web_database, without an extra generic instance at the same root. The new
type uses custom rather than inferring a mandatory SAS tier; default additional
scope includes it. Explicit exclusion of additional components still applies.
The catalogue/discovery retains the recognized launchers and PostgreSQL settings.
PGDATA and PGPORT literal launcher settings are parsed; invalid/dynamic ports and
credentials are excluded. No configuration script, SQL query or psql call is added.

PostgreSQL table/WAL internals are excluded only with an adjacent readable PG_VERSION
marker; its content is not read. Unrelated folders called data/base remain eligible.
History-marked copies remain separate and do not establish current instances.
Instance counts mean observed service/configuration roots, not the number of databases
inside a cluster, active operation, or exhaustive use by SAS jobs. External engines
and dynamically created connections still depend on available SAS/Metadata evidence.

The human report now lists/counts data-server instances and application contexts,
with original name/path and identified/candidate state. Duplicate component entries
do not inflate counts; long lists are bounded with explicit total/omission notice.
The source-shaped file views and their integrity checks are unchanged.

Report mappings now preserve generic PostgreSQL instances in Additional Configuration
files (existing table 455 style), using actually observed configuration source paths
rather than inventing a data/ suffix. Log settings keep instance/host identity and
relative paths remain unresolved. WIP labels and template assets are unchanged.
Known AAC/Decision Manager launchers have readable service labels; membership still
requires the existing startup evidence, not mere file presence. No Word delivery
was generated. Auxiliary data-server architecture-diagram rendering remains outside
this correction; do not claim it has been added to diagrams.

Validation: 69 scope/classifier regressions passed; final 7-check confirmation covered
six data-server tests and the corrected old credential-inventory expectation (excluded
since v5.2.51). Downstream config/log/service tests: 56 passed. Human summary: 9 passed,
including gawk/mawk/BusyBox. Launcher/environment parser: 39 passed; the independent
required-values run had 28 passing checks before fixing its new test's expectation for
an intentionally omitted dynamic PGDATA expression. Counts overlap, do not sum them.

Reclassification of the existing inventory alone identifies three roots: WIP,
AdvancedAnalyticsCommonDataServer and DecisionManagerCommonDataSvr. The original
collection is unchanged and its failed SAS queries remain unresolved. Evidence:
diagnostics/operations/sas94-data-servers-20261116/Original_Data_Server_Review.json.
Manifest SHA-256 remains 7b0dca4e0ac9f3debe045c96edbc88eb1fca3080ec73060773d9b6667de6f30f.

Release: dist/SAS94_Collector_v5.2.52.tar.gz
SHA-256: 4bb0588538c20487ab8874e333dbf33692b6e87af450be561334c5526c9b1d1c
Release verification: diagnostics/operations/sas94-data-servers-20261116/Validation.json
and verify_release.py. Simulated SAS only; the actual SAS code 17 is not fixed or
explained by this data-server discovery correction. Older releases are preserved.

# Report-scoped collection and source folder tree — 5.2.51, 16 November 2026

The operator requested only the sources required by the LEX-style implementation
report, with readable files organized in their original directory hierarchy.
Three agents implemented scope filtering, safe necessary-value parsing and the
source tree/importer while the root integrated budgets, probes, docs and release.

New output: ficheiros/<original absolute path without leading slash>.extrato.txt.
Each partial extract identifies selected values, original path, source lines and
limitations. Only complete safe source_text snapshots with exact original bytes
and matching SHA-256 retain their original filename; normalized values are never
presented as original CFG/XML/scripts. No source configurations are reopened.
evidence/source-tree.jsonl links each view to its verified projection and records
complete_copy/partial_extract/no_useful_content/not_exported. The human report
indexes original directory, filename, result location and completeness. Flat
CONFIG_NNNNNN views are replaced. The importer accepts and validates the tree,
rejecting missing/duplicate links, traversal, links and mislabelled copies.

Scope excludes operational log files/severity parsing, generic JAR/shared-library
inventory, Linux socket listings, package dependency probes and certificate reads.
Configured SAS ports/URLs, hostname/FQDN/IP, OS/hardware, SAS accounts/groups,
authentication/TLS settings and logging destinations remain. Certificate paths
in configuration remain evidence; the referenced certificate/key is not read.
Metadata and local SAS query outputs retain their separate authorized collection.
Legacy --logs roots can supply configurations but cannot re-enable operational logs;
legacy log-size/window flags are accepted without changing this scope.

SASHome/licenses/SAS94_*.txt, .responsefile and the existing
InstallMisc/InstallLogs/DeploymentRegistry.txt now have explicit catalogue rules.
The registry text is read when present, never generated by running a registry tool.
Dependency files are excluded before consuming the file-entry budget; configurations
inside lib directories, custom tiers and WAR/application boundaries are preserved.
Unknown or unsupported configuration values remain explicitly partial.

The static JVM parser now salvages independent literal Xms/Xmx/log settings when
other tokens contain unresolved variables; it does not expand or execute them.
ObjectSpawner USERMODS retains supported literal SSL options and symbolic path
references. The original LEX sasv9_local files already parsed correctly. The
current customer's omitted/no-value sources cannot be reconstructed without a
new collection or original evidence.

Facts rotate at 16 MiB into facts-0002.jsonl etc.; source chunks stay together.
All fact writers use append_facts, including scalar observations and unlocated
service candidates. Global limits are 100,000 records and 256 MiB structured facts;
oversized chunks/exhausted budgets produce explicit partial events. Projection
content is capped at 64 MiB even if the input-read budget is increased. Readable
views are capped at 8 MiB each/128 MiB total and the source tree at 64 MiB/4,000
directories. At most 2,000 projections/views keep normal package member counts
within the importer's 10,000-member bound. Source-tree directories use mode 0700,
including inherited-default-ACL cases. Existing scan/depth/source limits remain.

Validation: parser agent reported 143 passing targeted checks; scope suite passed
59 checks plus final 4-check confirmation after correcting an obsolete fixture.
Root regression had 90 passing checks and three failures: two expectations updated
for intentionally excluded logs/certificates, and an inherited ACL directory bug
fixed in the renderer. All three failed tests passed on rerun. Three rollover
checks passed, including full stream ordering, byte and record budgets. These
counts overlap and must not be summed as unique test totals.

Extracted release checks passed simulated Metadata/runtime invocation, inline mouse
multi-tier selection, path validation, credential exclusion, Compute-only runtime,
manual Metadata fallback, package hashes and normal import with the new tree,
compact console and five status/archive cases. Target PATH had no Python. The
renderer was additionally checked under gawk, mawk and BusyBox awk. Real SAS code
17 from the v5.2.49 collection is still undiagnosed; no live SAS engine was available.

Source-tree final suite: 67 passed (including 27 tree tests); ACL regression also
passed separately. A 2,000-source fixture with dispersed directories confirmed
that the 4,000-directory cap yields a package accepted by the importer.

A separate readable view of the original v5.2.49 evidence is available at:
cases/sas94/SAS94-RESULTADOS/ANALISE_20261116T011857Z/VISTA_POR_PASTAS_v5.2.51/.
It contains 137 extracts: 125 with selected values and 12 with no useful values.
Start with reports/RELATORIO_RECOLHA.txt or ficheiros/. It is a preview of existing
evidence, not a new collection/import package; omitted facts have not been recovered.
The original manifest hash is unchanged:
7b0dca4e0ac9f3debe045c96edbc88eb1fca3080ec73060773d9b6667de6f30f.

Release: dist/SAS94_Collector_v5.2.51.tar.gz
SHA-256: 1d264d67b7cf5a01a2b9ef8cb630a8e94d5f1e038ad3767f3037a94e946e1104
All 16 archive members match current collector sources. Previous archives and
checksums were verified unchanged. Diagnostics and release verification:
diagnostics/operations/sas94-source-tree-20261116/Validation.json and verify_release.py.

# Human collection report and concise console — 5.2.50, 16 November 2026

The operator requested a short confirmation/final screen and a readable account
of what the Collector actually collected. The source dialogue no longer prints
the entire discovery tree or internal unknown/candidate rows. One spaced summary
shows identity, selected tiers, paths and planned evidence; scope selection and
additional-component consent are preserved. All in One is displayed once. The
final screen shows a readable state, failed-marker count if nonzero, archive,
result directory and the human report path instead of raw JSON.

Every new package includes reports/RELATORIO_RECOLHA.txt with SAS execution and
validation outcomes, original-file counts, missing content, failures/limits and
an index linking original paths to reports/CONFIG_NNNNNN.txt. These text files
render sanitized configuration projections with values and source locators/lines.
Readable domain views include system, hardware, network, services, installation,
Metadata, local SAS, logs, security and Grid when observations exist. No source
configuration is reopened. The existing JSONL evidence remains the report input.
Individual detailed text views are capped at 8 MiB with an explicit message;
the human source index is also bounded. Original filenames are never flattened
across instances: numeric projection IDs keep same-named files distinct.

The operator supplied this actual v5.2.49 run during the task:
cases/sas94/SAS94-RESULTADOS/sas94-sasserver.demo.sas.com-20261116T011857Z-211958-1.
The recorded client/environment are asdas / lab; do not substitute SASTest or
Production from earlier example dialogues. All 158 declared payload sizes and
SHA-256 hashes matched. Manifest SHA-256:
7b0dca4e0ac9f3debe045c96edbc88eb1fca3080ec73060773d9b6667de6f30f.

Actual findings: discovery_service_properties failed with exit 1; sas_metadata
and sas_runtime each ran once and failed with exit 17, with no query output
directory. literal_metaparms_loaded succeeded. This does NOT establish that the
Metadata connection/authentication itself succeeded, and exit 17 does not identify
the cause. Raw SAS startup logs were not retained in that old package. There were
240 structured_output_file_limit events, plus discovery/service/certificate limits.
The 1147 partial / 561 unavailable aggregate markers are not unique failed files.

A separate confirmed bug blocked the normal importer: sas_configuration/facts.jsonl
was 16,777,804 bytes (588 above the 16 MiB limit). The final discovery policy record
bypassed append_facts. v5.2.50 writes that record through append_facts into its own
supported discovery-policy.jsonl payload. This prevents the closing overflow;
it does not recover facts already omitted from the old run by output limits.
The old bundle was also inspected read-only with a process-local 32 MiB diagnostic
reader bound: its hashes/structure and 70,264 imported facts validated. The production
importer was NOT changed and still rejects the original oversized stream by default.
Do not call that original package normally importable or complete.

Failed SAS invocations now inspect bounded private startup output for fixed
categories (licence, option, config access, permissions, shared libraries, disk,
initialization and numeric SAS errors). Only static categories/error codes enter
events and the human report, never arbitrary log lines. Unknown causes remain
explicit. A new live run is still needed to diagnose/fix the user's actual code 17;
this release does not claim that SAS execution problem or the systemctl failure
has been solved. Runtime/Metadata SAS program contents are unchanged.

Human views of the already-collected evidence were created separately under:
cases/sas94/SAS94-RESULTADOS/ANALISE_20261116T011857Z/.
Start with RELATORIO_RECOLHA.html (self-contained, searchable) or
RELATORIO_RECOLHA.txt. There are 3,016 original-path inventory entries and 137
readable configuration projections. The source collection was not modified.
Chromium verified all 3,016 entries, search (26 MetadataServer matches), opening
a source entry and no JavaScript errors; the screenshot was visually inspected.
The Collector itself generates portable TXT views, not this workstation HTML.

Release: dist/SAS94_Collector_v5.2.50.tar.gz
SHA-256: d2da1480dc989be818d8fba76acc7b06c56599900e9e49735e0864b44b1cac89
All 16 members match current sources. Earlier archives/checksums are unchanged.
Extracted-package checks passed inline mouse/multi-tier selection, SASHome and
LevN validation, automatic metaparms with fake SAS Metadata/runtime invocation,
credential exclusion, checksum-verified import including human views, Compute
runtime, manual Metadata fallback, 150 unknown directories retained in evidence
without expanding console output, and five final status/archive availability cases.

Final targeted regression: 108 tests passed in 196.19 seconds. Shell syntax
and Git whitespace checks passed.
New meaningful tests cover readable values/path provenance/Unicode, mixed-instance
same-basename extraction, honest missing SAS outputs, the near-16-MiB final append,
and startup errors with no credential exposure. No live SAS engine was available.
Diagnostics: diagnostics/operations/sas94-clear-summary-20261116/ contains
Validation.json, Collected_Run_Review.json, verify_release.py, review_collected_run.py,
console transcripts and human-report.png. Existing reports, architecture risks
recorded in CHECKPOINT.md, and prior backups were not changed.

# Mouse tier selection and SAS path validation — 5.2.49, 16 November 2026

The operator reported that entering SASConfig in the SASHome prompt was accepted
because the directory existed, followed by a missing SAS executable question.
The interactive SASHome prompt now requires recognized installation markers:
SASFoundation/9.4, SASDeploymentManager/9.4, SASWebApplicationServer/9.4,
SASWebServer/9.4, or the standard/alternative deployment registry file. It does
not infer SASHome from a directory name or hardcode a customer's absolute path.
A Web-only installation is valid without Foundation. Executable discovery still
uses the selected SASHome/SASFoundation/9.4/sas, with the existing launch-only
symlink exception. General source-directory symlinks remain excluded.

At the user's explicit request, interactive SASConfig/SASCFG input must contain
a readable Lev<number> directory or point to that level directly. Arbitrary
numeric levels are accepted, including Lev123; LevABC and Lev2backup are not
levels. Missing, wrong-type, permission and symbolic-link errors have separate
messages. Empty input still explicitly skips a source. Advanced CLI/offline
root inputs retain their existing partial-inventory behavior; these stricter
structural checks apply to the interactive path dialogue.

select_tiers.sh adds inline multiple checkboxes, mouse selection/confirmation,
numbers, arrows and Space/x. All tier combinations use the existing numeric
role parser. Several local tiers never imply All in One unless 7 is selected.
The environment menu's bounded key/cursor/mouse handling is shared, parameterized
for the 17-line tier block. Both menus retain normal scrollback, restore terminal
and mouse modes before path/password prompts, and fall back to a plain numeric
menu on small/unsupported/resized terminals. 0 switches to numeric input; q
cancels. No dialog, whiptail, Python or new target installation is required.

Archive: dist/SAS94_Collector_v5.2.49.tar.gz
SHA-256: 293ea96af60b5f9f56a5be668d8169fd6f922fcffd79efc578bae2e9d3bd6446
All 15 archive members match source; previous archives/checksums are unchanged.
The extracted package passed mouse selection of All in One, rejected a missing
path and SASConfig supplied as SASHome, rejected SASHome as SASConfig, then used
the correct Foundation executable and metaparms connection automatically. Both
SAS drivers were invoked, the result archive imported with verified hashes,
and credentials stayed out of outputs. Separate extracted-package checks cover
mouse multi-selection/deselection/confirmation, Compute runtime and invalid
metaparms fallback. The saved ANSI transcript was inspected.
Evidence: diagnostics/operations/sas94-tiers-paths-20261116/Validation.json,
automatic-setup.txt and verify_release.py.

Final regression: 138 tests passed in 340.57 seconds. Coverage includes both
inline menus, all 127 nonempty checkbox combinations, mouse deselection and
confirmation, numeric fallback, scrolling, resize/interruption restoration,
SASHome/configuration swaps, arbitrary numbered levels, missing/type/permission/
symlink errors, automatic Foundation selection, launch symlinks, mixed tiers in
Word, metaparms/credential handling and legacy plan-directory setup. Shell syntax
and git diff whitespace checks passed. No implementation failures remain in the
selected suite; no broader project-wide test result is claimed.

Validation uses actual POSIX shell and terminal events with simulated SAS;
it does not prove live customer SAS authentication or a physical SSH mouse.
Metadata/runtime query contents, report generators, prior customer reports,
CHECKPOINT architecture risks and existing backups remain unchanged.

# Automatic metaparms connection and tier-scoped SAS execution — 5.2.48, 16 November 2026

The user authorized automatic connection from the existing metaparms.sas and
centralizing Metadata queries on the explicitly selected Metadata tier. The
collector searches the supplied configuration root and Lev* directories for
*/MetadataServer/metaparms.sas. A unique readable file supplies a coherent
host/port/repository/user/password tuple, including SAS-encoded passwords.
The new POSIX AWK parser accepts literal OPTIONS and comments only, bounds
input to 64 KiB, rejects dynamic expressions and additional SAS statements,
and emits the secret only into the private connection file. It never includes
or executes the installation file. A bounded private snapshot is revalidated
against the selected public fields before use; the snapshot is then removed.
Source credentials never enter argv, environment, result JSONL or archives.
The source itself is inventory-only. Connection provenance is recorded without
inferring the configured account's privileges.

Missing, unreadable, invalid or multiple candidate files retain the manual
fallback with existing sasv9 connection suggestions. Explicit overrides never
reuse another connection's credentials. --skip-metadata remains available.
Noninteractive --yes collection can use a valid metaparms file. Query failures
retain local collection with explicit partial status. Metadata queries and
connection questions are restricted to the original Metadata tier selection,
including mixed-tier and All in One choices; additional discovery does not
silently enable a Metadata query. Runtime still executes on the selected local
SAS executable in other tiers, independent of Metadata. Only the selected
installation/session is queried; other SAS installations remain inventoried.

The shell already invokes both bundled SAS programs with -sysin, private output
and work directories, and installation autoexec disabled. It parses expected
CSV/procedure outputs to JSONL and packages them for import. The scripts do not
need manual execution. Log-location collection (Metadata properties, setenv,
Utilities properties, logging XML and inventory) remains active within supplied
roots without extra questions; absent/external sources remain explicit gaps.

Archive: dist/SAS94_Collector_v5.2.48.tar.gz
SHA-256: 396b54dfc6ce89b50cacfd5b02396bf77b3a3acd3375974c3d3d27304f1a4ec2
All 14 archive files match source. Previous archives/checksums remain unchanged.
Extracted-package checks cover automatic Foundation executable selection,
metaparms connection, both SAS driver invocations, Compute-only runtime,
invalid-file manual fallback, private cleanup, secret filtering and package
integrity/import. Saved transcript was inspected. Evidence and release verifier:
diagnostics/operations/sas94-metaparms-20261116/Validation.json and verify_release.py.

188 distinct regression cases passed: 185 in the main run plus three corrected
integration assertions rerun successfully. Those assertions now check imported
endpoint facts and the intentional partial status caused by the fake engine's
credential-leak fixture, rather than looking for raw SAS rows in normalized
facts. No implementation change was needed for those three assertion fixes.
Coverage includes literal parser rejection, Metadata/mixed/All in One tiers,
non-Metadata runtime, manual/explicit fallback, skip, noninteractive collection,
failed-query preservation, cancellation, credential filtering, existing shell
invocation/import and log-location report mappings. Shell syntax and whitespace
checks passed. The extracted package independently passed its acceptance checks.

Validation uses the real POSIX shell with no Python in its PATH and a simulated
SAS engine, including deliberate secret leakage in synthetic output. No actual
customer SAS/Metadata authentication or service health was tested. Existing
architecture/report risks in CHECKPOINT.md and previous backups are unchanged.
No customer report was regenerated.

# Quiet setup, plan directories and Metadata connection — 5.2.47, 16 November 2026

Automatic SAS executable and batch configuration paths are no longer printed in
the dialogue or summary. The values remain in the collected evidence. Manual
fallback questions remain available when paths are missing or ambiguous.
Deployment Plan accepts either a readable file or a directory containing
plan.xml, including a trailing slash and spaces. It validates that exact child
and stores the file path; no recursive or arbitrary XML-file selection is used.
An absent/unreadable plan.xml produces a specific retry message. Explicit
--plan directory input is normalized in the same way.

The three questions for additional logs, configurations/certificates and another
SAS root have been removed from normal dialogue. Discovery within the supplied
roots remains; --logs, --additional and repeated --sas-home/--config-root values
still support supplementary sources. Relevant configuration/log-location data
feeds the report, while other observations may remain technical inventory.

Metadata connection discovery reads selected batch/context configuration and
sasv9.cfg/sasv9_usermods.cfg under supplied roots and Lev* directories, including
SASMeta. It reads at most 64 files, 1 MiB per file and 8 MiB total. Validated,
unambiguous host/port/repository hints are retained; the server question is
skipped when its address is known. The connection alias is preserved and is not
substituted for machine identity. A Metadata tier declaration alone does not
invent a connection. Conflicts within/between files, invalid values, unavailable
recognized inputs and scan limits require an explicit connection choice.
The AWK suggestions mode gains an optional ambiguity marker; normal evidence
export and the JSONL schema remain unchanged. Explicit host overrides are not
combined with another source's port/repository defaults.

Credentials are still entered by the operator with password echo disabled.
Enter at an empty Metadata user prompt skips the query. --skip-metadata supports
an explicit skip while retaining local/runtime collection. No password is read
from configuration files. The query target is shown in the credentials heading.

Archive: dist/SAS94_Collector_v5.2.47.tar.gz
SHA-256: e5fd455cf44b438e1469cad3d0d2976be03e7559e64c20838c1498f919e13242
Previous 5.2.37 through 5.2.46 archives/checksums remain unchanged. All 13 new
archive members match source. 163 distinct source test cases passed: 143 main
regressions plus 20 path/setup cases. Coverage includes file/directory plan
input, missing plans, root/level Metadata discovery, coherent connection values,
same-file and cross-file conflicts, linked files, scan limits, secret-safe
suggestions, user/CLI skip, protected credentials, multiple tiers/Word headings,
terminal input and cancellation. Shell syntax and whitespace checks passed.
The extracted final package passed the exact Quickstart commands, quiet path
dialogue, plan directory, automatic Metadata alias/port/repository with simulated
SAS, conflict fallback, collection/import, Word tier heading and environment UI.
The saved quiet-setup transcript was inspected. No live customer SAS or physical
SSH mouse session was tested.
Evidence: diagnostics/operations/sas94-quiet-setup-20261116/Validation.json,
quiet-setup.txt, automatic-paths.txt and word-tier-heading.txt.

The wider architecture/report risks in CHECKPOINT.md remain pending. The earlier
verified project backup is preserved. This release does not reapprove a customer
report or change the SAS query programs.

# Short path dialogue and automatic SAS defaults — 5.2.46, 16 November 2026

The path dialogue now asks for SASHome and SASConfig/SASCFG (or Lev1/Lev2)
without the repeated explanatory paragraphs. The selected SASHome's readable,
executable SASFoundation/9.4/sas is used automatically and displayed once.
If missing, a short path question allows an explicit launcher or Enter to skip
SAS queries. Another installation on PATH is not silently substituted.

For that Foundation launcher, its readable sasv9.cfg is used automatically.
Otherwise a unique readable BatchServer/WorkspaceServer sasv9.cfg under the
selected configuration root or its Lev* directories is selected. Multiple
candidates require an explicit choice; Enter uses SAS defaults. This selects
the collector's batch configuration, not proof of a running server's settings.
The batch-config fact distinguishes automatic from operator selection.
Explicit --sas-executable/--sas-config overrides remain available; --sas-config -
uses SAS defaults, and --skip-sas retains its existing no-SAS behavior.

Optional empty paths now say Enter para saltar. With a suggestion, the prompt
says Enter aceita; - salta. Skipping continues without that supplied path.
Depot, Deployment Plan, additional roots, Grid and CA have short prompts;
Metadata guidance is shortened without changing credential handling.
The recommended configuration input is the SASConfig/SASCFG parent. A specific
Lev1/Lev2 is also accepted as the initial root; other supplied roots or observed
process paths can still contribute additional components. Existing local
discovery and collection limits remain applicable.

Archive: dist/SAS94_Collector_v5.2.46.tar.gz
SHA-256: 90c9bc3bf7752f810b3c6ef54ac0aa6367628770c9d80ea756ea8063622c27ae
Previous 5.2.37 through 5.2.45 archives/checksums remain unchanged; all 13 new
members match source. 101 distinct source tests passed (94 existing/regression
cases and seven new path cases). They cover parent/level inputs, automatic
Foundation paths, missing/ambiguous batch choices, explicit overrides, prevention
of a different PATH installation, symlinked launchers, skip semantics, protected
credentials, failures/cancellation, multiple tiers, Word headings and terminal UI.
Shell syntax and whitespace checks passed. The extracted final archive passed
the exact Quickstart startup, short automatic-path dialogue, ambiguous-level
choice, collection/import, output defaults, mouse/numeric selection, simulated
SAS/Metadata and multiple-tier Word verification. The saved dialogue was inspected.
No live customer SAS or physical SSH mouse session was tested.
Evidence: diagnostics/operations/sas94-short-paths-20261116/Validation.json,
automatic-paths.txt, startup-and-menu.txt and word-tier-heading.txt.

The wider architecture/report risks in CHECKPOINT.md remain pending. The previous
verified project backup is preserved; this release does not reapprove a customer
report. Collection parsers, SAS query programs and JSONL schemas are unchanged.

# Multiple explicit tiers and report declaration — 5.2.45, 15 November 2026

The tier menu now asks "Quais são os tiers deste servidor?" and shows choices
1 through 7 plus 0 to exit. Option 9 is removed and rejected; typing auto in the
interactive menu is rejected too. The prompt explicitly accepts several numbers
separated by commas, e.g. 1,2 for Metadata and Compute on the same server.
Spaces and duplicate selections are handled. Selecting several tiers does not
declare Single Machine; the explicit option 7 retains that declaration.
Discovery remains active internally. Legacy --roles CLI values remain accepted.

A preceding read-only probe found that 5.2.44 exported discovered internal roles
such as custom together with the operator's selection in collection.roles.
The report correctly rejected that mixed list as a tier declaration, so even a
manual Compute choice could leave the Installation Distribution heading unknown.
Version 5.2.45 now exports only the pre-discovery operator selection in that
manual fact, with a descriptive source locator. Generic Grid scope accompanying
an explicit controller/node selection is excluded from the report declaration.
The discovery policy still preserves selected/effective collection roles and
the component inventories retain their findings. Existing JSONL import/report
code needs no adapter change. Earlier collected packages retain their original
values and are not silently repaired by this release.

Archive: dist/SAS94_Collector_v5.2.45.tar.gz
SHA-256: b5fe57c4f9471633398dd0e1bf4dad7ac7660b8f6a9f5732688b2d0962480c0c
Previous 5.2.37 through 5.2.44 archives/checksums remain unchanged; all 13 new
archive members match source. 48 source regression cases passed. Actual Word
generation from collected fixture packages verifies 1,2; 1,2,3; and 4,5 as
multiple declared tiers under a single host heading, with discovery still
containing custom but the heading containing neither custom nor To be confirmed.
Other checks cover invalid option 9, multiple choices, Grid roles, All in One,
discovery, environment mouse/keyboard, output defaults/overrides, cancellation,
invalid executable retry and simulated SAS/Metadata credential protection.
Shell syntax and whitespace checks passed. Extracted-package validation passed
for the exact Quickstart startup, option 9 rejection, collection/import, internal
output directory and the generated Metadata Server / Compute Server Word heading.
Terminal transcripts and the generated heading were inspected. No live customer
SAS or physical SSH mouse session was tested; the synthetic Word is test evidence,
not a customer report delivery or full architecture approval.
Evidence: diagnostics/operations/sas94-multiple-tiers-20261115/Validation.json,
startup-and-menu.txt, tier-3.txt, word-tier-heading.txt and synthetic-multiple-tiers.docx.

The wider architecture/report risks in CHECKPOINT.md remain pending. The earlier
verified project backup remains preserved.

# One simple tier question — 5.2.44, 15 November 2026

After the output directory, the collector asks only "Qual é o tier deste
servidor?". The separate whole-installation layout question has been removed.
The tier options contain names only: Metadata, Compute, Middle Tier, Grid
Control/Management, Grid Node, Visual Analytics/VAAR, Single Machine (All in One),
and Deteção automática. No explanations appear beside or below the options.
Multiple tiers can be entered as 1,2; 0 exits.

Menu option 7 explicitly declares Single Machine with operator provenance
role_selection:all-in-one and includes all discovered local components. The
other tier choices do not assert a whole-environment topology. Explicit
--deployment-type values remain available; the legacy --roles CLI mappings
and rejection of All in One with --deployment-type multi are preserved.
The inline environment selector, automatic server name, website/author prompts
and internal SAS94-RESULTADOS default from 5.2.43 remain in place.

Archive: dist/SAS94_Collector_v5.2.44.tar.gz
SHA-256: 7f98e98c7c60cf1f39abd29e7c97d12a1d7f35efcb6e72fccd7b2dfbbce5f903
Previous 5.2.37 through 5.2.43 archives/checksums remain unchanged. All 13 archive
members match source. 45 source regression cases passed, covering menu choices,
multiple tiers, topology attribution, discovery, environment mouse/keyboard,
output defaults/overrides, invalid executable retry, cancellation and credentials.
Shell syntax and whitespace checks passed. Extracted-package checks passed for
the exact Quickstart commands, the names-only tier menu, All in One/Compute/auto
collection, internal/custom output paths, environment mouse/numeric selection
and simulated SAS/Metadata with protected credentials. All full result packages
passed import/integrity verification. The actual terminal transcript was inspected.
No live customer SAS or physical SSH mouse session was tested.
Evidence: diagnostics/operations/sas94-simple-tier-20261115/Validation.json,
startup-and-menu.txt and tier-1/2/3.txt.

The architecture/report risks in CHECKPOINT.md remain pending. This release
simplifies the collector dialogue; collection parsers and JSONL schemas are
unchanged. The previously verified project backup remains preserved.

# Inline environment menu and internal results folder — 5.2.43, 15 November 2026

The environment selector now stays in the current terminal dialogue. It neither
switches to an alternate screen nor clears previous questions. Its 15-line block
is redrawn in place; mouse coordinates account for the cursor position and
natural scrolling. Numbers, arrows, Space/x, Enter and the Confirmar button keep
their existing single-selection behavior. No environment is preselected.
If cursor-position reporting is unavailable, the inline menu accepts keyboard
selection without enabling the mouse. Unsupported/small terminals, missing stty
or a terminal resize use the plain numbered menu. Input typed during cursor
negotiation is preserved; cancellation and signals restore terminal attributes.

The default output is SAS94-RESULTADOS inside the collector's own directory,
independent of the launch working directory, including unattended runs. Enter
accepts the displayed folder. An explicit --output-root overrides the default
suggestion; a path entered at the prompt overrides either. README, QUICKSTART
and --help now start with sh collect_sas94.sh without the previous /tmp override.
The website prompt explains its purpose for obtaining the report logo; the
author prompt explains that it fills the report's author field.

Archive: dist/SAS94_Collector_v5.2.43.tar.gz
SHA-256: 07214643ff50c6c81a67ff59a7782696924544c3e66f1f122fe9cb8a70412141
Previous 5.2.37 through 5.2.42 archives/checksums remain unchanged. All 13 archive
members match the sources. 43 distinct source regression cases passed, covering
inline mouse/keyboard selection, cursor-report fallback, scrolling coordinates,
resize/interruption, default/custom paths, credentials and installation scope.
Shell syntax and whitespace checks passed. Extracted-package checks passed for
the exact archive-only Quickstart commands, internal default output from another
working directory, explicit CLI and interactive output paths, all three layout
choices, mouse selection, numeric fallback without stty, and simulated SAS and
Metadata queries with protected credentials. All full result packages passed
import/integrity verification. Saved terminal transcripts were inspected.
No live customer SAS or physical SSH mouse session was tested.
Evidence: diagnostics/operations/sas94-inline-menu-20261115/Validation.json,
startup-and-menu.txt, environment-menu.txt and layout-1/2/3.txt.

The architecture/report risks in CHECKPOINT.md remain pending; this release
addresses collector usability. The previously verified project backup remains
preserved. Collection parsers, SAS programs and JSONL schemas are unchanged.

# Separate installation layout from this server's tier — 5.2.42, 15 November 2026

The operator found the component menu confusing because it mixed the complete
installation layout with the current server's role. The dialogue now detects
and displays the server automatically, asks for the output directory, then asks:
1) Complete installation: all on this machine, several machines, or unknown.
2) This server's tier: Metadata, Compute, Middle Tier, Grid, VA, or unknown.

All on this machine records Single Machine Deployment with manual attribution
to deployment_selection:single, selects all discovered local components and
skips the tier question. Several machines records Multi-Machine Deployment and
asks which tier is on this machine. Unknown/Enter leaves deployment unconfirmed.
Tier 9 is labelled "Não sei — identificar pelos ficheiros"; it discovers local
roles and does not assert that no other SAS machines exist. Multiple known tiers
can still be entered as 1,2. UI options 7 and A were removed; legacy --roles CLI
mappings remain intact, including all-in-one/multi conflict rejection.

The preview now separately labels the operator's chosen function, functions
suggested by local component evidence, and complete-environment deployment.
Friendly tier labels replace raw internal role codes in the human summary.
The underlying discovery/parsers/SAS queries and JSONL schema are unchanged.
The environment mouse/number selector and removal of report-detail questions
from 5.2.41 remain. Server-name/reference questions have now been removed from
normal dialogue; --server-label still accepts an explicit reference in automation.

Archive: dist/SAS94_Collector_v5.2.42.tar.gz
SHA-256: e496baf3655cc4e84ba1e55389972a200df1499d7af2beeff7b25510f1d73687
Previous 5.2.37 through 5.2.41 archives/checksums remain unchanged. All 13 new
archive members match source. 32 source regression tests passed. Extracted
package tests passed for all three layout paths, actual menu order, automatic
hostname, simulated SAS/Metadata with protected credentials, mouse selection
and numeric fallback without stty. In the unknown-layout fixture, Compute was
discovered while deployment remained unconfirmed. Each full collected package
passed import/integrity verification. Terminal transcripts were inspected.
No live customer SAS execution was tested.
Evidence: diagnostics/operations/sas94-tier-scope-20261115/Validation.json;
startup-and-menu.txt and layout-1/2/3.txt show the resulting dialogue.

The broader architecture/report risks in CHECKPOINT.md remain pending. This
change clarifies collection scope and its declarations; it does not refactor
report generation or reapprove earlier reports. The verified backup is preserved.

# Environment selection and shorter dialogue — 5.2.41, 15 November 2026

The environment is now a single-choice menu with [x], selected by left mouse
click, number, or arrow keys plus Space/x. Enter or the Confirmar button accepts
the selection; nothing is selected by default. Other accepts a custom name.
The optional select_environment.sh UI uses xterm/SGR mouse events and stty/dd,
without Python/dialog/whiptail. Unknown or small terminals, or missing stty, use
the plain numbered menu; 0/Escape also returns to that menu. Existing explicit
--environment values and custom typed names remain accepted.

The mouse screen uses temporary terminal modes and consumes a full Confirmar
click before returning to ordinary prompts. Timed character reads allow signal
handling while idle. Exit/interruption restores mouse reporting, the original
screen and terminal attributes. The selector is a thirteenth package file;
keep all companion files together.

As requested, the entire optional report-details dialogue was removed:
participants, custom changes and group purposes are left for report preparation.
Existing explicit CLI inputs still work. Document author remains a question.
The old server-name field is now Referência da recolha, with the automatically
detected name and an explanation that Enter keeps the suggested reference.
It does not replace the observed hostname. Identificação do servidor and
Onde guardar os resultados are separate sections.

Archive: dist/SAS94_Collector_v5.2.41.tar.gz
SHA-256: b664968b2b965d7d31069017777bb219eefe0ebdac8b8aabad19eda7b51cf2f8
The 5.2.37 through 5.2.40 archives/checksums remain unchanged. All 13 new archive
members match source. Exact archive-only Quickstart startup, synthetic mouse
click/release events, numeric fallback without stty, full SAS/Metadata simulation
and credential protection passed after extracting the new archive. Actual menu
and shortened dialogue transcripts were inspected. All 87 distinct source
regression tests passed (one old static-input test was updated for the removed
question and rerun successfully). Physical SSH mouse support
and customer SAS connectivity still depend on the target terminal/environment;
no live customer SAS test was performed.
Evidence: diagnostics/operations/sas94-environment-20261115/Validation.json.

The JSONL schema and report importer are unchanged. Architecture/report risks
in CHECKPOINT.md remain pending; the earlier verified backup is preserved.

# Collector menu usability — 5.2.40, 15 November 2026

The operator was still running 5.2.38 and requested a vertical, clearly titled
menu with understandable guidance. Version 5.2.40 prints its own version in the
startup banner and uses Development/Test/Pre-Production/Production/Other in the
environment prompt, while preserving free-text environment values.

After the output directory, the menu asks which SAS components to collect.
Every option is on its own line with a short purpose. Option 9 is recommended
when installed components are unknown; its explanation describes searching
the supplied paths/processes/services and reviewing the findings. A explicitly
states that it collects the same components as 9. The separate one/many-machine
question has a plain-language heading. Option 7 retains the existing declaration
that the complete environment is on this machine. Dense LASR/internal-scope
explanations were removed from the menu. Website validation now has blank lines
and an example address. Existing menu mappings, discovery, CLI and JSONL format
are unchanged.

Archive: dist/SAS94_Collector_v5.2.40.tar.gz
SHA-256: 1db3c0505a291b6e093b0ce9a93f7c52d7b64931ebff8e6c3b9e561d838a6edd
Copy this archive, extract it and run the script inside SAS94_Collector_v5.2.40;
an already-extracted old collector does not update itself. The 5.2.37, 5.2.38
and 5.2.39 archives/checksums were verified unchanged.

Validation: 12 relevant menu/discovery/interactive tests passed. All 12 archive
files match their sources. The exact Quickstart commands were executed from a
directory containing only the archive; a terminal test retried an invalid
website, checked the titled vertical menu/full environment names and exited
with 0. Extracted-package tests passed for both simulated SAS queries with
protected credentials, and automatic discovery with the separate architecture
question and verified result package. The actual terminal transcript was
inspected; menu lines fit within 80 columns. No live SAS connectivity was tested.
Evidence: diagnostics/operations/sas94-menu-20261115/Validation.json and
startup-and-menu.txt in that directory.

The architecture/report risks in CHECKPOINT.md remain pending. The previous
verified project backup remains intact.

# Collector dialogue and input validation — 5.2.39, 15 November 2026

The operator's 5.2.38 run entered `BCP Team` at the optional-details yes/no
question. The old case statement silently skipped the details block. All three
yes/no questions now retry invalid input, accept Portuguese/English answers and
preserve their Enter defaults. To record a team, answer s, then provide
`Team name | Role` at the participant question (`Team name |` for an unknown role).
The summary shows recorded participant declarations or their absence.

The Portuguese dialogue now has blank lines, section headings and contextual
help for the installation paths, optional plan.xml/Depot, extra roots, Grid/LSF,
Metadata and CA file. Help distinguishes Enter accepting a suggestion from `-`
omitting it, and explains that omission can reduce evidence without changing
source files. Omitting Metadata explicitly skips that query while keeping local
collection and the SAS runtime session. The plan describes intended installation
layout and may not represent subsequent changes. Roles/plan input do not replace
Metadata access. An indicated Metadata connection is queried during discovery,
before final collection confirmation, as in previous versions.

Archive: dist/SAS94_Collector_v5.2.39.tar.gz
SHA-256: 43b8d82c6d64599ff4e52e9a59e75653fd73c6ac8e9eaaafb5571e2387494006
Copy that single archive to the SAS machine and follow the packaged QUICKSTART.
The separate checksum file is optional. The previous 5.2.37/5.2.38 archive hashes
were verified unchanged. All 12 new package files match their source files.

The exact Quickstart commands reached Cliente: from a directory with only the
archive. Extracted-package PTY tests passed for both simulated SAS queries with
protected credentials, invalid team input followed by a valid declaration,
empty Metadata omission, and automatic discovery without SAS. Result archive
integrity passed; the spaced transcript and field help were inspected. Child
PATHs contain no Python/jq/XML tools. Source regressions also exercise Enter vs
explicit omission of batch config, Metadata suggestions, final cancellation,
local component selection and symlinked SAS launchers (183 source regression
tests passed). No live customer SAS
execution or connectivity was tested.
Evidence: diagnostics/operations/sas94-dialogue-20261115/Validation.json.

Collection schemas, CLI flags, parsers and query programs are unchanged. The
architecture/consolidation/report risks recorded in CHECKPOINT.md remain pending.
The earlier verified project backup is preserved.

# Collector startup instructions — 5.2.38, 15 November 2026

The user received a missing .sha256 error before the collector started. The
archive was already sufficient to start collection. The distributed Quickstart
also still referenced 5.2.34. Release 5.2.38 fixes the package instructions and
version labels. Copy only dist/SAS94_Collector_v5.2.38.tar.gz; extraction, cd and
startup are joined with &&. The checksum sidecar is optional. At Cliente: the
operator answers the dialogue; it is no longer a shell prompt.

Archive SHA-256:
744469ce365cba6e4da88786f6df51f7f78bd82181d7d4aae1991c6bc6aafefb

All 12 archive members match current collector sources. The collector script
is byte-identical to 5.2.37 apart from VERSION. Exact Quickstart commands were
executed from a temporary directory containing only the archive and reached
Cliente: without error. Missing/damaged archives stopped before startup. Full
interactive tests passed with simulated SAS and with SAS unavailable, using a
PATH without Python; result archive integrity passed. No live customer SAS
execution was tested. The original v5.2.37 archive/hash remains unchanged.
Evidence: diagnostics/operations/sas94-startup-guide-20261115/Validation.json.

The architecture risks in CHECKPOINT.md remain pending; this release does not
change consolidation or report generation. The earlier backup remains intact.

# Identity correction and future delivery gate — 15 November 2026

The owner asked to prevent future hostname/alias inconsistencies. Read AGENTS.md
and docs/sas94/HOST_IDENTITY.md before new work. The case source of identity is
cases/sas94/LLoydsLex/host-identity.json, with original-file hashes and lines.

Production machine FQDN: appluva860.onprem.cloud.group, explicitly recorded in
Collect_Info/Prod/install.properties:137; short name appluva860 is on line 138.
The Production SAS alias is trnvaprd.onprem.cloud.group. Pre-production machine
FQDN: apptuv9f9f.onprem.cloud.test.group; alias trnvapprd.onprem.cloud.test.group.
Its installer FQDN property contains the alias, so do not blindly prioritise a
property name or infer a domain from the other environment.

The previous claim that the Production machine FQDN was unavailable was wrong.
Production v51 retains the short hostname and fails the new identity policy.
The prevention work does not revise delivered Word/PDF files. Correct all its
editorial labels and diagram in the next revision, then rerun identity, visual,
TOC, pagination and integrity checks. Historic validation below predates this
source verification and must not be treated as current identity approval.

Run app.platforms.sas94.host_identity as documented for every new delivery,
including targeted revisions. Preserve its audit and verify the final file
hashes. Bitmap/PDF identity verification still requires visual review.

Validation: 18 focused regression tests passed. The CLI passes Pre-production
v80 and rejects Production v51 with 26 identity discrepancies (11 headings,
11 TOC labels, narrative, Name, Machine Name and SVG). Existing deliverables
retain their prior hashes. Evidence:
diagnostics/operations/sas94-host-identity-policy-20261115/Validation.json.

# Current delivery — Pre-production v80 / Production v51 hostname consistency

Lloyds SAS 9.4 — Pre-production v80 / Production v51
Hostname and SAS alias consistency — 2026-11-15

Both reports now use the same naming convention: the hostname recorded in the
Machine Name inventory row identifies the server in headings, the table of
contents, the installation narrative, the Name field and the approved diagram.

Pre-production machine: apptuv9f9f.onprem.cloud.test.group
Pre-production configured SAS alias: trnvapprd.onprem.cloud.test.group
Production machine: appluva860
Production configured SAS alias: trnvaprd.onprem.cloud.group

Production previously mixed appluva860 and trnvaprd.onprem.cloud.group in its
headings and Name field. Those references now consistently use appluva860.
Section 4.1.1 of each report explains that the configured SAS service alias is
used in SAS connection settings and service URLs. Recorded machine names retain
their documented form; no new hostname or FQDN was inferred.

All 31 technical tables per report are preserved, including machine inventory,
hostknownby settings, certificates, library connections, logical server definitions
and product URLs. The simplified architecture images and Version/Date cover
formatting are unchanged. Runtime configuration was not modified.

Validation: all 11 hostname-bearing headings and all 42 TOC labels/page references
per report verified; zero Open XML schema errors; valid fields and paragraph
identities. PDF pagination remains 44 pages Pre-production and 43 pages Production.
Page caches match LibreOffice. Automatic field updates remain disabled. Microsoft
Word desktop reopening and native Word pagination were not tested here.

The ZIP contains Word/PDF reports, the unchanged diagram assets, a detailed naming
change record and validation results. Earlier v79/v50 deliverables are preserved in
deliverables/archive/v79-v50-before-hostname-consistency/. Source SAS.docx and all
previous case report folders are preserved.
Operations: diagnostics/operations/sas94-hostname-consistency-20261115/.

Report folders: preproducao-v80-hostname-consistency and producao-v51-hostname-consistency.

# Previous delivery — Pre-production v79 / Production v50 simplified architecture

Lloyds SAS 9.4 — Pre-production v79 / Production v50
Simplified architecture diagrams — 2026-11-15

Section 3.4 now shows three equal logical areas inside the documented VMware
server: Metadata, Compute/Analytics and Web/Mid-Tier. Two simple bands identify
supporting services and local storage. The diagrams use fewer labels and larger
text; technical details remain in the report tables. The environments remain
separate, with the appropriate machine name and configuration level.

Both covers retain Version: v1.00 and Date: November 2026. Other body content and
formatting are preserved. Only the image paragraph/image and necessary page
caches changed.

PDFs: 44 pages Pre-production and 43 pages Production. Both reports passed Open
XML schema validation, field/paragraph integrity, source-evidence comparison and
verification of all 42 table-of-contents entries. Diagrams are 4320 x 2610 PNGs
and editable SVGs, displayed at 7.2 x 4.35 inches, without cropping or distortion.
The smallest diagram text is 10.08 pt at this size.

Page caches match the final LibreOffice PDF. Automatic field updates remain
disabled. Microsoft Word desktop reopening and native pagination were not
tested here. Previous v78/v49 files are preserved in
deliverables/archive/v78-v49-before-simple-architecture/.

The ZIP contains both Word/PDF reports, diagram assets and validation records.
Source SAS.docx, prior report folders and technical approval status are preserved.
Operations: diagnostics/operations/sas94-simple-architecture-20261115/.

Report folders: preproducao-v79-simple-architecture and producao-v50-simple-architecture.

# Previous delivery — Pre-production v78 / Production v49 physical architecture

Lloyds SAS 9.4 — Pre-production v78 / Production v49
Version/date and deployed physical architecture review — 2026-11-15

Both reports show exactly Version: v1.00 and Date: November 2026 on the cover,
with aligned black text and no hyperlink underline. v78/v49 identify delivery
revisions; the document version remains v1.00.

Section 3.4 contains a new diagram derived from the respective current report.
Each environment has one documented VMware host with colocated Metadata,
Compute/Analytics and Web/Mid-Tier components, supporting services and local
filesystems. Machine identities and configured SAS service names are labelled
separately. Lev2/Pre-production and Lev1/Production configuration, ports, LASR
connections and backup locations remain distinct. Fourteen architectural claims
per environment are supported by table/row evidence from the current documents.
The historical template supplied the visual style: dashed teal boundaries,
pale-blue tiers and rounded component boxes. Its old topology was not reused.

Diagrams are supplied as 4320 x 4440 PNGs and editable SVGs, and embedded in Word
at 7.2 x 7.4 inches, without distortion or cropping. The smallest label is 9 pt
at the placed size. Surrounding body content and formatting are preserved.
The larger diagram adds one page per report: 45 pages for Pre-production and
44 for Production. The cover logo's text wrapping was corrected to align the
Version/Date block; its image, position and dimensions remain unchanged.

Validation: all 11 requested checks passed, zero Open XML schema errors, and
28 focused integrity/TOC/Word-review tests passed in the preceding session.
The resumed verification confirmed unchanged validated DOCX/PDF hashes, all
42 TOC references per report, and 341 evidence-row references per environment
against the final DOCX. The repeated references support 14 architectural claims.
All PDF pages were reviewed as contact sheets in the preceding session; the
resumed review rechecked both covers, diagrams, full-size indices and final pages.

Native TOC/PAGE/NUMPAGES caches now match the measured LibreOffice pagination.
Automatic field updating remains disabled. These files were not reopened in
Microsoft Word desktop; native Word pagination has not been independently tested.
Existing technical/commercial placeholders and approval status are unchanged.

The ZIP contains both Word/PDF reports, diagram source assets, source evidence,
validation records, review notes and checksums. Previous v77/v48 deliverables
are preserved in deliverables/archive/v77-v48-before-physical-architecture/.
The recovered source SAS.docx and earlier report folders remain preserved.
Operations: diagnostics/operations/sas94-header-architecture-20261115/.

Report folders: preproducao-v78-physical-architecture and producao-v49-physical-architecture.
The interrupted session was resumed from the exported conversation. Finalization: finalize_delivery.py; resumed verification: verify_resumed.py.

# Previous delivery — Pre-production v77 / Production v48 original format

2026-11-15: The owner rejected the global typography redesign and requested the
original format with consistent equivalent elements. Restored the v75/v46
packages, aligning heading fonts/sizes, narrative fonts, table-header sizes,
three outlier cells and two cover lines. Original layout, technical content,
table geometry, diagrams, Word TOC caches and all non-document.xml package parts
are preserved. No automatic field updates were enabled.

Current individual Word/PDF files are in deliverables/, together with
Lloyds_Preprod_v77_Prod_v48_20261115.zip and
LLOYDS_ORIGINAL_FORMAT_CONSISTENCY_20261115.md.
Report folders: preproducao-v77-original-consistent and producao-v48-original-consistent.
Previous redesign: deliverables/archive/v76-v47-before-original-format/.

28 focused tests passed; both DOCX packages have zero Open XML schema errors.
PDF previews have 44/43 pages, 42 verified TOC entries each and 102 unchanged
bookmark pages per report. Final PDFs were produced from separate temporary
copies; Word caches retain the original values and may differ from LibreOffice.
No new Microsoft Word desktop reopening or independent Word pagination test
was available. Source SAS.docx, prior versions and technical approvals remain
preserved. Read each report's Review_Notes.md and Final_Audit.json.

Operations: diagnostics/operations/sas94-original-format-20261115/.
Interrupted work was finished in conversation 01a1e05d-d4cb-7fe2-9fd4-76da6af4560a.
Resume audit and PDF sources: resumed-here/; finalization: finalize_here.py.

# Previous delivery — Pre-production v76 / Production v47 typography (superseded)

2026-11-15: Applied the typography proposal after the user's "seguimos" approval.
The interrupted session was resumed and its final audit and delivery completed.
Arial headings/body/tables and Consolas technical text now follow the documented
hierarchy, with consistent spacing and repeating table headers. The cover logo's
legacy tight wrap was disabled; its image, position and dimensions are unchanged.
All non-TOC paragraph text, table values, highlights, images, relationships,
bookmarks and field instructions are preserved. Section 3.3, the host-specific
diagram and aligned Name/Tier retain the prior editorial corrections.

Current files: individual DOCX/PDF in deliverables and
Lloyds_Preprod_v76_Prod_v47_20261115.zip. Case report folders:
preproducao-v76-typography and producao-v47-typography.
Standard: docs/sas94/LLOYDS_TYPOGRAPHY_STANDARD_20261115.md.
Previous delivery: deliverables/archive/v75-v46-before-typography/.
Source SAS.docx and all prior reports are preserved.

31 focused tests passed. Both packages have zero Open XML errors and valid
field/paragraph identities. Both PDFs have 49 pages and 42 verified TOC entries.
All PDF pages were visually reviewed; the cover was checked after its wrap fix.
The Word TOC caches now reflect LibreOffice pagination after restyling. Automatic
field updating remains disabled; no new Microsoft Word desktop reopening or
independent Word pagination verification was available. Fonts used in the PDF
are substitutes for the declared Arial/Consolas fonts, as documented in the notes.
Do not claim desktop Word verification or enable field-update prompts.

Operations: diagnostics/operations/sas94-typography-20261115/.
Resume audit/backups: its resumed-finalization/ folder. Final candidates: v8.
Technical approvals and existing yellow commercial/contact placeholders retain
their status. See each report's Review_Notes.md and validation manifests.

# Previous delivery — Pre-production v75 / Production v46 editorial review

2026-11-15: The user confirmed both v74/v45 Word files opened correctly, then
requested a formal technical-writing review. Both current Word reports preserve
those confirmed packages. Seven paragraph fragments and the physical diagram
were changed in each; all other body XML, TOC, styles, settings, numbering,
bookmarks, relationships and metadata remain byte-identical.

Section 3.3 has all five standard paragraphs with corrected grammar and spacing,
the correct environment/revision and qualified scope/Knowledge Transfer. Section
3.4 now includes all eleven approved service rows plus five registry components
inside one real host boundary; internal communication, no external bus. Section
4.1 Name/Tier is at the left margin with consistent tabs and scoped noProof.
The typography proposal is separate and has not been applied globally.

Deliverables: individual Word/PDF files and Lloyds_Preprod_v75_Prod_v46_20261115.zip.
Report folders: preproducao-v75-editorial-review and producao-v46-editorial-review.
Proposal: docs/sas94/PROPOSTA_NORMALIZACAO_LLOYDS_20261115.md and deliverables copy.
32 focused tests pass; both Word packages have zero schema errors. PDF previews
are 44/43 pages, with 42 verified TOC references and all 102 common bookmark pages
unchanged from the prior LibreOffice rendering. Word caches are preserved, not
replaced by PDF caches. New Word desktop reopening is untested here.

The replay uses app/platforms/sas94/physical_diagram.py for dynamic host cards
(tested with 1, 2, 4, 10 hosts). The legacy architecture.py template-insertion
routine was not run over the recovered masters. Do not use the broad review()
routine or enable automatic field updating. Technical approvals remain closed.
Source SAS.docx and older reports are preserved. Read each Review_Notes.md.
Operations: diagnostics/operations/sas94-editorial-20261115/.

# Previous delivery — Preprod v74 / Production v45 confirmed open

2026-11-15: User explicitly confirmed Preprod opens correctly. Production v44
showed the generic "fields that may refer to other files" update confirmation.
This was caused by the updateFields=true option introduced in v44. Removed only
that setting; Production settings.xml is now byte-identical to confirmed Preprod.
Body/styles/TOC caches/images/relationships and PDFs are unchanged. Native fields
are TOC/PAGEREF/PAGE/NUMPAGES; external relationships are ordinary hyperlinks.

Current Production: cases/sas94/LLoydsLex/reports/producao-v45-no-field-prompt/.
Current ZIP and individual files: deliverables/Lloyds_Preprod_v74_Prod_v45_20261115.zip.
Preprod and user source SAS.docx remain unchanged. Earlier versions are archived.
The user subsequently confirmed Production v45 opened correctly too. Independent
Word page-number verification was not performed on this Linux host.
The user requires a finished delivery without manual recovery or index work.
Do not re-enable automatic field updating as a substitute for finalization.

# Previous delivery — Word recovered Pre-production v74 / Production v44

2026-11-15: User supplied deliverables/SAS.docx, saved by Microsoft Word after
recovery and updating the index. Pre-production v74 is an exact byte copy of
that source. Production v44 uses the Word-saved package, replacing 240 body
paragraphs and the architecture image with its approved Production values.
All 1,697 body paragraph texts/tabs/line breaks match the respective approved
environment. Prior technical approvals remain closed. Source SAS.docx preserved.

Deliverables: Lloyds_Preprod_v74_Prod_v44_20261115.zip and four Word/PDF files.
Case folders: preproducao-v74-word-recovered and producao-v44-word-recovered.
The index bug was real: label refresh lost number prefixes and format_toc
removed number/title tabs. Both are fixed with tests; 31 focused tests pass.
Do not call the old review routine over these Word-saved delivery masters.

Both Word files have zero schema errors. Preprod retains actual Word caches
(43 pages). Production requests automatic Word field updating and may display
a field-update confirmation. Production was not reopened in Word here; the
specific earlier unreadable-content trigger has NOT been independently isolated.
Do not equate the identified index bug with proof of the recovery-warning cause.

PDFs are separately paginated previews: 44 pages Preprod / 43 Production, each
with 42 checked TOC references. PDF caches never overwrite Word-delivery caches.
Styles/numbering/theme remain semantically identical to the template. The Word
save recompressed its Preprod image and retained sensitivity label metadata;
the delivery preserves these user-saved properties. See Review_Notes.md and
Recovery_Validation.json for exact limits and provenance.

Operations: diagnostics/operations/sas94-word-recovered-20261115T164158Z/.

# Historical issue — Word recovery warning persists in the v73/v43 delivery

2026-11-15: The user reopened the delivery and again reported "Word found
unreadable content", followed by a need to update the table of contents.
The v73/v43 changes have NOT resolved the reported Microsoft Word behavior.
No further corrected document has been published in this investigation.

Local checks found no duplicate paragraph IDs, broken relationship references,
unbalanced field markers or bookmark IDs. A second library recognized the TOC
but its evaluation import was limited; neither result establishes Word health.
TOC page caches were measured with LibreOffice and can differ in Microsoft Word.
The next required evidence is a separate copy saved by Word after recovery and
index update, or the detailed Word repair log. Compare that copy against the
preserved delivered DOCX before choosing another repair. Do not remove the
editable TOC or alter approved technical content to conceal the symptom.

Diagnostic record: diagnostics/operations/sas94-word-recovery-followup-20261115T163151Z/Diagnosis.json

# Previous delivery — Pre-production v73 / Production v43, template and Word integrity repair

Resumed session 01a1d5d8-7b97-70f0-a70e-a2cdb94bad31 on 2026-11-15.
The user's reported unreadable-content warning motivated internal DOCX checks.
Both files had 55 duplicated paragraph/row identifier groups; 979 identifiers
were reassigned in each. The report generator now prevents these duplicates.
Both styles.xml parts exactly match the controlled template, restoring its
heading/TOC sizes and BodyText inheritance. Technical text and images match the
previous owner-approved reports. All previously closed validations remain closed.

Current report folders: preproducao-v73-template-integrity and
producao-v43-template-integrity under cases/sas94/LLoydsLex/reports/.
Current deliverables: four Word/PDF files and Lloyds_Preprod_v73_Prod_v43_20261115.zip.
PDFs: 44 pages Pre-production, 43 Production. Both have 42 verified TOC references,
zero schema errors, seven commercial/contact missing occurrences and 15 retained
highlight runs. Focused regression tests: 29 passed. Prior inputs/reports preserved.
Microsoft Word desktop opening remains untested: do not claim the warning is
confirmed resolved based on schema checks or PDF rendering alone.
Operations: diagnostics/operations/sas94-template-integrity-20261115T151353Z/.
Read each new Review_Notes.md, Validation.json and Resumed_Validation.json.

# Historical delivery — Production v42 aligned with closed Pre-production validations

2026-11-15: The user explicitly instructed: “ajusta o de prod com o mesmo de
preprod e ajusta os caminhos em conformidade. se houve coisa que validei em
preprod estao validadas e fechadas.” The repeated Preprod in the next sentence
was interpreted as Production/Preprod equivalence in this explicit context.
This supersedes earlier restrictions that left accepted Preprod items pending
in Production. Do not reopen these accepted technical report decisions or ask
for the same confirmation again.

Current Production: `cases/sas94/LLoydsLex/reports/producao-v42-owner-aligned/`.
Current combined bundle: `cases/sas94/LLoydsLex/reports/Lloyds_Preprod_v72_Prod_v42_20261115.zip`.
Pre-production remains v72 unchanged. Both documents have 42 pages, 31 tables
with identical per-table row counts, seven commercial/contact missing occurrences
and fifteen highlight runs (the seven missing fields plus eight retained dates,
SAS Authentication and Xmx/Xms review highlights). Technical items accepted by
the owner are closed, including relative library/monitor presentation decisions.

Production now includes the same 61 log rows, eleven service rows and eight
libraries, plus the reviewed ordering of sixteen unchanged account/value pairs.
Paths use Lev1; WHATEVER uses /data/sas/work/Lev1/whatever. Cache service/path
uses ins_41415, supported by Production's own configured locator port 41415.
Production host/IP, hardware, licence, ports, URLs, memory/PAM and seven original
library rows remain unchanged. Architecture service caption now references
section 4.1.10, as already reviewed in Preprod.

Read Owner_Environment_Equivalence.json, Confirmed_Section_Mapping.json and
Review_Notes.md in v42. Source_Provenance.json records effective mapping order:
the historical v41 source mapping is followed by the new owner confirmation and
document overlay. The old raw collection alone does not encode the new closure;
use the retained replay script when reproducing this specific delivery. Do not
mistake historical v41 gap reports for the current owner-approved status.

Open XML schema: zero errors. Forty-two final TOC page references verified.
Original inputs and previous deliveries are preserved. No new Word desktop or
live SAS test was performed; provenance remains owner confirmation where used.
No application/collector code change; collector remains 5.2.37.
Operations/backups: `diagnostics/operations/sas94-production-owner-aligned-20261115T143809Z/`.
All entries below describe historical delivery states.

# Historical delivery — Production v41 reconciled / Pre-production v72

2026-11-15: Applied the reviewed reporting rules to Production's own inputs after
the user's instruction “aplica então”. Production v41 supersedes v40:
`cases/sas94/LLoydsLex/reports/producao-v41-reconciled/`.
Read its `Reconciliation_Review.md` and `Remaining_Gaps.json` before continuing.
Combined delivery: `cases/sas94/LLoydsLex/reports/Lloyds_Preprod_v72_Prod_v41_20261115.zip`.
Pre-production Word/PDF remains v72 unchanged (42 pages). Both commercial
document versions remain v1.00; v41/v72 identify delivery revisions.

Production: 8 configuration rows, 7 libraries, 16 account rows, 64 port rows and
21 web URLs. All three Production setenv and SASIOLA rows now resolve using
Production evidence. Host trnvaprd.onprem.cloud.group, alias appluva860, Lev1;
order 9D4N6R, support site 70224306. No Preprod inventory or values transferred.
Defaults and path rules are attributed in Applied_Review_Rules.json, not relabelled
as measured Production observations. LASR monitor display reuses the consistent
Production root/SASIOLA host under the approved rule; endpoint validation remains
unperformed. Relative Data and Data/valib bases remain unverified.

Production has 9 visible missing-text occurrences: 7 commercial/contact, 1 Apache
Web Server log destination and 1 explicit startup-list gap. Fourteen provisional
Utilities-derived log paths remain yellow with inherited attribution. Total:
31 yellow runs including intentional dates, SAS Authentication and Xmx/Xms.
The old eight Metadata/session launcher rows do not establish startup membership;
preserved in Previous_Service_Rows.json, replaced by an explicit gap plus the
separately supported Deployment Agent. Six unresolved service cells persist in
the mapping. A lower Word placeholder count is not proof of full technical closure.

Final Production Word/PDF: 40 pages, 42 verified TOC references, zero Open XML
schema errors. Hashes and 1,666 XML locator uses checked. All 17 non-comment PAM
rules match Production input. Visual checks: pages 1, 3, 28–40; all 40 pages have
text. Microsoft Word desktop opening and live SAS operation remain untested.
Inputs and prior deliveries preserved. See Validation.json and the delivery
manifest for hashes, remaining occurrences and limits.

Collector 5.2.37 retains pam_faillock.so phase flags preauth/authfail/authsucc;
45 parser tests passed and the actual release package passed the no-Python POSIX
collection/import smoke check with secret exclusion and no discovered-script
execution. Archive: `dist/SAS94_Collector_v5.2.37.tar.gz`.
Operations/backups: `diagnostics/operations/sas94-production-reconciled-20261115T141242Z/`.
No application mapper changes were needed. Git still has no commits; preserve
existing staged/untracked work. All sections below describe historical states.

# Historical diagnosis — Production placeholder count was misleading

2026-11-15: The user challenged why Production was not closed alongside Preprod.
Confirmed process failure: Production v40 is only a Word repair of v39; later
technical mappings and reviews were applied to Preprod without regenerating Prod.
59 is the stale Word placeholder count, not 59 independent missing inputs.
Current mapping resolves all three Production setenv rows, all three SASIOLA
connections and non-distributed LASR from existing Production inputs. The old
service table also predates the approved startup-membership rule.
Diagnosis and candidate mappings:
`diagnostics/operations/sas94-production-parity-20261115T140624Z/Diagnosis.md`.
No new document was generated by this diagnostic. Do not describe the v40 gaps
as proven input omissions; reconcile current mappings and attributable approvals
with Production sources first. Do not copy Preprod-specific facts or inventory.

# Historical delivery — Pre-production v72 and Production v40

User requested continuation and both environment documents immediately.
Bundle: `cases/sas94/LLoydsLex/reports/Lloyds_Preprod_v72_Prod_v40_20261113.zip`.
Pre-production Word/PDF remains v72 unchanged (42 pages).
Production Word/PDF now in `cases/sas94/LLoydsLex/reports/producao-v40-word-reviewed/`
(39 pages). Read its Review_Notes.md for the scope and remaining evidence gaps.
Both have 42 verified TOC page references and zero Open XML schema errors.
Microsoft Word desktop opening is still untested.

Production applies existing Word-review/pagination helpers to its own v39.
Its technical paragraph text is preserved except the cover version correction
from v1.04 to v1.00. Five TOC heading bookmarks restored; fields retained and
open-time updates disabled. Existing image bytes and Production values remain.
Production still has 59 missing-text occurrences and 79 yellow runs, including
previous provisional Utilities mapping assumptions. This is a document repair,
not the same technical review coverage as Pre-production. LASR monitor remains
unresolved because Production SASIOLA connections lack corroborating evidence.
Do not copy Pre-production values into Production to fill these gaps.
Pre-production retains 7 missing-text occurrences and 15 highlighted runs.

No application code, collector, input files or earlier reports changed.
Verified input/Word/PDF and HANDOVER backups, audit and render evidence:
`diagnostics/operations/sas94-production-word-review-20261113T170233Z/`.

# Recovered session — v72 Word/PDF exist and are verified

Recovered on 2026-11-13 from
`codex-session-01a17e0e-3c91-7842-b78f-2b306561e790.md`.
The latest active work is the complete Word review requested after v71.
Current delivery: `cases/sas94/LLoydsLex/reports/preproducao-v72-word-reviewed/`.
Word/PDF basename:
`SAS® 9.4 Lloyds Banking Group - Pre-production - Post-Engagement Implementation Report v1.00`.
Read [the recovery record](docs/sas94/SESSION_RECOVERY_2026-11-13.md) before
continuing; older entries below describe their own historical revisions.

The existing v72 files were preserved and their recorded hashes verified.
PDF: 42 pages; 42 TOC references agree with the final recorded pagination.
Open XML schema validation was rerun: zero errors. Focused tests: 18 passed.
Native TOC/PAGEREF/PAGE/NUMPAGES fields remain; 13 external hyperlinks, no other
external relationships; automatic field update on opening is disabled.
The previous session corrected structural faults, bookmarks, TOC/body formatting,
cover overflow, table widths/headers and architecture-image flow/caption.
Section 5.1 highlights were removed without changing Data or Data/valib.
LASR monitor now reuses trnvapprd.onprem.cloud.test.group under the user's
explicit instruction. Cover version now agrees with Document History (v1.00).

Residuals: 7 missing-text occurrences for commercial identifiers and participant
names/roles. 15 yellow runs total, including intentional dates, SAS Authentication
and three Xmx/Xms entries. Relative library paths still have no verified absolute
base. No Microsoft Word desktop opening test or final user acceptance is recorded;
do not promise warning-free opening solely from schema/LibreOffice validation.
The recovery request required no document regeneration or further code changes.

Collector remains 5.2.36. Production and Viya were not updated by this review.
Git has no commits and extensive pre-existing staged/untracked work; preserve it.
Evidence: `diagnostics/operations/sas94-word-repair-v72-20261113/`.
Recovery checks and the previous HANDOVER backup:
`diagnostics/operations/session-recovery-20261113T170011Z/`.

# Historical review — v71 final Pre-production review / TOC

User said “seguimos” after the final standard support approval. There was no
further chapter, so final review was performed. Delivery:
cases/sas94/LLoydsLex/reports/preproducao-v71-final-review/.
Full Word/PDF: 45 pages; Contents.pdf isolates pages 4–5, visually checked.
42 TOC references populated, 4 stale labels corrected, five lost bookmarks
restored by unique exact heading-text matches. All measured bookmark pages agree
between two independent renders. Only PDF pages 4–5 changed extracted text;
chapter XML is identical except for five invisible heading-bookmark pairs.
Every other DOCX ZIP resource is byte-identical to v70. Original template,
neutral template and v70 Word hashes are preserved. Production is unchanged.

New reusable app/platforms/sas94/toc.py finalizer refreshes existing labels and
PAGEREF caches with source-hash validation and ambiguous/missing-link rejection.
The generator refreshes labels after architecture rendering; SAS94 MISSING now
uses English and explicit English highlighting (shared Viya policy unchanged).
scripts/render_sas94_pagination.py reuses the previous read-only UNO exporter,
without updating Writer indexes or saving Word. It is workstation-only.
54 focused tests passed in 20.08s. No real SAS runtime tested; no client changes.
Collector remains 5.2.36. Instructions: docs/sas94/FINAL_REVIEW.md.

Current residuals: 8 missing-text occurrences, 18 highlighted runs overall.
Missing: commercial Site Number (p7), Contracts Site Number (p7/p9), Customer/SAS
participants names and roles (p8), LASR monitor (p40; bihpgrdc.hpmc.url empty).
Preserve intentional yellow: November 2026 dates, SAS Authentication default,
three Xmx/Xms cells. Data and Data/valib remain literal relative paths needing
context/working-directory evidence; do not prefix a guessed base. Inherited
blank page 39 preserved; no layout changes outside the index were authorized.
No new question was sent and no new owner confirmations were inferred.

Mapping_Index.md/json links 25 chapter/source mapping/rule entries with hashes;
source sidecars have historical scope, not new global coverage totals.
Current_Highlights.json records actual Word locations. Final_Review.md separates
missing information and deliberate review highlights, in English. Validation,
manifest and checksums included. This is not 100% live technical certification.
Operations/backups/reproducers:
diagnostics/operations/sas94-final-review-v71-20261113/.

# Latest rule — v70 standard support text; collector 5.2.36

Owner explicitly said this is always the default text and requested removal of
yellow. The original “Technical support is included with this SAS software license.”
sentence now always renders as standard/template_standard without highlighting.
Do not ask the owner for this confirmation again. This is a universal wording
rule, not a fabricated automatic contract observation. Dynamic support-site
numbers still require actual licence evidence and retain gaps when missing.

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v70-standard-support/.
Full PDF remains 45 pages; Support_and_Training.pdf isolates page 45, visually
checked with no yellow. All document text and earlier XML/ZIP resources unchanged.
Section 11 pending fields: 0. Site 70224307 remains sourced; no source numbers,
contacts, resources, training text or previous page approvals were changed.
Word SHA256: 990306439a71295cdef88f85d2cad3982074fc2b69d4f9d7bda484802d66c541.

remaining_sections.render preserves the standard phrase and records any legacy
support.entitlement_confirmed observation separately. No missing-field state or
highlight for this sentence. Collector 5.2.36 removes the interactive support
question; legacy --support-entitlement yes|no|unknown remains compatible as an
optional observation. QUICKSTART/README and support mapping docs updated.
Package: dist/SAS94_Collector_v5.2.36.tar.gz
SHA256: 8e2f8f2bcfdd992b1145c00edc9237a8079ec457923e30603e93cf669459ce12.

27 focused generator/engagement tests passed in 13.62s, including real POSIX
interactive dialogue with synthetic data and no support question; missing site
remains highlighted and legacy explicit observation remains in mapping. Actual
archive smoke test on a restricted no-Python PATH passed. Script non-execution,
secret-sentinel exclusion, archive/source integrity and Word/PDF checks passed.
Tests are fixtures, not live SAS/contract verification. No new client dependency.

Owner_Standard_Support_Rule.json records the directive. Original template, v69,
Production and earlier archives preserved. Backups/reproducers:
diagnostics/operations/sas94-standard-support-v70-20261113/.
We are at the final report page. Await further owner direction/final review;
do not assert every earlier residual field/runtime check is complete.

# Latest review — v69 section 11 Additional Support / SAS Training

User said “seguimos” after section 10. Reviewed final section only.
Delivery: cases/sas94/LLoydsLex/reports/preproducao-v69-additional-support/.
Support_and_Training.pdf isolates page 45 of the 45-page full PDF, visually checked.
Word SHA256: f55314eff92341a00aaa3ea540a78cf389401af77096253e3948d015a370849f.

Technical support site 70224307 is verified in SID line 19, matching order XML
sid/@setnumid, and order email decoded-body line 35, all for order 9D4N6S.
The Preprod plan.xml contains 70224306; explicitly recorded as a discrepant,
non-authoritative site for this supplied licence. No reference-template example
sites or Production licence values used. Support_Source_Audit.json records exact
locators/hashes, agreement and rejected plan value.

Contacts, hyperlinks, resource tables and training paragraph preserve exact
original template wording. They are standard content, not live link/contact
verification or proof of purchased/delivered training. Only the dynamic support
site is installation evidence. Earlier body XML and all other ZIP resources
unchanged, including section 9 name approvals and section 10. Collector 5.2.35
already handles SID/order sources and --support-entitlement yes|no|unknown; no
collector change. No application code change or new test suite for this review;
actual source value/hash, original-template text, XML preservation, PDF visibility
and manifest checks passed. Rules: docs/sas94/ADDITIONAL_SUPPORT.md.

Pending: no support.entitlement_confirmed declaration was present. An async
question asked whether Lloyds Pre-production support is included, with options
Por confirmar / Sim, está incluído / Não está incluído. No answer received during
this turn. The original “Technical support is included...” sentence remains yellow;
this is not evidence that support is excluded. If the owner answers, record that
answer explicitly and update only this review status/sentence as appropriate.
Do not infer confirmation from previous approval of two URL names.

This is the final report page, not a declaration that every earlier unresolved
item or runtime check is complete. Await owner input/final-review direction;
there is no next numbered chapter. Previous deliveries/template/Production and
collector archives preserved. Operations:
diagnostics/operations/sas94-support-v69-20261113/.

# Latest review — v68 approved URL labels; section 10 Backup

User said remove yellow (the names are correct) and continue. Recorded approval
for the exact Pre-production Template Editor and Permission Manager URLs as
provided/manual in report.url_product_names with an attributed source file.
Names and all document text are unchanged; no yellow remains in the 21-row URL
table. Persistent declaration matches exact URLs, not row numbers or host aliases;
future generation uses it without requiring the user to repeat the confirmation.
No Metadata query success or ownership observation was fabricated.

Reviewed section 10 only after that approval: shared vault
/app/sas/backup/vault/Lev2, retention 30, installed Backup and Recovery Tool 9.47.
The first two come from DocB_SoftwareComponents_05NOV2026.xml, component[40]
TextStore property lines 15–16. Version is registry.xml Key[124]/Key @name 9.47,
with exact product displayname verified. Although 30/9.47 also appear in the
reference template, actual source values/hashes were checked independently.
Original standard prose retained, including default schedule and illustrative
Lev1 local vault path; no real schedule, backup run or restore was tested.

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v68-backup/.
Full PDF 45 pages. Product_URLs.pdf page 42 has no highlights; Backup.pdf pages
43–44 visually checked. Sections 9/10 only were re-rendered; all Word text and
other body XML/ZIP members preserved. Original template, v67, collector 5.2.35
and Production unchanged. Backup table 3 sourced cells, 0 pending. Collector
already queries these class-scoped properties and registry; no release needed.

45 tests passed in 6.81s, including persistent exact-URL confirmation and existing
URL/remaining-section tests. Actual backup XML/property/registry values, hashes,
rendered-cell visibility and source preservation independently validated.
Rules: docs/sas94/BACKUP.md; URL approval in docs/sas94/PRODUCT_URLS.md.
Code change: RemainingData.urls() applies declared report.url_product_names to
existing collected endpoints only; original product evidence is retained.
Operations: diagnostics/operations/sas94-backup-v68-20261113/.
Word SHA256: a733c6f350b9caf8cbee1ce9f267c67b4d29ad3557ea21c756c3be999e82fec5.
Current review is section 10; next is 11 Additional Support / SAS Training.
Do not advance without owner direction. No Git staging/reset/commit.

# Latest correction — v67 section 9 includes ALL human web interfaces

Owner clarified that end user includes every profile, including administrators:
all URLs through which a person accesses a web application. Supersedes the prior
narrow primary-business-application suggestion. Implemented in the reusable
section 9 renderer only; collector/RemainingData.urls() still retain all endpoints.

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v67-web-interfaces/.
Section-only Product_URLs.pdf page 42; full PDF now 45 pages (table shortened).
Original template styles/prose and all other body XML/ZIP resources preserved.
Production, earlier deliveries, collector 5.2.35 and source bundle unchanged.
Next section remains 10; await owner direction.

21 interactive URL rows, including administration, monitoring, theme/template
editing, login, preferences, permissions and report/content entry. Nineteen known
API/service/resource URLs excluded from the table only, preserved with exact
source references and reasons in Product_URLs_Selection.json/Markdown and the
40-row original inventory. Unknown/custom contexts stay visible for review;
substring matching or a shared port cannot establish UI classification.

New app/platforms/sas94/url_audience.py + assets/url-audience.json implements
functional catalogue selection with explicit entry-path exceptions (a recorded
SASContentServer/dircontents.jsp can be included without creating that URL).
remaining_sections.render applies it only to section 9. Classification is purpose
assessment, not a live GUI/permissions test. Missing product names for Template
Editor and Permission Manager now show functional labels inferred from recognized
contexts, still yellow; formal Metadata ownership was not fabricated. No generic
To be confirmed cells in this actual table. 40 confirmed cells, 2 inferred names.

44 focused tests passed in 6.81s: audience/filter behavior, existing product URL
mapper and remaining-section generation. Actual selection, source/catalogue
hashes, unchanged bundle, Word preservation and PDF visibility checked; page 42
visually reviewed. No live SAS/HTTP tests. Collector remains 5.2.35 with no added
query/dependency; collection must never be restricted by this presentation filter.
Rules in docs/sas94/PRODUCT_URLS.md, owner definition in delivered URL_Policy.json.
Word SHA256: acd1f6a742243e11a799739026d434255062af760403729dfca8723b775aef0e.
Backups/reproducers: diagnostics/operations/sas94-web-interfaces-v67-20261113/.

# Latest clarification — section 9 endpoint audience review

Owner asked why five rows are yellow despite recognizable URL names, and which
URLs are end-user entries. Inspected actual DOCB identities/PublicType: technical
components are also Application, so no reliable universal end-user flag exists.
Created a functional review of all 40 v66 URLs at
cases/sas94/LLoydsLex/reports/url-audience-review-20261113/ (JSON, Markdown, hashes).
Nine primary URL rows represent eight interactive applications (Stored Process
two paths); 4 user-support, 7 administration, 19 backend/resources, 1 content deep
link. Five functional names inferred from recognized contexts; formal ownership
remains unconfirmed. No role/entitlement or HTTP tests. Metadata instance records
and functional audience judgment are kept separate; unknown custom URLs must
remain reviewable. Rules appended to docs/sas94/PRODUCT_URLS.md.

Word/PDF v66 and collector 5.2.35 unchanged: this was a classification question,
not authorization to remove administration or technical evidence from the report.
If owner requests an end-user-only table, use the recorded primary selection,
retain the full inventory/diagnostics and preserve all other report sections.
Do not advance section 10. No code change/test suite needed for this review.
An attempted official PDF retrieval returned an empty body; no documentation
verification claim or quote was made from it.

# Latest review — v66 section 9 SAS Product URLs; collector 5.2.35

User requested “seguimos” after section 8. Only section 9 was revised.
Delivery: cases/sas94/LLoydsLex/reports/preproducao-v66-product-urls/.
Full PDF 46 pages; Product_URLs.pdf isolates pages 42–43, visually checked.
All other body XML/ZIP parts preserved from v65; Production and original template
unchanged. Next section is 10, Backing up SAS 9.4 content; await owner direction.

40 URL rows, 75 sourced cells and 5 unresolved product names. Pending paths:
/SASIdentityServices, /SASPermissionManager, /SASTemplateEditor, /SASTheme_default,
/SASVisualAnalyticsServices. URLs are sourced from GetTCPConnections.log, but
that log lacks connection IDs and the DOCB exports have unresolved reference IDs.
Do not guess ownership from path/app name or shared port. Collector already
queries full connection attributes and owning SourceConnections/DescriptiveComponent
relations; actual query output with sufficient permissions/limits is needed.
Product_URLs_Gaps.json records the gaps and malformed log entries at lines 102–103.

New product_urls.py supports explicit same-app contextroot/host/port/protocol
assembly and root-relative URLs bound to a unique evidenced same-context origin.
No default parts or malformed-log string repairs. Exact known product URL can
label an equal legacy URL and retain both sources. Metadata property
vfabrchyperc.server.url identifies the separate Environment Manager console
https://trnvapprd.onprem.cloud.test.group:7444/; the mid-tier URL remains separate.
Preferences /entryPoint.do resolved from its context plus collected endpoint.
Four Theme URLs now have explicit component property sources. No HTTP/network
availability or live SAS tests. Original static prose and table geometry retained.

Collector 5.2.35 adds only class-scoped vfabrchyperc.server.url to SAS/AWK projection;
no new question/dependency. Package: dist/SAS94_Collector_v5.2.35.tar.gz
SHA256: 4af48c2741308cc74a383e4480997c5f3bd9d3e8c33901bd202f6ba2fb98b3ae.
92 focused tests passed in 8.27s (product URLs, remaining sections, component
Metadata, shell SAS parser). Actual archive no-Python POSIX smoke test passed;
source hashes, XML/property/line locators and Word preservation verified. Tests
are fixtures/simulations, actual Lloyds file parsing is audited separately.
Rules: docs/sas94/PRODUCT_URLS.md. Per-cell mapping, source audit, gaps, validation,
collector validation, tests, manifest and SHA256SUMS delivered with Word/PDF.

Word SHA256: 46a7d3efe04f09167392bf977bc5a2cb147d2847953c1ac142bcf2bf4edcc389.
Operations/backups: diagnostics/operations/sas94-product-urls-v66-20261113/.
A preview initially included page 44; corrected to 42–43 without altering Word
or full PDF. Reproducer now detects section 10 heading without a required space.
No Git staging/reset/commit or customer-service execution.

# Latest review — v65 section 8 Load Balancing

User requested “seguimos” after the vfabrictcsvr question. Revised section 8 only.
Delivery: cases/sas94/LLoydsLex/reports/preproducao-v65-load-balancing/.
Full report remains 46 pages; Load_Balancing.pdf isolates page 41, visually checked.
Original template, v64, collector archive and all other report body/ZIP resources
are preserved. Production and sections 6.2/7 are unchanged. Next section is 9,
SAS Product URLs; do not advance without the owner's direction.

Four actual typed ServerComponent rows from the two Preprod DOCB exports, with
19 confirmed cells and 1 not-applicable Spawner cell for Metadata Server. The
Metadata blank matches the original template. Original section-specific Server
labels retained. Host and Machine both show the registered alias
trnvapprd.onprem.cloud.test.group; physical OS hostname remains apptuv9f9f in other
sections. A registered Machine.Name is accepted only with connection corroboration.
No live DNS, failover, process-health or effective load-balancing validation.

RemainingData.balancing() now accepts forward UsingComponents and explicit
reciprocal UsedByComponents relationships to IOM Spawner. No hostname-only
association. Multiple spawners retained; missing names/compute associations remain
explicit gaps. Renderer preserves original blank for not_applicable Metadata.
Collector 5.2.34 already queries all five columns' attributes/edges, so no release
or new client dependency is needed. Rules: docs/sas94/LOAD_BALANCING.md.

52 focused tests passed in 7.34s (load-balancing, remaining-sections, component
Metadata). Fixtures/simulations are not live SAS validation. Actual Lloyds source
hashes and all mapped XML locators were independently checked during generation;
Load_Balancing_Source_Audit.json records them. Mapping/validation, manifest and
SHA256SUMS delivered beside the report. Backups/reproducers:
diagnostics/operations/sas94-load-balancing-v65-20261113/.
Word SHA256: 68a4e53e4202b9e3e7445a75567c9692305edbaef1531ea3e6184dd416cff71f.

# Latest update — v64 section 6.2 owner-provided OS group default

Owner requested "mete default o grupo sas e da uma descriçao é o grupo para os
users da instalaçao". Section 6.2 now has one row: sas | Group for the SAS
installation users. Both values are provided/manual via report.group_purposes,
with owner declaration in Owner_OS_Group_Default.json and scope to Lloyds
Pre-production/current host. This replaces the visible gap by explicit owner
instruction; it is not a live id/getent result or proof of account membership.
No universal group-name assumption added to the collector.

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v64-os-group-default/.
Only section 6.2 changed; original template, section 6.1, section 7 and other
body XML/ZIP resources preserved. Collector remains 5.2.34; existing manual OS
group-purpose mechanism suffices, and actual account-group collection continues.
Mapping rules recorded in docs/sas94/GROUPS_CREATED.md. No new code/test suite
needed for this data-only declaration; generation validates scope and source.
Reproducer/backup: diagnostics/operations/sas94-osgroup-default-v64-20261113/.
Production unchanged; no Git staging/reset/commit. Current review remains 6.2.

# Previous correction — v63 section 6.2 OS groups; collector 5.2.34

Owner clarification: section 6.2 is for operating-system groups of sas, sasdemo
and sassrv. The earlier Metadata-group interpretation is superseded. Current
section is 6.2 again; section 7 from v62 remains unchanged. Delivery:
cases/sas94/LLoydsLex/reports/preproducao-v63-os-groups/.

No client id/getent output is available for these accounts. The supplied inventory
lists paths, not ownership; XML/properties do not establish OS primary GIDs or
supplementary memberships. Seven Metadata rows removed from 6.2, preserved in
Metadata_Groups_Separate_Inventory.json and collection.json. Original table shows
a yellow unresolved row. No group names invented. An asynchronous request asked
for `for u in sas sasdemo sassrv; do id "$u"; done` on the client Pre-production
host; no reply was received before this delivery. If supplied later, preserve
client/host attribution and map those actual primary/supplementary groups.

os_groups.py and RemainingData.groups() now use only host-scoped OS evidence or
explicit OS group/purpose declarations. Metadata groups remain available through
RemainingData.metadata_groups(). Names deduplicate by host/GID; primary and
supplementary roles retain their account lists. Missing names, conflicts and
incomplete membership queries keep report coverage partial.

Collector 5.2.34 always queries the three default accounts, including idle users;
--os-accounts customizes report targets. Process owners remain extra system
inventory. getent passwd, id -u/-g/-G and getent group are bounded read-only calls.
Output keys system.account_groups.<account> avoid cross-account scalar conflicts.
The stage records UID, primary/all GIDs, names, completeness, host/time/commands.
No shadow/password columns, sudo or user/group modifications. Optional missing
commands remain explicit gaps. Stage limits: 32 accounts, 256 IDs per account,
256 name lookups, 60-second budget between calls plus per-command timeouts.

38 tests passed in 18.59s, including actual POSIX collector with simulated id/getent
on a no-Python PATH; shared/missing/multi-host group cases and Metadata exclusion.
Actual archive smoke/integrity/safety checks passed. These are fixtures, not the
client's group memberships. Package: dist/SAS94_Collector_v5.2.34.tar.gz
SHA-256: 818a23b4f068044d7735de44dc8aa35ac9e590fce02a46192e8e8caf79bfb904

Only 6.2 Word body range replaced; all other body XML/ZIP resources identical to
v62. Full PDF 46 pages; OS_Groups.pdf page 38 visually checked. Source/template/
previous-delivery/collector hashes preserved. Rules: docs/sas94/GROUPS_CREATED.md;
repository inventory separately in docs/sas94/METADATA_GROUPS.md.
Backups/reproducers: diagnostics/operations/sas94-osgroups-v63-20261113/.
Production unchanged; no Git staging/reset/commit. Await actual OS group evidence
or further user direction; do not reinsert Metadata groups in section 6.2.

# Previous review — v62 section 7 SAS Solution Configuration; collector 5.2.33

User requested "seguimos na documentaçao sff"; advanced to section 7 only.
Delivery: cases/sas94/LLoydsLex/reports/preproducao-v62-solution-configuration/.
Eight of nine cells mapped; LASR monitor host remains yellow because the actual
bihpgrdc.hpmc.url is empty. Workers now read Not applicable (non-distributed LASR),
supported by SMPMODE=1 on both SASIOLA servers in the supplied Software/Server DOCB.
No inference from the overall Single Machine answer. Mixed/missing/conflicting
modes remain unresolved for other clients. The root-host row retains the explicit
LASR host reference, not a separate distributed-cluster root role.

/opt/TKGrid is a literal configured value in VA Notes and server INSTALL fields;
its physical existence and active use were not checked. PATH corroborates the
Lev2 sigfiles repository. None is the recorded data-server type. VA Services and
Visual Data Builder each have registry display version 7.53. Existing protocol
is https from the collected application endpoints. No source from another client
or environment was used. Source_Audit preserves the empty monitor field.

solution_configuration.py handles SASIOLA Property evidence and applicability.
Direct XML and portable CSV paths retain owning Property relationships. The
monitor mapper now uses its explicit HPMC endpoint when present and no longer
hardcodes a gap; generic resolver no longer substitutes lasr.host for monitor or
sigfiles for LASR path. Collector 5.2.33 adds finite SMPMODE/INSTALL/PATH Property
values; invalid modes/nonliteral paths are rejected by portable parsing.
Client remains POSIX Shell without Python. No raw Notes or service execution.
Package: dist/SAS94_Collector_v5.2.33.tar.gz
SHA-256: 540be6cfdc66b1d28b65207cb9563dbbb6dc28f976998572ab97d60a0adb8d8f

50 focused tests passed in 7.53s, plus actual archive /bin/sh restricted-PATH
smoke/integrity/safety checks. Account/group generated selectors remain aligned.
These are offline and simulated checks; no live SAS/Metadata/filesystem check.
Distributed worker-host enumeration remains a documented collection gap, not a
completed capability. Missing monitor requires explicit URL/host or owner input.

Only section 7 Word range replaced; other body XML/ZIP resources identical to
v61. Full PDF 46 pages; Solution_Configuration.pdf is page 40 and visually checked.
All protected source/template/previous-delivery/collector hashes preserved.
Rules: docs/sas94/SOLUTION_CONFIGURATION.md.
Backups/reproducers: diagnostics/operations/sas94-solution-v62-20261113/.
Production unchanged; no Git staging/reset/commit. Current section is 7; await
user direction before section 8 Load Balancing. Five group purposes in 6.2 remain
unresolved from the previous review.

# Previous review — v61 section 6.2 Groups Created; collector 5.2.32

The user said "ok seguimos" after the extra-user audit, authorizing progression
to 6.2. Delivery: cases/sas94/LLoydsLex/reports/preproducao-v61-groups/.
Actual Pre-production DocB_SoftwareComponents_05NOV2026.xml contains 13 selected
group properties, yielding seven names. BI Web Services Users and SAS General
Servers have explicit descriptions, copied literally. Administrators, SAS System
Services, Visual Data Builder Administrators, Visual Analytics Data Administrators
and Visual Analytics Users have no supplied descriptions; Purpose remains yellow.
No IdentityGroup instances are present in the current inputs. LDAP schema fields
are not actual groups. These configured references do not prove completeness,
creation during this engagement, OS group presence or effective permissions.

The earlier mapper recognized oma.group.* but missed actual oma.identitygroup.*
and VA component group references. group_data.py now maps both formats and the
class-owned VA fields, deduplicating exact names while preserving provenance.
Missing descriptions do not erase available descriptions; conflicts stay open.
IdentityGroup.Desc is now projected for explicit purposes. Existing optional
owner group-purpose input remains available. No mandatory new question.

Collector 5.2.32 includes the matching SAS/AWK selection rules and Desc query;
scripts/sync_sas94_group_rules.py keeps generated blocks aligned. The client
remains POSIX Shell without Python. No raw Notes or password fields exported.
Package: dist/SAS94_Collector_v5.2.32.tar.gz
SHA-256: 40c3b10bfd5cda4a2d02c6aa3088c80893dc01b73ed42ffeb6d2b7bfd6296adf
19 focused tests passed in 6.76s; actual package /bin/sh restricted-PATH smoke test
and integrity/safety checks passed. Generated SAS inspected; Metadata CSV is a
simulation, not a live SAS query. Five purposes remain unresolved.

Only 6.2 Word range replaced. Other body XML/ZIP members unchanged from v60,
including the expanded 6.1 and all approved earlier sections. Full PDF 46 pages;
Groups.pdf pages 38–39. All sourced values readable; originals and previous
release hashes preserved. Group rules: docs/sas94/GROUPS_CREATED.md.
Backups/reproducers: diagnostics/operations/sas94-groups-v61-20261112/.
Production unchanged; no Git staging/reset/commit. Await user review of 6.2 before
advancing to section 7. Earlier "do not advance to 6.2" is superseded by the user's
latest progression instruction.

# Previous correction — v60 section 6.1 product accounts; collector 5.2.31

User correction: the four-account table omitted many users. Do not advance to 6.2.
Delivery: cases/sas94/LLoydsLex/reports/preproducao-v60-product-accounts/.
Actual Pre-production DocB_SoftwareComponents_05NOV2026.xml and
DocB_ServerComponents_05NOV2026.xml now provide 16 purpose/account rows and 14
unique IDs. The prior four values were correct but coverage was incomplete.
Added: sassrv, dbmsowner, SharedServices, tdadm, sassearch@saspw, vatadm, vdbadm,
sasevs@saspw, EVManager and sasevdb. Different uses of sas/dbmsowner stay separate;
identical uses merge preserving sources; sasevs remains a source-supported alias.
Web Server configuration user is not presented as an effective process owner.
ODBC corporateread is recorded separately; SAS product purpose is not established.
No invented saswebanon; source has anonymous login disabled and no supplied ID.

Shared account_rules.py drives report_metadata.py/identity_data.py and generated
SAS/AWK selectors via scripts/sync_sas94_account_rules.py. The collector now
exports selected component account properties and accepts LogicalServer
ReportProperty records. Class-owned custom account fields are supported, with
unresolved purpose/conflicts kept for review; no passwords/raw Notes exported.
The portable client remains POSIX Shell with no Python requirement.

23 focused tests passed in 7.80s. The actual collector archive was extracted and
exercised with /bin/sh and restricted no-Python PATH; integrity/safety checks
passed. This includes fixtures and simulated Metadata output, not real SAS batch
or login tests. Package: dist/SAS94_Collector_v5.2.31.tar.gz
SHA-256: a22331be8f7bbe3aada49ca1dc108f880871b0d4152664c58819c9429bab1e37

Only 6.1 Word range replaced; other body XML and ZIP resources byte-identical to
v59. Full PDF 46 pages; User_IDs.pdf page 38 shows all 16 readable rows. Unreviewed
6.2 shares that physical page. Original/source/previous-delivery hashes unchanged.
This table is not a complete Metadata Person/Login, OS or database user census.
Rules: docs/sas94/USER_IDS.md. Tests and exact provenance accompany the delivery.
Backups/reproducers: diagnostics/operations/sas94-accounts-v60-20261112/.
Production remains unchanged. No Git staging/reset/commit.

# Superseded coverage assessment — v59 section 6.1 user IDs

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v59-user-ids/.
Section 6.1 independently verified from Pre-production DOCB. Existing four rows
were correct: SAS Demo User=sasdemo; SAS Trusted User=sastrust@saspw;
SAS Administrator=sasadm@saspw; Installation UserID=sas. Selected properties:
oma.person.demo/trustusr/admin/installer.login.userid. Exact source/property
line/object/TextStore IDs and hashes saved. Installer corroborated by
install.properties os.localhost.userid line 140. No additional account inferred.

No content or code correction required. Eight cells source-verified, zero gaps
or yellow cells in 6.1. Full Word byte-identical to v58; existing verified PDF
reused for efficiency. User_IDs.pdf is page 38 of 45, which also displays the
unchanged 6.2 table; only 6.1 reviewed. Next section to review is 6.2 Groups Created.
Collector 5.2.30 already collects permitted role/userid Metadata properties;
no new prompt or release. No passwords exported, live login/account-state test
or SAS execution. Mapping/collection rules in docs/sas94/USER_IDS.md.
Backups/reproducers in diagnostics/operations/sas94-identities-v59-20261112/.
Production and all existing document content unchanged; no Git staging/reset/commit.

# Previous document — v58 Metadata libraries; collector unchanged

Advanced to chapter 5 / 5.1 only. Delivery:
cases/sas94/LLoydsLex/reports/preproducao-v58-metadata-libraries/.
All eight Pre-production libraries mapped from DocB_SASLibraries_05NOV2026.xml.
The mapper previously inspected only HostName; the three SASIOLA connections
actually provide RemoteAddress. It now supports both for SASClientConnection,
rejects conflicting addresses/invalid ports, preserves per-library relationships
and handles absent connection names without losing a valid endpoint. No double
Connection: prefix; host/port on separate lines inside the existing cell.

Environment Manager Data Mart LASR and Visual Analytics LASR use 10012; Public
LASR uses 10032, all on registered alias trnvapprd.onprem.cloud.test.group. These
are configuration observations, not live endpoint tests. Data and Data/valib
remain exact/yellow relative strings; no base inferred from IsRelative=0.
All 24 cells contain source values; two require path-base review. No invented
library/other-environment data. Original template layout/text preserved.

11 relevant tests passed in 5.89s, including remote-address/conflict/missing-name
regression and full/targeted renderer parity. Actual DOCB independently checked.
Full PDF 45 pages; Libraries.pdf page 37, text/visual checks passed. Other body
XML/ZIP resources identical to v57 (including approved 4.1.10). Source/template/
previous-delivery/collector hashes preserved. Collector 5.2.30 already queries
the required fields; no release or new prompt. Mapping/collection rules in
docs/sas94/LIBRARIES.md. Backups/reproducers in diagnostics/operations/
sas94-libraries-v58-20261112/. Production/chapter 6 onward unchanged.
No Git staging/reset/commit; await page-by-page direction for chapter 6.

# Previous document — v57 dependency confirmation; collector unchanged

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v57-dependencies-confirmed/.
Owner confirmed the six displayed Depends On lists; yellow removed. Service
names, paths, operands, row order, Run As and table geometry unchanged. All 11
rows retained. Host/service/exact-name-list confirmation is reusable without
approving future different dependencies. Source and previous review state kept;
provided status records the owner's confirmation, not a runtime test.

DOCX comparison confirms only six highlights/empty run-property containers removed.
Other body XML/ZIP resources identical to v56. 10 focused existing tests pass.
Collector remains 5.2.30; package unchanged. Production/other report sections
unchanged. Reproducers and backup: diagnostics/operations/sas94-services-v57-20261112/.
No Git staging/reset/commit. Current section remains 4.1.10.

# Previous document — v56 operands; collector 5.2.30

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v56-service-operands/.
Only 4.1.10 revised. Ordinary rows use owner-provided start, stop, status.
Deployment Agent: /app/sas/sashome/SASDeploymentAgent/9.4/agentadmin.sh with
start, stop, stat up. Previous path/reference actions preserved with explicit
supersession/previous assessment. These are provisional owner values, not new
customer file observations. Dependencies/order/layout/Run As sas unchanged.

Collector 5.2.30 includes agentadmin.sh and retains agent.sh. It prioritizes
startup/service-control reads before general configuration within current bounds.
No script execution, including status/stat up. Both path/hash evidence and selected
argument dispatch labels retained; multi-argument/delegated actions remain partial.
Report selects admin for same-installation pair; actual actions override owner
defaults. Scoped report.service_operands uses component identity to distinguish
service-specific/default records. No collector-wide assumption of supported actions.

Package: dist/SAS94_Collector_v5.2.30.tar.gz
SHA256: 01dc93cc9ba52b268d774bd5539d6f9a08d4addf6e9b148c6d49ca4cfd3a6fed
42 focused tests passed in 25.18s; extracted distributable restricted-PATH smoke
passed. No live SAS validation. Reproducers/backup: diagnostics/operations/
sas94-services-v56-20261112/. Original sources and previous reports preserved.
Full PDF 45 pages; section PDF 35–36. All text and visual checks passed; other
body XML/ZIP resources identical to v55. 86 protected hashes preserved.
Production unchanged. Current review remains 4.1.10; next requested section
can proceed when directed. No Git staging/reset/commit.

# Previous document — v55 service membership/dependency order; collector unchanged

Delivery: cases/sas94/LLoydsLex/reports/preproducao-v55-service-order/.
Only 4.1.10 changed; 11 rows. Removed owner-excluded Scheduling/Operating System
Services, Foundation/Remote Services and Deployment Tester. Original inventory
and excluded-row evidence retained. Deployment Agent remains separately listed.
All three Web instances display Metadata, WIP Data Server, JMS and Web Server,
with actual DOCB per-server JMS and component-level dependency evidence. Cache
Locator retained for WIP instance 1_1 only; direct use by each JVM not established.
Names-only cells preserve qualified assessments/source locators in sidecars.

Rows ordered using named dependencies and reference startup flow as tie-break;
no arbitrary JVM-to-JVM dependency introduced. Scoped exclusions/order and sourced
assessments are reusable. Cycles/conflicting membership/reviews flagged. JMS/Web
Server control files remain missing in current evidence; no paths invented.
Collector 5.2.29 already searches extensionless activemq/httpdctl; unchanged.

Run As sas, no yellow. Ten start/stop pairs are lab-reference child invocations,
not a full customer supported-action list. Agent operands blank. 4 source gaps,
6 blank cells, 6 visible yellow dependency cells. Approved widths unchanged.
35 focused tests passed in 17.03s. Full PDF 45 pages, Service_Created.pdf pages
35–36; visual and text checks passed. Other body XML/ZIP resources identical to
v54; 71 protected source/delivery hashes unchanged. No live service execution.
Reproducers/backups: diagnostics/operations/sas94-services-v55-20261112/.
Production and chapters after 4.1.10 untouched. Do not advance chapter 5 without
direction. No Git staging/reset/commit.

# Previous document — v54 service table readability; collector unchanged

Owner confirmed sas as Run As and requested removal of its yellow highlight,
service names only in Depends On, removal of To be confirmed and better columns.
Current delivery: cases/sas94/LLoydsLex/reports/preproducao-v54-service-layout/.

Only 4.1.10 changed. All 14 Run As values are sas, owner-confirmed and unhighlighted.
Depends On shows explicit service names one per line; qualifications are retained
in the mapping, not displayed in the table. Unspecified prerequisites and generic
WIP/service-under-test descriptions are not converted to invented service names.
Unknown cells are empty; six original evidence gaps remain in the mapping.
64 source values, 60 displayed values, ten blank cells, six yellow dependency
cells. The request to remove yellow applied to sas; dependency review status is
retained. No To be confirmed is rendered in 4.1.10; other sections are unchanged.

Approved widths: Service Type 22%, Script Location 35%, Operands 13%, Run As 8%,
Depends On 22%. Total table width remains 10,584 twips. Header text, fonts, styles,
margins and original paths preserved. Full PDF now 45 pages; section PDF 35–36
(two pages, previously three). All visible cell values checked in PDF. Original
body XML outside 4.1.10 and other ZIP members are byte-identical to v53.

Reusable implementation: scoped report.run_as_installer_confirmed=yes; separate
service_dependency_names records and display_value projection preserve original
guidance/status. Only services use blank missing display. Full report format
audit admits the exact owner-approved service widths, scoped to that table's
headers, while preserving all other formatting checks. 27 relevant tests pass,
including full/targeted rendering parity after the audit update. Collector
5.2.29 and its distributable hash are unchanged; no new SAS/service execution.

Original inputs, v53 and template hashes preserved. Initial column-layout preview
retained in diagnostics/operations/sas94-services-v54-20261112/initial-layout-review/.
Reproducers/backup/validation: diagnostics/operations/sas94-services-v54-20261112/.
Production unchanged. Do not advance to chapter 5 without user direction.
No Git staging/reset/commit or original input changes.

# Previous document — v53 service details; collector 5.2.29

Owner supplied Deployment Agent relative path SASHome/SASDeploymentAgent/9.4/agent.sh,
asked to use the installation user for Run As, and added the dependency-matrix
DOCX at cases/sas94/. Original filename contains a non-UTF-8 byte; preserved as-is.
An ASCII-named byte-identical copy and complete extracted table data are in
diagnostics/operations/sas94-services-v53-20261112/. Its SHA-256 is
86c1e168c024c0116306397dccea2c96241f4758c2d11b68dab2227a4c0bde6c.

Current report: cases/sas94/LLoydsLex/reports/preproducao-v53-service-details/.
Only 4.1.10 changed. Agent path is now /app/sas/sashome/SASDeploymentAgent/9.4/agent.sh,
from owner declaration + host-bound SASHome. The installation user sas is evidenced
by registry.xml line 7; install.properties line 140 corroborates the name. All 14
Run As cells show sas as yellow proposals, not verified effective service users.
The source DOCX explicitly provides proposed/unvalidated dependencies: ten cells
contain qualified English guidance, yellow. Functional/conditional/unspecified
distinctions retained. IRStudio, Remote Services, Cache Locator and Deployment
Agent dependencies remain missing. Scheduling Server and Agent operands also
remain missing because no customer control script has been supplied for either.
Other 12 rows retain reference start/stop. 64 populated cells, six missing,
30 yellow (24 proposals + six missing). Matrix's Remote Services M8 lifecycle
concern is recorded for review; no independent vendor validation or row removal.

New reusable service_details.py applies scoped owner path declarations, installer
proposals and dependency guidance. Exact collected service dispatch labels can
replace reference operands. Exact matching systemd User/relations take precedence.
Collector 5.2.29 reads known control scripts in service_control mode, preserving
selected environment data and exporting literal argument-case labels and selected
account declarations. Does not execute scripts/help/status. Dynamic/multiline/
heredoc/delegated logic remains explicitly partial. Target still requires no Python.

Package: dist/SAS94_Collector_v5.2.29.tar.gz
SHA-256: b3d39c74694366e8a8987d38c34d480e8025e592bb88a0f935537182e4b950fb.
83 distinct relevant tests pass across the final suite and focused catalog rerun.
Two older catalog tests still expected pre-5.2.26 startup behavior; updated to
startup mode and services output domain, then four catalog cases passed. The new
seven cases include POSIX/BusyBox, secrets, nested dispatch, account proposal,
dependency qualification, target path and no-Python collection checks. Released
package smoke/integrity test passed. No live SAS/service execution test.

Full PDF remains 46 pages; Service_Created.pdf shows 35–37. All mapped text visible,
visual review completed. Other body XML/ZIP resources identical to v52. Sources,
v52 and template hashes unchanged. Production unchanged; do not advance chapter 5.
Reproducers/backup/validation: diagnostics/operations/sas94-services-v53-20261112/.
No Git staging/reset/commit or original input changes.

# Previous document — v52 mapped startup structure; collector 5.2.28

Latest owner clarification: the supplied controller structure applies to Lloyds,
with the service list varying by environment. This is an explicit confirmation,
not a request to keep blocking on the original Lloyds controllers. Registered
report.startup_reference_confirmed with host scope and the three reference IDs.

Current report: cases/sas94/LLoydsLex/reports/preproducao-v52-startup-mapped/.
14 rows retained: 13 local service-control memberships are now operator-confirmed,
plus Deployment Agent separately. All exact Lloyds paths retained. 12 operand
cells now contain start, stop from the matching reference child invocations.
No extra laboratory service, root, account or dependency is inserted. Scheduling
Server has no matching operand reference; Run As/Depends On and Deployment Agent
details remain unresolved. 39 populated values, 31 missing/yellow (was 56 yellow).
Owner confirmation and original reference source lines/hashes accompany mapping.

Only 4.1.10 changed; original generic text/design and other body XML/resources are
byte-identical to v51. Full PDF: 46 pages; Service_Created.pdf: pages 35–37.
All mapped values visible in PDF; visual review confirms known names/paths/actions
unhighlighted. v51, original inputs and template hashes unchanged. Production
unchanged. No chapter 5 work.

Reusable implementation: app/platforms/sas94/startup_reference.py. Approved source
observations can supply operands to observed target control paths through bounded
literal matching. Reference data never creates target paths/members; standard
session launchers remain excluded. Actual target-controller memberships take
precedence. No arbitrary Shell evaluator or credential copying.

Collector 5.2.28 retains script/action references with safe technical redirects,
needed for Web instance commands. No scripts or redirects are executed. Package:
dist/SAS94_Collector_v5.2.28.tar.gz
SHA-256: 1b5151d01222210ddb18d88b64dcb4992e3b80d9b4494dea67873a3d2e225dfc.
72 tests passed; extracted package /bin/sh no-Python smoke/integrity test passed.
No live SAS/service validation. Reproducers/backups/validation:
diagnostics/operations/sas94-startup-v52-20261112/. No Git staging/reset/commit.

# Previous collector — 5.2.27; supplied laboratory startup controller analysis

The owner supplied cases/sas94/sas.servers, sas.servers.pre and sas.servers.mid
as laboratory references. All three were read and parsed; none were executed.
Full analysis, per-line extracts with actual hashes, baseline comparisons,
test/package/preservation validation and reproducers are under
diagnostics/operations/sas94-startup-lab-20261112/.

Main start sequence invokes pre, six local component branches, then mid.
The preamble calls 20 optional helpers; their executable guards are not proof
of installation. Mid has six helper groups and dynamic Web/Geode enumeration.
Remote Services/Deployment Tester helper definitions are not active calls here.
Metadata failure explicitly aborts subsequent main startup. SERVERUSER plus su
establishes controller intent, not the effective account of every child.

Collector rules for all three files already existed. Version 5.2.27 extends
selected safe statements with flags, file guards, literal conditions, log/context
paths, source references, account-switch intent and enumeration expressions.
Fixes commented braces corrupting function attribution in the real mid source.
These observations are not evaluated and do not automatically resolve complex
startup membership. All three real inputs correctly remain partial. Existing
simple direct mapping remains supported; no raw script copying or execution.

68 focused tests passed, including seven new cases. All three actual reference
extracts match on gawk POSIX and BusyBox. Restricted-PATH /bin/sh collection and
the released package smoke test pass without Python/jq/xmlstarlet in target PATH.
No live SAS/service test. Package: dist/SAS94_Collector_v5.2.27.tar.gz
SHA-256: d6934eb964f951aea62511868b8711bf9958dd35e3af16805b464bff2241ca11.

Lloyds v51 below remains the current document, unchanged. The actual Lloyds
controllers are still missing; do not replace provisional rows with laboratory
paths, services, accounts or topology. No document regenerated this turn.
No chapter 5 work, Git staging/reset/commit, or original input changes.

# Latest document — v51 owner-authorized startup reference

Latest user instruction: "assume o exemplo que te dei do meu laboratorio".
They rejected the near-empty v50 table. The new host-bound operator assumption
report.startup_candidate_review=yes is retained in Owner_Startup_Assumption.json
and collection.json. It applies to Lloyds Pre-production only; never silently
assume laboratory topology for other clients/hosts.

Current report: cases/sas94/LLoydsLex/reports/preproducao-v51-startup-reference/.
14 entries: 13 service-control candidates with exact inventoried Lloyds paths,
plus the separately registry-backed Deployment Agent (control path unresolved).
Service Type is yellow for assumed sas.servers membership. Known original paths
stay unhighlighted. Operands/Run As/Depends On remain missing. 27 populated
values, 43 missing, 56 yellow cells. Workspace/Pooled/StoredProcess/Batch/JES/
Workflow/VA scheduled launchers remain excluded absent actual startup evidence.

Provisional fallback is an explicit owner opt-in and only applies when no
startup rows exist. Actual controller rows supersede it. Default behavior for
other cases is unchanged. No laboratory pathname/account or startup order was
copied into Lloyds. The actual sas.servers remains missing.

Only 4.1.10 changed. Other body XML/resources and the corrected sasauth.conf
path remain identical to v50. Full PDF 46 pages; preview pages 35–37. Original
narrow table widths retained. All mapped text and highlight states checked.
20 focused tests passed. Inputs/template/v50 hashes unchanged. No live SAS test.
Collector remains dist/SAS94_Collector_v5.2.26.tar.gz (unchanged hash).
Reproducers/backups: diagnostics/operations/sas94-startup-v51-20261112/.
Do not advance to chapter 5 without user direction. No Git staging/reset/commit.

# Superseded v50 presentation — owner authorized provisional entries above

# Latest document — v50 startup-service scope / collector 5.2.26

Owner correction supersedes v49: 4.1.10 must list services orchestrated by the
actual sas.servers, plus Deployment Agent separately. Metadata launchers or
inventoried scripts are not membership proof. Do not reinstate the 20-row v49
candidate list. Workspace/Pooled/StoredProcess/Batch etc are not automatically
services; a customized actual controller may still explicitly invoke them.

Current report: cases/sas94/LLoydsLex/reports/preproducao-v50-startup-services/.
The supplied Lloyds inputs do not contain actual sas.servers/pre/mid contents.
One yellow row represents the unresolved startup list; Deployment Agent is named
from this host's registry, but its exact control script and other fields are
unknown. 1 known cell, 9 yellow cells. Historical observations remain in the
unchanged collection.json and v49. All body XML outside 4.1.10 and other DOCX parts
are identical to v49. Correct v48 sasauth.conf path remains intact.

An async question asks for the actual lab sas.servers path. No answer received
at completion. The pasted user content is the previous table, not script source.
Only non-Lloyds Utilities/script_templates files are available as technical
references; never transfer their paths/services/accounts/order into Lloyds.

Collector 5.2.26 has a dedicated startup parser, with prioritized controller
reads and explicit sas.servers.pre/mid rules. It exports SELECTED source
statements, definition lines, hashes and coverage, NOT complete raw scripts.
Simple direct calls in start_servers reached by the main start dispatcher can
map automatically. Indirect/conditional flow, sourced configuration, dynamic
instance enumeration, companion traversal and multiline syntax remain partial
for source review. Never claim complete SAS startup analysis from these excerpts.
Deployment Agent collection remains separate. No source script, even status,
is executed. No additional prompt, installation or Python dependency.

Application services() now uses startup_rows; ordinary systemd rows only enrich
exact same-host members. Unsupported startup coverage remains a visible gap.
Documentation: docs/sas94/SERVICE_CREATED.md. The next useful inputs are
/app/sas/config/Lev2/sas.servers and its invoked companions, plus the actual
Deployment Agent control script. Production requires its own source files.

Package: dist/SAS94_Collector_v5.2.26.tar.gz
SHA-256: 28ce01af7ccb58f6a30d9aa48df5d687d7934843b63047babcba068c53157b75.
81 focused/regression tests and 49 package tests passed. Extracted no-Python
package smoke test passed; no live SAS service test. Full PDF 45 pages; focused
Service_Created.pdf shows page 35 only. Original section-break pagination leaves
a blank page 36 in the full PDF; it was not removed by changing another section.
Inputs/v49/lab-template hashes preserved. No Git staging/reset/commit.
Reproducers/backups: diagnostics/operations/sas94-startup-v50-20261112/.
Do not advance to chapter 5 without user direction.

# Superseded v49 membership — retained for history only

# Latest document — v49 Service Created / collector 5.2.25

The user explicitly resumed ("seguimos") after the v48 path correction. Reviewed
ONLY 4.1.10. Do not advance to chapter 5 without the user's next instruction.

Current report: cases/sas94/LLoydsLex/reports/preproducao-v49-service-created/.
The corrected v48 sasauth.conf path remains /app/sas/sashome/SASFoundation/9.4/utilities/bin.
No /opt/sasinside data or non-Lloyds Utilities evidence was used.

Section 4.1.10 has 20 rows (previously 8), 40 sourced cells and 60 missing cells.
The eight DocB launchers remain; 12 missing control paths were added from the
already owner-bound Lloyds Pre-production inventory. Exact source lines/hashes
and Metadata property/object locators are in Service_Created_Mapping.json.
No supported action, account, dependency, service creation or live state is
inferred from a path. Operands, Run As and Depends On remain yellow throughout.
No native WebServer/JMS/Deployment Agent launcher was found in that path listing;
no standard path was substituted. Main missing evidence is actual control-flow
and service-account/dependency configuration, not another copy of DocB.

Reusable classification: app/platforms/sas94/service_configuration.py. It accepts
same-host observed paths, excludes backups/templates/usermods and handles arbitrary
instance names. RemainingData.services keeps systemd Requires/Wants/After labelled
separately; it previously lost Wishes/ordering when normalized depends_on existed.

Collector 5.2.25 adds explicit selected-environment/path rules for control scripts,
including extensionless activemq/httpdctl. It does NOT export full scripts or
interpret dynamic script control flow. Do not claim a new collection will always
complete the 60 missing fields. No new prompt, Python dependency or script execution.
Package: dist/SAS94_Collector_v5.2.25.tar.gz
SHA-256: c649854226fee9fee55b838f99493b259da69bac4dc799159972b3d078ffaaa5.
Extracted-package test under /bin/sh without Python/jq/xmlstarlet passed; source
paths reached the report and secrets were excluded. No live SAS service test.

Full PDF: 46 pages. Service_Created.pdf covers pages 35–37; page 35 also retains
the end of 4.1.9. Original column widths and row splitting are unchanged: the
narrow Service Type column wraps labels and a row continues onto page 37.
All mapped text was checked per PDF column and the three previews inspected.
Other body XML and DOCX parts are byte-identical to v48. Inputs/template/v48 hashes
were rechecked. Production untouched; no Git staging/reset/commit.

Reproducers/backups/test logs: diagnostics/operations/sas94-services-v49-20261112/.
Detailed field/collector limitations: docs/sas94/SERVICE_CREATED.md.
The delivery Test_Report.md records final test outcomes.

# Superseded stopped status — explicit continuation authorized v49 above

# Latest document — v48 sasauth.conf path correction; 4.1.10 STOPPED

The user stopped the proposed 4.1.10 review. That turn performed reads only;
no services changes are authorized. Latest action is ONLY correcting the wrong
/opt/sasinside directory in 4.1.9.

Current report: cases/sas94/LLoydsLex/reports/preproducao-v48-sasauth-path/.
Correct directory: /app/sas/sashome/SASFoundation/9.4/utilities/bin.
Correct file: /app/sas/sashome/SASFoundation/9.4/utilities/bin/sasauth.conf.
The Lloyds Pre-production SASHome and exact native sasauth.conf inventory entry
support it. The earlier /opt/sasinside owner binding is superseded and preserved
in Path_Correction.json plus prior versions; it is no longer an active binding.
The corrected collection and owner-path-confirmations.json drive future reports.

Validation: document.xml equals v47 with exactly ONE path string replaced;
every other DOCX part is identical. No column widths, configuration values,
other rows or other sections changed. Collector remains 5.2.24; no code changes
or new collection needed. PDF checks and source hashes are in the delivery
validation. Original input/template/prior delivery files remain unchanged.
Reproducer/backups: diagnostics/operations/sas94-path-v48-20261112/.
No Git staging/commit/reset. Do not resume 4.1.10 without the user's instruction.

# Superseded v47 delivery — use v48 corrected path above

# Latest document — v47 Custom Configuration readability / collector unchanged

Latest user request supersedes v46 presentation (2026-11-12): omit the original
Metadata comment banner from the report and widen Change Text. Active options
must keep their original quotes/spacing. Other report sections remain untouched.

Current delivery: cases/sas94/LLoydsLex/reports/preproducao-v47-custom-configuration/.
Only 4.1.9 changed. Change Text is now 40% (previously about 15%); remaining widths
are Type 12%, Directory 20%, Filename 15%, Reason 13%. Total width 10584 twips,
fonts, borders, colours and introductory text remain. The original template file
was not edited. This is an explicitly user-authorized exception to its widths.

Metadata display omits 11 leading lines (standalone comment banner + adjacent
blank lines). The four option lines remain byte-for-byte the original suffix,
including "SSL" and all certificate/objectserverparms quotes. Complete source
text remains untouched in collection.json; display_omitted_leading_lines records
the presentation-only removal. Inline comments/quoted markers are not stripped.
All prior values/path/Reason rules remain; Xmx/Xms stay yellow in original units.

Focused PDF covers pages 34–35; full PDF 45 pages. All mapped values checked in
PDF and actual Word text; other body XML/non-document.xml parts match v46.
The full-generation format auditor admits the revised grid/cell widths only
for the original five-column Custom Configuration table, retaining all other
format checks. See tests and Custom_Configuration_Validation.json in delivery.

No collector change or new collection needed: current package remains
SAS94_Collector_v5.2.24.tar.gz. Complete evidence still includes comments;
this is solely report presentation. No live SAS/PAM tests performed.
Reproducers/backups: diagnostics/operations/sas94-custom-v47-20261112/.
No changes to Production, original inputs/template or previous deliveries.
No Git staging/commit/reset. Continue only when the owner directs the next step.

# Superseded v46 presentation — apply v47 banner/width rules above

# Latest document / collector — v46 Custom Configuration / 5.2.24

Latest user corrections supersede v45 (2026-11-12):
- sasv9_local.cfg directory = this environment SASHome/SASFoundation/9.4.
- sasenv_local directory = this environment SASHome/SASFoundation/9.4/bin.
- sasauth.conf directory = /opt/sasinside/SASHome/SASFoundation/9.4/utilities/bin,
  retained literally as the user supplied it. This differs from the recorded
  /app/sas/sashome SASHome; it is an owner-confirmed path, not a remote filesystem
  observation. Do not silently normalize it. owner-path-confirmations.json binds
  these locations to host/copy path/hash, including the SASHome source evidence.
- All missing reasons default to Configuration; setenv keeps Performance.
- setenv Change Text uses original units: xmx 8192m / xms 2048m; 2048m / 2048m;
  8192m / 8192m. ALWAYS yellow for user sizing confirmation, even manual entries.
- Metadata sasv9_usermods.cfg must be the complete original text, including
  comment header, blank lines, spaces, quotes (including "SSL") and final newline.

Current delivery: cases/sas94/LLoydsLex/reports/preproducao-v46-custom-configuration/.
Only 4.1.9 changed. All other body XML and DOCX resources equal v45. Eight file
rows, all 40 values populated, only the three setenv value cells require review.
The complete Metadata text (729 bytes) is byte-identical to the source; exact
text including OOXML line breaks was also checked in the actual table cell.
Full PDF 47 pages; focused section PDF covers pages 34–37. Header/column widths
and fonts remain original; full Metadata comments make the narrow table longer.
No new 4.1.10 work is authorized or performed.

Collector 5.2.24 uses a separate sas.configuration.source_text observation for
small sasv9_usermods.cfg files. It preserves UTF-8 bytes/text, including final
newline using actual input byte count. Complete text is exported only if no
parser omissions/errors and size/secret checks pass; otherwise file status is
partial with an explicit missing-full-text record and selected fields retained.
No source or referenced private key is executed/read. Complete snapshot import
is bound to the same host/path/hash; incomplete older packages remain highlighted.
Do not recreate source syntax from normalized key/value pairs.

Fixed remaining_sections.fill_cell: prior phrase matching dropped multiline
highlights because text_of ignores w:br. Whole review cells now receive yellow
run properties directly, preserving text and styles. Verbatim source text also
bypasses template-placeholder spacing so literal braces are not altered.

Validation: 292 related regression tests passed (85.45s), plus final focused
checks recorded in the delivery Test_Report.md. The extracted 12-file collector
package ran under /bin/sh with no Python/jq/xmlstarlet in PATH; full usermods
source text survived collection, archive validation, import and report mapping.
No live SAS or PAM authentication test. Original inputs/templates/v45 unchanged.
Package: dist/SAS94_Collector_v5.2.24.tar.gz, SHA-256
18f1f5956b08f0596ab37abaff8b10f0ce45795f8b5742164600b8a3b19f019c.
Reproducers/backups/test logs: diagnostics/operations/sas94-custom-v46-20261112/.
No Git staging/commit/reset. Reporting rules: docs/sas94/CUSTOM_CONFIGURATION.md.

# Superseded v45 review — apply v46 corrections above

# Latest document / collector — v45 Custom Configuration / 5.2.23

Latest user instruction (2026-11-12) explicitly supersedes the previous pending
Type/Reason question: default Type Modification; setenv.sh reason Performance;
sasv9_local.cfg reason Configuration. setenv Change Text is ONLY xmx then xms.
Show actual sasenv_local settings, and add Metadata sasv9_usermods.cfg,
Foundation sasauth.conf and /etc/pam.d/sasauth. No progression to 4.1.10.

Current deliverables: cases/sas94/LLoydsLex/reports/preproducao-v45-custom-configuration/.
The Word preserves every other body XML node and every other DOCX member from
v44. Original table columns, widths, fonts and introductory text remain intact.
Eight file rows, 33 populated cells, seven yellow cells. Full PDF: 47 pages;
Custom_Configuration.pdf: pages 34–36, without advancing into 4.1.10.
All known mapped text was checked in the PDF; source hashes remain unchanged.

Values: SASServer1_1 xmx 8GB / xms 2GB; SASServer2_1 2GB / 2GB;
SASServer12_1 8GB / 8GB. sasv9_local: WORK /data/sas/work/Lev2,
MEMSIZE 4G, SORTSIZE 2G. sasenv_local has 11 literal OpenSSL/ODBC/Oracle
assignments, including unexpanded references and three LD_LIBRARY_PATH lines.
Metadata usermods has SSL, certificate/key paths (never key contents), and
objectserverparms (bridge port 8562, trustedPeers and hostknownby). sasauth.conf
confirms methods=pam. PAM file contains 13 source-backed rules, with bracket
controls and permitted arguments. Inactive example LDAP settings are not used
to claim active LDAP authentication.

Path evidence: Metadata usermods' own trustedPeers path + inventory line 285;
PAM path is explicitly user-provided and snapshot-bound in owner-file-binding.json.
Three paths remain unresolved: sasv9_local.cfg has Foundation root and
misc/deployment variants (inventory 112939/112933); sasauth.conf has native and
DBCS variants (112943/112931); sasenv_local is absent from the inventory.
Do not pick these from a staging filename. Reasons for Metadata usermods,
sasenv_local, sasauth.conf and PAM were not defaulted by the user and remain
unknown. No extra defaults have been invented.

New reusable report helper: app/platforms/sas94/custom_configuration.py.
RemainingData separates literal source settings and user-authorized rules;
offline path bindings require host + copy path + copy hash. The importer retains
normalized authentication/expressions without losing the old collection-file
facts contract. Compatible older partial PAM projections are superseded by
complete projections of the identical source line/snapshot.

Collector 5.2.23 exports these selected settings, handles # comments correctly
in sasauth.conf, keeps PAM bracket controls/allowlisted arguments, and applies
bounded safe CFG/CONF/XML/properties parsing to custom configuration files.
The established input structure is preserved: evidence/files.jsonl links each
host/original path to evidence/configuration/NNNNNN-basename.jsonl. Every output
now includes reports/configuration-input.txt. Never flatten packages by basename.
This is sanitized technical collection, not raw copies or secrets. Limits,
unsupported syntax and omissions remain explicit. No scripts/PAM were executed.
SAS Note KB0036255 was linked by the user; retrieval returned a JavaScript portal
without article content, so no claim of independently verifying the Note.

Package: dist/SAS94_Collector_v5.2.23.tar.gz.
Reproducers, tests, backups and draft preservation:
diagnostics/operations/sas94-custom-v45-20261112/.
Rules: docs/sas94/CUSTOM_CONFIGURATION.md. No Production/input/template changes,
Git staging, commit or reset. Tests and hashes: see the delivery validation report.

# Superseded review — v44 (latest defaults above override pending questions)

# Latest document / collector — v44 Custom Configuration / 5.2.22

Owner said to continue to 4.1.9. New Preprod Word/PDF and review:
cases/sas94/LLoydsLex/reports/preproducao-v44-custom-configuration/.
Only 4.1.9 changed. Three renamed source copies now display original setenv.sh
filenames/directories from same-snapshot CATALINA_BASE plus previously bound
original-file inventory. Added sasv9_local.cfg as a fourth current-setting
candidate. Its original directory is unresolved: inventory has both Foundation
root and misc/deployment copies; do not pick one from the staging filename.
The original text/table properties and every other body XML/DOCX part are intact.
Full PDF remains 44 pages; Custom_Configuration.pdf shows page 34.

Seven known cells, thirteen yellow cells. Type, Change Text and Reason remain
unknown for all four candidates. Current settings are ONLY in review diagnostics:
SASServer1_1 Xms2048m/Xmx8192m, SASServer2_1 Xms2048m/Xmx2048m,
SASServer12_1 Xms8192m/Xmx8192m; sasv9_local.cfg WORK=/data/sas/work/Lev2,
MEMSIZE=4G, SORTSIZE=2G. Nine values verified in original files with line/hash
provenance. No original/copy byte-equivalence or historical modification claim.

An async question asks whether those settings were engagement changes, defaults,
or still unknown, and requests the reason. NO ANSWER RECEIVED. Do not treat
elapsed time as confirmation or insert template “Modification”/“Performance”.
Future owner answers belong to this pending 4.1.9 review. 4.1.10 has not been
reviewed; it is merely visible below the focused section preview.

Reusable candidate/path resolution is in RemainingData.custom_candidates;
explicit owner change declarations still take precedence. Fixed the workstation
importer to project both sas.jvm.options and inventory.jvm_options as JVM
inventory rows (previously some packages kept them only as facts). Existing
packages can be reimported. The portable collector now reminds the operator to
declare only changes made during the engagement; no new question/dependency.
Rules: docs/sas94/CUSTOM_CONFIGURATION.md. Collector:
dist/SAS94_Collector_v5.2.22.tar.gz, SHA-256
f1970e23e98eda46df0c464ccda738850204d6ec70591f8bf9624ed4dd691c98.
Package extraction and actual no-Python Shell collection/import passed,
including a JVM value reaching the normalized inventory. No live SAS test.
Baseline: 22 passed. Final related regression: 119 passed in 68.63s.
Reproducers, validation, test logs and before-file copies:
diagnostics/operations/sas94-custom-v44-20261112/.
Production and original input/template files are unchanged; no Git commit/reset.

# Previous review — 4.1.8 Web application assignments, 2026-11-12

Owner said to continue. Reviewed 4.1.8 only; the existing v43 Word table already
equals all 15 source-backed product assignments (SASServer1: 4, SASServer2: 2,
SASServer12: 9). Word, PDF, template and input bytes were preserved. No new Word
revision or application/collector change was necessary. The current document
remains preproducao-v43-port-assignments/ with collector 5.2.21.

Review delivery: cases/sas94/LLoydsLex/reports/
preproducao-4.1.8-web-applications-review-20261112/. Web_Applications.pdf shows
pages 33–34; review Markdown/JSON retain exact assignment/name/enablement Note
properties, registry IDs/names, component edges, host ownership and source hashes.
All 15 values/associations were checked directly in the original XML/registry.
The 33 physical WAR inventory entries (20/2/11) are recorded separately: individual
WAR modules are not automatically separate product rows in the template.

One unresolved candidate is documented: biservmid / SAS Shared Services is in
the registry, and globalroot has webappsrv.biservmid.server=server1, but the
corresponding configured SoftwareComponent/owning-web-container edge is absent.
Do not promote that global default or infer ownership from similarly named WARs.
The existing collector already queries the deployment/description/ownership
relationships needed for further investigation; no extra prompt/release added.

Reusable rules: docs/sas94/WEB_APPLICATION_ASSIGNMENTS.md. Existing tests for
remaining sections, web product logs, logical labels and port assignments:
28 passed in 9.25s. No live SAS test. Reproducer and before documentation copies:
diagnostics/operations/sas94-webapps-review-20261112/. Next section is 4.1.9;
it has not been reviewed or changed in this turn.

# Latest document / collector — v43 port assignments / 5.2.21

Owner authorized recording the port rules and filling the document. Preprod v43:
cases/sas94/LLoydsLex/reports/preproducao-v43-port-assignments/.
Only 4.1.7 changed: all 19 prior rows preserved, 45 sourced rows added (64 total).
Full PDF has 44 pages; Port_Assignments.pdf previews pages 31–33. Each of the
64 port values was checked against the actual XML source and hashes; no yellow
port cells. Other body XML/DOCX parts and table properties remain unchanged.
All 4.1.6 names, paths and owner assumptions are preserved. Production remains
v39; no Preprod port data was reused for it. The source configurations do not
prove listening ports, firewall access or live service operation.

Reusable rules: app/platforms/sas94/port_rules.py and port_assignments.py,
report_metadata.py projection, RemainingData.ports. properties() accepts a
caller-specific allowlist so portbank.port1 and agentPort are not silently lost.
The catalogue generates SAS/AWK fragments using scripts/sync_sas94_port_rules.py;
regression tests check synchronization and every selected property through XML
and actual AWK. CLI remaining-sections --section ports restricts a revision.
Exact catalogue and ownership rules: docs/sas94/PORT_ASSIGNMENTS.md.

Collector dist/SAS94_Collector_v5.2.21.tar.gz SHA-256:
6bd5a7a060a131fabf2a40850b4160e56825d21044ac4f9d1d27fb0cdf094761.
Package extraction, member equality, no-Python Shell run and result manifest
passed. Metadata compilation/authentication still needs real SAS validation.
Baseline focused tests: 41 passed; final related regression: 184 passed.
Internal source reprojection, generation, render/source checks, package checks
and before-file copies: diagnostics/operations/sas94-ports-v43-20261112/.
Port_Assignments_Mapping.json/.md and Validation.json accompany the Word.
collection.json uses compact JSON to remain within the existing 16 MiB reader
limit; no content was removed and the public loader validates it. A failed TOC
audit output is retained internally; it is not the final delivery. No Git reset,
staging or commit was performed.

# Previous review — 4.1.7 missing port sources, 2026-11-12

Read-only review requested against the original template. Preprod v42 has 19
port rows; actual Preprod DocB Notes provide 18 additional mapping groups.
Review, exact XML locators/property lines and source hashes are under
cases/sas94/LLoydsLex/reports/preproducao-4.1.7-port-review-20261112/.
Internal reproducer: diagnostics/operations/sas94-port-review-20261112/audit.py.
Delivery checksums passed; template, current Word and source files unchanged.

RemainingData.ports currently maps connection objects and enabled Web instance
ports, omitting other component Note properties. Several are also outside the
report Metadata projection. A future correction must update both, preserve
host ownership and enablement, distinguish published ports/internal connectors/
external dependencies, and never import example template port values. These
are recorded configuration values, not verified live listeners. No application,
collector or Word change in this review. Latest documents/releases below remain
current; no Preprod port data transferred to Production.

# Latest document — v42 logical application names

Owner requests logical names, removes `(SASServer...)` from display, and permits
name inference. Preprod v42 is in cases/sas94/LLoydsLex/reports/
preproducao-v42-logical-application-names/. Changed only 33 first-column names;
all 61 rows, paths, 14 owner-assumed paths and other document sections preserved.
Examples: SAS Studio, SAS Content Server, SAS Logon Manager. Runtime identifiers
remain in mapping, never used to invent log filenames or installation evidence.

Reusable assets/web-application-names.json maps known WARs to logical labels and
Metadata property stems. LogData prefers host-bound legal.name values. Actual
labels: 18 recorded legal names via catalogue association, 11 inferred labels
with recorded context roots, 4 catalogue-only inferred labels. All name
associations are explicitly distinguished from confirmed deployment facts.
Logical_Application_Name_Changes.json and Logical_Application_Names.md retain
source locators and hashes. Unknown WARs have readable, explicitly inferred
labels. 31 focused tests passed, including source priority and host separation.
Collector remains 5.2.20 because it already retains these Metadata properties.
Production remains v39; no Preprod data reused. Internal generation/render:
diagnostics/operations/sas94-log-logical-names-v42-20261111/.

# Previous document and collector — v41 / 5.2.20

Owner explicitly asked to add the missing per-SASServer application rows and
include the outstanding logging source files in the collector. They also said
"para ja assumimos que esta certo" for the existing 14 provisional paths.
New Preprod delivery: cases/sas94/LLoydsLex/reports/
preproducao-v41-all-web-applications/. Customer-named Word no longer carries
the Utilities Review suffix. 28 original rows/texts remain; 33 WAR rows were
inserted under their full instance (20/2/11). Exact inventory WAR names are used,
not guessed product names or log filenames. Each directory comes from its own
setenv. Other body XML, styles, margins and DOCX parts are unchanged.

14 paths have yellow removed on explicit owner assumption; status is provided/
manual, verification_status=owner_assumption_pending_collection. Acceptance is
recorded separately in Owner_Log_Path_Assumptions.json and never exported as
independent evidence or a default for other customers. Production remains v39;
no Preprod inventory is reused for it.

Collector 5.2.20 adds explicit Scheduling, Remote Services and WIP Data Server
source rules; other requested logging sources already had rules. It exports
per-WAR and log-directory facts separately from bounded component arrays,
including custom instances. Source technical extracts are filtered JSONL under
evidence/configuration; no raw source execution or unrestricted secret-bearing
copies. Dynamic Shell remains partial. Journal contents are inventoried only.
118 focused tests passed in 20.62s, including actual Shell without Python and
realistic fixtures. No real SAS test. Reproducer, package and PDF validation:
diagnostics/operations/sas94-log-coverage-v41-20261111/.

# Previous document — Pre-production inventory log review v40

User asked to fill and deliver the document using the evidence already present,
without requesting a blanket set of logging configuration. New delivery:
cases/sas94/LLoydsLex/reports/preproducao-v40-inventory-log-mapping/.
Only 4.1.6 changed: missing Apache directory filled from inventory line 112802;
ten existing provisional paths have confirmed directory prefixes dehighlighted.
Their filename/pattern-to-directory associations remain yellow and provisional.
Three Remote Services paths and the Metadata journal path remain fully yellow.
There are 28 rows, 14 provisional associations and zero blank destinations.
This is not 100% log-file validation. Other sections and DOCX parts are unchanged.

Reusable log_locations.py now projects explicitly host-bound path inventories
and fills missing Apache directories from exact listed paths. Separate output
records all 33 WAR directories (20/2/11 per instance) with source lines/hashes;
no fuzzy WAR-to-product or XML-to-log ownership inference was added. Current
product mapping remains registry + DocB + setenv. Inventory is Preprod-only;
Production remains v39. No /opt/sasinside data used. Original template preserved.
35 focused tests passed. Internal reproducer and validation:
diagnostics/operations/sas94-inventory-log-review-v40-20261111/.
Portable collector remains 5.2.19; no client script change in this revision.

# Latest collector — individual Web log inventory, 5.2.19

Collector now records local com.sas.log.config.url values, supports selected
Log4j 1/2 file destinations and rotation patterns, and inventories Web/Logs files
including custom instance names, old/oversized logs and rotated/compressed names.
Raw log lines and compressed contents are not exported. Default content limits
remain 7 days, 2 MiB per log and 16 MiB total. XML variables are never expanded;
configured paths do not prove file existence. External logging roots still need
operator selection. No scripts, DTDs or external entities are executed/loaded.

Source answer: all six Lloyds Collect_Info/{Preprod,Prod}/setenv*.sh line 16
declare com.sas.log.config.url with their own Lev2/Lev1 Web/Common/LogConfig.
cases/sas94/inventario_sas.txt lines 475-507 supply logging XML filenames.
Those actual Lloyds XML contents are still missing. No new report generation;
v39 remains the latest document review and reports stay under cases, not diagnostics.

Validation: 127 focused tests passed in 20.49s. Extracted 5.2.19 package passed
actual /bin/sh execution with Python absent from PATH, fixture XML extraction,
archive import integrity and all 12 member hashes matching repository files.
No real SAS/JVM or customer-server execution. Internal results/reproducer:
diagnostics/operations/sas94-log-file-collection-20261111/.
Package: dist/SAS94_Collector_v5.2.19.tar.gz; SHA-256:
1c814dfa62ded96f1405373acc55196de5894ae273853cc63c64fc4d6885d0ee.

# Latest document review — Web log directories per application, v39

Owner clarified that Web/Logs/SASServer* must appear on the individual product
rows, not only the generic Web Application Server rows. Implemented reusable
LogData.web_product_logs using RemainingData.webapps (installed registry IDs,
DocB DependsOnComponents/assignment/enabled names) joined to same-host local
CATALINA_BASE and the explicit setenv log property. No invented log filenames.
Supports all local standard replicas and exact custom names; excludes disabled,
uninstalled, unmatched and remote applications. Existing product destinations win.

Deliveries: cases/sas94/LLoydsLex/reports/preproducao-v39-application-log-directories
and producao-v39-application-log-directories. Changed six product path cells:
Backup/Recovery, HTML Themes, Web Themes -> SASServer1_1; Environment Manager and
Studio -> SASServer2_1; Visual Analytics Services -> SASServer12_1. Lev2/Lev1
paths each come from their own evidence. Original 28 rows, labels, table design,
all other cells and body sections retained. Fourteen Utilities proposals remain
yellow; only the separate Apache SAS Web Server Configuration remains missing.

Tests: 43 passed, including realistic synthetic Metadata/registry joins, source
provenance, replicas, exact custom names, remote host separation and disabled/
missing assignments. Diagnostics/reproducers: sas94-web-product-logs-v39-20261111.
At the v39 document review, collector 5.2.18 already collected the required
directory and assignment fields; individual log collection was extended above.
No live SAS or per-application appender execution was tested. User-facing Word,
full PDF, Log_Locations.pdf and Application_Log_Mapping.md are in reports only.

# Previous correction — actual Lloyds Web application log paths, v38

Delivery location correction: the owner rejected links to reports in diagnostics.
Extracted review pages now reside beside the full Word/PDF in each v38 reports
directory: LLoyds-Pre-production-v38-page-30.pdf and
LLoyds-Production-v38-page-29.pdf. Their former diagnostics copies were moved;
delivery manifests were updated and verified. Always link review deliverables
under cases/sas94/LLoydsLex/reports, keeping diagnostics for internal checks.

Owner requested correcting the missing Web/Logs/SASServer* mapping and delivering
the documents. The six Lloyds setenv files explicitly define
-Dconfig.lev.web.appserver.logs.dir on line 16: Preprod Lev2 and Prod Lev1, each
with instances 1_1, 2_1 and 12_1. These are confirmed configuration values,
not Utilities adaptations or verified live filesystem observations.

Offline parsing and collector 5.2.18 now retain that property. LogData joins it
to CATALINA_BASE within the same host/file snapshot and uses it for the instance
row, retaining container-log inventory separately. Tests cover custom names,
host isolation, conflicts, unsafe paths and real /bin/sh collection without
Python. Initial targeted run: 77 passed. Additional regression and extracted
package tests/results: diagnostics/operations/sas94-web-logs-v38-20261111/.
Additional regression: 57 passed (134 total across the two selected runs).
Extracted 5.2.18 archive passed actual /bin/sh collection without Python, including
the new log-path field and archive integrity. Both PDFs were rendered and viewed;
all six corrected paths are visible, and source/document manifest hashes match.

Latest review copies: cases/sas94/LLoydsLex/reports/
preproducao-v38-web-application-logs and producao-v38-web-application-logs.
Word files retain the Utilities Review suffix because the 14 earlier provisional
paths remain yellow. Exactly three Web path cells changed from v37 and are no
longer yellow. Other cells, body outside the table, table formatting and all
other ZIP members are unchanged. Focused preview: Log_Locations.pdf. Sources:
Web_Application_Log_Mapping.md and Web_Application_Log_Changes.json. Updated
collection.json contains Lloyds evidence only; display proposals stay separate.
No changes to original sources/templates and no live SAS execution.

# Previous owner request — provisional Utilities paths, v37

Owner explicitly authorizes borrowing the non-Lloyds Utilities paths for visual
review after adapting to Lloyds. This supersedes the prohibition only for these
separate provisional copies; it does not confirm installation evidence. Scope
applied: 4.1.6 log locations. Deliveries under cases/sas94/LLoydsLex/reports:
preproducao-v37-utilities-preview and producao-v37-utilities-preview. Customer
named Word/PDF have an explicit "Utilities Review" filename suffix; focused
preview is Log_Locations_Utilities_Review.pdf.

Fourteen path cells per environment are now absolute proposals, all yellow.
Three adapt explicit reference roots; eleven combine recorded directory names
with a proposed component/Web log base. Lloyds filenames/aliases are retained.
No raw reference properties or mixed collection bundle is added. Existing
absolute values and 7/10 missing product/instance rows remain unchanged. Original
table formatting, labels, other rows, body outside the table and all other ZIP
members are preserved. Sources, substitutions and assumptions are recorded in
Utilities_Review_Changes.json and Utilities_Review_Mapping.md in each delivery.
Reproducer/validation: diagnostics/operations/sas94-utilities-preview-v37-20261111.

v36 remains the evidence-backed baseline. No application or collector code was
changed for this explicitly requested visual preview. Do not promote provisional
paths to confirmed facts or apply this cross-customer exception automatically.

# Previous delivery — complete v36 drafts, 11 November 2026

Both Lloyds drafts now cover 4.1.7 through section 11/SAS Training. Deliveries:
`cases/sas94/LLoydsLex/reports/preproducao-v36-remaining-sections/` and
`cases/sas94/LLoydsLex/reports/producao-v36-remaining-sections/`. Each contains
customer-named Word/PDF, focused preview, per-cell mappings/gaps, collection,
review index, collection guidance, validation and final manifest/SHA256SUMS.
Next joint review starts at 4.1.7; completion of the drafts is not owner approval.

The original template and earlier body XML before 4.1.7 remain unchanged.
All other DOCX members match v35. Final validation checks 555/552 source
references and nine actual source files per environment. Full suite:
824 passed, 18 skipped, 1 deselected, two dependency warnings (411.94 seconds).
Final focused suite: 21 passed. Test logs and delivery validators are in
`diagnostics/operations/sas94-remaining-sections-20261111/`.

54 new-section cells per environment remain yellow/review-required. PDFs have
42/41 pages. Recorded presentation issues: Preprod page 33 is blank except
footer; Prod table headers at bottoms of pages 30/31 continue on next pages;
preserved TOC fields need review/refresh. Do not claim perfect pagination or
complete operational coverage. See docs/sas94/REMAINING_SECTIONS_VALIDATION.md.

Collector 5.2.17 is in `dist/SAS94_Collector_v5.2.17.tar.gz` with SHA-256 sidecar.
The extracted package passed /bin/sh collection without Python and archive
import/integrity checks. Metadata query tests are simulated; no real SAS engine
or customer server was available. New optional owner declarations occur only
before collection starts. No raw Notes, passwords or arbitrary command operands
are exported. Shared report modules: report_metadata.py, remaining_data.py,
remaining_sections.py; CLI: `sas94 remaining-sections`.

The non-Lloyds Utilities reference was structurally reviewed (147 files).
It informs collection rules only; no values entered Lloyds reports. Detailed
keys and source lines: docs/sas94/UTILITIES_REFERENCE_REVIEW.md. Report rules and
collection requirements: docs/sas94/REMAINING_SECTIONS.md.

Earlier handover entries below are historical and are superseded by this entry.

# Historical authorization — finish remaining report sections for later review

Owner now authorizes continuing after the Utilities audit through the end of
both Lloyds reports, then reviewing each page together. Earlier stop-before-4.1.7
instructions are superseded. Preserve original static template text/styles,
English output, source provenance and yellow unresolved fields. Never copy data
from the new non-Lloyds cases/sas94/Utilities reference into Lloyds.

Utilities review: docs/sas94/UTILITIES_REFERENCE_REVIEW.md, diagnostics/operations/
sas94-utilities-reference-20261111/. 147 files; 75 properties; 47 unique log keys.
Collector 5.2.16 adds AutoLoad logfile, web enabled flags/names/assignments.
49 tests pass; twelve actual source files parsed before/after. Global/default
snapshots include fifteen web definitions but only five true flags, plus SASApp
and SASAppFM context variants. Do not treat global properties as installed products.

Remaining starting point: v35 reports, section4.1.7, then4.1.8, custom config,
services, libraries, identities/groups, VA, load balancing, URLs, backup and
support/training. They still contain generic rewritten prose/Portuguese gaps;
restore exact original standard prose and mapped English cells from evidence.

# Latest review — 4.1.6 log locations v35, 11 November 2026

Deliveries: preproducao-v35-log-locations and producao-v35-log-locations under
cases/sas94/LLoydsLex/reports. Only 4.1.6 changed; unrelated Word body XML and ZIP
members are preserved from v34. Source: each environment's DocB SoftwareComponents;
Preprod additionally uses the owner-bound inventory for three web-instance log
folders. No new Production paths are inferred from the old 4.1.4 confirmation.

Both tables have 28 rows: Preprod 7 absolute, 14 relative, 7 missing; Prod 4
absolute, 14 relative, 10 missing. Relative names are exact but yellow for an
unknown base directory. See docs/sas94/LOG_LOCATIONS.md and the per-delivery
Log_Locations_Mapping.json for evidence/gaps. No fabricated template filenames.

New shared full/targeted log_locations.py and sas94 log-locations CLI. Collector
5.2.15 adds bounded selected Metadata log properties, Batch LogDir, local log
options and support for SAS logging namespace XML. Shell tests run without
Python; Metadata execution is simulated, not production-validated.
Stop before 4.1.7. Earlier entries below are historical.

# Current review — 4.1.4 path confirmation v34, 11 November 2026

Owner confirmed inventario_sas.txt is Lloyds Pre-production and Production has
the corresponding Lev1 paths. Applied that evidence using existing normalized
records and revise_configuration; no application/collector code was changed.
Latest deliveries: preproducao-v34-confirmed-configuration and
producao-v34-confirmed-configuration. All 33 path fields have accepted evidence
and no yellow. Preprod: 32 confirmed + 1 provided; Prod: 3 confirmed + 30 provided.
The 29 newly accepted Production paths are owner assertions, not live observations.

Exact scope/statement: cases/sas94/LLoydsLex/path-confirmation-20261111.json.
All other sections including 4.1.5 are preserved. 100% applies only to these
33 path fields, not complete installation validation. Two Metadata definitions
remain unassigned in diagnostic object-to-host mappings; that partial status
was preserved. See docs/sas94/KEY_CONFIGURATION.md and diagnostics/operations/
sas94-path-confirmation-v34-20261111/. Collector remains 5.2.14.

# Current review — authorized Metadata backup row, 11 November 2026

Owner explicitly requested adding /app/sas/backup/metadata/Lev2 to 4.1.5.
Reusable mapping reads iomsrv.metadatasrv.backup.dir from typed Metadata
LogicalServer Notes, not a hard-coded path. Both Lloyds XMLs confirmed their
own paths: Pre-production Lev2 and Production Lev1, property line 20 at
LogicalServer[1]/Notes/TextStore[2]/@StoredText. Latest deliveries are
preproducao-v33-metadata-backup and producao-v33-metadata-backup (eight rows).
The previous seven rows and other sections are preserved. Original template
unchanged; extra row explicitly authorized. Collector 5.2.14 includes the narrow
LogicalServer Note projection; live SAS query validation remains outstanding.
Diagnostics: diagnostics/operations/sas94-metadata-backup-v33-20261111/.
Source explorer docb-preprod-structured-review-20261111 reflects v32 and was
not overwritten. Do not advance to 4.1.6 before owner review.

# Current review — 4.1.5 SAS Product Repositories, 11 November 2026

User requested 4.1.5 only. Lloyds v32 deliveries add seven explicit repository
paths per environment from that environment's DocB_SoftwareComponents XML.
Original prose/table retained; all other body XML and ZIP members are checked
byte-identical to v31. Sections 4.1.4 and 4.1.6 were not changed. See
`docs/sas94/PRODUCT_REPOSITORIES.md` and each v32 source mapping.

New reusable product_repositories.py, original-template catalogue, full generator
integration and targeted CLI command. Selected Notes projection preserves raw
hash/coordinates and host ownership; no template data or raw Notes exported.
Collector 5.2.13 adds bounded read-only selected Notes queries, not a new prompt
or Python dependency. Actual local Shell collection and simulated query import
are tested; the SAS Note query has NOT run on a real SAS engine here.

Evidence/tests: diagnostics/operations/sas94-product-repositories-v32-20261111/.
Next review is 4.1.6, only after user validation. Pending earlier question:
standalone inventario_sas.txt remains unbound until owner confirms environment.

# Current confirmation — automatic collector/report path, 11 November 2026

Owner requires the collector to discover the actual paths and Web instance
count, collect the required technical information and feed the report without
per-file manual assembly. Recorded that contract in REPORT_RULES.md and
KEY_CONFIGURATION.md. Existing collector 5.2.12 already implements discovery,
readability checks, safe content extraction, path/hash inventory and packaging.
No runtime change or new collector release was necessary for this verification.

Added tests/test_sas94_collector_report_paths.py. Two cases execute the actual
/bin/sh collector with no Python in its PATH on a synthetic SAS configuration:
13_1, 14_1 and PaymentsWeb, despite an initial Metadata-only role hint. Verified
actual hashes and technical extracts, archive import, six report paths,
missing-setenv fallback, secret omission and no source script execution or
mutation. 2 tests passed in 8.04s. Evidence:
diagnostics/operations/sas94-collector-report-paths-20261111/tests-initial.txt.
These are fixture integration tests with local Linux probes, not live SAS or
Metadata validation. Current reports remain Lloyds v31, unchanged. In a
Multi-Machine deployment all relevant host packages are needed for environment
coverage; do not equate local discovery with complete remote inventory.

# Current check — variable Web instances, 11 November 2026

User asked where 4.1.4 values came from and whether other environments can have
more/fewer Web instances (13, 14, etc.). Verified dynamic discovery and mapping:
no numeric instance list is hard-coded in the collector or resolver. Added nine
synthetic regression cases for one/five instances, 13/14, replicas, high numbers,
custom names, renamed input copies and AWK discovery feeding the report.
Fixed labels losing a replica suffix: 13_1 and 13_2 now stay distinct when both
exist, and lone non-default replicas retain their suffix. 59 targeted tests
passed in 7.98s. Both Lloyds v31 33-row mappings are unchanged; no new report was
needed. Documents/collector package remain v31 / 5.2.12. Evidence is under
diagnostics/operations/sas94-dynamic-web-instances-20261111/.

Source explanation: Web instances from each setenv CATALINA_BASE (line 8), conf
references from CLASSPATH (line 18); Compute roots from typed DocB Command/
CmdLine associations; Metadata context from host-bound sasv9_usermods settings;
Foundation path from the owner's earlier answer. Standard relative filenames
come from the template specification; derived paths remain yellow. Original
Word customer values are never evidence. The additional path inventory's
Pre-production binding remains awaiting owner confirmation; do not silently
confirm it. Scope is still 4.1.4, with no move to the next section.

# Current delivery — 4.1.4 mapping v31, 11 November 2026

User accepted combined tier specifications but rejected a section full of
To be confirmed. The previous resolver was too strict about copied source
filenames. Now it maps explicit configuration references and shows standard
paths derived from evidenced roots in yellow, with inferred status. This does
not certify filesystem existence. Only 4.1.4 is changed.

Deliveries: cases/sas94/LLoydsLex/reports/preproducao-v31-configuration-mapping/
and producao-v31-configuration-mapping/. Each contains customer-named Word/PDF,
Key_Configuration_Files.pdf and English Key_Configuration_Mapping.md/json.
33 paths per environment: 1 owner-confirmed, 3 explicit Web conf references,
29 inferred/yellow. No To be confirmed remains within 4.1.4. Verification is
still partial; do not describe all paths as confirmed or claim live SAS tests.

Sources: setenv CATALINA_BASE/CLASSPATH; DocB typed component startup directories;
host-bound Metadata cfg classfactory/hostknownby/trustsaspeer; existing registry
and owner's Foundation path confirmation. The configured Metadata alias can
associate the Pre-production DocB only within complete Single Machine scope;
that shortcut is disabled for Multi-Machine. No arbitrary secret properties are
exported, and no supplied code is executed. Unknown roots remain unresolved.

84 targeted tests passed in 31.68s. Actual document/PDF row/highlight and
preservation checks accompany each delivery. Evidence and pre-change copies:
diagnostics/operations/sas94-key-configuration-v31-20261111/. Collector remains
5.2.12: existing discovery/inventory already records the required original
paths. Source-controlled template, all other Word sections and prior deliveries
are preserved. No Git staging/reset/commit. Await owner's 4.1.4 review; do not
advance to 4.1.5. See docs/sas94/KEY_CONFIGURATION.md and REPORT_RULES.md.

# Current delivery — section 4.1.4 v30, 11 November 2026

User asked to show the document after authorizing automatic Single/Multi-Machine
selection of the applicable original configuration specifications. Implemented
`key_configuration.py`, the 37-entry original-template specification catalogue,
Metadata component projection, full generator integration and targeted CLI.
Original prose/labels/table styling only. No invented paths or new report prose.

Deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v30-key-configuration/`
and `producao-v30-key-configuration/`. Open customer-named Word/PDF or focused
`Key_Configuration_Files.pdf`. They replace v29 for the current review, preserving
all other Word body XML and every other ZIP member. Pagination may shift.

Each environment has four groups, 33 entries: one owner-confirmed Foundation
configuration path and 32 missing original file/folder paths marked yellow.
Expected core tiers are based on the owner's scoped instruction; Single Machine
alone does not establish all roles. Save that distinction for other customers.
The pre-production Metadata alias association is unconfirmed and was not used
to assign its objects to the observed host. Unassigned/unknown components remain
in diagnostics. This is partial evidence coverage, not completed SAS validation.

70 relevant tests passed in 42.40s. Read Key_Configuration_Review.json,
Key_Configuration_Mapping.json/md and PDF_Validation.json in each delivery.
Execution evidence: diagnostics/operations/sas94-key-configuration-v30-20261111/.
The original template and collector 5.2.12 remain unchanged. No live SAS/customer
server tests. No staging, commits, resets or deletion of earlier deliveries.
Reusable rules: docs/sas94/KEY_CONFIGURATION.md and REPORT_RULES.md.
Do not advance to 4.1.5 without the owner's next page-review instruction.

# Previous correction — literal template, section 4.1.2 v29, 11 November 2026

The owner explicitly rejected invented/reworded text and added elements. Follow
the original template literally unless the owner expressly instructs otherwise.
Correct source values alone do not authorize extra report paragraphs. Do not
paraphrase static prose or mix elements from separate template examples.

4.1.2 had an abbreviated introduction and three blue root-path paragraphs
transplanted from the separate no-registry example (original body 389–391).
Restored original paragraph 341 verbatim; removed those three additions from
both targeted and full generation; sorted the existing 184 registry product/path
rows as the original paragraph specifies. All values and all other Word body XML
and ZIP members are preserved. Formatting was checked against the actual
original template paragraph/table, not only against the previous report.

New deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v29-template/` and
`producao-v29-template/`, with full customer-named DOCX/PDF and
`Sections_4.1.2-4.1.3.pdf` for continuous review. Read `Product_Folders_Review.json`,
`Product_Folders_Mapping.json`, `Template_Validation.json` and `PDF_Validation.json`.
v28 and its continuity extracts remain historical and contain the rejected prose.

Code: `product_folders.py`, `assets/product-folders-standard.json`, `report.py`
and the `sas94 product-folders` CLI. Rules: `docs/sas94/PRODUCT_FOLDERS.md` and
the mandatory instruction at the top of `docs/sas94/REPORT_RULES.md`.
46 relevant tests passed in 22.81 seconds. Actual registry/Word comparison retained
all 184 pairs for each environment. No collector change or customer-server
execution was needed. Evidence: `diagnostics/operations/sas94-template-v29-20261111/`.
Only 4.1.2 was corrected; do not claim the unreviewed remainder matches the
original in full, and do not advance to 4.1.4 until instructed.

# Previous review — continuity of sections 4.1.2–4.1.3, 11 November 2026

The owner accepted the hotfix presentation but had not seen 4.1.2 in full: the
previous `Hotfixes.pdf` excerpt contained only pages 25–26. The complete v28
reports already contain all 184 product/folder pairs on pages 17–24, followed by
4.1.3 on pages 25–26. Each pair was independently checked against its environment's
registry XML, with exact field locators retained. No Word/PDF report was changed.

Continuous 10-page excerpts and validation are now in
`cases/sas94/LLoydsLex/reports/revisao-v28-4.1.2-4.1.3/`:
`Pre-production_Sections_4.1.2-4.1.3.pdf` and
`Production_Sections_4.1.2-4.1.3.pdf`. They also include the final installation
root/configuration paragraphs. The first page includes the end of 4.1.1 because
it shares physical page 17 with 4.1.2. Review of the full 4.1.2 presentation is
still with the owner; previous confirmation concerned the product/path mapping.

# Previous review — SAS 9.4 Hotfixes v28, 11 November 2026

The owner said to continue after confirming 4.1.2 Product Bundle installation
folders (184 sourced product/location rows per environment). Reviewed only
**4.1.3 SAS Product Hot Fixes installed**. Do not advance to 4.1.4 without the
next page-review instruction. See `docs/sas94/HOTFIXES.md`.

Current Lloyds deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v28-hotfixes/`
and `producao-v28-hotfixes/`, with the existing full customer-named DOCX/PDF,
`Hotfixes.pdf` (physical pages 25–26), English source mappings and validation.
Each independent registry yields 86 hotfix IDs for 58 products. Grouped and
alphabetically sorted; original paragraphs restored exactly. Only Word body
children 355, 356 and 358 changed from v27; all other body XML and ZIP members
are byte-identical. Four PDF pages visually checked; all IDs/names verified.

Reusable `app/platforms/sas94/hotfixes.py`, `sas94 hotfixes` CLI and full generation
share rules. Parent product provenance is explicit in the XML parser. Existing
Shell projections are joined by their own package/file snapshot because each
projected record has a separate source ID. No collector executable change:
version 5.2.12 already collects the inputs. No remote SAS execution was done.
Registry entries cannot prove engagement timing or operational validation.

106 relevant tests passed in 26.16 seconds. Evidence and pre-edit code copies:
`diagnostics/operations/sas94-hotfixes-v28-20261111/`. Prior reports, inputs and
original templates preserved. Existing dirty Git state remains unstaged.

# Previous correction — SAS 9.4 General Summary v27, 11 November 2026

The owner confirmed the three yellow Lloyds SASHome-derived paths. They remain
unchanged and are now unhighlighted, recorded as host-specific operator evidence
in each collection. Confirmation files are
`cases/sas94/LLoydsLex/report-summary-paths-confirmed-{preproducao,producao}-20261111.json`.
Future regenerations retain these confirmations without requiring an answers flag.

The web authentication provider defaults to **SAS Authentication**, yellow until
reviewed. The old Production responsefile setting remains a separate SAS BI Web
Services observation, not validation of the new default. Full and targeted
generation share this rule. Current deliveries are `preproducao-v27-general-summary`
and `producao-v27-general-summary` under the existing reports directory.
16 focused tests passed; no collector or server changes were necessary.

# Previous correction — SAS 9.4 General Summary v26, 11 November 2026

The owner requested CPU Model name in Processor Speed, only `8 cores` / `32
cores` in CPU Count, and observed Hypervisor vendor (`VMware`) for the virtual
machine model field. Implemented with source lines from each unchanged cpu.txt.
Disk Storage now includes every row and all six columns of disk.txt: 35 rows in
Pre-production and 34 in Production; each was verified in both Word and PDF.

The owner also requested conventional paths from the known SASHome. The report
now shows `InstallMisc/HotFixes`, `SASFoundation/9.4/sas`, and
`SASFoundation/9.4/sasv9.cfg` below that root, yellow and explicitly inferred
until verified. Custom verified selections take precedence. Foundation config
is not guaranteed to be the active server/NLS/batch config.

Current deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v26-general-summary/`
and `producao-v26-general-summary/`. Review `General_Summary.pdf`, pages 15–17.
Only body table 346 changed from v25; all other Word content is byte-identical.
The complete disk list adds one page. Source mappings and validation are adjacent.

Collector 5.2.12 adds optional bounded lscpu, df usage percentage and Foundation
configuration-path checks, without additional questions or required Python.
Package: `dist/SAS94_Collector_v5.2.12.tar.gz`. Tests: 66 passed in 31.87 seconds;
no customer-server/SAS execution performed. Evidence:
`diagnostics/operations/sas94-summary-v26-20261111/`. General Summary rules are in
`docs/sas94/GENERAL_SUMMARY.md`. Product Bundle installation folders remain the
next unreviewed section. Earlier states below are historical.

# Previous review — SAS 9.4 General Summary v25, 11 November 2026

The next-page request is implemented for section **4.1.1 General Summary**.
Read `docs/sas94/GENERAL_SUMMARY.md` and `docs/sas94/REPORT_RULES.md` for the
reusable source rules. New deliveries are under
`cases/sas94/LLoydsLex/reports/preproducao-v25-general-summary/` and
`producao-v25-general-summary/`; each contains the full customer-named DOCX,
`General_Summary.pdf` (physical pages 15–16), field mappings and validation.
Only this summary's five body elements changed; prior pages/product lists and
later sections are preserved. The next section to review is **SAS Product Bundle
installation folders**; it has not been advanced in this revision.

Registry order identity joins matching order.xml support site, description and
media revision. Linux captures alone supply hardware. Missing DMI model, hotfix
directory, verified executable and primary batch configuration stay yellow in
both reports; Pre-production also lacks CPU frequency and web authentication.
Production authentication is explicitly scoped to SAS BI Web Services. Its
machine hostname is `appluva860`, retaining the owner's existing alias evidence.
No new customer-server observations were made.

Collector **5.2.11** adds selected batch-config and hotfix-directory accessibility
facts, without new prompts or Python. Executable availability is retained with
batch execution skipped. Package: `dist/SAS94_Collector_v5.2.11.tar.gz`.
103 relevant tests passed across the final suite and a corrected stale-dialogue
test rerun. Audit evidence: `diagnostics/operations/sas94-general-summary-20261111/`.
The following earlier handovers remain historical records.

# Handover — SAS 9.4 v5.2: actual technical content delivery

Updated 2026-11-04. The customer test revealed that the collector rejected a potentially linked SAS launcher and that several previously listed configuration sources only had name/size inventory. The user explicitly rejected this incomplete delivery. The unreleased executable-only 5.1.1 stage (511 passed / 18 skipped) was expanded to v5.2.0.

Current code adds isolated launcher symlink support, static environment/JVM/Java wrapper parsing, install.properties selection, 202 catalogue rules, per-source sanitized JSONL extracts, reports/collected-files.txt, and strict import verification of extracts without duplicate facts. These are selected technical fields, NOT original unredacted files; unknown/dynamic expressions remain partial.20 catalogue rules deliberately retain inventory for secrets, repository payloads, binaries/libs and SysV scripts. No installation scripts are sourced/executed by parsing.

Final validation: 578 passed, 18 skipped, 2 existing warnings (293.94s), including browser. 96 source/test hashes stable. The extracted distribution also receives dedicated execution checks; see distribution-validation.json.

Current generic delivery: `cases/sas94/coletor-sas94-v5.2/SAS94_Collector_v5.2.tar` (also gzip). Full validation and limits: [COLLECTION_CONTENT_VALIDATION.md](docs/sas94/COLLECTION_CONTENT_VALIDATION.md). Diagnostics and a persistent nine-source synthetic example: `diagnostics/operations/sas94-executable-20261104T150643Z/`. Backups: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-executable-20261104T150643Z/`. Old 5.1 kit/cases remain untouched. No real SAS/Metadata/LSF execution was available here; do not represent simulated queries as customer acceptance.

The user is actively testing the 5.1 kit on a client server, entered an empty executable after rejection and reached the final confirmation with SAS/Metadata unavailable. That run can only be partial. Final response must supply the 5.2 kit and restart instructions, and be candid about filtered extracts versus full original copies. Git has its prior unusual index; no staging/reset/commit.

---

# Handover — SAS 9.4 executable hotfix v5.1.1

Updated: 2026-11-04. A customer test reached an empty Executável SAS suggestion despite supplying SASHome, then rejected the usual SASFoundation/9.4/sas path. The collector rejected all symlinks; the remote file type/permissions were not yet returned. This is corrected only for the explicitly selected SAS launcher, with -f/-r/-x checks, original invocation path retained, clearer errors and CLI SASHome autodetection. General source/output symlink boundaries remain strict. No new target dependencies or SAS/report implementation changes.

Validation and release details: [EXECUTABLE_VALIDATION.md](docs/sas94/EXECUTABLE_VALIDATION.md). The new generic distribution is `cases/sas94/coletor-sas94-v5.1.1/SAS94_Collector_v5.1.1.tar`, with TAR.GZ, guide and checksums. Previous releases and case results remain preserved. Targeted backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-executable-20261104T150643Z/`. Diagnostics: `diagnostics/operations/sas94-executable-20261104T150643Z/`. The tests use POSIX shell fake SAS launchers, not a real SAS installation.

The user is currently testing on a customer server and needs the corrected package plus restart instructions; do not claim remote SAS authentication/queries were validated. Git still has its pre-existing unusual index; no staging/reset/commit was performed.

---

# Handover — SAS 9.4 All-in-One inventory revision v5.1

Updated: 2026-11-04. The collector is now `collectors/sas94/collect_sas94.sh` version 5.1.0, still invoked with `sh collect_sas94.sh` and without Python on the SAS host. The user supplied `cases/sas94/inventario_sas.txt` to improve file discovery/collection for a real All-in-One installation. It contains 112,988 unique paths,20,202,362 bytes, no file contents/types/permissions/timestamps/collection command. Do not attribute it to BIC or use it as configuration/hardware values. Input SHA-256: `f6eeb60c196bea1f8d76c7ff93385e100a28b4ec4361a3d3cfa22089378e03bb`.

Current guide: [collector README](collectors/sas94/README.md); validation and actual limits: [ALLINONE_INVENTORY_VALIDATION.md](docs/sas94/ALLINONE_INVENTORY_VALIDATION.md). The catalogue has **188 rules**,56 more than v5.0, with no new runtime dependencies/resources. Ten runtime files still accompany the entrypoint. New literal AWK modes cover Apache, PostgreSQL, pg_hba, pg_ident, limits and nsswitch. External Catalina descriptors expose only root Context path/docBase as unresolved references, with no Resource/Valve credentials or invented endpoints. Unsupported namespaces/XML structures remain partial. Technical configuration files without a recognized parser, including custom IRStudio/hq-server forms, become `unparsed_configuration`, not complete inventory evidence.

The scanner uses a shared breadth-first queue across roots and yields a directory after 128 entries, retaining the global 5,000-entry budget and depth/byte limits. The scan-time budget counts active time per root. Narrow payload deferral covers resources/html/scripts/images/WEB-INF/lib inside exploded WARs below WebAppServer/sas_webapps, WebAppServer temp/work, Web/Temp and SASStudioSessions. Conf, META-INF, WEB-INF/classes and WEB-INF/web.xml remain eligible. Each deferred subtree yields a partial event; no omitted-child count is invented. Paths outside these boundaries remain eligible, including IRStudio work.

Lifecycle distinguishes runtime candidates, reference, historical_candidate and payload. Sampleplans/templates and WebServer/conf/original are references; known dated/old file variants, WebServer/conf/Backup, WebServer/ssl/Old and Backup/Results/<ISOdate>T... snapshots remain historical candidates. They do not supply live configuration or component signatures. A dated Utilities/plan.<date>.xml is a candidate plan, not automatically historical. The input has84exact-basename plan.xml files under sampleplans plus that candidate; never summarize this as “no real plan exists”. Names do not establish active configuration or installation date.

Full pre-change backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-allinone-inventory-20261104T130051Z/`; 5,708 files verified, SHA-256 `043e8cf7d778c20f9391f62197dc2e78956df0ca2fb12bb04c909fdc9f19d9ef`. Run: `diagnostics/operations/sas94-allinone-inventory-20261104T130051Z/`. Baseline **443 passed / 18 skipped / 2 warnings**; final **490 passed / 18 skipped / 2 warnings**, 230.98 seconds, browser included, 92 source/test hashes unchanged. PowerShell's previous temporary executable no longer exists; those 18 tests were explicitly skipped, no installation was attempted. The intermediate run with 488 passing tests changed sources during execution and is retained separately, not accepted as final.

Final BIC regression is `bic-v5-regression-final/` in the run. The 14 original inputs alone feed collection; no incoming SAS program is executed. All 2,097 source facts remain semantically identical to v5, including file/hash/line/locator/status/scope; 13 parsers, 137 configuration observations, 63 ports retained. Word retains 10,110 main XML elements/attributes/structure and 176 field states (50 confirmed / 122 missing / 3 generated / 1 withheld); only generation date/core timestamps differ. Stable provenance, template policy and block/table expansions match. No analysis-machine hardware is assigned to BIC. The original BIC report and previous collector releases remain preserved.

Final Viya regression is `viya-v5-regression-final/`: 49/50 DOCX members equal with current clock, differing only in generated dates; 50/50 equal with the baseline clock changed only in memory. No Word visual/pagination acceptance or live SAS/Metadata/LSF execution is claimed. Application, SAS programs, templates, dependencies and Docker configuration remain unchanged. No Docker build/runtime was executed in this phase; retain static/runtime distinctions.

The full inventory was also reconstructed under a temporary root with empty/synthetic contents, not the actual server files. Both default 60s and optional 180s runs reached 62 priority targets, including 33 Catalina descriptors. Default hit the configuration-root active-time limit; 180s did not hit time/global-entry limits but remained partial, including 45 depth-limit events and unknown/unavailable content. Neither proves exhaustive collection. The operator guide includes `sh collect_sas94.sh --scan-seconds 180`; other limits still apply. Do not interpret the differing wall-clock durations as a benchmark.

The new generic distribution is `cases/sas94/coletor-sas94-v5.1/SAS94_Collector_v5.1.tar` and `.tar.gz`, with checksums and guide. It is outside BIC and contains no private inventory/client inputs. `distribution-validation.json` records extraction/execution with and without optional hash/compression tools and the exact source hashes. Inputs, earlier outputs, application state and Git index remain preservation boundaries. The repository still has no HEAD and a pre-existing unusual index; do not stage/reset/commit merely to clean status.

## Previous collector phase — retained history

# Handover — SAS 9.4 architecture-independent discovery v5

Updated: 2026-11-03. The current collector is `collectors/sas94/collect_sas94.sh`, version 5.0.0, invoked with `sh collect_sas94.sh`. It remains POSIX Shell with no Python/jq/xmlstarlet or installation dependency on the SAS host. Ship the Shell library, five AWK files, file catalogue and two SAS programs alongside the entrypoint. See [operator guide](collectors/sas94/README.md), [discovery validation](docs/sas94/DISCOVERY_VALIDATION.md), [component criteria](docs/sas94/DISCOVERY_COMPONENTS.md) and [Metadata projection](docs/sas94/METADATA_DISCOVERY.md).

Roles are initial hints, not discovery filters. Filesystem, process/service and read-only Metadata discovery precede classification, scope confirmation, extraction, validation and export. Multiple installations/levels/contexts and additional unknown components are inventoried. The default is to include discovered local components; declining keeps their inventory and marks excluded extraction partial. The interactive menu supports auto/all and multiple roles. Repeated CLI roots are supported; old numeric CLI aliases remain compatible with v4, while interactive menu numbers follow the new menu. Use role names for new automation.

When credentials are supplied, the read-only Metadata query occurs during discovery **before final confirmation** and is reused afterwards. No Metadata paths become local scan roots. Explicit host relations determine local/remote status; unknown runtime candidates keep null paths. No speculative name-based merging occurs. Foundation alone does not prove configured Compute; lsf.conf alone does not distinguish Grid Control/Execution; VAAR/LASR naming remains candidate evidence. Unknowns, parser failures, limits and permission issues cannot become completed merely through inventory.

Private credential handling, 0700/0600 verification, no argv/environment secrets, bounded allowlisted parsing and private archive publication are preserved. No discovered scripts/autoexecs are executed. Batch uses only the selected executable/configuration even when several installations are inventoried. Hardware belongs to the observed Linux host. SAS/Metadata/LSF production acceptance remains outstanding; fixture/fake-process tests do not prove live operation.

Distribution: `cases/sas94/bic/reports/coletor-sas94-v5/SAS94_Collector_v5.tar` and `.tar.gz`, with checksums. Copy the complete bundle. Older releases and BIC's main report `cases/sas94/bic/reports/validacao-automatizada-v2/SAS94_Installation_Report.docx` remain preserved. No incoming `GetTCPConnections.sas` was executed; never disclose its embedded secret.

Backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-component-discovery-20261103T094937Z/`, 5,362 verified files; archive SHA-256 `448df967e2b769ecc6b2254ddb4efdd421dcdf38e20f0298174a88db04571398`. Run: `diagnostics/operations/sas94-component-discovery-20261103T094937Z/`. Baseline **379 passed**; final **461 passed**, browser included, 201.77s and the same two prior warnings. Code/test hashes remained unchanged during the final suite. An earlier run was superseded after BIC exposed a typed-root deduplication regression; final roots are deduplicated by kind+path, and the dedicated regression test passed.

BIC final evidence is under `bic-discovery-validation/retry-typed-roots/` in the run. All 13 parser source/mode pairs and 2,097 original facts were preserved: 137 configuration observations, 63 ports, XML373/TXT375 products with158 hotfixes each, plan3machines/73components/156deployments. Four discovered offline components remain partial, three unknown. No physical host or local analysis-machine hardware was assigned to the BIC sources. The experimental Word preserves 10,110 main-document XML elements/attributes/structure; only generated date/core timestamps differ, with23/25 DOCX members identical. Field states remain50confirmed/122missing/3generated/1withheld. Provenance IDs/timestamps are new, while source file/hash/line/locator is preserved. No final visual Word acceptance is claimed.

Viya baseline-clock comparison: **50/50 DOCX members identical**. Existing cases/templates/state/dependencies and Git index are preserved. The only application source change maps `sas.components` to the dedicated `discovered_components` inventory. `app.main:app` and runtime paths were checked locally. Docker static COPY/allowlist paths were verified, but **Docker build/runtime was not executed** because daemon privileges/rootless prerequisites remain unavailable. No staging/reset/commit/install/sudo occurred; the pre-existing unusual index and lack of HEAD remain. Final audit and distribution validation are recorded in the run.

## Previous collector phase — retained history

# Handover — SAS 9.4 portable Shell collector v4

Updated: 2026-11-02. The primary remote Linux collector is `collectors/sas94/collect_sas94.sh`, version 4.0.0, invoked with `sh collect_sas94.sh`. It uses POSIX Shell, four bundled AWK files, a 132-rule file catalogue and the two existing SAS templates. It needs no Python/jq/xmlstarlet or software installation on the SAS host. The earlier Python/PowerShell tools remain separate compatibility interfaces. See [Shell validation](docs/sas94/SHELL_VALIDATION.md), [operator guide](collectors/sas94/README.md), [feature matrix](docs/sas94/SHELL_FEATURE_MATRIX.md), [file inventory](docs/sas94/SHELL_FILE_INVENTORY.md) and [examples](docs/sas94/SHELL_EXAMPLES.md).

The interactive flow asks for identity, multiple roles, output directory, detected/confirmed paths and Metadata connection with hidden password, then one confirmation. It performs bounded Linux/file/log/Grid probes and automatically launches separate runtime/Metadata batches. It produces JSONL/TAR with optional gzip/SHA-256 and explicit partial/unavailable states. No discovered scripts/autoexecs are executed. Hardware is local Linux evidence; CPUCOUNT/licence fields are never hardware. The reference Word and Instructions.html never supply data.

Credential protection applies and verifies modes 0700/0600, including inherited-ACL filesystems, before storing the password. Private archives are built before publication. The operator's existing output-root permissions are not changed. Secret transport never uses argv/environment, and outputs are allowlisted. Same-UID/root access, SIGKILL, power loss and non-physical deletion limits remain explicit. Real SAS logging/PRINTTO/authentication/API/LSF acceptance is still pending; local fake-SAS tests do not prove it.

The application imports shell TAR/TAR.GZ/directories through `app/platforms/sas94/shell_collection.py`, reusing normalization/consolidation/reporting. It checks the archive without extracting untrusted paths. No-hash packages remain cryptographically unverified. The only SAS program extension is optional Person/AuthenticationDomain inventory and allowed associations, enabled by the v4 driver and disabled by default for older collectors. No Metadata writes/Login secrets are collected.

Distribution: `cases/sas94/bic/reports/coletor-sas94-v4/SAS94_Collector_v4.tar` and `.tar.gz`, with checksums. Copy the complete bundle, not just the `.sh` file. Older releases and BIC's main report `cases/sas94/bic/reports/validacao-automatizada-v2/SAS94_Installation_Report.docx` remain preserved. The new offline integration Word is an experiment, not a replacement for that report.

Backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-posix-shell-20261102T144751Z/` (4,787 files verified). Run: `diagnostics/operations/sas94-posix-shell-20261102T144751Z/`. Baseline 236 tests; final **379 passed**, browser included, same two deprecation warnings; source hashes unchanged during the full suite. Permission-hardening reruns live under `final-bic-validation/permission-hardened/` and `final-local-linux-validation/permission-hardened/`; earlier snapshots remain diagnostic history.

BIC: only original `Meta,CS,MID`, `VaaR`, `license`, `planfile` scanned, with no Python in collector PATH. XML373/TXT375 products and158hotfixes each; plan3machines/73components/156deployments. Preserve those distinctions. Offline sources remain unbound to physical hosts; zero local hardware observations attributed to BIC. Experimental Word:50confirmed/3generated/1withheld/122missing occurrences. Never execute incoming `GetTCPConnections.sas` or expose its literal secret. All14originals and53previous BIC report files remain unchanged; secret-candidate screening passed. This offline envelope has less report coverage than full original-source review; it demonstrates import/provenance without inventing host bindings.

Viya regression: ordinary output differs only in three generated dates (49/50 DOCX members identical); a baseline-clock run has50/50 identical members. Existing346case files, templates, state, dependencies, Viya/shared/web code and Git index preserved. Docker build/runtime is **blocked**, not passed: current UID lacks daemon privileges and rootless prerequisites. Static runtime paths/allowlist are unchanged. No sudo/install/staging/reset/commit. The repository's lack of HEAD and unusual pre-existing index remain.

## Previous collector phase — retained history

# Handover — SAS 9.4 single-command collector v3

Updated: 2026-10-29. The latest user request is implemented in `collectors/sas94/collect_sas94.py` version 3.0.0: running only `python3 collect_sas94.py` prompts for the user-selected output directory, installation paths and Metadata connection/password, then automatically launches the two supplied SAS programs and packages their selected evidence. `/var/tmp/sas94-resultados-sessao` is an operator example, never a hard-coded case path. No manual SAS submission is required for the default Linux workflow.

Passwords use hidden input, private transient driver/log files and no argv/environment credential transport. Source tracing is guarded before credentials; documented LOGCONFIGLOC basic:INFO routing is used. Failed, missing or unrecognized procedure results remain partial. Ctrl+C/SIGTERM and timeout stop child processes and remove transient launch files. The fresh local UTF-8 batch has installation autoexec disabled; do not describe it as an existing remote Workspace session. Actual SAS/Metadata/PRINTTO behavior still needs a target-server acceptance run; local tests use a fake SAS executable.

Distribution: `cases/sas94/bic/reports/coletor-sas94-v3/SAS94_Collector_v3.zip`. Guide: [collectors/sas94/README.md](collectors/sas94/README.md). Validation: [docs/sas94/SINGLE_ENTRY_VALIDATION.md](docs/sas94/SINGLE_ENTRY_VALIDATION.md). All previous BIC inputs, reports and the v2.1 ZIP remain byte-identical. Existing `.sas`/`.ps1`, application, templates, dependencies and Docker files also remain unchanged. Never execute the incoming customer `GetTCPConnections.sas`.

Complete backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-single-entry-20261029T031957Z/` (4,661 files verified). Run evidence: `diagnostics/operations/sas94-single-entry-20261029T031957Z/`. Baseline: 205 tests including browser; final: **236 passed**, with the same two pre-existing deprecation warnings (`tests-after-final.txt`). Thirty-one new tests cover prompting, actual configuration discovery over synthetic files, orchestration, secret handling and cancellation. A separate local Linux package and synthetic SAS → ZIP → consolidated evidence → Word check passed; neither supplies BIC installation facts. Docker inputs match the already validated image; no new Docker build was needed or claimed. No staging, reset or commit was performed; the pre-existing unusual index and lack of HEAD remain.

## Previous completed reporting phase

# Handover — SAS 9.4 automated evidence and reporting

Updated: 2026-10-28. The current authorized task implements the Linux SAS94 collector, structured evidence/consolidation, template traceability and experimental BIC report in the existing application. Earlier statements below that SAS94 generation is not integrated describe historical stages and are superseded.

## Current implementation

- `app/platforms/sas94/`: bounded parsers, provenance/evidence validation, package consolidation, complete template contract, source resolver, experimental report and CLI.
- `app/documents/text_ranges.py`: shared localized OOXML replacement/highlighting.
- `collectors/sas94/collect_sas94.py`: standalone Python 3.6+ syntax, standard-library Linux collector with role menu, real-path suggestions, read-only probes, bounds, public certificate metadata and ZIP/JSON outputs. Local execution validated on Python 3.12; actual SAS/LSF and old Python still require the target infrastructure.
- Existing Windows and SAS scripts retained. The Metadata SAS program has one intentional allowlist addition, TCPIPConnection `Service`, to collect complete URL paths; the previous source is backed up. No supplied customer SAS code has been executed.
- `report-templates/sas94/SAS94_Installation_Report_Template.docx`: neutral controlled resource. Its contract classifies 307 fields, 610 body items and 1,611 original table cells. Private example facts/images never supply report data.
- `python -m app.cli sas94 review|analyze|consolidate|generate`: explicit platform workflows. Viya commands, web interface, `app.main:app`, Docker UID 10001 and `/data` remain the existing contracts. There is no SAS94 selection in the web UI yet.

Read [SAS94 workflow](docs/sas94/COLLECTION_WORKFLOW.md) and [collector instructions](collectors/sas94/README.md). Keep private case inputs/reports separate from service-owned state and generated diagnostics. Row-specific answer keys in the gap workbook prevent answers leaking across repeated rows. Manual answers and their attribution are screened; overrides keep prior evidence. Manifests verify integrity, not source authenticity.

## BIC scope and deliverables

Authoritative case: `/mnt/Lab/ViyaDocSAS/cases/sas94/bic/`. The user provided this location. There are 14 original source files plus an explicit operator context record in normalized evidence. BIC's environment is **unknown** until confirmed; do not infer DEV from a hostname. Original inputs, previous case reports and templates are preserved.

The responsefiles identify two hosts. The plan's three machine selections do not prove three physical servers. Unlabelled registry/Install files remain source-scoped; no source-to-host binding may be inferred from folder proximity or the Word example. Registry TXT/XML inventories differ and both observations are retained. Delivered Linux/Windows Workstation licences do not prove the active licence, a Windows server or CPU/core hardware. TCPIP configuration URLs are not availability tests. The incoming `GetTCPConnections.sas` contains a literal secret and must never be executed or reproduced in a derived package.

Current delivery location: `cases/sas94/bic/reports/validacao-automatizada-v2/`. It contains the experimental Word, complete matrix, evidence inventory, gaps, coverage, provenance and validation. Reusable collector ZIP: `cases/sas94/bic/reports/coletor-sas94-v2.1/SAS94_Collector_v2.1.zip`. A read-only PDF preview and overall execution validation are kept separately from the sealed report package so its hashes remain valid.

All unsupported fields remain black on yellow. Existing generic guidance/tables retain their meaning. Server/licence blocks follow observed contexts and can change the table/page count. Formatting properties and provenance are audited. The preserved cover spacing puts the date on page 2 in LibreOffice; do not claim identical pagination or silently re-save the Word with a converter. Review the final document in Microsoft Word.

## Preservation and verification

Complete pre-change backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-linux-pipeline-20261028T173926Z/`; 4,242 files verified, archive SHA256 `94f0984cf3b7a2f0d0c4c949a86c700be4784e41a80176902e1d9f4de5943428`.

Execution evidence: `diagnostics/operations/sas94-linux-pipeline-20261028T173926Z/`. Baseline included all tests and browser: 142 passed with two pre-existing warnings. Read `tests-after-final.txt`, Docker validation, `viya-document-comparison.json` and preservation checks for final results. The fresh Viya baseline/current reports have identical payloads in all 50 DOCX members. A separate live collector run belongs to the ViyaDoc development machine and must never populate BIC hardware.

Final verification: **205 tests passed**, including browser; two pre-existing warnings. The BIC v2 Word has 195 source-supported occurrences, 3 generated values, 251 unresolved occurrences and one withheld secret field. Docker HTTP and both CLIs passed; 54 shipped runtime resources match the workspace. The isolated validation daemon was stopped after removing its own containers. See `docs/sas94/VALIDATION.md` and `cases/sas94/bic/reports/validacao-automatizada-v2-verificacao/Validation_Report.md`.

No Git staging, commit or reset was performed. The repository began without a committed HEAD and with a pre-existing unusual index; the index is preserved. Git status alone cannot describe this task's changes. Compare against the complete backup inventory instead.

## Historical handovers

The following records describe earlier phases and separate cases; preserve their evidence but do not treat their status or field counts as the current BIC result.

# Handover — architecture and SAS 9.4 preparation

Updated: 2026-10-28, after direct SAS 9.4 collection scripts were created and packaged.

The authorized architecture migration separates shared document mechanics, Viya rules, HTTP/CLI workflows, private cases, persistent application state and diagnostics. `app.main:app`, Docker `/data`, the supported Word template and current Viya behavior are preserved. SAS 9.4 generation is not integrated in the application; a case-specific report using XML evidence now exists.

**Latest user request:** the user does not want to rely on `Instructions.html` and asked where the actual collection scripts are. They now exist under **`collectors/sas94/`**: `Collect-SAS94.ps1`, `Collect-SAS94-Runtime.sas`, `Collect-SAS94-Metadata.sas`, plus a Portuguese `README.md`. ZIP: **`cases/sas94/instalacao-01/reports/coletor-sas94-v1/SAS94_Collector_v1.zip`**. These are operator tools run on Windows/SAS infrastructure, separate from maintainer-only `scripts/` and Python application code. They do not use `Instructions.html`, example Word values, or apply installation/service changes. SAS execution is separate from PowerShell. No application SAS94 generator was added.

The user should execute PowerShell on each Windows host and the SAS programs in the relevant configured runtime/metadata sessions, then place resulting folders in `cases/sas94/instalacao-01/input/recolha-direta/`. That destination is guidance; it has not been pre-populated. Each run creates a fresh output child. Unknown settings/secrets are omitted, access failures and limits recorded. Windows CPU/RAM describe the observed guest; SETINIT CPU/model fields are licensing data, not a hardware probe. Reports are not automatically repopulated by these scripts. Human/contractual/history information and tests never performed still need other evidence.

Collector validation: baseline ordinary pytest **122 passed, 1 deselected**; final **141 passed, 1 deselected**, both with the same two pre-existing deprecation warnings. Nineteen added cases comprise 18 PowerShell parser/fixture/mock tests and one static SAS contract check. PowerShell 7.4.22 was installed outside the repository from a verified official archive. **No actual Windows CIM/registry, Windows PowerShell 5.1, or SAS engine execution has been performed here.** The two SAS programs were reviewed statically. Runtime temporarily uses PRINTTO and returns to the standard log; use a session without custom pre-existing PRINTTO routing. Metadata uses the active repository, an optional expected-repository guard and bounded queries; it does not establish complete visibility or effective permissions.

An offline PowerShell check parsed all 16 current XML/responsefile sources, including 580 registry product records, and explicitly reports `offline_files_only`. This is parser evidence, not evidence that Linux is the source SAS host. Results and validation are under `diagnostics/operations/sas94-collectors-20261028T152745Z/`. Complete pre-change backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-collectors-20261028T152745Z/` (4,137 verified files; archive SHA-256 `d7370b53b2a26e4b276555d5c1e3eaf5fdc6815da37a7a28659cf0868e080626`). ZIP contains only the three scripts, guide and checksums. Existing inputs/reference/reports and application resources remain the comparison baseline; see the preservation validation in this run.

**Authoritative user instruction (2026-10-28): the Word is only a template/example of structure and presentation. Never populate new reports with its installation values, even as attributed reference content.** Use permitted collection files or explicit technician responses. Missing facts remain **Por confirmar**. This includes hardware, CPU/cores/RAM, IPs, licences, contacts, intervention history, commands and customer images. Source-to-host associations derived by comparing against the Word are also inadmissible. The first SAS94 populated example violated this boundary and is superseded.

**Latest presentation instruction:** preserve all generic template text and existing tables, including generic backup guidance, public support links and training text. Highlight only missing information in black on yellow; known XML values and generic/editorial text stay unhighlighted. In a mixed row/cell, a missing product does not make its known path yellow. Product-name columns must not contain internal XML property keys. Generic template guidance is retained as guidance, not presented as verified installation configuration. This supersedes v2's removal of generic text and yellow formatting of whole editorial notes.

**Previous report delivery:** the user replaced the empty responsefiles with eight populated files and asked to continue filling while preserving the original template format/structure. The new report is **`cases/sas94/instalacao-01/reports/revisao-responsefiles-v4/SAS94_Installation_Report_Responses_v4.docx`**, with a 50-page PDF, XML/responsefile inventories, provenance, validation, `COMO_OBTER_INFORMACAO.md` and the 381-row `Campos_por_confirmar_com_instrucoes.xlsx` (answers empty). All 811 response properties were parsed; 48 sensitive values omitted; 104 overlapping XML comparisons showed no substantive conflict. The report adds plan/configuration paths, service names, groups, ports and a VA provider selection. Eleven prior question pairs with unchanged field/location are newly filled; additional service rows also introduce unknown details. Hardware, actual Windows service identities, live validation and licence contents remain unknown unless supported independently.

Four Config responsefiles identify the local host explicitly and match XML hosts. Four Install files and all four registry files still have no accepted physical-source binding. An asynchronous question asked the user to confirm Meta→sasprdukw001, Compute→sasprdukw003, MID→sasamlprd and VaaR→sasprdukw004; **no answer has been received**. Do not infer confirmation from elapsed time, filenames, remote Metadata endpoints, installer accounts or SID filenames. In particular, the registry MID installer qualifier differs from the metadata hostname. A future explicit answer can unlock per-host installation inventory, SASHome/SID and other source-scoped facts. Preserve responsefile choices as choices, not proof of current operation or installation success. `webappsrv.authentication.type=host` is scoped to SAS BI Web Services, not global web authentication. The backup override flag `no` does not establish absence of a vault, and provider `None` does not establish absence of LASR.

The earlier zero-byte inspection and 379-question guidance remain preserved at `reports/recolha-pendente-20261028/`; those observations are historical, not the current input status.

**Original-format requirement implemented in v4:** v3 had added tables and altered margins/widths/styles through a LibreOffice save. The clean draft also contained preview-specific row/page tweaks. V4 therefore replays the variable-field recipes directly against original OOXML, preserving original styles, numbering, theme, margins, headers/footers, table/row/cell/paragraph/run formatting and drawing geometry. It has the original 63 tables; supplementary registry inventories stay in Excel. Generic content is intact (111 paragraphs, 274 fixed cells and mixed fragments/links). Word is never saved by LibreOffice: a read-only export supplies the PDF and bookmark pagination; only existing page-number cache text is updated in the master. Format audits checked 63 table properties/grids, 666 row properties, 1,487 cell properties, 2,024 paragraph properties, 2,697 run properties and six drawing geometries. The only highlighting changes implement the user's missing-only yellow rule. Variable rows/text and pagination can change; do not claim pixel/page-count identity with the example. Original private values/media still never supply installation facts.

V4 scripts/evidence are in `diagnostics/operations/sas94-responsefill-v4-20261028T133218Z/`. Source/highlight audit passed: 2,140 source-reference uses, including 80 response references; 38 response-derived values checked in Word; 377 missing text spans black/yellow; no known/generic yellow. The Word contains 381 questionnaire pairs (including image alternative text and repeated contextual questions). Audited DOCX SHA-256: `a107e0c9d41bf232edd144eb9ed643cb56a5ec8acbeeda44f55b1bb668596ffd`. Full pre-v4 backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-responsefill-v4-20261028T133218Z/` (4,058 files verified). Original inputs/reference, previous deliveries, Viya case, runtime/resources/tests and Git index remain unchanged. No production SAS94 code, dependency or deployment change was made.

Responsefile inspection, workbook validation, preservation and format evidence: `diagnostics/operations/sas94-responsefiles-20261028T110009Z/`. A complete verified backup precedes this follow-up: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-responsefiles-20261028T110009Z/` (4,049 files verified). All original inputs, reference Word, v1/v2/v3 deliveries, application/runtime, Viya case and Git index remain unchanged. No application or production SAS94 generator changes were made.

Start with [README.md](README.md), [architecture](docs/ARCHITECTURE.md), [storage](docs/STORAGE.md) and the [migration report](docs/migrations/2026-10-architecture.md).

The initial SAS 9.4 follow-up mapped all eight XML inputs and the filled Word. See [source mapping and implementation sequence](docs/sas94/SOURCE_MAPPING.md); private server/table details are in `cases/sas94/instalacao-01/source-mapping.md`. The original Word has 63 body tables with four non-uniform server blocks. Historical Word fingerprint comparisons are not used in the corrected report. Installer-account qualifiers supply XML-only hints, not confirmed source-host bindings; all four registry source machines remain unconfirmed. Registry inventories and hotfixes are displayed by filename.

The complete pre-analysis backup is `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-analysis-20261027T181724Z/`; analysis inventories and preservation checks are under `diagnostics/operations/sas94-analysis-20261027T181724Z/`. This follow-up changes documentation only. Original inputs, the filled Word, application code, supported Viya template and deployment configuration remain unchanged.

The subsequent template preparation produced a review draft, not an application generator: `diagnostics/operations/sas94-template-20261027T185328Z/SAS94_Installation_Report_Template_Draft_v3.docx`, with a 33-page PDF under `preview-v3/`. It has 307 named fields, four unassigned server layout slots, two distinct licence slots and neutral replacement images. The [template contract](docs/sas94/TEMPLATE_CONTRACT.md) records row/block ownership, cleansing decisions, deliberate layout corrections and acceptance limits. Versions 1/2 are retained diagnostics; use version 3 for review. The complete pre-preparation backup is `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-template-20261027T185328Z/`.

The first populated example remains in `cases/sas94/instalacao-01/reports/exemplo-preenchido-v1/`, byte-identical and preserved for history. It used Word reference values and must not be used as the installation report. Its one-off scripts/evidence remain in `diagnostics/operations/sas94-populated-example-20261027T193043Z/`; do not reuse its `reference-values.json` or inferred source bindings to populate a new report.

The source-corrected v2 remains preserved in `cases/sas94/instalacao-01/reports/revisao-xml-v2/`. Its source boundary remains valid, but it was superseded for missing highlights, over-removal of generic material and internal property keys shown as products.

**Preserved v3 history:** `cases/sas94/instalacao-01/reports/revisao-xml-v3/SAS94_Installation_Report_XML_v3.docx`, with a 55-page PDF. It resolved 307 fields and had 67 tables, 405 yellow missing phrases and 379 questions. V4 supersedes it for responsefile data and original formatting. Do not edit or reuse v3 as the formatting master.

The v2 one-off extraction/authoring/audit scripts are under `diagnostics/operations/sas94-xml-only-20261028T093903Z/`. Its renderer never opens the filled Word or previous values/reports as data. Independent audits validated 2,377 XML locator uses, 67 tables/707 rows, 1,542 rendered cells, blank questionnaire responses, and the complete 580-product/64-hotfix inventory. All original XML/Word, seven v1 delivery files, 202 Viya outputs, source/runtime/test files and Git index were preserved. No app code or dependencies changed; document audits were run rather than repeating unchanged app tests. Complete verified pre-correction backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-xml-only-20261028T093903Z/` (3,950 files verified).

The v3 authoring/evidence run is `diagnostics/operations/sas94-review-v3-20261028T101907Z/`. It reuses XML facts, corrects product labels from XML names and keeps technical keys in provenance/inventory. Audits passed: 111 generic paragraphs/274 static cells/mixed fragments and hyperlinks retained; 67 tables/707 rows/1,542 cells preserved through rendering; 405 missing spans yellow/black; 2,089 XML locator uses valid; paths and ports unchanged. Visual review confirmed page 16's missing product/known path distinction. Full pre-v3 backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-review-v3-20261028T101907Z/` (3,995 files verified). Original inputs, v1/v2, app/runtime/configuration, Viya case and Git index are unchanged. No production SAS94 implementation or app test changes were made.

- Viya rules: [docs/viya4/REPORT_RULES.md](docs/viya4/REPORT_RULES.md). Preserve the approved formatting, original dates, product table, release-specific documentation, section 4.3/4.3.3 behavior and Windows-confirmed HTML embedding.
- Supported template: `report-templates/viya4/SAS_Viya_Platform_Installation_Report_Template_v2.docx`; preserved hash `7f69c0335297965d5db119bed856bcd96f5758700a02f58aa3c76511ee8c14e5`.
- Current Viya comparison case: `cases/viya4/source-comparison-01/`. The latest user delivery remains `reports/revisao-v23/`, with 26 retained answers. No final user acceptance has been recorded. The next questionnaire round must use the exact edited v23 Excel and adjacent provenance. The mixed-source authorization applies only to this case.
- SAS 9.4 supplied material: `cases/sas94/instalacao-01/input/` and `reference/`. Review `reports/revisao-responsefiles-v4/` and follow its collection guide. Outstanding confirmations include Install/registry origins, 148 ambiguous product associations, hardware, licensing, service identities, custom tuning, backups and live availability. No dummy application profile or production generator was created.
- Local service-owned state: `app-state/`. Private operator cases and generated diagnostics are separate and excluded from Git/build context.
- Full verified backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/architecture-migration-20261027T170946Z/`. It includes the entire prior repository, Git, Python environment, private material, runtime state and baseline tests/outputs.
- Historical original bundles: `/mnt/Lab/ViyaDocSAS-preservation/archive/architecture-migration-20261027T170946Z/`. Preserve them; do not rewrite historical provenance merely to change paths.
- Validation evidence is recorded under `diagnostics/operations/architecture-migration-20261027T170946Z/` and in the full-backup directory. The before/after Word payloads are identical. Runtime/container validation used disposable state, not the existing installation database.

No commit or reset was performed; the existing repository has no committed HEAD. Review publication suitability before committing private history or template examples. Create a new backup before subsequent implementation and preserve newer user edits.

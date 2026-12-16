# ViyaDocSAS handover · SAS94 Collector 5.2.65

## Published implementation · 16 December 2026 UTC

Release branch `release/sas94-5.2.65` and fast-forwarded main deployed
`4543f592e06791a9817dfdebf7f29693a60ebc45`. The subsequent release record
changes documentation only. See [production status](docs/release/RELEASE_STATUS.md).

* [Release CI](https://github.com/porpam82/ViyaDocSAS/actions/runs/49908520606)
  and [main CI](https://github.com/porpam82/ViyaDocSAS/actions/runs/49920187808)
  passed. Each ran 4,918 passing cases with 9 skipped and 3 deselected.
  All 63 specification requirements passed, including all 50 mandatory Word
  integrity selectors without skips. Microsoft Open XML checked 12 synthetic
  packages against Office 2010 and Microsoft 365 with zero errors in 24 checks.
* Initial run 49898894828 caught a reverse dependency, a superseded diagram
  expectation and overlapping synthetic SASHome evidence. Shared document
  integrity now owns UTC formatting and validation. SAS 9.4 retains the
  same public formatter and final enforcement. Tests require precisely one
  diagram and distinguish absent, unique and conflicting home evidence.
* Automatic Coolify deployment `ptafi6oehubotmkn1xetfbmv` finished on the
  implementation commit. Health and login returned HTTP 200. Protected
  routes redirected to login. The persistent /data mount was unchanged.
  Neither individual production records nor an authenticated production
  download were independently inspected. Authenticated synthetic checks
  and deterministic packaging verified the release digest locally.
* Keep historical report access under review. Older SAS 9.4 versions
  without compatible timestamps or a matching integrity manifest can
  return HTTP 409. Preserve originals and strict current validation.

## Production release approval · 16 December 2026

The owner accepted the Lloyds V10 implementation report and authorised
release through the existing GitHub Actions and Coolify gates. The owner
opened the original V10 in native Microsoft Word without unreadable content,
recovery, a field-update prompt, repair or resaving. The earlier V7/V8
opening defect is closed. Keep all customer material, detailed reviews,
diagnostic files, original hashes and private bindings outside Git.

* Keep the approved C01–C29 rules. Normal invocation is
  `sh collect_sas94.sh`. Retain authorised sources by default, protect
  sensitive content and exclude historical copies. Collect independent
  commercial sources, configured Grid evidence and bounded user and group
  observations. Keep existing archives readable. Interpretation remains
  deterministic on the server.
* Preserve the installation order and its literal description independently
  from applicable environment licences. Establish scope before ranking
  commercial evidence. Preserve corroborated renewals and separate runtime
  components, technical licence evidence and unused candidates. Apply the
  same selection to the cover, site and platform fields, commercial groups,
  technical support and machine-specific references. Keep the Installation
  Key withheld. No private source binding is part of this release.
* Retain the single-page cover, consolidated diagram, measured media size,
  installation resources, dynamic configuration and backup paths, service
  dependencies and operands, highlighting and scoped account assignments.
  Preserve the documented service inventory limitations and leave execution
  identities unresolved without evidence. Authentication detection remains
  deferred with the approved highlighted default. The configuration
  comparison baseline is still deferred.
* Control A required recovery. Control E changed only the two core
  timestamps and reached the separate field prompt with inherited dirty
  fields. Use `word_integrity.core_timestamp` for actual UTC instants at
  whole seconds ending in Z. Preserve visible dates, live TOC, page caches,
  unlocked fields, bookmarks, hyperlinks, paragraph identifiers and disabled
  automatic updates. Validate the final ZIP after pagination and any review.
  Require the approved digest through publication, recovery and download.
  See [DOCX integrity](docs/sas94/DOCX_INTEGRITY.md). LibreOffice rendering
  and Microsoft Open XML results alone cannot establish desktop acceptance.
* The normal CLI and authenticated web workflows passed focused synthetic
  checks including regeneration, late corruption, safe recovery and downloads.
  The mandatory specification gate includes 50 DOCX integrity test selectors
  without skips. The SDK gate checks both Office 2010 and Microsoft 365,
  including paginated and reviewed synthetic documents.

Distribution `SAS94_Collector_v5.2.65.tar.gz` contains 23 reviewed files.
SHA-256 `34e52a5a884fea40c281831db5bb251723279a8ce69886960e7e45ed051814d1`.
Use the authenticated Collector page and verify its companion checksum.

## Collector 5.2.64 · published 15 December 2026 UTC

Previous production commit `f3d4907cc9e1bb81710c5cb0363c6301a243de45`.
Release CI 49528318324 and main CI 49538910126 passed with 4,758 tests
passing, 9 skipped, 3 deselected and 20 successful Microsoft SDK checks.
Coolify completed the automatic deployment at that commit.

* **C03, C12–C19.** The previous history guard covered just three controls.
  The shared Collector guard and lifecycle checks now exclude recognised
  backup, ORIGINAL and historical configuration contents. Some paths remain
  metadata-only. Preserve live backup policies, active product names and
  existing native snapshot rules. For older packages, component_scope now
  filters retained markers and supplies the same check for current settings,
  Key Configuration files and service controllers/launchers. Keep diagnostic
  evidence and blank service placeholders.
* **C03, C14–C17, C24, C26–C29.** The line filter previously lost CERT_HOME
  beside PASSWORD and MEMSIZE beside METAPASS. protect_sas94_source.awk
  now retains independently delimited literal assignments or CFG options
  on those lines. Preserve line positions and separate source/derivative
  hashes. Ambiguous text, dedicated credentials and keys stay protected.
* **C05–C07, C09.** A failed installation or Depot XML probe previously
  prevented commercial file selection. Original mode now uses local
  Deployment Manager order folders or an identified or unique Depot for
  order.xml, order_ext.xml, soi.html and ordersummary.html. Known contributing
  orders still constrain selection. With no order or local folder evidence,
  do not guess among multiple child Depots. Folder selectors cannot establish
  installed orders, authorise additional SID or Plan probes, or trigger
  occupancy measurement. Existing extracts cannot recover omitted bytes.
* **Deferred TODO C13–C16.** The private Metadata, Compute and Middle Tier
  inventories contain 150, 406 and 8,114 records. Of 8,670, 22 are quarantined
  and 8,648 are unverified candidates. No approved reference is available.
  `configuration_baseline.py` has empty `REFERENCES`. Its existing server
  comparison requires a compatible verified reference and complete original.
  Keep current observations separate from proven changes. Complete baseline
  review separately with owner approval. Never collect historical customer
  files for that purpose.

**Validation.** 161 targeted cases passed in 93.45 s in the offline parity
container, including the default content path, protected export and backend
settings, catalog eligibility, active backup exceptions, older archive
selection, services, automatic resources and synthetic comparison checks.
See private `review62-RnSmOKUm/restore_final`. Direct mixed-line checks
agreed on default AWK, GNU AWK and BusyBox AWK. Both shell syntax checks
and `git diff --check` passed. These local checks excluded full regression and customer
acceptance. The earlier Lloyds evidence gaps remain open.

## Collector 5.2.63 · published 15 December 2026 UTC

Release branch `release/sas94-5.2.63`, remote main and Coolify match
`8698675cdc5e5a9ba174bf17e805d8d62320a772`. Publication is complete.
Initial release run 49375347142 on 09c8a28 failed two cases. The correction
lets the existing validator reject malformed content status with ValueError
and checks that a password-bearing registry copy retains technical content,
omits the password and records separate hashes. Both cases passed locally.
Collector and download code were unchanged by the correction.

Release CI 49419796579 passed before main advanced. Main CI 49429573344
also passed. Each recorded 4,733 passed, 9 skipped, 3 deselected, 3 warnings,
the specification gate and 20 successful Microsoft Open XML SDK checks.
Coolify webhook o97ledbiqi2mtowsrolzmc6b finished at the tested SHA.
Production /health returned HTTP 200 with status ok after rollout and again
after main CI. Download and checksum both returned HTTP 303 to /login.
The deployed version and prior authenticated local package test confirm
SAS94_Collector_v5.2.63.tar.gz with 23 files. Local package SHA-256
`213733af8849ed692054d4e27f5f6f52ef41be1ce1e79974ed79ea93eb7bfe28`.
No authenticated production attachment was retrieved. Native Word and
customer report acceptance remain open. No new customer collection or report.
The records below for 23b0be3 refer to 5.2.62 only.
Keep the pre-existing untracked Single Machine results directory private.

Prepublication replay of the current inputs confirmed a missing T05 row.
Full and targeted paths now use the Order Date formatting for Order Description
and the existing matched installed-order resolver. Verified the isolated T05
value against all three summaries and 18 references. Each of the two supplied
families independently lists the same 27 distinct products with identical
product dates. Checked the three source IDs, paths and SHA-256 per product
per family. No cross-family borrowing. Each name occurs once on the cover.
These are supplied letters, not evidence of additional active products.
The source projections cannot establish the omitted raw SID contents.
No further customer collection or complete customer document authorised.

Focused validation in the offline parity container passed 472 behaviour cases
with 19 deselected and 243 specification traceability checks. No skips in
either final run. Logs are `verified` and `trace` in the private directory below.
Covered bare invocation with simulated SAS, legacy modes, source protection,
tamper rejection, service controls on GNU and BusyBox AWK, identity and
isolated Word cells. The BusyBox screen failure in the earlier run was fixed
by escaping the slash in the URL expression. See `fragmentout2` and `out3`
for current private replay. Shell syntax, distribution contents and diff
whitespace checked. Do not equate these checks with a release run.

### Evidence checked

The requested v1 DOCX and all three unchanged 5.2.62 Pre-production inputs
are now available privately under the operator's home. Exact filenames and
SHA-256 are in ~/viya-validation-private/review62-*/log. This directory also
holds the local validation scripts and results. Keep it private. Read the
existing Word XML, imported and consolidated all three packages (175,598
facts), then checked T05, licence, custom, service and URL fragments with
source IDs and digests. No separate production job answers or mapping supplied.
Do not use the historical 5.2.58 comparison as current evidence.

* All three packages used extracts. SOI retained only the number. The order
  extensions and order summary did not supply the missing date. The number,
  order description in each machine summary and ship revision already appear.
  Web authentication is populated but highlighted. The logo is the approved
  missing-image placeholder. Preserve fallback and publication rules.
* The supplied Word shows yellow gaps for date, expiry and occupied Depot
  size. Equal live measurements were rejected across owners. The server now
  checks matching media, command scope, path and measurements. It recovers
  occupancy and SAS expiry from these archives. LSF and SAS Grid observations
  collided on order/site/platform. Both now retain separate 27-product groups
  and sources. The supplied cover catalogue remains complete.
* Both observed runtime expiries were present. Metadata has three products.
  Compute lost its entire list at unsupported product line 29. No current
  SETINIT log survived to prove the exact spelling. Historical SHARE*NET
  explains a reproducible parser difference, not a current product count.
* All six WAS prerequisite files have inventory hashes and sizes but no
  payload (partial, not_exported, no_supported_fields). Only Cache Locator
  was supported in the current rows. Five independent local lab files supplied
  22 real host/port/timeout/description rows. All parsed. The customer syntax,
  dependencies and execution order remain unverified.
* Current replay gives 3/11/14 services and 3/4/6 custom rows in Metadata,
  Compute and Middle Tier order. Six heap rows retain highlights. No active
  instruction inventory survived. Agent verbs include stat without proof
  of up. LSF has seven operands, no verified execution user and blank
  dependencies. Proxy and port observations lack a verified connector for
  the internal Theme Designer and Flex links. No environment change proved.

### Implementation and continuation

* The bare command reuses original-file packaging with unchanged selection
  scope, live probes and bounds. Legacy extracts remain explicit. Server import
  verifies paths, inventory, bytes and SHA-256 before processing. Commercial
  XML/HTML use the matched-order importer. The shared AWK grammar accepts
  literal SAS/SHARE*NET. Existing service and routing gates remain in force.
* Distinguish original, sanitized, sanitized_fields and not_exported. Verify
  derivative bytes against their own digest and cross-check reported source
  size/hash against inventory. No completeness or original-identity claim
  from redacted bytes. Wizard, backup INI, agent selector and selected helper
  projections remain restricted. Process arguments stay private. Screens
  can miss unfamiliar secrets or withhold ambiguous content. Keep archives
  restricted and retain independent document confidentiality validation.
* Reprocess existing archives first. For unresolved findings seek only matching
  current sources with path, host, capture and SHA-256. Prioritise the complete
  Compute runtime result group including setinit.log and status, explicit
  commercial order date, six prerequisite files, relevant usermods, agentadmin.sh,
  LSF account evidence and matching web connector/proxy files. Check retained
  private job artefacts and scoped answers before requesting anything. The
  order email and logo are optional. No blanket customer rerun is justified.
* See REPORT_RULES and ACCEPTANCE_MATRIX for reopened items. Confirm any
  available new sources privately. Complete generation, formatting, Microsoft
  Open XML, original identity, diagram, PDF and native Word review still
  require the later delivery phase and separate report approval.

## Recovery and evidence preservation review · investigation only

Supersedes "local only" below for publication status. Local and GitHub main
match `23b0be3807aca2d150afadfaec047398f6c39fd3`. Word v3 and Collector
5.2.62 landed in d82f0fc, followed by 6a63ad9 and 23b0be3. GitHub release
49210355873 and main 49215884230 both succeeded at that SHA. Both logs show
4,704 passed, 9 skipped, 3 deselected and 3 warnings. Microsoft Open XML
steps succeeded. Coolify webhook dzuxyjjjagr1cfj0aifzkxu3 finished at that
SHA. Health rechecked HTTP 200. Previous session recorded HTTP 200 for the
5.2.62 attachment. The authenticated package is built by app/collector_download.py
from bundled files. Local dist ending at 5.2.61 is stale. No fresh authenticated
download. Preserve the existing untracked Single Machine results directory.
Only this handover edited. No collection, generation, suite, commit, push or deploy.

### Evidence boundary

Only the three older 5.2.58 original-mode customer archives were found under
`~/private-collections/<customer>/`. Existing private v3 field audit, paths and
fragment checks are under `~/viya-validation-private/v3-*/`. Do not commit any
of these. Rechecked old command output, runtime product lines, Grid SID and
original script/route coverage. Older measurements and counts below remain
historical. Old discovery lists an LSF SID name but the corresponding bytes
were absent. A SAS Grid SID original with dated product rows was present.

Obtain privately the exact published v1 DOCX identified by the owner and
the three unchanged 5.2.62 Pre-production uploads (Metadata, Compute/Grid,
Middle Tier) from the same job. No such local set found. Preserve any job
mapping, scoped answers, manifest hashes and warnings. Do not request a new
run first. The reported extracts, number-only SOI, six omissions, release,
expiry, resources, provider, operands, missing fields, internal link and logo
are unverified on this version. No customer change or Word regression proven.
Keep C05–07, C09–10, C12–19 and C23 under review. Existing C04 Word review
and all other gates stand. Matrix edits deferred by handover-only instruction.

### Confirmed mechanisms in 23b0be3

* Filtered facts existed at first checkpoint 8c6b7d1. 26e385b added readable
  .extrato.txt on 16 November UTC. ff9e20f introduced the two modes that day,
  default original. 6f38c03 switched to extracts on 11 December without changing
  5.2.58. Inspect collection.json, not just version. December 10 owner requests
  preferred sufficient excerpts and sanitized projections for sensitive files.
  No explicit blanket field-only mandate found. docs/AI_INDEPENDENT_RUNTIME.md
  and Collector README document the decision. The web page gives the bare command.
* Under collectors/sas94, collect_sas94.sh:996–1016,1792–1826 writes selected
  AWK facts. render_sas94_report.awk:301 labels readable derivatives. Status
  alone yields no payload. parse_sas94_files.awk:249 accepts just seven named
  host:port keys for startup.prerequisites. No match explains no_supported_fields,
  partial, parser_reports_incomplete_or_unavailable_fields and not_exported.
  test_sas94_current_controls uses one supported syntax. Check all six C19.4
  paths separately. No dedicated prerequisite-to-target join found in
  service_dependencies.py. Keep guide, installed service and configured route
  proof distinct. Only verified original routes feed web_routes.py and the
  proxy fallback. shell_collection.py also checks agentadmin.sh bytes for stat up.
  LSF needs its own execution evidence and blank dependencies.
* original copies bounded eligible snapshots with literal paths under ficheiros/,
  including usermods, prerequisites, ordinary configs, controls and selected SID.
  gerados/ holds bounded command and SAS outputs. evidence/original-files.jsonl
  indexes them. app/platforms/sas94/shell_collection.py validates and delegates
  to original_files.py, raw_system.py and raw_sas_results.py using trusted AWK.
  Preserve extracts-only live path probes at collect_sas94.sh:2292–2320.
  Preserve discovery, safety, historical and inventory exclusions and limits.
* de10901 deliberately projects order.xml, order_ext.xml, soi.html and
  ordersummary.html even in original. See collect_sas94.sh:1794, README and
  test_sas94_automatic_resources. Commercial modes also lack original import
  registration. f_order_summary requires matching order and explicit adjacent
  cells. Check matched XML first. Email optional. Keep Installation Key withheld.
  Wizard paths, backup INI and selected agent helpers also remain filtered.
  Both modes support du -sh then -sk. Check MEASURE_DEPOT, command completion,
  facts and answers. SoftwareOrderData.depot_usage rejects multiple host/command
  contexts even at equal size. report.py:981 omits not_found, conflicts can show.
* d82f0fc fixes the literal asterisk product only in the server's private AWK
  adaptation and licensing.py. Collector parse_sas94_results.awk:599,620–625
  still suppresses the entire product list on that line. Runtime expiry can
  survive. test_sas94_word_v3 covers original log parsing. LicenseData and
  SoftwareOrderData group supplied observations by order/site/platform without
  family. Check source IDs, platform, status, products and EXPIRE separately.
  Conflicts can suppress supplied products and order expiry. A filename proves
  neither entitlement nor application. Keep installed components independent.

### Approval needed before implementation

1. Trace the saved job from inventory and actual members through source ID,
   SHA-256, parser, resolution, answers and final Word cells including highlights
   and order. Reanalyse retained inputs before seeking only missing current
   evidence. Never splice in older values. Logo absence remains non-blocking.
2. Reuse the original channel for approved current sources. Keep discovery and
   read-only probes bounded. Preserve safe bytes independent of field support.
   Keep credential/key stores excluded. Existing 0700/0600 and integrity checks
   cannot prevent embedded secrets, licence material or sensitive output.
   Approve per-source handling first. Withhold prohibited material, explicitly
   identify any sanitized copy with its own digest and record every omission.
3. Add bounded commercial import with verified order binding. Centralize report
   interpretation on the server, separate licence families, verify prerequisites
   against installed targets and retain historical extracts/original readers.
   Keep the same scope, deterministic templates and C01–C29. Cover bare command,
   both legacy modes, confidentiality, failures and resolved cells before a
   default switch. Update tests including default_safe_collection, simplified_invocation
   and original_export, guides and matrix with approval. Record automated checks,
   Microsoft Word review and owner acceptance separately. No rewrite proposed.

## Approved follow-up · local only · Collector 5.2.62

Supersedes earlier Depot, account and capture notes. Software Depot Size
uses measured usage, with numeric fallback. Email optional. Saved evidence
shows 29G occupied and 27/28 accounts including verified Scheduling Server.
LSF has no proven account or actions. Keep its dependency cell empty.
Current CONNECT usermods, WAS prerequisites and lsf_daemons now have static
capture rules. Extracts preserve only supported safe fields. Eleven targeted
cases passed including synthetic capture in both modes and service table rows.
Obtain fresh evidence before closing missing script and order content gaps.
No live run, full generation or publication. Word review remains pending.

## Word v3 owner review · acceptance reopened · local changes only

The production output from 333f134 remains unaccepted. See the [field and
instance matrix](docs/sas94/ACCEPTANCE_MATRIX.md#word-v3-review) for C04–07,
C09–10, C17–19 and C23. Earlier C20 publication remains historical and intact.
No real document regeneration, Collector change, baseline promotion or release.

The preserved local report and original v5.2.58 inputs were available. The
exact reviewed Word file and historic LEX binary were not. Compared the
approved LEX source record in SOFTWARE_ORDER.md. The private field audit and
path register stay outside Git. Source search and parsing details follow.

* The three SASHome/deploymntreg/registry.xml observations (line 5) and
  ConfigData/status.xml records (line 3) identify the installed order. Matched
  Depot/sid_files text originals supply EXPIRE (21), NAME (19), SITE (19–20)
  and OSNAME (20). All reached the prior order table. Key withheld by policy.
  The live measurement is occupied usage. Required capacity needs the explicit
  commercial statement (LEX mail line 21), date needs Order Summary Date
  (LEX line 23) or matching media. Neither was established.
* No order.xml, order_ext.xml, soi.html or ordersummary.html in the originals.
  v5.2.61 discovery_sas94.sh searches SASHome/SASDeploymentManager/*/order_data/
  ORDER and Depot/order_data/ORDER for XML, Depot/install_doc/ORDER for HTML.
  Synthetic parser checks cover /order/description/@v, /order_ext/@order_date,
  labelled cells and /order/@ship_event with number and maint_level. No
  qualifying event in captured registry, logs or properties. Preserve TS1M9.
  Absence from the capture cannot establish absence on the live installation.
* Compute SETINIT line 29 contains SAS/SHARE*NET. The parser rejected the
  product grammar and discarded the section. The private analysis grammar
  and consumer now recognise this literal only. Whole Compute query validation
  still reports partial in the isolated subset. The independently confirmed
  SETINIT product projection is complete and source-bound (78 versus 3 on
  Metadata). The public licence and cover labels distinguish SID inventory.
* Shared Depot and installed order match. No verified applied SID path.
  Wizard hotFixConfigure.instructions.file and the same-host runtime launcher
  establish the two configured paths. The 31 component authentication settings
  do not prove global web authentication. No applicable Middle Tier Foundation.
* Projected Word tables show 19 technical purposes plus one highlighted
  fallback for ObjectSpawner.sh, six highlighted heap pairs, 26 administration
  usernames, and three verified agentadmin.sh stat up entries. A former
  opt-in-only account test conflicted with the new rule. The revised test
  retains explicit proposal and systemd precedence. SchedulingServer.sh
  forwards to SAS_COMMAND without management verbs or a fixed caller. The
  LSF unit does not establish a username or child interface. No specific
  lsf_daemons content rule found. v5.2.61 file_catalog.tsv covers
  <level>/<application>/OLAPServer/OLAPServer.sh and
  <level>/ConnectSpawner/ConnectSpawner.sh, previously inventory only.
  Agent helper usage is static, with the special branch still unresolved.
* No startup.prerequisites bytes for any of the six instances. The matrix
  records the independently configured routing and service joins. The exact
  Theme Designer path has a matched proxy. A negative LocationMatch for Flex
  provides no equivalent endpoint. Keep the recorded Flex address.
* One bookmark-only spacer followed a service table before DocBHead1 inherited
  pageBreakBefore. No explicit late page break or section break identified.
  Heading3 inherited keepNext, but resource and site labels lacked it.
  No local keepLines chain or fixed row heights demonstrated the Word defect.
  The spacer correction preserves bookmarks. Microsoft Word pagination,
  heading placement and final owner review remain open.

Focused checks covered 64 distinct cases including the revised account rule,
the Word v3 regressions and affected synthetic generation paths. The final
48-case selection passed. Targeted original-file import and table fragments
checked mapped source IDs and hashes. No complete new document audit or
Microsoft Word visual verification. A fresh analysis of originals will be
needed to populate new projections from old cached evidence.

## C20 corrected · 13 December 2026 · authorised for publication

The owner accepted the completed isolated replay. The sole publication
blocker recorded below is resolved. The shared SAS 9.4 log projection now
sets both value and display_value to the verified Web Server logs directory.
The configured filename, original sources, machine ownership and manual
overrides are preserved.

The new rendered-cell regression reproduced the stale filename before the
fix. Four focused tests passed after correction. Using the saved extraction
and the actual log renderer, compared all three tables against the accepted
DOCX. Exactly one of 56 rows changed, solely the Web Server destination.
All six PostgreSQL filenames, application log groups, other cells, source
references and projected evidence values matched. No full replay or live
collection. The archived DOCX remains unchanged. The owner will review a
new production document in Microsoft Word, including live logo positioning.
All C01–C29 criteria, the original 16 rules and prior evidence gaps remain.

## Final isolated replay · 13 December 2026 · C20 blocks publication

One authorised run using the original three v5.2.58 archives completed.
Local valid_draft only. No retry, code correction, commit, push or deployment.
The [matrix](docs/sas94/ACCEPTANCE_MATRIX.md) records current results for
C01–C29 and the 16 original requirements. Older pending and failed replay
notes below are historical. The owner has not accepted this output.

- Blocking defect in 4.3.6, Writer page 65. The SAS Web Server row in
  the downloaded DOCX and the rendered PDF ends in ftp_error.log. The
  confirmed servers[].logs.item.path value is the verified logs directory.
  log_locations.py:959 changes value but retains the previous display_value.
  At :1077 render prefers that filename. The prior check of the underlying
  mapping alone missed this difference. Align the projected display with
  the verified directory while retaining configured_file and provenance.
  Check the actual rendered cell, manual overrides and PostgreSQL filenames
  before any further publication. No change made to the implementation.
- Worker 590.366 s, first complete authenticated status 591.183 s from upload.
  Extraction and consolidation 395.257 s, preparation 27.165 s, DOCX 67.397 s,
  internal checks 5.015 s and 8.911 s around Writer pagination 9.328 s,
  publication preparation 37.119 s, verification 1.523 s, evidence 20.799 s,
  publication 17.831 s. Timings use stage transitions.
- Authenticated HTTP 200 download identical to the stored local DOCX.
  All 114 publication file hashes passed. Measured and published ZIP timestamps
  differ, all package part contents match. Identity check passed on downloaded
  DOCX and SVG. Formatting passed and all 5,362 confirmed references across
  2,466 fields passed strict provenance. No source or baseline changes.
- Private run directory outside Git contains
  download.docx, final.pdf, audit results and stage timings. Preserve outside
  Git. Word visual acceptance remains pending. Offline logo fallback used.

## Formatting audit correction · 13 December 2026 · local only

The failed replay below remains the last complete real-data attempt. The
formatting defect was reproduced independently with the actual audit and
isolated Metadata and Compute Custom Configuration fragments from preserved
evidence. The failed document itself was unavailable. No customer replay.

- C04/C17. Both rejected w:tr[2]/w:tc[2]/w:tcPr, the first File Directory
  data cell. Its w:tcW was 1250 pct units (25%) with w:vAlign center.
  Section 4.x.9 uses the catalogue prototype at original body index 372
  (neutral body index 273, table 19), width 2252 before adjustment, centred.
  The long Change Text layout correctly changes only the width. The audit
  used the last identically headed table (original index 522, table 53)
  for adaptive widths. That cell lacks centred alignment. The short layout
  passed because the audit had precomputed that variant across prototypes.
- The audit now matches the catalogue source geometry against the template
  and checks each table's computed grid and each header/data cell against
  the corresponding column using the existing width function. No rendering,
  source validation, evidence, baseline, licensing or production limit changes.
  The private report.failed diagnostic now identifies the formatting property,
  structural position, prototype and rule without document text or attributes.
- C27. Nine focused checks passed for both custom widths, mutations, private
  failure persistence, expanded cover, architecture and service pagination.
  All 17 isolated section checks passed, including both prior rejections.
  The exact five-host Grid web test also passed in the offline Writer image
  (38.73 s total for the test including two revisions). Ten focused passes.
- CI 49177308172 exhausted a 20 s end-to-end polling budget while the first
  revision was in verification. No per-stage CI duration or worker failure
  was logged. Only the Grid test now allows 60 s per revision. Other waits
  retain 20 s and errors still fail immediately. CI itself was not rerun.
- Ready for a separately authorised end-to-end replay. Publication, final
  provenance, local visual inspection and Microsoft Word acceptance remain
  pending. Preserve C01–C29, the original 16 rules and all deferred items.

## Consolidated replay · 13 December 2026 · blocked in formatting audit

The single authorised local replay has been used. No retry, fix, publication
or production action. See the [matrix](docs/sas94/ACCEPTANCE_MATRIX.md) for
the current C01–C29 and original checklist disposition. Earlier successful
replays and projected counts belong to earlier validation stages.

- GitHub Actions 49177308172 on ab38c8b recorded 4,657 passed, one failed,
  nine skipped and three deselected. Only
  `tests/test_web_platforms.py::test_sas94_topologies_multi_collection_web_edit_word_history_without_excel[grid-5]`
  failed. At line 111 the initial wait raised
  `AssertionError: Processing did not finish after 20.0s (last stage: verification)`
  in tests/support.py:96. No worker exception shown. The current code retains
  that deadline. The host lacks Writer and its synthetic attempt failed in
  pagination. The exact test passed in 39.23 s total in the isolated parity
  image with Writer. CI timing risk remains. No full suite.
- One authenticated submission in the offline parity image with current app
  code, standard limits, read-only originals and isolated storage. All three
  uploaded SHA-256 values matched. Elapsed 492.764 s to observed failure,
  492.042 s on the job clock. Instrumented extraction including consolidation
  394.749 s, preparation 27.340 s, DOCX construction 67.676 s and internal
  validation 1.749 s on the diagnostic clock. Offline logo unavailable,
  processing continued.
- Local audit event 5, revision 1, word / internal_document_validation.
  ValueError, sanitised detail invalid_value. Trace jobs.py:188,
  platform_service.py:443, sas94/processing.py:165, sas94/report.py:1379
  and :850 (timing wrappers omitted). _format_audit rejected a formatting
  property against source prototypes. Its dynamic property kind and location
  were not retained. The worker logged the exception and reached worker-end
  before the parent recorded exit -15. No evidence of timeout or OOM.
- Local database state error, generation 0, zero published versions. No DOCX
  or rendered PDF exists. Strict source validation follows this audit. No
  claim of zero violations, layout verification, publication or download.
  Private diagnostics in private storage outside Git.
  Preserve failure evidence. Isolate the mismatched property against its
  prototype before deciding on a correction. Keep the gate intact. Another
  real-data generation requires new authorisation.

## Consolidated SAS 9.4 acceptance work · local, awaiting replay authorisation

Production baseline `ab38c8b` successfully generated Word v2 from v5.2.58
according to the owner. This supersedes the earlier pending publication note.
Actions checked once. Run 49177308172 failed, preceding 49172269595 passed.
The failure has not been attributed to these local changes.

Use the [normative matrix](docs/sas94/ACCEPTANCE_MATRIX.md) for each ID's
cause, scope, implementation, regression coverage, validation and open limits.
Keep the original 16 rules, host identity policy and earlier decisions below.
These are local engineering results, pending final replay and owner approval.

- C01–C03 and C24. Shared template and evidence processing retained. Checked
  selected source IDs, hashes and locators for architecture, folders, services,
  custom configuration and key files in private projections. Revisions now bind
  host sections by existing heading identity in either document order. No
  production changes to reviews, diagnostics, timeouts, collections or versions.
- C04–C05 and C08. Inline proportional logo, flowing products and identification
  block, smaller architecture canvases without forced panel pages, role ordering,
  adaptive service and change columns and repeatable headings. Verified Metadata,
  Compute with Grid and database evidence, and separate Middle Tier. Visual
  spacing, text wrapping, TOC, page fields and large topology layout need Word.
- C06–C07 and C09–C12. Confirmed commercial parser projections for order.xml,
  order_ext.xml, soi.html and ordersummary.html in synthetic fixtures. v5.2.61
  can supply matching files where present. Existing inputs do not establish all
  commercial details, including exact date, description, revision and Internal
  Reference. Keep unknown fields open. Runtime site evidence on two machines,
  three Plan references, two shared SID references, application unverified.
  Foundation inapplicable on third host. Verified receipt and registry XML join
  recovered 188, 200 and 56 installation folders. Another 28 lacked a unique
  match. Confirmed key paths rose from 45 to 58, covering all projected custom
  paths. Inferred values still require confirmation.
- C13–C18. Private inventory of bounded original configuration candidates includes
  150, 406 and 8,114 records, including XML. Quarantined 22 from baseline use.
  The remaining 8,648 are unverified candidates only. No raw file or customer
  reference belongs in Git. Comparison uses reviewed compatible fingerprints,
  with none approved for distribution yet. Current settings projected 4, 10 and
  6 rows. See C14 and C15 register for owner examples, all six highlighted WAS
  heap pairs and omitted defaults. No original Object Spawner script to establish
  precise edits or disabled lines. CONNECT Spawner scripts absent, TLS case
  checked synthetically. Further original references and syntax coverage needed.
- C19–C23. Retained service inventory 3, 11 and 14. Only 1, 3 and 1 supported
  execution accounts respectively. Some operands remain unresolved. Deployment
  Agent dispatch establishes stat alone. Corrected web logs directory, retained
  PostgreSQL filename rule and numeric instance ordering. Omit empty solution
  chapter in full generation. Rebuild if applicability changes in an older Word.
  URL checks reduced 32 entries to 30 while retaining distinct access endpoints.
  Earlier 97 ports and 19 application mappings were not re-counted here.
- C25. Defer deterministic upload detection without duplicate extraction,
  controlled cancellation, configurable isolated parallel workers and targeted
  evidence processing optimisation. Preserve all prior constraints below.
- C26–C29. Focused batches recorded 269 passing test executions including
  dependency reruns, one optional BusyBox skip. Initial failures and setup errors
  were corrected and rechecked. Only synthetic DOCX and private field checks.
  No complete customer replay, full suite, live collection, production generation,
  commit or deployment. Closed Single Machine document unavailable locally.
  Before final acceptance obtain authorisation for complete replay, verify
  provenance, identity, diagram and final PDF against the exact output, then
  obtain Microsoft Word review. Never use a fixed page count.

## Publication pending CI and future upload workflow

- Actions 49172269595 on `7c424a6` was still in progress at the publication
  check. The accepted correction, regression test and documentation remain
  local. The saved validation results below were reviewed without rerunning them.
- Future requirement only. Show Installation Name and collection upload on
  the initial form. Remove the platform selector. Reuse archive validators
  before queueing to detect SAS 9.4 or SAS Viya 4 deterministically from each
  archive's contents without AI. Explain and reject mixed-platform uploads,
  unsupported formats, corruption and ambiguous results. Cancellation and
  configurable concurrent processing remain deferred as described below.

## Compute/Grid service provenance · local correction, 13 December 2026

- The saved three-machine v5.2.58 extraction reproduced the production gate
  failure at report.py:1324. All three original archive hashes matched the
  previous replay. Of 1,709 fields, 1,579 were confirmed. Only the LSF Service
  Type in Compute/Grid 4.2.10 (`servers[].services.item.service_type`) failed.
- The Grid mapping introduced in 82e1cce passed a complete discovery row to
  the shared source resolver. Alongside the two valid registered references
  (service unit and local component marker), it treated 23 file and two process
  observations in the component's nested `sources` as report references.
  All 25 lacked manifest IDs. Of these, 22 matched file hashes and three had
  no digest. Neither registered reference had a hash mismatch.
- The Grid mapping now cites the registered component source and fact alongside
  the unit. It retains the full discovery inventory and confirmed status. No
  manifest edits, identity changes, Collector upgrade or validation exceptions.
  The new regression failed before the fix. All 18 focused checks passed after
  it. The unmodified gate passed on the saved extraction with zero violations.
  Both diagnostic projections stopped before pagination and DOCX publication.
- Actions 49172269595 was in progress at the single requested check.

### Single isolated replay and final mapping check

- One authenticated local replay in the production-equivalent image with
  read-only originals, isolated storage, networking disabled and normal limits.
  Worker 572.755 s. First authenticated complete status 573.169 s from upload.
  Extraction 388.15 s, preparation 26.55 s, DOCX construction 65.19 s,
  internal checks 4.31 s before and 6.89 s after Writer, pagination 10.07 s,
  publication preparation 34.90 s, final verification 1.82 s, evidence storage
  18.16 s and publication 16.33 s. Remaining time covers worker transitions.
- Local v1 published as valid_draft. HTTP 200 download identical to stored DOCX.
  All 114 publication file hashes passed. Writer measured 67 pages and 65 TOC
  links, all correct. ZIP timestamps differed but every measured package part
  matched. Final DOCX/SVG identity passed. Three distinct 3.5.1 and 4.x blocks,
  correctly scoped service tables and PDF headings. The gate checked 4,513
  references across 1,579 confirmed fields with zero failures.
- 28 services (3 Metadata, 11 Compute/Grid, 14 Middle Tier), 45 confirmed
  configuration paths, 97 ports, 19 web mappings on Middle Tier only, 32 URLs,
  three Plan and Depot references, 31 supplied cover products, three supplied
  and two runtime groups. Author attribution, customer and environment retained.
  Repositories, accounts, groups and VA applicability checked. The supplied
  SID remains attributed to its original machine. Commercial details, applied
  SID and complete startup evidence remain unverified. All three service
  warnings and the non-blocking offline logo warning were retained.
- A wider audit after publication found the same raw source list in the partial
  architecture diagram, outside the confirmed-field gate. Ten records covered
  roles and configuration coverage on all hosts and configuration roots on the
  first two. Raw occurrences were 69, 424 and 352 respectively. A shared
  component reference projection now handles both mappings. Rechecking the
  saved extraction removed all 845 raw occurrences, preserved all 35 architecture
  field values, statuses and fact IDs, and reproduced all four panel PNGs and
  140 service cells exactly. No second DOCX generation. The original replay
  artifacts remain immutable. Final focused set passed 26 tests including
  Single Machine, service eligibility, ordering and component ownership.
  Local changes only. Production remains on 7c424a6.

## Production diagnostics on 7c424a6 · 13 December 2026

- The owner confirmed the clarification count fell from 516 to 33. The previous
  Word v1 remains available. Actions 49172269595 was in progress at the single check.
- SAS 9.4 audits 26 (revision 5) and 32 (independent revision 1) both reached
  word / internal_document_validation and raised ValueError (invalid_value).
  Trace in app/ runs through jobs.py:188, platform_service.py:443,
  platforms/sas94/processing.py:165 and platforms/sas94/report.py:1324.
  Total, stage and substage times were 386091/62612/1366 ms and
  380532/60630/1273 ms respectively. Both workers handled the error and exited 0.
  The check rejected a confirmed field's source identifier or SHA-256 against
  the input manifest before pagination. The exact field and branch were not logged.
  The check predates v5.2.61. No evidence of a new mandatory Collector input.
  Isolate the offending binding using existing v5.2.58 evidence, then correct
  the producing mapping or leave unsupported data unresolved. Keep the gate.
- Viya 4 audit 30 (revision 1) raised PackageError (invalid_value) during
  validation / extraction. Trace in app/ runs through jobs.py:174,
  platform_service.py:56, platforms/viya4/collector.py:50 and :24,
  platforms/viya4/archive.py:7 and source_files.py:54. Total 684 ms, stage
  and substage 449 ms, exit 0. At least one archive lacked the required
  get-k8s-info layout. Its actual platform was not recorded.

### Future queue work after generation reliability is restored

The current worker holds an exclusive volume lock, claims one eligible job
by oldest update time in SQLite and waits for its isolated child before taking
another. Publication checks the job token and input revision.

The owner requires authorised queued cancellation and controlled running
cancellation preserving original collections, answers and published documents.
Support configurable worker concurrency and queue management across users and
installations. Isolate temporary directories, rendering, LibreOffice profiles,
diagnostics and publication per job. Preserve individual progress and status
and prevent competing publication for one installation. These changes remain
deferred. See [Report Rules](docs/sas94/REPORT_RULES.md).

## Visual Analytics applicability and CI · 13 December 2026

- Actions 49166546017 on `ddf6627` finished with 4,641 passed, one failed,
  nine skipped and three deselected. The sole failure was a test assertion
  after synthetic DOCX generation. It cannot explain the production failure.
- Updated the TOC test to require the parent solution heading and SAS Training
  while excluding the unevidenced Visual Analytics subsection. The positive
  configuration test checks its heading and all nine cells. Both section
  applicability tests passed. The corrected document validation test passed
  in 3.31 seconds with its normal isolated synthetic DOCX fixture. The previous
  41 diagnostic and 18 review checks remain recorded below, for 62 focused
  passes. Production regeneration is reserved for the owner.
- Release commits include the CI correction `65a2a47`, private worker
  diagnostics `1fa547b` and review consistency changes `0aa2b65`.
  Collector v5.2.61 and processing limits remain unchanged.

## Legacy commercial evidence and review consistency · local, 13 December 2026

- No missing-file blocker found for v5.2.58 without order.xml, order_ext.xml
  or soi.html. Empty and registry-backed synthetic inputs retained unknown
  commercial values, installed maintenance and available order data. Checked
  the original Software Order table fragment, highlight validation and publication
  path conversion. Legitimate missing fields produce validation warnings. No
  Software Order, licensing or Collector changes.
- The detail view reads the last published extraction plus current answers.
  Revision 4 never published. The 516 count therefore cannot measure that
  attempt. Optional omissions were counted and the label filter discarded
  configuration filenames containing punctuation. Both are corrected locally.
- Missing saved resource and configuration entries now use the Word models
  against saved evidence. Preserve shared Plan/Depot origin, local failures,
  explicit answers and stable keys. Supplied SID evidence stays on its source
  host and cannot prove which SID was applied. Reuse Word applicability for
  web application and VA gaps. No persisted records or versions rewritten.
- 18 focused checks passed, including seven new synthetic cases. No complete
  document, collection or production processing. The 41 earlier diagnostic
  checks were retained without repetition. Actions 49166546017 remained in
  progress at the single check. Exact revision 4 exception, the production
  breakdown of the 516 records and the revised live count remain unverified.

## Revision 4 investigation and local worker diagnostics · 13 December 2026

- Production on `ddf6627` reported a Word-stage failure after extraction and
  before worker verification. The request and last poll were 384 seconds apart.
  Exact worker duration and exception remain unknown. Coolify exposes container
  logs and the /data mount definition. No authorised file or SQL interface was
  available to read the job, audit rows or attempt artifacts. The old child
  discarded stderr and persisted only a generic failure category for this path.
  No confirmed timeout, memory failure, pagination failure or regression.
- Word v1 remains published. The logo warning comes from its published metadata.
  The 516 fields count missing, review, not_found and conflict records in the
  existing review catalogue. Neither observation establishes the cause.
- Local changes only. Administrators can inspect future report.failed details
  in the private SQLite audit and parent worker logs. Check revision, stage,
  substage, elapsed milliseconds, exception class, bounded reason and application
  file/line locations, and signed worker exit status. A handled failure can exit
  zero. Abrupt exits retain the last checkpoint without a Python traceback.
  Raw streams, source text, customer values and exception payloads stay excluded.
  No database migration or frontend diagnostic endpoint.
- 41 focused synthetic cases passed, including SAS 9.4 adapter failure, caught
  pagination error, SIGKILL, timeout, disk limits, recovery, retry, preservation
  of prior Word bytes and frontend confidentiality. Actions 49166546017 was
  still in progress at the single requested check. No production retry, report
  behaviour change, Collector change, timeout increase or deployment.

## Configured service inventory and release · 13 December 2026

Supersedes item 11 below. The earlier projection required controller proof for
ordinary services. Reused the host-bound inventory, startup capture checks,
control mappings and existing field resolvers to join independent instance
configuration. Service membership does not certify operational startup.

- Private v5.2.58 section projection 4 → 28 rows (Metadata 3, Compute 11,
  Middle Tier 14). Three five-column tables passed technical fragment checks.
  All 28 paths observed, 21 partial operand lists, five labelled SERVERUSER
  declarations, zero verified effective users and 24 dependency assessments
  including documented absence of listed prerequisites. All three warnings remain.
- Twelve branch and four sourced-effect diagnostics still limit startup evidence.
  v5.2.61 already records bounded file guards, executable observations and the
  conditional hadoop_env.sh presence used by level_env.sh. Validate on the next
  real capture. No additional Collector or licensing changes.
- Four affected tests passed (configuration, instance and capture isolation,
  legacy paths, delegated operands). Prior 83 accepted cases retained. No full
  document build or live collection. Baseline Actions 49047342803 succeeded.
- Release commits a6a0f2d, fd2468d, 82e1cce and de10901 plus this documentation.
  The download handler and checksum match the 22-file v5.2.61 distribution.
  Only reviewed sources and synthetic tests included. Private results remain
  untracked. Verify rollout and authenticated download separately.

## Report applicability and services · 12 December 2026

Reused the private Closed Single Machine decisions and original template.
Measured in memory on preserved v5.2.58 evidence (three machines, 187,684 facts).
These are section projections. Earlier baselines are identified where retained.

| # | Status and evidence |
|---|---|
| 1 | Partial. Verified installed Order preserved. Matching commercial date and description absent from export. |
| 2 | SAS participant 0 → 1 through EngagementData. Role and customer contacts require explicit input. |
| 3 | Installed maintenance preserved. Matching commercial ship event unavailable. |
| 4 | Existing release-backed Internal References 0 → 3 retained. Revision open. Approved hidden rows and independent licences unchanged. |
| 5 | DistributionData resolves three historical media locations, replacing one parent with its evidenced child. Plans 1 → 3 retained. Three supplied SID paths at origin, application unproved. |
| 6 | Existing confirmed roots 1 → 2 retained. Third root and executable/hotfix defaults unverified. JVM review highlight unchanged. |
| 7 | ConfigurationData recovered two Foundation and four application context paths. 39 confirmed, 8 inferred and 10 missing → 45 confirmed (2/29/14). Distinct files retained. |
| 8 | Removed scope inferred from aggregate roles and bundles. Web configuration confined to the evidenced tier. WIP data server belongs to Compute. |
| 9 | RepositoryData retained three locations (1/0/2). Three unbound properties match existing locations and supply no extra established owner. Empty table replaced by notice. Publication check still rejects isolated headers and lost rows. |
| 10 | Two inapplicable web tables omitted. One populated table retained. Numbered headings preserved. |
| 11 | Partial. Service Definitions 3 → 4 populated rows (1/2/1), all with exact paths. Three Deployment Agents plus an active LSF unit. Reused startup_declarations, service_configuration, service_details, service_dependencies and service_order. Resolve local membership before remote guidance and per-level ordering. All hosts retain the incomplete inventory notice. |
| 12 | Existing 20 → 97 ports (2/20/75) and 0 → 19 web mappings preserved. |
| 13 | identity_data retains 16 confirmed account-purpose rows. Registry installer fallback fills omissions without listing OS users. |
| 14 | os_groups retains six confirmed group rows (2/2/2), labelled by evidenced FQDN. |
| 15 | remaining_sections suppresses the unsupported VA table (1 → 0). No deployed VA configuration established. LASR candidate markers alone are insufficient. |
| 16 | RemainingData, product_urls and url_audience retain 93 deduplicated observations. Display 60 → 32, preferring external peers and retaining the dedicated Environment Manager endpoint. No live URL test. |

**Service evidence boundary.** The stored controller projection lacks the
conditional hadoop_env.sh presence observation and executable guard evidence
for companion and child scripts. Twelve branch and four source-effect diagnostics
remain. Inventory alone cannot prove membership. Agent dispatch operands
remain partial. No verified LSF public operands or effective Run As values.
Defer these capture gaps to qualified newer evidence. Do not assume v5.2.61
will resolve every site-specific guard, helper or account.

**Checks.** 83 distinct focused cases passed including Single Machine scope,
cross-host service dependencies, guard and capture integrity, Grid units,
effective accounts, ordering, omissions, group and URL ownership. In-memory
XML checks covered section fragments only. No full Word build, pagination,
live collection or full suite. Collector v5.2.61 and licensing unchanged.
Git main at effb7fe aligned with origin/main, 44 modified tracked files including
previous work, three untracked test files and untouched private results directory.
Nothing staged, committed, pushed or deployed.

## Collector v5.2.61 · local candidate · 12 December 2026

- **Confirmed v5.2.60 export defect.** A synthetic original-mode collection reproduced missing order exports. The catalogue expected order_data directly under the selected Depot, missing a parent of Depots. SASHome candidate filtering and the catalogue omitted retained SASDeploymentManager orders. A discovery entry alone never proved export. The earlier capture gap below concerns archive contents only.
- **Resources (5).** Removed only the Depot and Deployment Plan questions. Preserved CLI overrides, legacy selections and origin. Reused bounded discovery, XML/properties parsing, filtered file export, du and DistributionData. Resolve sas.startup.location, then Wizard preferences/logs. Check direct media or one level of children. Separate historical paths from current access and omit unavailable occupied size. Resolve plan.file with plan.dir, directory alternatives, product references, Utilities copies and Depot plans. Validate SAS structure, require independent order agreement for unbound alternatives and leave ties unresolved. Keep inaccessible original references.
- **Orders (1, 3, 4).** Registry common/product orders and ConfigData configured objects establish scope per machine. Prefer matching retained order.xml/order_ext.xml across Deployment Manager versions, then corresponding Depot XML and explicitly labelled SOI/summary cells. Reused SoftwareOrderData, SummaryData and EngagementData. Filtered fields include number, explicit date, description, maintenance, ship event, media and SID identifiers where present. Internal Reference uses the existing installed release and matched revision rules. No timestamps as commercial dates. Licence selection unchanged. Runtime order can differ.
- **Evidence limits.** The preserved three-machine v5.2.58 bundle yielded 76 consistent plan.file references, 444 product order observations and one corroborated deployment order. Plan coverage stayed 3/3, with three supplied and two runtime groups. Commercial files were absent from the export. Actual date, description and commercial revision remain unverified. Field coverage was exercised synthetically. Unsupported layouts, missing internal order IDs or ambiguous alternatives cannot establish commercial values or plan equivalence.
- **Validation.** 53 focused tests passed, one optional BusyBox case skipped. Includes terminal matrix, legacy CLI and archive handling, local and complementary orders, removed and unrelated products, alternative paths, historical copies, ownership, size visibility and independent licences. Both shell syntax checks and diff checks passed. No live collection or full document generation. Previous 104-test results, 16 decisions and outstanding report work below remain in force, including deferred service inventory.
- **Local package.** `dist/SAS94_Collector_v5.2.61.tar.gz` and adjacent `.sha256` verified. All 22 members match tracked Collector sources byte for byte. No results directories included.
- **Git.** main at effb7fe aligned with origin/main. 31 modified tracked files including prior corrections, two untracked focused test files and the untouched private results directory. Package ignored. Nothing staged, committed, pushed or deployed.

## Current local corrections · 12 December 2026

- `main` at `effb7fe`, aligned with `origin/main`. Uncommitted report, test and documentation changes, including the earlier review below. New focused test file. Nothing staged. Existing private Single Machine directory remains untracked and untouched.
- **Identity and paths (6, 12).** `Resolver.same_host` indexes unambiguous sourced Linux pairs and same-file installer evidence when uname is already qualified. No change to catalogue keys, manual answers, aliases, architecture or chapter generation. In-memory projections on the preserved three-machine v5.2.58 evidence (187,684 facts) recovered ports **20 → 97** (2/20/75), web product mappings **0 → 19** (all on Middle Tier) and confirmed SAS roots **1 → 2**. `SummaryData` confirmed **2** previously inferred Foundation configuration paths from exact local original-file inventory. This proves existence only. Executable/hotfix defaults and the third Foundation root remain unconfirmed. JVM highlighting unchanged.
- **Order and licences (1, 3, 4).** Registry `last_order` in `$SASHOME/deploymntreg/registry.xml` agreed on one order. The new workstation projection of three hash-matched `$SASCONFIG/ConfigData/status.xml` originals returned the same identifier across 81 configured objects. `SoftwareOrderData` now resolves the number despite orderless SETINIT records. Reused `LicenseData`, commercial mail, media and registry receipt checks. Verified original-mode current output uses the package timestamp while the receipt uses generation time. Requiring the verified current payload, package, host, command and hashes recovered installed release for **0 → 3** matching Internal References. Revision remains partial. Removed redundant order Site Number and Contracts Site Number from visible order/licence rows, retaining technical support, source records and key withholding.
- Nine supplied observations across two orders and two runtime observations remain internal. **8 → 5** displayed groups (three supplied for the installed order and two distinct runtime sites). The latter match supplied records under another order and establish no applied SID path. Runtime product rows **3/0**. Selected 34 supplied product observations, 31 distinct cover names. The same selection applies to cover validation. No environment or filename inference.
- **Resources (5).** Reused `DistributionData` and verified package role/deferred-input flags. Three media locations remain sourced (one selected, two local installer records). Plan **1 → 3** with Metadata attribution. Three matching Depot SID paths shown once as supplied at origin, **zero** applied files established. No propagation of local SASHome, SASConfig, Grid/LSF or Process Manager paths. Identity inputs were present.
- **Evidence limits.** No matching Depot `order_data/<order>/order.xml`, root/additional or Deployment Manager copy, `install_doc/<order>/soi.html`, attributed order mail or equivalent commercial Metadata evidence in these captures. No dedicated SOI mapping established. Order Date, description and ship-event revision remain unavailable. Existing `parse_order`, `SummaryData.order_field` and `EngagementData.media_revision` retain the order/media joins. Never substitute media time or installed maintenance. No Collector change. Defer only the v5.2.58-specific gaps described below.
- **Validation.** 104 focused synthetic checks passed, including original template fragments, commercial attribution, conflicting and foreign evidence, timestamp guards, source ownership and Single Machine behaviour. Five generation cases excluded. Private checks were read-only projections, no complete document, Collector, full suite, deployment or CI. The earlier **597.29 s** replay remains the performance baseline.
- **Pending at that checkpoint, superseded above.** Participant mapping (2), component ownership, distinct file rows and repository links (7–9), applicability and URL selection (10, 15–16), account and group scope (13–14), startup branches and dependencies (11, all 4.x.10, deferred). Recheck visible layout and pagination separately when authorised. Preserve the existing dynamic sections, performance, progress and non-blocking logo changes.

## Release and working tree

- Before this release, production ran `7b61707` on `main` (processing progress). Coolify webhook deployment `tr0sfr8c0hgdivrp6gcc4cus` finished. Health returned HTTP 200 with `{"status":"ok"}`. CI **failed** with 2 failures and 4,602 passes. The Open XML SDK step was skipped. [Run 49037024466](https://github.com/porpam82/ViyaDocSAS/actions/runs/49037024466)
- Successful baseline on `2bfda4a` in 32m 44s. Pytest had **4,600 passed, 9 skipped, 3 deselected**. Microsoft Open XML SDK passed **20/20** checks on untouched SAS 9.4 and Viya DOCX outputs. Node.js deprecation maintenance is deferred. [Run 49033657742](https://github.com/porpam82/ViyaDocSAS/actions/runs/49033657742)
- Release commits on `main` cover logo fallback (`11e38a9`), alias lookup performance (`a0139a8`), architecture and Grid roles (`c9b4dd7`), hostname identity (`61f8b42`) and focused CI fixes (`f30ceee`).
- Private inputs are the three original archives under `/home/sas/private-collections/<customer>/` (owner-supplied directory, name redacted) and the untracked `collectors/sas94/SAS94-RESULTADOS_SingleMachine/`. Keep both read-only, local and out of staging. Never put customer content, extracted values, configuration or reports in Git, tests or this handover.

## Focused CI follow-up

- The frontend validation-error fixture now supplies the same progress context as the route. The test wait helper reports elapsed time and last observed stage on timeout. Existing assertions and the 20-second deadline per wait remain unchanged.
- Only the two failures from run 49037024466 were run locally against the working tree including the alias index in the parity container. **2 passed in 40.02 s**. The five-machine Grid test took 38.78 s across both generations and the edit/history checks. Both waits passed. The earlier CI delay did not reproduce and its cause remains unconfirmed. No production changes in this follow-up.

## Local logo fix and real replay

- On `7b61707`, two attempts stopped after extraction because `LogoUnavailable` escaped the branding adapter before Word generation. Catalogue labels persist only on publication, explaining the blank customer. Production retained only the error category. An independent request reproduced HTTP 200 with an error page lacking an eligible header logo.
- **Logo correction.** Continue with the approved missing-logo placeholder and show a sanitised warning after publication. Retain public HTTPS and same-host checks, bounded retrieval and decoding, source locator and hashes, validated offline cache, manual fallback and resource errors. Six focused tests passed, including authenticated retry from three saved archives, metadata, Multi-Tier detection, warning, Word download, invalid image/cache, fallback, cache reuse and network restrictions.
- The owner supplied the optional LSF installation path offered by Collector **v5.2.58** for Compute. The three original captures confirmed customer, environment, document author and website. The isolated replay continued without a logo into Word generation. It was manually stopped at **30m 22s** with no DOCX or published version. The bottleneck was subsequently isolated below. The default worker budget is 1,800 seconds. The production override is unverified.
- **Pending validation.** A production retry using the saved archives remains unverified. The controlled local replay below verified publication and the warning.

## Local follow-up · 12 December

- A bounded in-memory Word sample located repeated full fact scans in `ConfigurationData.belongs()`. The dominant caller was the per-host configuration filter in `LogData.report_projection()` (log_locations.py:776). An isolated log probe counted 71,614 cross-host lookups there. At 25.97 ms per scan the estimated cost of that filter alone was 31 minutes. This is a measurement-based estimate, not a trace of the interrupted run.
- Reused the generation resolver's fact-key index for alias candidates. Status, scope and manual evidence are still evaluated on each lookup. Mutable review keeps its scan fallback. Indexed lookups averaged about 7 µs and the full host-membership filter took 0.273 s locally. No timeout change or full replay. End-to-end completion remains unverified.
- Catalogue labels combine existing evidence-based tier classification with Grid. Keep legacy Grid labels and partial or conflicting deployment handling. Architecture matches accepted scheduler records to uniquely named machines, preserving multiple roles and manual overrides. The local v5.2.58 evidence confirmed both LSF roles. No Collector or service table changes.
- Identity preparation now accepts an installer short name when uname and hostname -f agree on the FQDN and the original installer pairing verifies it. Restricted temporary manifest preparation passed on the original archives. No final Word, SVG, PDF or publication approval.
- 15 focused tests passed across catalogue, scheduler roles, identity, component scope and resolver indexes. Git diff whitespace check passed. Private inputs remain local and untouched.

## Current performance baseline · controlled local replay · 12 December 2026

- One authenticated upload of the three original v5.2.58 archives through the local production image with current application code, isolated database and storage, read-only originals, external network disabled, normal worker limits (1,800 s and 2,048 MiB). Worker completed in **597.29 s (9m 57s)**. First authenticated complete status at 598.09 s from upload start. No Collector execution or production changes. This supersedes the pending local replay above. Live production remains unverified.
- Observed wall times in seconds, using worker instrumentation and 30 s operation samples. Archive payload extraction 1.75, evidence parsing/validation/consolidation 386.06 (combined extraction stage 387.81), report preparation including branding and identity 26.49, Word construction before pagination 83.52, Writer/UNO pagination 9.68, final DOCX checks and mapping export 47.14, publication path preparation 5.71, worker verification 1.33, evidence storage 18.50 and publication 17.08. Minor differences from total reflect stage transitions and rounding. Long parser waits were successive original files. No timeout change.
- Catalogue customer and environment matched original evidence. Word contained sourced customer, environment and author. Multi-Tier + Grid, three unique machines. Compute had configured database and middle-tier components as well as both observed LSF master and execution roles. No duplicate chapters. Three installation blocks and three machine chapters, all 30 subsection labels matched their respective machine. All 57 configuration rows matched the host mappings. Three independent Service Created tables at 4.1.10, 4.2.10 and 4.3.10 matched their host-scoped fields. Inventory content unchanged and still pending owner review.
- Missing-logo placeholder and visible non-blocking warning confirmed. Final DOCX/SVG identity passed. Both Writer passes agreed on 66 pages and 66 TOC links. All measured DOCX package parts matched the download. Local version 1 published, authenticated HTTP 200 download identical to stored bytes. Application classification **valid_draft**. No final customer delivery or live-site logo test. Private artifacts retained locally outside Git.

## Original presentation and identity findings

- Distributed Metadata, Compute and Middle-Tier roles establish Multi-Tier. Grid also has direct evidence. The catalogue displays only Grid and obscures tier distribution. Preserve both dimensions.
- The architecture reports a generic Grid role. Captured `lsid` and `bhosts` identify Compute as the LSF master and an available execution host. Distinguish those roles using attributed scheduler evidence.
- All three original FQDN captures agree with the installer records. On Compute, `uname -n` returns the FQDN. The identity gate treats the installer's paired short name as a different machine despite matching `hostname -f` and installer FQDN. Preserve the gate and distinguish aliases from machine identities. Follow `AGENTS.md` and `docs/sas94/HOST_IDENTITY.md`.

### Multi-Tier review · accepted Single Machine reference

The owner-supplied SAS 9.4 Pre-production Post-Engagement Implementation Report v1.00 (Closed) is the accepted functional output reference alongside `SAS94_Installation_Report_Template.docx`. Reviewed locally against the saved three-machine v5.2.58 publication, its mappings and historical section decisions. The owner’s consolidated [16-point checklist](docs/sas94/REPORT_RULES.md) now governs this review. The closed DOCX establishes presentation, not how each cell was produced. Its values and row counts are never defaults.

**Original diagnosis before correction.** `evidence._adapt_collection` leaves catalogue FQDNs empty. `Resolver.same_host` consequently misses independently verified short/FQDN pairs even though the final identity gate passes. In a read-only comparison, supplying only the verified pairs to the existing resolver recovered port, web and root records. Reuse those unique host-scoped pairs for matching while retaining original scope keys, aliases, conflicts, manual answer keys and chapter order. Never infer ownership from a DNS suffix or query host. Preserve one host context per machine across all architectures.

| Review topic | Evidence and smallest recommended action |
|---|---|
| Software Order | `SoftwareOrderData._observed` rejects the whole number field when SETINIT groups lack commercial orders. Supplying only the existing SID groups confirmed the number. Exclude runtime rows from commercial number resolution only. Keep distinct supplied groups, conflicts and runtime products. Date requires matching commercial evidence. Historical key inclusion was case-authorised. Keep withholding by default. |
| Release revision and Internal Reference | `SummaryData.order_field` and `LicenseData.internal_reference` already join registry and matching order media. The saved inventory marks order.xml unavailable within selected roots. No matching ship event. Use existing order intake when available. Do not manufacture a revision. |
| Site rows | Closed Word omits Contracts Site Number in order and licence tables and the redundant order Site Number, retaining support sites. The template and earlier section specs retain commercial fields. No proof of automated removal. Align visible rows and coverage in `software_order.py`, `licensing.py` and shared rendering, preserving underlying evidence and distinct support identifiers. |
| Installation resources | `DistributionData.path/recorded_media` resolves media on all hosts. Only one selected plan, no accepted host-specific installation SID selection. Metadata-only prompting is intentional. Reuse recorded response paths or attributed answers per installation. A discovered licence file alone does not establish which SID was used. Historical plan answers were attributed. |
| Root and technical path highlighting | Verified pairs recover Compute session SASROOT through `SummaryData.resolve`. No equivalent Foundation proof on the web tier. Two exact Foundation configuration paths are already inventoried but shown as inferred. Reuse the host-bound file evidence for existence, separately from active use. Keep unverified defaults yellow. GENERAL_SUMMARY v27 records owner confirmation. The current Collector gates several path scalars on extracts mode. |
| Key Configuration Files | `ConfigurationData.groups/path` already produces 57 rows, 39 confirmed, 8 inferred and 10 missing. Pairing alone did not change those statuses. KEY_CONFIGURATION v34 used an owner-bound inventory. Reconcile exact component/file evidence or attributed confirmations only. |
| Repositories | `RepositoryData.assigned/report_rows` yields three visible locations. Three properties lack established owners. Pairing alone did not add rows. Reuse AssociatedMachine and component links when supplied. Preserve the December omission rule for unresolved optional paths. The eight reference entries were sourced separately. |
| Ports and Web Application Server | `RemainingData.ports/webapps`, `port_assignments.py` and `report_metadata.py` already implement the joins. Verified pairs matched 44 previously unmatched connection hosts and the web container. Existing methods returned 97 port rows versus 20 and 19 product mappings versus zero. These are diagnostic results, not delivery counts. Retain ownership, registry and enablement checks. Do not target the reference's 64 and 15 or substitute WAR counts. |
| Services | `service_configuration.startup_rows` and `remaining_sections.render` still yield one populated row per machine after pairing. Saved diagnostics show unresolved controller branches and source effects on all hosts collectively. Historical SERVICE_CREATED records owner-confirmed membership and reference operands. The closed table has 11 rows with five blank dependency cells. Preserve the separate pending inventory decision below. |
| Accounts and solution | `identity_data.py` and `account_rules.py` already produced 16 sourced account rows. Compare purpose and ownership, never transfer identities. `RemainingData.va` and `solution_configuration.py` lack confirmed solution properties here. Candidate markers do not prove applicability. Use the existing product and mode checks before filling or suppressing rows. |

**History and scope.** The host catalogue, matching and order grouping behaviours trace to checkpoint `8c6b7d1`. Commit `0994c76` separated runtime licence display without resolving commercial aggregation. No later regression was established. CLI and browser share `processing.load_collections/generate`. CLI targeted revisions, additional order inputs and manual confirmations can change output. No browser-only renderer defect was demonstrated. Keep Collector v5.2.60 unchanged. Defer v5.2.58-only gaps in public Usage, selected helpers, startup directories and backup projections. Do not attribute all missing service membership to version differences.

Existing test anchors in `tests/test_sas94_*.py` include software_order, installation_distribution, general_summary, port_assignments, remaining_sections, repository_location_contract, service_configuration and solution_configuration. The initial review was read-only. The implementation and validation below supersede its recommendations where indicated.

## Approved behaviour and completed checks

- The owner accepted upload, extraction, generation, Word download, automatic logo acquisition, corrected proportions and TOC page numbers. Intake asks only for installation name, platform and one or more archives. Resolve metadata and topology from evidence, never archive count. Keep uncertain tiers and partial hosts explicit. Retain sourced review, justified edits, supplementary uploads, website correction and exclusion of incompatible archives with originals preserved. Plain-string conflicts open correctly.
- Viya 4 combines compatible captures for one namespace using shared UID or observed application host. Preserve report fields, node roles, components, licence evidence, conflicts, historical versions and operator labels. Focused browser, intake, review and immutable Viya download checks passed.
- Progress uses authenticated polling of worker events for extraction, Word, verification, evidence storage and publication. Elapsed time starts at claim, survives reload and resets on retry. Keep sanitised errors, CPU and wall-clock timeouts and publication gates. Four focused progress tests passed. Full production acceptance remains pending.
- Center logos within the existing cover slot without cropping or distortion. Writer verified 4:1, 1:4 and 1:1. SAS CLI and web share Writer/UNO pagination, measured clickable TOC caches and disabled on-open field updates. Preserve heading bookmarks, original styles and removal of redundant blank paragraphs and page breaks. Earlier browser validation confirmed identical stored/downloaded bytes, integrity, logo provenance and 42 TOC links across 66 Writer pages. Native Word Navigation remains unconfirmed.
- Keep the entire JVM Change Text cell yellow for complete and partial heap settings, including source units, observed label and file-specific missing-option qualifications. Show the resolved PostgreSQL log filename once and retain the directory internally as `directory_covered_by_configured_file`. Keep unmapped WARs internally with host, instance and path as `unmapped_deployment_artifact`. Mapped WARs show logical name and exact destination in a non-splitting row.
- Preserve distinct licence evidence, grouped log destinations, historical configuration exclusions, LASR applicability, host-scoped vaults, confidentiality and DOCX integrity gates. Keep approved section specifications under `docs/sas94/`. Retain both CI dependency locks, Collector output, byte guards and BusyBox awk/GNU awk/mawk portability. All 81 prior failures and 27 related checks passed locally.

## SAS 9.4 sections 4.x.10 · Services Created

Owner authorised evidence-backed corrections on 12 December. Preserve `docs/sas94/SERVICE_CREATED.md` and the qualifications in `service_dependencies.py`, `service_configuration.py` and `service_order.py`.

- Build per host, configuration level and instance from selected startup branches, controller guards and local scripts. Separate Web Application Server and Cache Locator instances and Deployment Agent from the controller. Show incomplete inventory. Scope exclusions to reviewed cases.
- Trace actual `<level>/sas.servers`, invoked pre/mid scripts, sourced `level_env*.sh`, service scripts and matched OS units. Retain host, path, hash and locator. Exclude historical backups. Verify Deployment Agent's `<SASHome>/SASDeploymentAgent/9.4/agentadmin.sh` and operands `start, stop, stat up` against installed scripts. Select Environment Manager's helper via sibling `conf/rollback.properties` and literal `set.HQ_AGENT_BUNDLE`. Keep clean product names and verified operands. Derive Run As from effective process or matching execution configuration, separately from management-script identity.
- Local configuration takes precedence. Distinguish systemd Requires, Wants and After. Apply SAS Table 6.1 only to evidenced versions and components. Separate prerequisites, recommended sequence, full-functionality guidance, none listed and unknown. [SAS guide](https://go.documentation.sas.com/api/docsets/bisag/9.4/content/bisag.pdf#page=84)
- Metadata precedes OLAP, Object Spawner, CONNECT Spawner, Deployment Tester and DIP Job Runner. Web Application Server lists Cache Locator. Environment Manager needs WIP Data Server and Web Application Server for full functionality. Locator guidance depends on tier and topology. Starting it before DIP can avoid log errors.
- SAS lists none for Metadata, WIP Data Server, JMS Broker, Web Server, Environment Manager Agent, Deployment Agent and a middle-tier locator with local Web. Require instance evidence for additional relationships.
- Documented dependencies now precede ordering. Order existing prerequisite rows first. Use sourced host-specific `report.service_order` for ties, then stable inventory order. Pre/main/mid flow can inform presentation. Report missing targets, conflicts and cycles without inventing or dropping rows.

## Working boundaries

- Single agent, scoped changes and focused tests only. Reuse existing evidence. Keep SAS read-only and runtime AI-independent. Preserve CLI/web, templates, SAS 9.4 Single Machine, Multi-Tier, Grid and Viya 4. Collector execution, redesign, service controls, broad audits and report regeneration require authorisation.
- Explicit approval is required for commit, push or deployment. Preserve authentication, Cloudflare routing, SQLite, external `/data`, installations, collections and immutable versions. Coolify app `viyadocsas`, UUID `7leouze9pnqm7txkcdxs9qkb`, service `viya-reports`. Use the existing webhook and verify deployed SHA, health and CI separately. Rollback tag `backup-before-uat-20261212`. [Health](https://viyadocsas.porpamtech.com/health)

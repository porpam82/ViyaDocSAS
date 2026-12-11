## Report quality and Word integrity amendment — 11 December 2026

The owner's subsequent review makes unreadable Word content a P0 release
blocker and refines the existing section rules below. It does not reopen the
whole project audit or authorize changing the approved report structure.

- Document generation must construct valid OPC/WordprocessingML, including
  settings, relationships, tables, fields and drawings. A readable ZIP,
  well-formed XML, python-docx import or LibreOffice PDF is insufficient evidence.
  Use standards-aware Microsoft Open XML SDK checks in development/CI and a
  lightweight deterministic runtime gate before atomic publication. Native Word
  acceptance must be recorded separately and never claimed when unavailable.
- Logging locations require evidence of an actual logging destination, not
  merely a working, executable, installation or configuration directory. Do not
  blacklist directory names: a genuine configured destination remains valid.
- Use a shared local catalogue of verified SAS product aliases and component
  display names. Preserve unknown sourced names and distinct components. Keep
  original names/provenance and the complete supplied-SID cover catalogue.
- Service cells contain only names, script paths, supported public operands,
  established effective accounts and confirmed dependencies. Keep shell flow,
  line numbers, internal tags and parser diagnostics outside Word. A field's
  evidence status must not inherit uncertainty from unrelated service fields.
  Script existence alone does not establish conditional service membership;
  startup ordering alone does not establish a dependency.
- A configured relative library location is not an invalid value merely because
  its effective absolute location is unavailable. Resolve it only using evidence
  of the owning application context and execution base. Preserve host/context,
  multiple locations and credential-free database connection information. The
  owner authorizes a readable `SAS Library` header and wider first column while
  retaining the existing table style and columns.
- URL configuration validity, product identity and runtime availability are
  separate. Confirmed configured URLs need no live HTTP request and must not
  inherit yellow from an untested runtime. Deduplicate proven product aliases
  for the same endpoint; retain distinct components/endpoints. Root-only values
  require explicit product endpoint evidence, not a missing-context fallback.
- Common Vault is distinct from local deployment vaults and Metadata backup.
  A successful authoritative configuration query can establish an absent Common
  Vault as `Not configured — Local vaults are used`; a failed/inaccessible query
  cannot. Defaults require explicit labelling unless confirmed. Collect only
  necessary sanitized configuration, never backup contents or credentials.

The exact failing report must remain private and unchanged. Regression tests
must reproduce confirmed defects and inspect actual generated/downloaded DOCX
content and formatting. Preserve all earlier product-folder, configuration,
repository, log, licence-cover, capture-isolation and confidentiality corrections.
The final acceptance uses a fresh complete Collector execution, automatic web
processing, offline/repeated processing, CLI/web comparison and independent
review. No AI dependency, manual technical injection or manual DOCX repair is
part of the production workflow.

## Cover catalogue amendment — 11 December 2026

The report owner explicitly requires **every product from the supplied licence
files to appear on the cover**, with automatic continuation onto as many pages as
needed. This is the owner's decision for the existing report specification; no
additional layout approval is required to implement it.

- Include the complete supplied-SID product catalogue for the installation's
  customer and environment, consolidated across its collected tiers. Preserve
  full names, deterministic source order and the existing equivalent-name
  deduplication, retaining every contributing source and locator.
- The original 13 product paragraphs are template prototypes, **not a product
  limit**. Never truncate, summarize, replace the list with `SAS 9.4`, omit names
  to fit, or reject an otherwise valid catalogue because it exceeds 13 entries.
  A shorter manually supplied catalogue cannot suppress known supplied-licence
  products.
- Expand and paginate the cover automatically through the shared generation
  engine. Preserve the existing template's typography, static content and
  subsequent report structure. Cover-only revision and normal CLI/web generation
  must retain the same complete technical catalogue.
- Supplied-SID products remain licence evidence. Keep recorded query-session
  `PROC SETINIT` products, registry installation inventory and planned products
  in their respective evidence classes; none may silently replace or contaminate
  a supplied-SID cover catalogue. Existing missing/conflicting-source policies
  still apply; this change does not invent missing product names.
- Regression acceptance must inspect the actual generated DOCX for small,
  original-boundary and larger catalogues, including every source name and
  continuation behavior. Verify supplied-SID/session separation, provenance,
  deduplication and preservation of following sections. Test fixtures remain
  synthetic and CI must not require customer collections.

This amendment supersedes the previous 13-line rejection/no-extra-page rule in
[COVER.md](COVER.md), the page-01 mapping catalogue and historical notes below.
It changes cover capacity and pagination without reopening unrelated approved
section rules.

## Product correction amendment — 11 December 2026

This amendment records the report owner's explicit product requirements of
11 December 2026. The existing section specifications below remain authoritative;
this is not a replacement specification. Earlier dated review notes remain history.
Where they allowed the following presentation, this amendment supersedes them:

- **4.1.2:** list reliable installation locations, consolidating identical product,
  host and normalized path associations while retaining source evidence and
  meaningful distinct variants. Omit optional unresolved location rows, retaining
  products and reasons in the inventory/diagnostics. Missing mandatory information
  or absent collection coverage must remain explicit.
- **4.1.4:** a verified file location does not become uncertain because its content
  was empty, excluded or partially parsed. Distinguish observed existence, explicit
  configured locations, conventional inferred paths and inaccessible/missing files.
  Keep highlights only where the displayed value needs confirmation under its
  section rule. Other deliberately approved review highlights remain unchanged.
- **4.1.5:** location cells contain useful repository paths. Resolve relative
  values only using evidenced, same-instance bases; omit optional unresolved rows
  and retain diagnostics outside Word. Preserve mandatory backup gaps in their
  required sections, and distinguish the shared vault from Metadata backup.
- **4.1.6:** location cells contain only reliable absolute directories, files or
  filename patterns with established directories. Dynamic filename tokens remain
  valid; unresolved directory tokens, standalone patterns, appender descriptions,
  non-file appenders, configuration-source paths and diagnostic prose do not.
  Preserve active/alternative selection and component ownership in evidence.
- Across all sections, retain the original template, section structure, approved
  static prose, provenance, manual review and meaningful missing-information rules.
  Do not hide required evidence failures by applying optional-row filtering.

The runtime workflow is deterministic: Collector archives → automatic validation
and shared CLI/web processing → diagrams and existing Word template → automatic
document validation → download. Excel and web editing remain optional. Collector,
processing, descriptions, diagrams and report validation require no AI model,
service, credentials, agent or accelerator. Every technical value must have a
reproducible source mapping; missing values are never invented.

Tests must inspect generated DOCX content and highlighting, include negative
controls, and enforce this specification before publication. A valid draft with
legitimate gaps can be downloaded; confidentiality or structural integrity failures
cannot be presented as successful validation. Real customer inputs/reports stay
private; committed fixtures are synthetic.

Validation binds each dynamic field to its actual rendered occurrence. Equal
text elsewhere in the paragraph cannot substitute for that field or inherit its
evidence status. Missing-value styling must preserve other explicitly approved
review highlights, including multiline Custom Configuration values. These are
enforcement rules for the existing evidence and formatting requirements, not a
change to which values the owner requires to be highlighted.

The historical index explicitly describes some later-section work as drafts
awaiting owner review. Recovering those drafts does not establish approval; retain
their documented limitations and the existing template rather than inventing an
unrecorded decision.

## Machine identity — 15 November 2026

For all new deliveries, apply [HOST_IDENTITY.md](HOST_IDENTITY.md) and the
mandatory final Word/SVG identity check. Use the evidenced machine FQDN for
editorial identification; retain service aliases in technical configuration.
Search original sources before declaring a FQDN missing. This supersedes older
notes that preserve a short Machine Name or service alias in the Name line.

## Owner direction — finish remaining sections before joint review

The resulting v36 drafts now extend through section 11/SAS Training. Follow
[REMAINING_SECTIONS.md](REMAINING_SECTIONS.md) for field-level sources,
collector 5.2.17 guidance and explicit missing information. Earlier reviewed
Word content is retained from v35. The next owner review can resume at 4.1.7;
generation of the later draft sections does not count as their approval.

After the non-Lloyds Utilities analysis, continue through the end of both Lloyds
reports. Retain provenance and collection guidance per section; future joint
review may correct the draft. Earlier stop-before-4.1.7 notes below are historical.
Utilities informs field structure only; its values are not Lloyds evidence.

## 4.1.6 — log destinations, 11 November 2026

Use the original prose, headers and labels. Record exact source values, never
template paths. Relative names/patterns stay yellow while their absolute base
is unknown; missing destinations use To be confirmed. Do not join filenames to
conventional folders or transfer one environment's paths to another. Preserve
host/instance ownership, query/file provenance and unassigned observations.
Full and targeted generation share [LOG_LOCATIONS.md](LOG_LOCATIONS.md).
The section is awaiting owner review; stop before 4.1.7.

## Owner-confirmed path evidence — 11 November 2026

For Lloyds only, the owner confirmed the supplied plain inventory belongs to
Pre-production and explicitly confirmed the corresponding Production Lev1
paths. Use the inventory with host attribution for Pre-production. Record
Production values as provided by the owner, not as independent observations.
Retain the exact approved path list and source statement in Path_Confirmation.
This does not authorize applying the same conversion to other customers or
unreviewed paths. Accepted path evidence removes yellow for those fields;
other coverage/operational diagnostics remain separate.

## Owner authorization — Metadata backup in 4.1.5, 11 November 2026

Include a distinct `SAS Metadata Server` row for the explicitly recorded
`iomsrv.metadatasrv.backup.dir` path. This addition was explicitly requested by
the owner and extends the original row catalogue, preserving the original
introduction/table design. Never hard-code the Lloyds path or configuration
level. Keep its evidence separate from the active Metadata repository and the
SAS Deployment Backup and Recovery Tool shared vault. See
[PRODUCT_REPOSITORIES.md](PRODUCT_REPOSITORIES.md).

## Section 4.1.5 — repository mapping, 11 November 2026

Preserve the original introduction and two-column table. Combine applicable
product repositories for Single Machine; keep Multi-Machine ownership explicit.
Use selected product configuration properties, never the template example paths
or the example statement that no repositories were registered. Repeated VA
repository properties can include custom names. Equal paths are deduplicated
with all evidence retained; conflicting values remain yellow. Recorded path
configuration is not a live filesystem test. Keep provenance and collection
requirements in [PRODUCT_REPOSITORIES.md](PRODUCT_REPOSITORIES.md) and each
Product_Repositories_Mapping. This review stops before 4.1.6.

# SAS 9.4 report rules and approved mapping index

**Mandatory owner instruction, reaffirmed 11 November 2026:** follow the original
template literally. Do not add or rewrite static text, append explanations or
combine paragraphs from different example blocks without an explicit contrary
instruction from the owner. A value being correct does not authorize adding a
new paragraph for it. Diagnostics and collection guidance belong outside the Word.

The v29 correction restores the exact original 4.1.2 paragraph and removes three
path paragraphs incorrectly transplanted from the separate no-registry example.
The table leads directly to 4.1.3, as in the original. All sourced product/path
rows remain, sorted as specified by the original paragraph. See
[PRODUCT_FOLDERS.md](PRODUCT_FOLDERS.md).

Latest generated section awaiting owner review: **4.1.4 Key Configuration Files**.
See [KEY_CONFIGURATION.md](KEY_CONFIGURATION.md) for source selection, missing
path rules, collector coverage and the v31 validation. Only 4.1.4 changed in v31.

Previously reviewed section: **4.1.3 SAS Product Hot Fixes installed**.
[HOTFIXES.md](HOTFIXES.md) records the source fields, Shell collection method,
grouping/sorting rules and v28 validation. Use only host-bound registry hotfix
identities; preserve individual source references when removing display
duplicates. Retain the original two standard paragraphs and table design.
Registry presence does not establish the application date or operational state.
Those hotfix contents remain unchanged in the 4.1.4 revision.

This register consolidates the report owner's instructions for reuse across
customers and environments. It is maintained alongside each page review. The
code and the page-specific mappings below identify what is already implemented;
this document does not certify unreviewed pages or live SAS operation.

## Required automatic selection for section 4.1.4

The owner requires the report process to determine deployment topology from the
submitted collection and its recorded declarations, then select the applicable
original-template configuration fields automatically. This must not depend on
manual report assembly for each customer.

Physical topology and logical roles are distinct. A Single Machine deployment
consolidates all applicable original tier specifications for the components on
that machine. A Multi-Machine deployment scopes each server section to that
server's discovered components, including hybrid servers with several roles.
Remove only duplicate product/path associations; retain distinct configurations.
Preserve original static text, table design, source provenance and yellow missing
dynamic values. Do not introduce explanatory prose into the report.

One submitted server package alone cannot prove Single Machine. Use the recorded
All-in-One declaration or sufficient environment evidence; conflicting or
incomplete topology must be flagged for confirmation instead of guessed.

Implementation status on 11 November 2026: `key_configuration.py` selects the
original tier specifications from host-bound components and declared roles,
using `DeploymentData` for topology. Both full generation and targeted revision
use this logic. An explicit All-in-One declaration establishes the expected core
tiers; Single Machine alone does not prove that every core component exists.
Lloyds v31 uses the owner's case-specific request to combine those tiers. Each
environment now has 33 mapped paths: one owner-confirmed Foundation path,
three explicit Web configuration-directory references and 29 standard paths
derived from evidenced roots. Derived paths remain yellow and `inferred`;
unknown roots still produce `To be confirmed`. Do not describe inferred paths
as observed files. Unknown components and unassigned Metadata objects remain
explicit in diagnostics. The mapping retains the evidence and collection check
for each line; this is partial verification despite having no blank paths.

WebAppServer rows are dynamic: discover each instance from its own component
record or literal `CATALINA_BASE`, then repeat the applicable original file
specifications. Never hard-code Lloyds' 1/2/12 instances or its total row count.
Keep 13/14, custom names and replica suffixes distinct. The source filenames,
paths and verification status remain attached to each instance. See the
variable-instance tests and rule in [KEY_CONFIGURATION.md](KEY_CONFIGURATION.md).

The collector-to-report contract is automatic: discover the accessible local
components, verify actual paths/readability, collect supported technical
content with source coordinates and report gaps explicitly. An inferred path
is not a substitute for collection. A source-backed file path can fill 4.1.4
without an operator confirming each conventional location manually. Unknown,
unreadable, excluded and unparsed files must retain their limitations.

Environment-wide completeness requires the relevant packages from every host.
Metadata may describe remote components, but a local scan does not verify their
files. Each page review must record required fields, collection rules and
resolver coverage; the current 4.1.4 tests do not certify all report chapters.

## Rules applying to every customer

| Topic | Report-owner rule | Implementation / detailed mapping |
|---|---|---|
| Reference template | Preserve the original structure, static prose, tables and formatting. Substitute only environment-specific values. Do not rewrite static wording, punctuation or spaces. | [Template contract](TEMPLATE_CONTRACT.md); reviewed prose catalogues in `app/platforms/sas94/assets/engagement-standard.json` and `installation-standard.json` |
| Evidence | The example Word document supplies presentation and designated static prose, never installation values. Do not invent missing values or borrow them from another environment. | Platform resolvers and per-delivery collection/mapping files |
| Language | Report text and new reusable mapping/guidance documents are in English. User-facing conversation may be in Portuguese. | Reviewed page modules; unreviewed legacy content still needs review |
| Missing information | Preserve the sentence/table and highlight only the missing dynamic value as yellow `To be confirmed`. Record conflicts rather than selecting an arbitrary source. | Reviewed resolvers and focused formatting tests |
| Diagnostic prose | Source discrepancies, collection limitations and technical diagnostics belong in the evidence/mapping files; they must not replace original standard report paragraphs. | [Page 10 text correction](PAGE_10_TEXT.md), `installation.py` |
| Provenance | Retain the field, value, source file or command, source host when established, hash, line/XML locator, status and transformation. Distinguish manual assertions, planned values, installed components and observed operation. | `collection.json` and per-delivery `Page_*_Mapping.json/md` |
| Customer and environment | Use the collector/project answers. A licence site name, hostname or example customer cannot substitute the report customer. | [Cover](COVER.md), [Document History](PAGE_06.md) |
| Deployment type | Only `Single Machine Deployment` or `Multi-Machine Deployment`. Consolidated observed hosts may prove multiple machines. A single sample or local role selection alone cannot prove complete single-machine scope. Explicit All-in-One selection declares that scope. | `deployment.py`, `cover.py`; [cover mapping](../../app/platforms/sas94/assets/page-01-mapping.json) |
| Cover products | Include all products from supplied licence files across the installation's tiers, remove equivalent duplicate names and retain full names/source order/provenance. Automatically continue the cover across pages; no 13-product cap, summary or omission. Keep session SETINIT products separate. | Cover catalogue amendment above; `cover.py`; cover mapping |
| Licence tables | Preserve order/site/platform context. Deduplicate within the same group; do not combine conflicting renewals or fill one tier from another tier's licence. | [Licensed Software Components](PAGE_09.md), `licensing.py` |
| Customer logo | Ask for the official customer website in the collector. Obtain the logo on the report workstation with source attribution; preserve its original report position. Missing logos remain explicit. | `branding.py`; cover mapping |
| Document name | `SAS® 9.4 CustomerName - Environment - Post-Engagement Implementation Report v1.00`; the Document Name equals the published filename stem. | `document_history.py`; [Document History](PAGE_06.md) |
| Author and reviewer | Ask for Document Author in the collector. Reviewed By uses that same name and source. Do not infer either from Linux/SAS accounts. | `document_history.py`; collector dialogue |
| Version | Use `1.00` for the current agreed report workflow. | `document_history.py` |
| Document History dates | Default to the recorded extraction month/year in English, highlighted yellow for visual verification. An explicit attributed date may override it. A default date does not prove review or delivery. | `document_history.py` |
| Distribution | `SAS Project Team` and `(Customer) Project Team`, one row each. | `document_history.py`; no messages are sent |
| Engagement date | Reuse the Document History month/year and its yellow visual-verification marking. | [Engagement Summary](PAGE_08.md), `engagement.py` |
| Standard section 3.3 | Keep the designated original prose; change only customer, environment, installed SAS release and its evidenced revision. Retain the specifically requested single space after the customer in the preparation paragraph. | `engagement-standard.json`, `engagement.py` |
| Software order / Depot | Use matching order evidence. Customer comes from the project answer; Depot occupied space comes from measurement of the selected directory, not a copied example size. | [Software Order](SOFTWARE_ORDER.md), `software_order.py`; collector Depot measurement |
| Standard 3.5 / 3.5.1 introductions | Keep every static word and space. Substitute only the recorded installation account, environment, installed SAS release and matched media revision. Missing fields do not remove the sentence. | [Page 10 text correction](PAGE_10_TEXT.md), `installation-standard.json`, `installation.py` |
| Installation account | Use registry `install_user` with appropriate host scope, or an attributed installer answer. The collecting user is not an installer substitute. | `installation.py`; existing collector `sas.installer_recorded` projection |
| Hardware | Use Linux observations on the source machine. CPUCOUNT and licensing fields are not physical CPU/core measurements. | Existing Linux collector and source mapping |
| General Summary | Preserve labels/prose; display CPU Model name in Processor Speed, cores only in CPU Count, and observed hypervisor vendor for virtual machines. Include all disk rows/columns. Scope order/authentication evidence correctly. Missing values and unverified SASHome-derived conventional paths are yellow. | [General Summary](GENERAL_SUMMARY.md), `general_summary.py` |
| Web authentication default | Display `SAS Authentication` in yellow until explicitly confirmed. Keep SAS BI Web Services responsefile settings as separate observations; do not use them to validate the default. Confirmed paths lose yellow only for the host/customer whose owner supplied the confirmation. | `general_summary.py`; host-specific operator assertions |
| Collector | POSIX Shell, no required Python on the SAS host; user chooses the results directory. Discover accessible components regardless of the initial role selection; retain unknown/custom components and limitations. | [Collector guide](../../collectors/sas94/README.md), [file inventory](SHELL_FILE_INVENTORY.md) |
| Incremental review | Review one logical template section at a time. Record original-template page identity separately from rendered PDF page numbers. Preserve previous deliveries and unrelated content. | Page-specific revision commands and preservation tests |

## Case-specific answers are not reusable defaults

The following belong to the current Lloyds case and must not silently populate
another customer or a new environment:

- Customer name and official website supplied for Lloyds.
- Author/reviewer Paulo Morgado: another collection asks for its own author.
- The explicit Single Machine declaration for the two reviewed environments.
- The specifically requested current extraction/document month.
- The provisional Depot size previously requested for this case; new collections
  should use the measured selected directory.
- Hosts, installation paths, configuration levels, orders, site numbers,
  installation accounts, releases/revisions, products and logos.
- The explicit instruction to display the matching order's Installation Key in
  the current document. Keys remain out of ordinary mapping/diagnostic output;
  a future case must use the supported explicit inclusion mechanism and its own
  matching order evidence.

Case inputs, declarations and actual source-to-value mappings remain under
`cases/sas94/<case>/`, not in the reusable prose catalogues as defaults.

## Reviewed section index and current limits

| Original template page / section | Reusable mapping | Per-delivery mapping |
|---|---|---|
| 1 — Cover | [COVER.md](COVER.md), `assets/page-01-mapping.json` | `Page_01_Mapping.json/md` |
| 6 — Document History | [PAGE_06.md](PAGE_06.md), `document_history.py` | `Page_06_Mapping.json/md` |
| 7 — Software Order | [SOFTWARE_ORDER.md](SOFTWARE_ORDER.md), `assets/software-order-mapping.json` | `Software_Order_Mapping.json/md`; existing reviewed deliveries also retain `Page_07_Mapping.json/md` |
| 8 — Engagement Summary | [PAGE_08.md](PAGE_08.md), `assets/engagement-standard.json` | `Page_08_Mapping.json/md` |
| 9 — Licensed Software Components | [PAGE_09.md](PAGE_09.md), `licensing.py` | `Page_09_Mapping.json/md` |
| 10 — Architecture | [PAGE_10.md](PAGE_10.md), `architecture.py` | `Page_10_Mapping.json/md` |
| 10 — 3.5 / 3.5.1 introductions | [PAGE_10_TEXT.md](PAGE_10_TEXT.md), `assets/installation-standard.json` | `Page_10_Installation_Mapping.json/md` |
| 11 — Per-host Installation Distribution | [PAGE_11.md](PAGE_11.md), `assets/installation-distribution-standard.json` | `Page_11_Mapping.json/md` |
| 4.1.1 — General Summary | [GENERAL_SUMMARY.md](GENERAL_SUMMARY.md), `assets/general-summary-standard.json` | `General_Summary_Mapping.json/md` |
| 4.1.2 — Product Bundle installation folders | [PRODUCT_FOLDERS.md](PRODUCT_FOLDERS.md), `assets/product-folders-standard.json` | `Product_Folders_Mapping.json` |
| 4.1.3 — Installed hotfixes | [HOTFIXES.md](HOTFIXES.md), `assets/hotfixes-standard.json` | `Hotfixes_Mapping.json/md` |

The reviewed field/prose rules are shared by full generation and targeted
revision; they are not one-off edits of the Lloyds documents. Tests exercise
other/synthetic customer inputs, missing data, conflicts and preservation of
unrelated Word content. Per-page documents record the actual test results; the
page 11 review passed 45 focused tests. This is not a complete production or
live-SAS certification.

The per-host installation review preserves the original `Role (hostname)`
heading and full introductory sentence. Resource paths require scoped evidence
or attributed answers, and every distinct host-bound registry name is retained
in its original product-list paragraph style. A SID parent directory alone does
not establish the Depot location. These rules are shared by new environments.

Prefer the collector's `Deployment Plan` answer (`sas.paths.plan`, normalized to
`sas.plan_file` with operator evidence), or an attributed record for that host.
When no selection is supplied, a host-bound responsefile `CUSTOMIZED_PLAN_PATH`
may fill the recorded installation path. This does not override failed or
conflicting actual selections and does not claim a new filesystem/content check.
Collect the selected file before the general scan; retain its sanitized content,
original path, hash when supported and read/parse/export status. Path selection
and successful content collection are separate observations. Unresolved values
remain yellow; offline staging paths never become installed paths.

Approved on 11 November 2026: keep Products from the installation registry;
DocB application names do not replace this list. Recorded Depot fallback uses
`sas.startup.location` and `os.localhost.host.name` from the same installation
file, bound to the report host by exact identity or a scoped, sourced operator
alias declaration. Never infer a Depot from a SID parent path or bind unrelated
files globally. Production v24 applies this rule using the owner's confirmation
that `appluva860` is the hostname and `trnvaprd` its alias.

Historical review status: the entire remaining report had not yet completed this page-by-page review.
Legacy paragraphs, headings and mappings outside the reviewed scope may still
need correction. The architecture renderer is explicitly partial: it does not
yet render the entire discovered-component graph. At that review stage, layout
limits included the original cover's 13 product lines and the diagram's four
host cards. The cover limit and its approval prerequisite are superseded by the
explicit cover catalogue amendment above; this historical note must not block
automatic cover continuation.

Preserving the template is the general rule. The previously documented page
break before 3.4 is a specific layout correction to prevent the original-sized
floating diagram being clipped; it is not permission to redesign other pages.

## Update procedure for each next page

1. Compare the original page/section and separate static prose from dynamic slots.
2. Record each dynamic slot's source, collection method, scope, transformation
   and missing/conflict behavior in its page mapping.
3. Record new report-owner rules here and in the owning catalogue/resolver.
4. Change the collector only when the required evidence is not already collected;
   otherwise document the existing command/file/field used.
5. Exercise the reusable generation logic, verify unchanged static text and
   formatting, and produce a new case delivery with actual provenance.
6. Mark implemented, partial and unreviewed behavior accurately. Never turn a
   current case answer into a global default.

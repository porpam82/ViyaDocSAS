# Application architecture

This is a checkout/container application with Viya workflows, SAS 9.4 evidence/report commands and one HTTP interface. The existing `app.main:app` execution contract remains stable. No wheel distribution or plugin framework is required.

## Dependency direction

- `app/web/` handles HTTP, cookies/CSRF, request validation and presentation. Its HTML/static files are owned by that component.
- `app/jobs.py` owns queue polling, recovery, version persistence and retention; it calls shared workflow operations for attachment preparation and rendering.
- `app/cli.py` parses arguments and presents results. `app/workflows.py` preserves the direct-report and attributed source-review operations, sharing attachment preparation and rendering with the worker.
- `app/platforms/viya4/` owns Kubernetes/get-k8s-info/ARK interpretation, the Viya field catalogue, source resolution, template positions, report construction and platform validation.
- `app/platforms/sas94/` owns allowlisted SAS94 parsers, source identities, fact validation/consolidation, the template catalogue, missing-field resolution and experimental report generation. Its CLI is exposed through `app.cli sas94`; it does not silently extend the Viya web installation schema.
- `app/documents/` owns reusable OOXML, XLSX serialization and OLE embedding. `app/source_files.py`, `app/redaction.py`, `app/questionnaire.py` and `app/provenance.py` supply shared mechanics and types. These modules must not import a platform implementation; an architecture test enforces that boundary.

The Viya archive adapter specifies the required collector layout to the shared bounded reader. The XLSX engine accepts an explicit schema; Viya applicability, legacy workbook behavior, labels and choices stay in the platform wrapper. The renderer and validator share Word primitives and a template contract. The renderer calls the validator after writing the document; the validator no longer imports the renderer, removing the previous cycle.

## Compatibility boundaries

`app/platforms/viya4/deployment.py` retains its established function names while owning ARK data. Names were not changed merely for visual consistency. The platform questionnaire exports the prior workbook API; shared schema and merging are implemented separately. The current platform is selected explicitly, rather than through an unused registry.

Legacy serialized styles, workbook format identifiers and provenance strings remain unchanged. References beginning with `app/product_table.py:`, `app/report.py:` or `app/collector.py:` identify existing provenance rules; they are not imports or runtime filesystem lookups. Renaming those strings would change historical content attribution. The original `Viya*` OOXML style identifiers and `viya-missing-fields-v1` format are also compatibility contracts.

The two Viya CLI operations remain distinct. `review` recovers adjacent incremental provenance and can compare explicitly authorized mixed sources; `generate` preserves its direct import behavior. SAS94's subcommands use their own evidence and answer formats, without changing these Viya contracts.

## Resources and state

Controlled Word resources stay visible under `report-templates/<platform>/`. The Viya template's filename/bytes are preserved. SAS94 has a neutral template and a complete structural contract under its profile's assets. Private filled references are not runtime resources. The documentation catalogue belongs to the Viya profile and the OLE icon to document embedding. `REPORT_TEMPLATE` remains the Viya override; the SAS94 CLI has `--template`, requiring the mapped structural contract.

Private cases are operator-managed. The SQLite database and web uploads/versions are service-managed and follow the existing six-month retention policy. Diagnostics are generated evidence. Historical preservation is outside the working repository. These different lifecycles are described in [STORAGE.md](STORAGE.md).

## Operator collectors

`collectors/sas94/` owns the standalone POSIX Shell/AWK Linux collector and its SAS templates; previous Python and Windows PowerShell collectors remain available for compatibility. They collect direct host, configuration, runtime and metadata evidence; they are neither maintainer utilities nor application-side report extractors. The primary Linux entrypoint is `sh collect_sas94.sh`; neither Python nor application dependencies are required on the collection host. `scripts/` remains reserved for repository maintenance.

Collectors do not import the Python application, execute its report workflow, use `Instructions.html` or consume the filled Word example. Source paths are read-only; each run writes a new output directory. Private results belong in `cases/<platform>/<case>/input/`, not beside the source scripts or under `app-state/`. The Docker allowlist excludes collectors and tests. The [collector guide](../collectors/sas94/README.md) documents execution, omission rules, limits and the difference between a completed query and complete deployment visibility.

The Linux v5.1 interactive entry point owns identification, discovery, scope confirmation and launching the two adjacent SAS templates in separate batches. Roles are hints; the separate discovery library and classifier inventory components before deciding which evidence to extract. When credentials are supplied, the read-only Metadata batch runs during discovery so its findings can be reviewed before the final collection confirmation; its output is reused afterwards. The entry point asks for an operator-selected output directory and Metadata connection, accepts the password through hidden terminal input, and creates a private transient driver instead of putting credentials in process arguments or the environment. As of 5.2.63 it defaults to private source files and read-only outputs using the existing original-file index. JSONL records provenance, observations, restricted projections and omissions. The Collector writes the manifest and TAR (gzip optional) and removes its scratch directory. The server checks package integrity and source bindings before interpreting files and commands. Explicit extracts remain supported. Failure, timeout, missing SAS or incomplete query evidence produce explicit partial/not-run results. The previous Python collector retains its compatibility interfaces; the Shell command exposes its own explicit noninteractive/offline options.

This execution boundary is a fresh local UTF-8 batch with installation autoexecs disabled and private WORK/SASUSER. Runtime evidence is scoped to that session; it does not assert equivalence with an existing Workspace or run sessions on a remote Metadata host. The collector checks query outputs as well as process exit status. Simulated executable tests establish orchestration behavior; real SAS logging, procedure capture, authentication and visibility require target-server acceptance. No application module, generic execution framework or Docker dependency is needed for this operator workflow.

The v4/v5/v5.1 `sas94-shell-collection-v1` envelope is read by `app/platforms/sas94/shell_collection.py` on the analysis machine. The bounded reader verifies tar paths/types, payload declarations, sizes and available SHA-256 values without extracting archive paths. No-hash packages retain an explicit unverified state; locally computed package fingerprints never become claimed original-file hashes. Exact repeated observations retain payload coordinates, and duplicate-source diagnostics distinguish repeated fields from different physical file origins. It delegates fact normalization to the existing SAS94 adapter.

The earlier `sas94-collection-v1` envelope preserves per-command/file observations; the application converts it to `sas94-evidence-v1` facts, hosts and inventories. Keeping these schemas separate avoids shipping app dependencies to old SAS servers. Small parsers exist in both runtimes for this reason; integration tests validate interoperability. Collection manifests check integrity, not source authenticity. Merging checks client/environment identity, retains contradictory observations and removes only exact duplicates.

## SAS 9.4 evidence and Word boundary

The reusable SAS94 profile supersedes one-off authoring for new deliveries. Historical reports/scripts remain preserved. Shared `app/documents/text_ranges.py` provides localized Word text editing; SAS-specific field meaning, source acceptance, template prototypes, provenance and format auditing stay in the profile. The full contract classifies original body elements, table cells, headers and variable fields. Repeated blocks use original properties and expand according to actual hosts/licences, without assuming the reference's four-host topology.

The Word supplies presentation, generic text/tables and structural contracts. Installation facts and their source-to-host bindings must come from permitted input evidence or explicit technician responses. No example installation value may be used as a fallback, even when attributed. Unsupported values remain **Por confirmar**, highlighted yellow in the current SAS94 report; supported values and generic content are unhighlighted. Internal source property keys belong in provenance, not in the report's product-name columns. Recorded configuration, planned configuration and operational validation are distinct. See [reporting rules](REPORT_RULES.md).

SAS94 fields retain source path/hash, XML/line/command locator, host, observation date and evidence class. Unlabelled registry copies remain source-scoped unless explicitly bound; nearby responsefiles do not establish their physical origin. Missing values remain yellow and cannot be silently replaced by inferred/conflicting candidates. Manual resolutions retain previous evidence, and repeated-row answer keys include stable source context.

Adding SAS94 to the HTTP interface later requires explicit persistent platform identity and upload/job dispatch. That is separate work: the web model and global Viya configuration are not presented as a generic multi-platform API. See [SAS94 workflow](sas94/COLLECTION_WORKFLOW.md) for schemas, usage and operational limitations.

## SAS94 component discovery

The remaining report sections share `report_metadata.py` (selected object/edge/property
projection), `remaining_data.py` (evidence and host ownership) and
`remaining_sections.py` (original-template rendering and targeted revision).
Full and targeted generation use the same cell resolver; diagnostics and source
mapping remain outside the Word text. Explicit application context roots can
associate legacy URL-only evidence with a configured product on its evidenced
host. Cyclic/conflicting references and unassigned endpoints stay unresolved.
See [remaining report sections](sas94/REMAINING_SECTIONS.md). The Shell/SAS query
uses matching allowlists and adds no target Python dependency.

The v5.1 Shell entrypoint separates identification, bounded discovery, classification, authorized extraction and export. `discovery_sas94.sh` orchestrates local filesystem/process/service observations; `classify_sas94_components.awk` owns known signatures, unknown-component inventory and explicit path associations. Role selections never filter initial discovery. File extraction follows the owning component, preventing broad file patterns from overriding its role.

Metadata components are projected by the existing results parser using explicit associations and a separate ID namespace. Their paths never authorize filesystem scans. The application maps `sas.components` into a dedicated `discovered_components` inventory, retaining provenance and candidate/unknown status rather than treating these as confirmed installed servers/products. Existing v4 packages and the report generator remain supported. See [current collector validation](sas94/ALLINONE_INVENTORY_VALIDATION.md).

The v5.1 filesystem queue alternates roots/directories under the existing global entry budget. Known web payload/temporary subtrees are deferred with partial events; configuration and deployment descriptors remain eligible. File lifecycle distinguishes runtime candidates from reference, historical-candidate and payload inventory. The classifier cannot promote these non-runtime entries into live component signatures or parser fallbacks. Literal Apache/PostgreSQL/authentication parsers expand the existing AWK implementation without runtime dependencies. The supplied All-in-One path listing provides collection targets, not configuration values or proof of a running installation.

# Accepted path confirmation — Lloyds v34, 11 November 2026

The report owner explicitly confirmed that `cases/sas94/inventario_sas.txt`
belongs to Lloyds Pre-production, and that the corresponding Production paths
are equivalent using Lev1. The attribution and exact list are recorded in
`cases/sas94/LLoydsLex/path-confirmation-20261111.json`.

This is case-specific evidence, not a global rule for converting environments.
For Pre-production the 29 formerly inferred paths have 28 exact listing matches
and one directory supported by a listed descendant. Each reference retains
the original inventory hash and line plus the owner's host attribution.
The inventory date was not supplied and is not invented. The earlier three
Web conf references and Foundation confirmation remain.

For Production the 29 paths are explicitly owner-confirmed, with `provided`
status and operator-assertion provenance. They are not labelled as independently
collected on the Production host. Both documents now have all 33 displayed paths
supported and no yellow in 4.1.4. Path text is unchanged; all other DOCX content,
including the eight 4.1.5 repository rows, remains intact.

100% here means coverage of the existing 33 path fields. It does not certify
current filesystem access, file contents, service operation or complete
installation/component coverage. The diagnostic section status remains partial
because two Metadata definitions (Web Infrastructure Platform Data Server and
SAS DATA Step Batch Server) still lack an explicit object-to-host association.
Do not suppress these diagnostics merely because the displayed paths are filled.

The existing normalized evidence records and targeted revision mechanism were
reused; no application or collector code change was required. Collector 5.2.14
remains current. Preserve v33 and earlier deliveries as historical revisions.
Validation: 39 targeted tests passed; final Word/PDF checks are recorded under
`diagnostics/operations/sas94-path-confirmation-v34-20261111/`.

---

# Key Configuration Files — section 4.1.4

The report owner authorized combining applicable original tier specifications
for a Single Machine installation. Preserve the original introduction, group
headings, product labels and two-column table design. No diagnostic prose or
new explanatory paragraphs belong in Word.

`app/platforms/sas94/assets/key-configuration-standard.json` contains 37
deduplicated specifications extracted from the hash-identified original Word.
It supplies expected filenames, never customer paths. `key_configuration.py`
selects and renders these specifications for each host. The full generator and
the targeted `sas94 key-configuration` command share that implementation.

## Selection and evidence

| Information | Evidence | Rule |
|---|---|---|
| Physical topology | Existing `DeploymentData`: declared deployment, observed hosts, aliases and conflicts | One submitted package does not prove Single Machine. |
| Expected core tier scope | Explicit collector All-in-One declaration or attributed, host-scoped role answers | Single Machine alone does not imply all roles. Declarations do not prove file existence. |
| Local components | Collector `discovered_components` with matching host/locality and identified state | Scope each server independently, including hybrid roles. Unknown components remain diagnostic inventory. |
| Metadata components | `DocB_ServerComponents` class/type, AssociatedMachine and SourceConnections | Use typed objects and supported associations, not free-form display names as identity. Unassigned/remote objects do not become local facts. |
| Recorded component directory | Absolute script pathname in Metadata Command/CmdLine | Read only the first token; never execute it or export credential arguments. A recorded command is not a filesystem check. |
| WebAppServer instances | Host-bound literal `CATALINA_BASE` assignments | Preserve separate instances. A renamed offline setenv copy establishes the recorded instance root, not its original filename. |
| Installed Foundation/other products | Host-bound registry product identity and location | Installation root is not proof of all configuration files below it. |
| File/folder path | Actual original source pathname, explicit configuration reference, inventory observation or attributed confirmation | Match the expected component and filename. Explicit references populate the field. Standard paths derived from evidenced roots are shown in yellow with `inferred` status; unknown roots remain `To be confirmed`. No inferred path proves file existence. |

Optional CONNECT and DataFlux specifications require component evidence; they
are not inferred from a generic Compute role. Specifications may cover only part
of a custom component's configuration. Missing catalogue coverage is recorded
outside the report and does not certify complete installation coverage.

## Variable numbers of WebAppServer instances

There is no fixed list of server numbers and no fixed 33-row requirement.
The Lloyds rows come from the supplied instances, not the original example's
instance numbers. `CATALINA_BASE` identifies each instance root; `CLASSPATH`
can explicitly reference its `conf` directory. The two original WebAppServer
specifications (`bin/setenv.sh` and `conf`) repeat per identified instance.
Each retains its own source and verification status. A renamed copy's filename
does not determine its instance number.

Collector catalogue patterns use `SASServer*`; component discovery also
recognizes custom instances by their directories/configuration/control files.
Thus `SASServer13_1`, `SASServer14_1` and custom names are supported when collected.
The report consumes those discovered components or literal `CATALINA_BASE`
records. Missing collection evidence cannot establish that an instance is absent.

When the same server number has several instances, labels retain the suffix
(for example `13_1` and `13_2`) rather than displaying both as `13`. A lone
non-default instance such as `987_3` also retains its suffix. Paths remain
separate across roots/hosts. Existing Lloyds labels `01`, `02`, `12` are unchanged.

On 11 November 2026, 59 targeted tests passed, covering one/five instances,
13/14, replicas, a high instance number, custom names, original/renamed setenv
copies and the real AWK classifier's output feeding the report resolver.
These are synthetic/offline tests, not customer-server execution. The existing
Lloyds v31 mappings were compared against the updated resolver and are unchanged.
Evidence: `diagnostics/operations/sas94-dynamic-web-instances-20261111/`.

## Collector mapping

The portable collector remains 5.2.12; this report revision adds no target
dependencies and performs no customer-server execution. Existing
`file_catalog.tsv` rules cover context cfg/usermods and appserver autoexec,
Workspace/Pooled/Stored Process cfg/autoexec/logconfig, ObjectSpawner Metadata
and logging, Web setenv/wrapper configurations and PostgreSQL/HBA files.
`discovery_sas94.sh` also recognizes `sasv9*.cfg` and additional configuration
patterns. Read failures, excluded content and scan limits remain limitations.

Deliver the complete collector package with original paths, source host,
inventory and hashes. Renamed isolated files lose path evidence. The delivery
mapping records every `required_file`, any evidenced component root, the
`candidate_path_for_collection` when determinable and a collection action.
Unknown candidates require identifying the component root first. Autoexec and
configuration contents are never executed by the report parser.

The collector-to-report integration is exercised by
`tests/test_sas94_collector_report_paths.py`: the actual `/bin/sh` collector runs
against synthetic 13_1, 14_1 and custom WebAppServer directories with Python
absent from its PATH. It receives only a Metadata role hint, discovers all three
local Web instances, reads their permitted configuration fields and produces a
hash-verified archive. The normalized package populates all six 4.1.4 paths
without inference when source files are available. A second scenario omits one
setenv file; the other paths still populate and that path stays inferred/yellow.
The tests also verify exact original-file hashes, retained technical extracts,
secret omission and that source scripts were neither run nor modified.
Both cases passed in 8.04 seconds on 11 November 2026. This validates the local
collection/package/resolver path on fixtures, not live SAS or Metadata access.
Results: `diagnostics/operations/sas94-collector-report-paths-20261111/`.

For Multi-Machine environments, run the collector on every relevant host and
consolidate the packages. A local component count is not the full environment
count, and remote Metadata definitions do not prove remote file availability.

## Lloyds v31

Inputs retain v29 facts and add the typed projection of each environment's
`DocB_ServerComponents_05NOV2026.xml`. The owner's Single Machine/full tier
instruction is saved in case-specific `report-tier-scope-*-20261111.json` and
in each delivery's `Tier_Scope_Answers.json`, with attributed manual facts.

Both reports contain four groups and 33 mapped file/folder entries:

- One Foundation `sasv9.cfg` path previously confirmed by the owner.
- Three WebAppServer `conf` directories explicitly referenced by each collected
  setenv file's `CLASSPATH`, using its literal `CATALINA_BASE` assignment.
- Twenty-nine standard paths derived from evidenced component/configuration
  roots and expected filenames. These are populated but remain yellow and
  `inferred`, with original-file checks still required.

The previous v30 exact-source-path-only policy unnecessarily left these useful
mappings blank. The new resolver distinguishes explicit references from
standard path derivations; it does not relabel inferred locations as observed
files. A configuration reference is not a live existence or service test.

The narrow offline parser reads `CATALINA_BASE` and exact `CLASSPATH` directory
references without executing Shell. In Metadata configuration, it reads the
known Metadata `classfactory`, `hostknownby` and `trustsaspeer` fields. The
host-bound Pre-production configuration records the alias and root needed to
associate its DocB components within the explicitly declared complete Single
Machine deployment. This is a recorded SAS identity, not a DNS test. That alias
shortcut is disabled for Multi-Machine scope; explicit machine associations
remain necessary there. Arbitrary properties/passwords are not exported.

For roots not explicitly recorded, a unique evidenced configuration level can
supply standard ObjectSpawner, WebServer, RemoteServices and data-server
locations. These stay inferred. Multiple levels are not arbitrarily reduced to
one. Recorded custom component directories and separate instances are retained.
No level or no applicable component evidence means no invented root.

Each `Key_Configuration_Mapping.md/json` records product, required filename,
value, status, source coordinates and the remaining collection check. The CLI
writes both formats for targeted and full generation. Reparsed raw files have a
separate projection identity; previous evidence is preserved and hashes remain
anchored to the supplied originals.

The targeted revision checks that all body XML outside 4.1.4 and every other
DOCX ZIP member remain byte-identical to v30. Expanded tables can change later
page numbers. The original controlled template is unchanged. PDF previews are
rendered using LibreOffice without re-saving the Word; review final pagination
in Microsoft Word.

Validation is recorded under
`diagnostics/operations/sas94-key-configuration-v31-20261111/` and in each
delivery's `Key_Configuration_Review.json` / `PDF_Validation.json`. Tests cover
Single/Multi-Machine selection, host isolation, scoped declarations, missing
paths, Metadata parsing without credential arguments, unknown components,
original labels, yellow gaps, full generation and targeted preservation.
These are fixture/offline tests, not proof of live SAS operation.

Validation result: 84 targeted tests passed in 31.68 seconds, including source
parsing, secret omission, literal-versus-expanded Shell variables, ambiguous
roots, yellow inferred paths, topology scope and preservation. Both actual
Word/PDF deliveries are additionally checked for all 33 paths, zero remaining
4.1.4 placeholders and the correct yellow status on all 29 inferred paths.

The separately supplied `cases/sas94/inventario_sas.txt` contains entries for
all 33 Pre-production paths (including descendant entries for directories).
Its environment binding is awaiting the owner's answer. It is retained as
supplementary corroboration with hash/line coordinates, not silently promoted
to confirmed host-bound evidence. It does not prove Production paths.

## File-location evidence amendment — 11 December 2026

The owner requires verified path existence to remain independent from content
collection/parsing. A local Collector file observation with an exact original
path, file hash, byte count and runtime lifecycle can establish a configuration
file's location even when its containing application-context discovery remains
a candidate. This does not certify the component's operation or the file content.
The mapping retains both the component classification and content parse status.

Remote-host observations, historical/reference files, failed reads and unqualified
candidate paths do not clear highlights. Explicit configured locations remain
distinct from observed existence; conventional paths without evidence remain
inferred. Regression tests in `test_sas94_configuration_evidence_contract.py`
include empty files, excluded/unparsed contents, two application contexts, negative
source controls and inspection of the actual generated DOCX highlights.

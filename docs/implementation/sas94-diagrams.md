# SAS 9.4 architecture and final identity checks

The existing FastAPI/Jinja application reuses the SAS 9.4 evidence resolver and
controlled Word resource. No Collector behavior or Viya renderer changes belong
in this implementation.

## Rendering contract

`ArchitectureData(Resolver(bundle, answers)).mapping()` contains observed hosts,
host-scoped roles, explicitly evidenced relationships, source records and gaps.
`physical_diagram.render_pages(mapping)` produces an environment overview and
bounded host/tier panels. Long inventories continue onto additional pages;
there is no four-host limit or new arbitrary maximum. PNG and SVG use the same
wrapped label layout. Word uses inline pictures inside its existing architecture
section, retaining the controlled template file, styles, numbering and theme.

Supported role labels include Metadata, Compute, Workspace, Object Spawner,
Stored Process, Grid Control, Grid Node, Midtier, Web, Visual Analytics, LASR,
VAAR, Database and Shared storage/infrastructure. Multiple roles can share one
physical host. `identity.roles`, `system.roles`, `collection.roles` and
`infrastructure.roles` facts retain observed/configured/operator-declared state.
An infrastructure role alone cannot create a physical node: an independently
observed machine identity is also required.

`topology.relationship` facts contain `from`, `to` and `type`. Both endpoints
must resolve unambiguously to included machine identities. Their sources and
state remain attached; an operator declaration is never promoted to live
observation. Endpoint aliases, planned machines, licences and defaults create
neither machines nor edges. Unresolved relationships remain explicit gaps.
One collection does not establish complete single-machine scope or prove that
all communication is internal.

`generate_report()` returns `architecture_artifacts`, containing a sibling
`<report>.architecture/` directory, combined `architecture.svg`, individual
panel PNG/SVG files and a hash manifest. These are technical derivatives and
must use the same authenticated, owner-authorized download policy as the report.
The Word package is checked after rendering, TOC updates and confidentiality
projection. Every embedded panel hash must match the corresponding source-backed
render. Source paragraph locations are refreshed after diagram pagination and
verified against final XML; stale provenance blocks generation.

## Original-evidence identity gate

`build_identity_manifest(bundle, evidence_files, destination)` accepts a mapping
of original SHA-256 or source ID to safely extracted original capture paths.
The caller must verify archive safety first. The helper never opens untrusted
`source.path` values as local paths. It checks exact original hashes, lines,
property conflicts and the paired short hostname/FQDN. Explicit physical-host
owner associations cannot be replaced by a conflicting alias.

A complete result is `status=ready` and a v2 manifest path; incomplete evidence
returns `status=incomplete`, structured gaps and no fabricated sources. Original
captures copied beside this manifest remain confidential and must stay in
restricted storage, separate from shareable Word/diagram derivatives.

Pass `identity_manifest` and `identity_environment` to `generate_report()` for
final delivery validation. Without them a generated report is explicitly an
unreviewed draft (`validation.machine_identity.delivery_ready=false`). With a
manifest, a failed final Word/SVG identity check raises an error and must not
be published as a successful version. All expected hosts must be checked in
headings, TOC, Name, Machine Name, narrative and SVG; aliases stay literal in
technical configuration values. The check preserves v1 single-host manifests.

Automated package checks do not replace visual inspection in the target Word
renderer or an independent PDF rendering; page caches must be updated there.
The implementation does not rewrite previous reports, originals or templates.

## Verification

`tests/test_sas94_multihost_word.py` creates original synthetic captures and
actual controlled-template Word reports for 1, 3, 5 and 10 servers, checks final
identity/provenance/panel hashes, and rejects tampered artwork. Ten hosts is a
regression fixture, not a product limit. Additional tests cover incomplete
single-host collection scope, source-bound relations, shared infrastructure,
missing originals and changed source bytes. PowerShell and production data are
not involved.

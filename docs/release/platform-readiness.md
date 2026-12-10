# SAS platform release gate — 2026-12-10

**Both mandatory platforms are present in the prepared release. No new
platform-specific deployment blocker was found by this focused evidence review.**
This does not approve production migration or replace the final regression and
production safeguards. No reports were regenerated, private inputs opened,
production data accessed, or application/Collector/template code changed here.

## Release contents and accepted evidence

All **159 files** in
`diagnostics/acceptance/corrected-image/source-manifest.json` match both the
working tree and the staged Git index. The manifest includes 17 Viya runtime
paths, 67 SAS94 paths, 23 web paths, 22 SAS94 Collector paths and both Word
templates. These counts describe files, not test results. Collector and template
paths have no staged changes against baseline `340c6c5`.

The Dockerfile copies both platform engines and their assets through `app/`,
both controlled Word templates, and the existing SAS94 Collector. Viya's
get-k8s-info and ARK instructions remain available on the Collectors page.
`app/platform_service.py`, the installation forms and report/version routes
retain Viya and SAS94. SAS94 offers Single Machine, Multi-Tier and Grid,
multiple collection uploads, native web rows, provenance, conflicts and
server identity/role presentation.

The existing corrected-image evidence uses image
`sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`:

| Synthetic scenario | Hosts/topology | Preserved report versions |
|---|---|---:|
| SAS Viya 4 | Synthetic Kubernetes deployment | 3 |
| SAS94 Single Machine | 1 host, several declared roles | 2 |
| SAS94 Multi-Tier | 3 hosts: Metadata, Compute/Object Spawner, Midtier | 2 |
| SAS94 Grid | 7 hosts, including 2 Grid Nodes and shared infrastructure | 2 |

`preview-current-result.json` records four installations, nine Word versions,
twelve original collection archives, preserved originals and an untouched
initial account with mandatory password change. These are local synthetic
acceptance results, not production inventory or production validation.

The corrected Viya v3 DOCX hash matches its recorded review result. Both cover
representations and the reviewed PDF say `Status: For review`; historical
versions retain their original bytes. The separately generated corrected Grid
DOCX also matches its recorded hash. Its result records seven verified machine
identities, two Grid Nodes, eight PNG/SVG panels, whole-package confidentiality
validation and no raw embedded originals. Both 128 GiB and 96 GiB conflict
candidates retain source hashes/locations; neither wins automatically, and the
Word value remains highlighted `To be confirmed`.

Evidence: `diagnostics/release/platform-manifest-review.json`,
`diagnostics/acceptance/preview-current-result.json`,
`diagnostics/acceptance/word-review/viya4-demo-v3/review.json` and
`diagnostics/acceptance/corrected-grid-generation/result.json`.
See [the existing Word/diagram review](../acceptance/word-diagrams-review.md)
for the prior actual visual inspection; it was not repeated.

The existing expandable architecture renderer has no four-server restriction.
Its source-bound overview and host/tier panels preserve multiple roles and
multiple hosts with the same role. Missing/conflicting identities remain
explicit; no default network relationships are manufactured. Viya's existing
report path remains separate and preserved.

The Viya CLI `generate` and `review` accept `--answers` JSON/web envelopes;
legacy `--complement` workbooks and optional `--excel-output` remain. Existing
web Excel controls appear under **Opções avançadas → Excel — Compatibilidade**
only for Viya. Both platform report workflows operate without Excel; no SAS94
Excel integration was added.

## Retained limitations and deployment classification

- **SAS94 cover date and TOC:** existing LibreOffice review puts the cover date
  on a separate page and displays unrefreshed TOC page caches. Microsoft Word
  field refresh and final pagination inspection were not performed. These are
  final-document presentation limitations, not evidence of a failed application
  startup, lost report content or broken mandatory generation workflow. They
  do not block application deployment; they do block claiming the specimens
  are finished customer deliveries without document review.
- **Historical operational-log inventory:** the unchanged test still fails on
  the baseline; its exact scope and web correction path remain documented in
  [known deviations](../implementation/known-deviations.md). It is the user's
  accepted non-blocking exception, not a passed test.
- **Nine private invocations remain unexecuted:** one real Viya/OpenShift
  extraction/report case; one SAS94 original/inventory-count case; one
  registry/hotfix/plan parity case; one source-recognition case; three supplied
  controller variants; one portable collection of those controllers; and one
  service-template observation case. Only their test definitions were read.
  The [exact nine-case table](../acceptance/auth-migration-coolify.md#nine-private-cases-remain-unexecuted)
  remains applicable. Their absence leaves material uncertainty about parser,
  inventory and confidentiality behavior on those particular real inputs.
  Synthetic coverage does not establish private-customer validation or complete
  sanitization of arbitrary inputs. No newly identified platform defect here
  makes their absence an additional automatic deployment blocker.

The full final-source regression result belongs in `qa-results.md`; earlier
acceptance counts are not represented as a new suite run. Authentication,
production ownership, backup, migration, proxy and rollout gates remain the
coordinator's separate mandatory prerequisites.

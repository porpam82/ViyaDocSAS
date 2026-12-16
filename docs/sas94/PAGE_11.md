# Original page 11 — per-host Installation Distribution

Latest evidence audit: [DocB and environment comparison, 11 November 2026](PAGE_11_DOCB_REVIEW.md).
The report owner subsequently approved retaining the registry Products list.
Production v24 fills the previously missing Depot/path/host and Plan fields
using recorded sources and the explicit hostname/alias confirmation. The rules
below describe this implementation; DocB does not replace the Products list.

This review covers section 3.5.1.1 and the equivalent installation blocks for
other source hosts, stopping before **Configuration Details**. The original
heading pattern, paragraph wording, labels, indentation, fonts and product-list
paragraphs are retained. No example host, path or product becomes an input value.

The original sentence is preserved literally, including the two spaces before
the hostname:

> The SAS Software installation occurred on the  {{hostname}} server. The location of the SAS Installation Media, SAS Installation Plan file, SAS Installation Data (SID) file and installed SAS Product bundles are documented below:

| Element | Mapping | Missing/conflict behavior |
|---|---|---|
| Heading | Original `Role (hostname)` pattern. Use a concise scoped role declaration; for the sole host of an explicitly confirmed single-machine deployment, use `Single Machine Deployment`. | Yellow `To be confirmed`; narrative diagnostics and `auto`/`all` selections are not tier names. |
| Hostname | Observed FQDN, or hostname if FQDN is absent; retain explicit alias bindings. | Do not borrow a name from `install.properties`, a plan or the template. |
| Installation media | Prefer the scoped collector Depot path or attributed answer. Recorded fallback joins `sas.startup.location` and `os.localhost.host.name` from the same `install.properties`, with exact host identity or a scoped operator `system.host_aliases` assertion. Original `path on host` wording retained. | No SID parent-path inference, cross-file hostname borrowing or global rebinding. Conflicting/failed selections stay unresolved. A recorded installer path is not a new filesystem check. |
| Plan path | Prefer the collector `Deployment Plan` answer (`sas.paths.plan`, normalized to `sas.plan_file`). If absent, use host-bound responsefile `CUSTOMIZED_PLAN_PATH`, explicitly recorded as installation evidence in the mapping. | Failed/conflicting nonempty collector selections are not replaced by historical values. Missing/conflicting recorded paths stay yellow. Neither source proves successfully collected Plan content. |
| Resources | Plan, explicit machine SID selections, same-capture local SASHome copies matching the installation site, and configured LSF resources. | Keep the Depot directory in Media only. Deduplicate per host. A shared inventory cannot assign files to machines. Paths do not establish activation. |
| Products | Distinct names from that host's accepted installation registry, alphabetical as in the original list, one original paragraph per name. | Do not include unbound registries, planned products or licence-only products. Retain unresolved observations as gaps. No silent truncation. |

The complete technical component list can span several pages. This is different
from the cover's licensed product/solution list. Registry presence records
installed-package evidence; it does not certify successful execution or services.

## Lloyds validation case

Both cases retain the user's **Single Machine Deployment** declaration. Source
grouping remains explicit in the normalized bundle.

| Field | Pre-production | Production |
|---|---|---|
| Hostname | apptuv9f9f.onprem.cloud.test.group | trnvaprd.onprem.cloud.group |
| Depot path | /app/sas/depot/SAS_Software_Preprod_SAS9.4M9_Depot | /app/sas/depot/SAS_Software_Prod_SAS9.4M9_Depot |
| Depot host | apptuv9f9f | appluva860 |
| Plan path | /app/sas/resources/planfile/plan.xml | /app/sas/resources/planfile/plan.xml |
| SID path | /app/sas/depot/SAS_Software_Preprod_SAS9.4M9_Depot/sid_files/SAS94_9D4N6S_70224307_LINUX_X86-64.txt | /app/sas/depot/SAS_Software_Prod_SAS9.4M9_Depot/sid_files/SAS94_9D4N6R_70224306_LINUX_X86-64.txt |
| Distinct host-bound registry names | 184 | 184 |

The Pre-production Depot path and short hostname come from the actual collector
dialogue supplied by the report owner in the conversation. The exact relevant
excerpts were preserved as attributed, case-specific answers in
`cases/sas94/LLoydsLex/report-installation-answers-preprod-plan-20261106.json`.
This revision also records the exact `Deployment Plan` answer from the same
transcript. The earlier Depot-only answers file remains unchanged.
The answer file's hash/locator is retained in the delivery. This records the
operator's selection; no new remote filesystem check was performed.

Production v24 uses `install.properties` line 144 (`sas.startup.location`) and
line 138 (`os.localhost.host.name`). The report owner confirmed that hostname
`appluva860` and alias `trnvaprd` identify the same server; the attributed
assertion is preserved in `report-host-alias-production-20261111.json` and
imported as scoped `system.host_aliases` evidence. This permits the installation
resource join without rewriting other source-host observations. The SID path is
not used to derive the Depot.

The Pre-production Plan path comes from the supplied collector dialogue, not
the responsefile. The supplied plan copy refers to the Production order; that
content discrepancy remains unresolved. Supply the actual selected file from
Pre-production. Production's responsefile path is now used as recorded
installation evidence because no collector Plan selection was supplied.
Its source/locator and the lack of a new filesystem/content check remain explicit
in the page mapping. Recorded paths are also listed in `historical_plan_paths`.

## Existing collector coverage

No collector dependency or additional prompt is required for this section.
Collector 5.2.10 prioritizes the explicitly selected Plan before the general
file scan, avoiding a competing catalogue rule or earlier byte-budget use.

- `collect_sas94.sh` already asks for Depot, Plan and SAS installation paths,
  validates access and records `sas.paths.*` with source-host attribution.
- The existing hostname/FQDN probes identify the observed source host.
- Existing registry projections export installed names and provenance.
- Existing responsefile projections export `CUSTOMIZED_PLAN_PATH` and
  `SAS_INSTALLATION_DATA` without copying credentials. The former supplies the
  recorded Plan fallback; the latter supplies the separate SID field.
- Role declarations and the complete-environment deployment answer remain
  separate from automatic discovery and service validation.

The selected Plan is parsed even with a custom filename outside the normal
catalogue. Its technical content is delivered in
`evidence/configuration/<id>-<filename>.jsonl`, linked by `evidence/files.jsonl`
and `reports/collected-files.txt`. This is a sanitized extract, not a raw XML
copy. Source hashes are retained when supported; access, size, parsing and
export failures are explicit. Offline staging paths never become live paths.

An attributed answer may use
`servers[<source-host>].installation.media_location`, `.media_host` and `.plan_file`.
It applies only to that report host; it is never a default for another tier or
customer. The report-workstation CLI accepts these through `--answers`.

## Reusable implementation

`app/platforms/sas94/installation_distribution.py` owns the shared field model,
original block rendering and targeted revision. The neutralized original
paragraphs and their source-template hash are in
`assets/installation-distribution-standard.json`. Full generation and targeted
revision use the same model; this is not a manual edit of an individual report.

```sh
.venv/bin/python -m app.platforms.sas94.cli installation-distribution \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery \
  --answers /absolute/path/attributed-resource-answers.json
```

`--answers` is optional. `Page_11_Mapping.json/md` records each substituted value
and every product's source/locator. Targeted revision preserves other ZIP
members and all body XML before/after the installation blocks, including the
previously reviewed introductions and the subsequent Configuration Details.
Heading bookmarks are preserved. A mismatch between base-report hosts and new
evidence is rejected instead of reassigning machines by list position.

## Validation

45 tests passed in 14.25 seconds across installation distribution, installation
introductions, the SAS94 pipeline and targeted formatting. The focused tests
cover host separation, scoped answers, duplicate/unbound/planned/licence-only
products, conflicts, literal prose/spacing, missing-only highlights, long lists,
full/targeted parity, bookmark integrity and unchanged surrounding XML.

The Plan-source correction is delivered in `v23-page11`. Earlier revisions and
source/template files remain unchanged. See [PAGE_11_PLAN_VALIDATION.md](PAGE_11_PLAN_VALIDATION.md)
for correction tests and case preservation checks. Tests are local
parsing/generation checks, not live SAS certification.

Production v24 supersedes the exclusive Plan-source rule and completes these
three fields with recorded evidence and the confirmed alias. Pre-production v23
remains the current delivery for that environment. See
[Production v24 validation](PAGE_11_PRODUCTION_V24.md).

# Production v24 — installation resource completion

Report-owner instruction, 11 November 2026: keep the registry Products list and
fill the remaining Production installation resource fields. The owner explicitly
confirmed `appluva860` as the hostname and `trnvaprd` as its alias.

| Field | Value | Source |
|---|---|---|
| Installation media | `/app/sas/depot/SAS_Software_Prod_SAS9.4M9_Depot` | Production `install.properties`, `sas.startup.location`, line 144 |
| Media host | `appluva860` | Same file, `os.localhost.host.name`, line 138, plus the attributed hostname/alias declaration |
| Plan path | `/app/sas/resources/planfile/plan.xml` | Both Production installation responsefiles, `CUSTOMIZED_PLAN_PATH`, line 30 |
| Products | Same 184 distinct registry names | Existing host-bound `registry.xml`; names, order and provenance unchanged |

The alias statement is imported as a scoped `system.host_aliases` observation
from `cases/sas94/LLoydsLex/report-host-alias-production-20261111.json`. Each
derived Depot record retains both installation-file locators and this source.
Original bundle identities are not rewritten and no extra physical host is
created. Repeated source projections may have distinct source IDs; joining
requires the same source ID or matching path/hash/capture time within the same
source group. An identity from another file/capture cannot fill the field.

Collector selections remain preferred. When no Plan selection is supplied,
host-bound responsefiles can document the recorded installation path. Failed
or conflicting nonempty collector selections are not replaced by old values.
The recorded installer location follows the same principle for the Depot.
No additional operator input was needed for these three fields. No new Linux,
SAS, Metadata, DNS or remote filesystem verification was performed.

## Implementation and collection

`installation_distribution.py` owns the reusable selection/derivation, used by
both full generation and targeted revision. The original Word paragraphs and
styles are reused. Only missing dynamic fields are filled. The template field
requirements and central report rules describe the same precedence.

Collector 5.2.10 already asks for Depot/Plan, records observed host identities,
collects `install.properties`/responsefiles and processes the selected Plan. No
Shell/SAS code change or new dependency is needed for this page. The explicit
case alias declaration resolves an ambiguity in the older supplied captures.
DocB product extraction changes are outside the approved registry-list choice.

## Validation

Baseline: **11 passed in 1.74 seconds** for the original installation-distribution
tests. Final relevant suites: **63 passed in 25.69 seconds**.

```sh
.venv/bin/python -m pytest \
  tests/test_sas94_installation_distribution.py \
  tests/test_sas94_plan_collection.py \
  tests/test_sas94_installation.py \
  tests/test_sas94_pipeline.py \
  tests/test_targeted_formatting.py -q
```

New checks cover recorded Plan fallback, collector precedence/failure, conflicts,
unbound paths, sourced alias/hostname joins, cross-file and cross-host rejection,
failed installer records, unchanged source-bundle identities and original content
preservation. Existing tests execute the portable collector with synthetic Plan
inputs; they do not establish successful live customer collection.

Actual Production document comparison with v23:

- Only two body paragraphs changed: the media path/host and the Plan path.
- No unresolved values or yellow highlights remain in this installation block.
- All 184 Products and their source records are identical.
- All XML outside the installation blocks and other DOCX members are byte-identical.
- The original template hash is unchanged.
- The PDF still has 38 pages, with unchanged page dimensions.
- PDF text differs only on physical page 10; its rendering was visually checked.

Delivery: `cases/sas94/LLoydsLex/reports/producao-v24-page11/`.
`Page_11_Full.pdf` is the focused resource page. The customer-named DOCX/PDF is
the full report. `Page_11_Mapping.json/md` and `Page_11_Validation.json` record
the field provenance and performed checks. Older deliveries, including the
unchanged current Pre-production v23 report, remain preserved. Other report
sections have not been advanced by this revision.

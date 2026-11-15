# Plan selection and collection — validation, 6 November 2026

## Implemented rule

The report Plan path is the host-bound collector `Deployment Plan` answer,
or an attributed record of that answer. Normalization preserves operator
evidence separately from responsefile `CUSTOMIZED_PLAN_PATH` observations.
Responsefile paths remain available in the historical mapping and cannot fill
this report field. Conflicting collector answers need explicit resolution.

Collector 5.2.10 processes the explicitly selected Plan before general file
collection. Existing bounded XML parsing, secret exclusion, content projection
and manifest validation are reused. No additional dependency or question is
introduced. A pathname observation and successful content export remain
separate facts; selected files can still be missing, oversized or unparseable.

## Tests

Baseline: **7 passed in 1.43 seconds** for the existing installation-distribution
tests before changes. Focused correction: **15 passed in 9.15 seconds**.

Regression run: **115 passed in 83.40 seconds**:

```sh
.venv/bin/python -m pytest \
  tests/test_sas94_installation_distribution.py \
  tests/test_sas94_plan_collection.py \
  tests/test_sas94_installation.py \
  tests/test_sas94_pipeline.py \
  tests/test_targeted_formatting.py \
  tests/test_sas94_shell_entry.py \
  tests/test_sas94_collected_content.py \
  tests/test_sas94_content_delivery_limits.py -q
```

The added tests execute the actual `/bin/sh` collector using synthetic Plan and
responsefile fixtures, including a PATH without Python/jq/xmlstarlet. They check
custom Plan names, explicit selection before catalogue handling, delivered
component/machine content, source paths and hashes, manifest verification,
secret exclusion, live/offline path separation, missing/oversized files,
historical-only evidence, failed selections, conflicts and host isolation.

The client archive `dist/SAS94_Collector_v5.2.10.tar.gz` contains 12 runtime/guide
files, with no Python files. The extracted payload was compared with every
source file, checked with `/bin/sh -n` and executed offline with a selected Plan
under a PATH without Python/jq/xmlstarlet. Its output archive imports, its
manifest verifies and its Plan technical content is present. SHA-256 is supplied
beside the client archive.

## Lloyds v23 report validation

| Check | Pre-production | Production |
|---|---|---|
| Plan source | Attributed earlier collector dialogue | No collector answer supplied |
| Visible Plan | `/app/sas/resources/planfile/plan.xml` | Yellow `To be confirmed` |
| Body text compared with v22 | Identical | Only the Plan pathname replaced |
| PDF text compared with v22 | Identical on all pages | Only physical page 10 changed |
| PDF page count | 37, unchanged | 38, unchanged |
| Page dimensions | Unchanged | Unchanged |
| XML outside installation blocks | Byte-identical | Byte-identical |
| Other DOCX members | Byte-identical | Byte-identical |
| Host-bound registry names | All 184 retained | All 184 retained |

Both rendered resource pages were visually inspected. The original formatting
and position remain; Production's missing Plan is highlighted yellow. Original
template SHA-256 remains
`67a4b0abafe7a0109850bf8dc0713c24e09b5d9f9d1b897e12bf2f18ed22d2b5`.
Previous reports and attributed answer files are preserved.

Delivery directories:

- `cases/sas94/LLoydsLex/reports/preproducao-v23-page11/`
- `cases/sas94/LLoydsLex/reports/producao-v23-page11/`

Each delivery contains `Page_11_Mapping.json/md`, including historical Plan
paths, `Page_11_Validation.json`, case notes and full/focused documents.
Diagnostic records are in
`diagnostics/operations/sas94-page11-plan-v23-20261106/`.

## Remaining limitations

No new collector execution occurred on either customer server. The attributed
Pre-production answer records the supplied transcript; it is not a fresh file
verification. The separately supplied Pre-production Plan copy still refers to
the Production order. Collect the actual selected file to resolve that content
discrepancy. Production still needs its collector Plan selection and file.

The archive delivers sanitized technical extracts, not raw XML copies. Parsing
can be partial for unsupported XML, and access/size/export limits remain explicit.
These local tests do not certify a live SAS installation or Metadata connection.

# Section 3.4 validation — 6 November 2026

Deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v19-page10/` and
`cases/sas94/LLoydsLex/reports/producao-v19-page10/`, each revised from its v18
document. Original reference template and all v18 documents were preserved.

## Automated checks

**82 tests passed in 22.34 seconds**, using:

```sh
.venv/bin/python -m pytest \
  tests/test_sas94_architecture.py \
  tests/test_sas94_branding_deployment.py \
  tests/test_sas94_licensing.py \
  tests/test_sas94_cover.py \
  tests/test_sas94_pipeline.py \
  tests/test_targeted_formatting.py -q
```

The architecture checks cover exact aliases, custom configuration paths,
source locators, planned/remote/licensed exclusions, unbound registry records,
conflicting configuration, single/multiple machines, conflicting topology
declarations, missing hosts, explicit diagram capacity failure, deterministic
PNG output, full/targeted generation parity, original anchor geometry and exact
preservation of other DOCX parts. The scoped formatting exception is tested to
reject a page break on an unrelated paragraph. These are synthetic regression
tests, not evidence of operation on a customer SAS server.

## Actual Lloyds documents

| Check | Pre-production | Production |
|---|---|---|
| Source-based architecture generation | Passed; partial evidence coverage | Passed; partial evidence coverage |
| PDF page count before / after | 37 / 37 | 38 / 38 |
| Section 3.4 physical page | 9 | 9 |
| Pages 1–7 extracted text | Identical | Identical |
| Pages 1–7 rendered pixels at 900px | Identical | Identical |
| XML outside section 3.4 | Byte-identical | Byte-identical |
| Changed DOCX members | document.xml and architecture PNG only | document.xml and architecture PNG only |
| Original image extent/anchor | Preserved | Preserved |
| Visual inspection | Complete readable diagram | Complete readable diagram |
| Live SAS/Metadata validation | Not performed | Not performed |

The necessary page break moves section 3.4 off the bottom of the licence page
while retaining the original floating-image geometry. The original clipped
placeholder is gone. Later section content remains untouched; overall page
counts are unchanged. The focused preview stops before section 3.5, which is
outside this review.

PDF image-resource payload lists differ even on earlier pages because their
resource dictionaries include the shared, replaced architecture image. This is
not proof of a visible change: independent page raster comparisons show identical
pixels for pages 1–7. DOCX media other than the architecture image is byte-identical.

Rendering used LibreOffice with the existing recorded metric-compatible font
configuration. The final native Word rendering with the customer's original
fonts remains the human reference. No claim is made of testing a live SAS host,
Metadata connectivity or all custom topologies.

## Gaps and runtime scope

Local Metadata/Spawner/Workspace placement and complete service associations
remain unresolved and yellow. Planned machines, licence product names and
Metadata endpoint aliases were not promoted to physical topology. The renderer
currently maps primary registry packages and supplied web instances; it does
not consume the entire discovered-component graph. See [PAGE_10.md](PAGE_10.md).

Pillow is pinned in the report runtime dependency lock consumed by Docker and in
development/browser locks. The container's existing `COPY app` includes the new
modules. No Docker image build or container execution was performed in this page
review; the SAS host collector remains unchanged and has no Python dependency.

Per-delivery checks are in `Page_10_Validation.json`, `Architecture_Review.json`
and SHA256SUMS. Diagnostic renders and the comparison result are under
`diagnostics/operations/sas94-page10-v19-20261106/`. Both private case results and
diagnostics are excluded from Git. No commit or staging operation was performed.

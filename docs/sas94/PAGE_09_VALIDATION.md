# Licensed Software Components validation — 2026-11-06

Current deliveries: `preproducao-v18-page09` and `producao-v18-page09`, based on
the approved v17 reports. Both use their own SID, registry and order evidence.
The complete per-field mapping and source coordinates are beside each DOCX.

**39 focused tests passed in 12.16 seconds.** The targeted licence/Software
Order/formatting tests cover SID dates and site
identity, platform-code presentation, internal-reference attribution, explicit
contract identifiers, duplicate inputs, conflicting renewals, separate tiers,
missing licence information, full and targeted generation, adding a new tier
without changing following XML, and the existing portable SID projection.
Separate regression tests for Document History, the evidence pipeline and
Engagement Summary passed (41 tests in 13.15 seconds).

Actual final DOCX comparisons verify unchanged bytes outside the licence
section and unchanged contents for every other ZIP member. The original
formatting audit passes. Earlier approved pages, November 2026, section 3.3's
standard prose/revision and the visible Installation Key remain intact.

Independent LibreOffice rendering retains **37 Pre-production pages** and
**38 Production pages**, with the same dimensions. Only physical page **8**
has changed text. It contains eight licensed products and one remaining gap,
Contracts Site Number, in each environment. Data and diagnostics are English.
The licence preview is cropped before the still-unreviewed section 3.4; a full
page preview is retained separately. This does not alter the DOCX/full PDF page
geometry or the architecture section. Original-font Word review remains the
final human layout reference.

Diagnostic files: `diagnostics/operations/sas94-page09-v18-20261106/`.
The checks are parsing, document and local collection-projection tests, not a
live SAS installation validation. The collector itself required no code change;
the missing contract identifier requires commercial evidence, not a new probe.

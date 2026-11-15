# Page 11 — DocB and environment comparison, 11 November 2026

This is an evidence audit of the actual Lloyds inputs and v23 reports. It does
not change the reports or assert that the current product-list mapping is final.
All six supplied DocB files were parsed afresh using the existing application
parser; each resulting evidence bundle passed `validate_bundle`.

Subsequent decision: the report owner approved keeping Products from the
registry. Production v24 fills the three resource gaps using recorded sources
and the confirmed hostname/alias; see [PAGE_11.md](PAGE_11.md). The audit below
records the earlier v23 state and does not require replacing the approved list.

## Why the reports differ

Both environments have responsefile `CUSTOMIZED_PLAN_PATH` observations for
`/app/sas/resources/planfile/plan.xml` and a supplied Plan XML copy. The additional
collector dialogue provided in the conversation concerns Pre-production only.
The v23 resolver accepts the dialogue/collector selection and excludes the
responsefile path from this report field. Consequently, the Production Plan is
yellow even though its recorded installation path is known. This is a source
selection decision, not a demonstrated installation difference.

The Depot difference has an additional host-attribution issue. Both supplied
`install.properties` files contain `sas.startup.location`. Production's file
identifies `appluva860`, while the report uses `trnvaprd`. After this audit,
the report owner explicitly confirmed that `appluva860` is the hostname and
`trnvaprd` its alias on the same Production server. This resolves the identity
objection; the two names must not be treated as separate machines. The case
assertion is preserved in
`cases/sas94/LLoydsLex/report-host-alias-production-20261111.json`.
It is not a new DNS/filesystem check, and the existing v23 delivery still
contains the earlier unresolved mapping. Pre-production's extra collector dialogue
explicitly supplies the Depot path and observed host. A SID pathname or an
unbound installation file does not establish the current location/host.

For recorded installation reporting, a collector-first fallback to an explicit,
host-bound responsefile Plan path is a reasonable alternative to the current
exclusive rule. It must remain labelled as recorded installation evidence in
the mapping and cannot imply a new access check. This audit does not silently
change the v23 rule or replace unresolved host attribution with assumptions.

## Actual DocB contents

Counts below refer to direct children of `GetMetadataObjects/Objects`, excluding
query templates and repeated nested references.

| Observation | Pre-production | Production |
|---|---:|---:|
| Distinct registry names used by v23 | 184 | 184 |
| DocB SoftwareComponents root objects | 672 | 672 |
| SoftwareComponent objects within that export | 69 | 69 |
| SoftwareComponent objects with PublicType=Application | 51 | 51 |
| Those applications with distinct nonempty ProductName | 48 | 48 |
| ServerComponents export root objects | 24 | 24 |
| SASLibrary export root objects | 8 | 7 |
| DocB source files included in v23 collection.json | 0 | 0 |

The 672 software-export objects comprise 69 SoftwareComponent,
220 DeployedComponent, 279 ConfiguredComponent, 80 ServiceComponent,
15 ServerComponent, seven LogicalServer and two ServerContext objects.
They are not 672 installed products. The same 15/7/2 server objects are repeated
in the ServerComponents export and must not be counted as additional servers.

The registry name sets are identical between environments. The 48 application
ProductName sets are also identical. Examples present in both environments:

- Visual Analytics 7.5
- SAS Studio Mid-Tier 3.83
- Web Infrastructure Platform 9.4
- SAS Environment Manager (SoftwareVersion 2.5.6 on that object)

The complete literal review list and per-object source locators are preserved
in `cases/sas94/LLoydsLex/reports/docb-product-review-20261111/Product_List.md`
and `Product_List.json`. Three further Application objects have no ProductName:
`Web Infra Platf Sched Svcs 9.4`, `Foundation Services 9.4` and
`SAS Application Infrastructure`. Those labels are explicitly taken from Name.

Only one of the 48 names exactly matches a registry display name:
`SAS Environment Manager`. Name differences are not proof of different products;
abbreviations, versions and granularity differ. ProductIdentifier alone is also
insufficient: identifier 826 occurs on multiple distinct application objects.

## Implications for Products

The original template describes **installed SAS Product bundles**. The current
184-line list is the detailed registry component inventory. Its installation
evidence is useful, but that does not demonstrate an appropriate product-bundle
summary. The DocB application list supplies configured names, versions and
metadata identities, but also contains configuration data, service applications
and framework objects. Replacing 184 names with all 48 ProductName values would
not by itself resolve the semantic difference.

A defensible mapping should combine installed-product evidence from the
registry with explicitly related configured application evidence from Metadata.
It should retain the full technical inventory, distinguish configured/installed/
licensed states and avoid claiming a local installation solely from a metadata
object. Fuzzy name matches must not silently establish identity. No products
may be borrowed from the Word example or the other environment.

The v23 list is populated exclusively from registry evidence. DocB files were
present on disk but absent from the normalized collections used for those
deliveries, so they could not contribute to that field. Previous Software Order
analysis of DocB does not constitute validation of this Products mapping.

## Collector and parser gaps found

The current SAS batch metadata program does not request `ProductName`,
`SoftwareVersion` or `ProductIdentifier` for SoftwareComponent/server objects.
The existing XML importer retains the first two but omits `ProductIdentifier`.
It also handles only a subset of the component types present in the DocB export.
A product comparison therefore needs coordinated collection/import changes,
including the output attribute allowlist, plus verified associations and tests.
Those changes and the product-bundle crosswalk are not implemented by this audit.

## Reproducible evidence

Private audit directory:
`diagnostics/operations/sas94-page11-docb-comparison-20261111/`.

`comparison.json` records all six paths/hashes, root-type counts, actual parser
validation results, per-application IDs/names/versions/XML locators, v23 missing
fields, historical Plan sources and name-set comparisons. Six additional JSON
files contain the freshly parsed evidence bundles. These are local parsing
checks, not a live SAS/Metadata execution. Existing reports and original inputs
remain unchanged.

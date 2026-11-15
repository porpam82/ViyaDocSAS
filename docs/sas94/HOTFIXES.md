# SAS Product Hot Fixes installed — section 4.1.3

Reviewed on 11 November 2026. This revision ends before Key Configuration Files.
The original template supplies the two standard paragraphs and table design;
it supplies no product names or hotfix numbers. Its SHA-256 is recorded in
`app/platforms/sas94/assets/hotfixes-standard.json` and checked against the template contract.

## Mapping and collection

| Document field | Source | Interpretation |
|---|---|---|
| SAS Product | `registry.xml`: `/Registry/Key[@name="Machine"]/Key[@name="INSTALL"]/Key/Key/Key/Value[@name="displayname"]/@data` | Product in the same host, registry, product ID, version and platform as the maintenance entry. |
| Hot fix Numbers | The same product's `Key[@name="maintenance"]/Key/Value[@name="id"]/@data`, where `displayname` starts with `Hotfix ` | Individual installed-registry hotfix IDs; excludes maintenance-release entries, supplied licences and downloaded containers. |
| Heading host | Existing host-bound report identity | Retain the approved heading, including explicitly recorded aliases. |
| Standard prose and column headings | Original template body children 345, 346 and 348 | Exact standard wording and original formatting; not evidence of engagement dates. |

The collector already looks for `<SASHome>/deploymntreg/registry.xml` and
`<SASHome>/SASDeploymentRegistry/9.4/registry.xml` through `registry_xml` and
`registry_xml_variant` in `collectors/sas94/file_catalog.tsv`. It emits sanitized
`sas.products`, `sas.hotfixes` and `sas.maintenance` records and a file/parse
inventory. Source paths, locators, observed host, time and available hashes travel
with those records. This is not a raw registry download.

Run the existing collector on **each server** and retain its packages until
consolidation. No new question, release or target dependency is needed;
the package remains `dist/SAS94_Collector_v5.2.12.tar.gz`. Read/size/scan/parser
limitations still apply. If the registry is unavailable, provide a readable
registry or its scoped formatted Deployment Registry export. An empty hotfix
extraction is not proof that no hotfixes are installed.

Older Shell projections carry product ID/version in hotfix records and full names
in product records. `HotfixData` joins these within the same collection/file
snapshot. Structured imports assign source IDs to individual projections, so the
join also checks package scope, path, hash when available and collection time.
It never substitutes a product from another host or unrelated registry.
Ambiguous names and unvalidated observations remain incomplete and yellow.

Group by sourced product name, remove duplicate numbers within that product and
host, and sort products alphabetically and numbers by ID. Keep every observation
and its sources in `Hotfixes_Mapping.json`. No application date is inferred.

## Reusable execution

On the report workstation:

```sh
.venv/bin/python -m app.cli sas94 hotfixes \
  /absolute/path/collection.json \
  '/absolute/path/current-report.docx' \
  /absolute/path/new-delivery
```

The output directory must be new. It receives the revised Word, the same source
facts (with input-package verification refreshed), `Hotfixes_Mapping.json`, English `Hotfixes_Mapping.md`,
`Hotfixes_Review.json`, manifest and checksums. Full generation uses the same
resolution, grouping, original prose and mapping. The isolated command preserves
every other body element byte for byte and all other DOCX ZIP members.
Row/cell/paragraph/run formatting is checked against template prototypes.
PDF conversion does not rewrite the Word.

## Lloyds validation v28

| Environment | Independent source | Individual IDs | Product rows |
|---|---|---:|---:|
| Pre-production | `cases/sas94/LLoydsLex/Collect_Info/Preprod/registry.xml` | 86 | 58 |
| Production | `cases/sas94/LLoydsLex/Collect_Info/Prod/registry.xml` | 86 | 58 |

Every product/ID was checked against its source XPath and source hash. The two
separately validated registries yield identical hotfix lists. The 183 other
maintenance entries per environment are not hotfixes. Unbound formatted registry
observations do not populate these host tables.

Deliveries: `cases/sas94/LLoydsLex/reports/preproducao-v28-hotfixes/` and
`producao-v28-hotfixes/`. `Hotfixes.pdf` contains physical report pages 25–26.
Only body children 355, 356 and 358 changed from v27. The rest of the document
retains its content. Full reports contain 39 and 40 pages respectively.

**106 tests passed** (26.16 seconds): new resolver, single/multiple hosts,
duplicate/absent/conflicting observations, Shell source joins, English yellow
missing values, generation and immutable Word boundaries, General Summary,
report pipeline, POSIX AWK parsing and collection-package import. Additional real
registry/PDF checks verified all 86 IDs and 58 names in both PDFs; the four section
pages were visually inspected. No live SAS/Metadata or customer-server collector
execution was performed. Registry snapshots do not certify live operation or
application during the engagement.

Evidence: `diagnostics/operations/sas94-hotfixes-v28-20261111/`, including
`tests-final.txt`, `registry-validation.json`, `pdf-validation.json` and page
images. Original templates, inputs, v27 deliveries and collector executable
remain unchanged.

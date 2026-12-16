# Original template page 10 — Deployed Physical Architecture

## Permanent visual acceptance rule · 16 December 2026

Use the owner’s private arquitectura.png as a style reference only. Keep the
unaltered original outside Git and separate from configuration comparison.
Never embed it or transfer its example inventory, paths, storage or speeds.

The Word path uses physical_diagram.render_pages with architecture.apply_architecture.
Generate one inline image at template width beneath Heading 2. Preserve aspect
ratio and the inherited keep-with-next setting. Use a white field, discreet
server outlines, teal role headings, light tiers, rounded blue component blocks
and a small server glyph beside the OS. Center and wrap labels. Keep FQDNs
intact in the corresponding vector text. Reflow complete machine boundaries
by count with a fixed readable type size. Flag overflow before generation.
Never split, drop a machine or silently shrink text.

Use the deployment, environment and verified machine mapping. Show each
machine once with its own roles, including combined and Grid roles, primary
software and operating system. Use names without versions. Represent Metadata
by SAS Metadata Server and evidence-backed application contexts by SAS
Application Server. Preserve Grid roles and Base SAS where applicable.
Keep auxiliary data servers on that application level in technical inventories.
Retain dedicated or explicitly declared database roles. Require server-side
markers or attributed runtime proof for discovery. JDBC settings, libraries
and clients alone cannot establish hosting. Keep paths, detailed inventories, diagnostics
and evidence states out of the picture. No inferred network or storage.
Verify host identity, embedded PNG hash, aspect, count, heading placement and
readability on the rendered page. Native Word and owner review remain separate.

## Historical v19 and v20 examples

The earlier picture geometry and inventory below are historical only.

The subsequent v20 [standard-text correction](PAGE_10_TEXT.md) restores the
original 3.5/3.5.1 introductions visible on the same page. It preserves the v19
diagram and changes only the environment-specific values in those sentences.

The v19 section used the original diagram relationship, anchor, size and position.
The source template's four example machines, Windows paths and network speed
are not installation evidence. The v19 diagram showed the observed host,
Linux release, paths and selected primary components backed by that host's
registry and supplied configuration. It does not draw unproven network links.

| Diagram element | Source / rule | Pre-production | Production |
|---|---|---|---|
| Deployment | Existing attributed operator declaration; local role selection alone is insufficient | Single Machine Deployment | Single Machine Deployment |
| Environment | Collector/project environment answer | Pre-production Environment | Production Environment |
| Observed host | `hostname.txt`; explicit hostname/FQDN aliases deduplicated | apptuv9f9f.onprem.cloud.test.group | trnvaprd.onprem.cloud.group |
| Linux | `rhel.txt`, measured distribution/version; not licence platform | Red Hat Enterprise Linux 9.8 | Red Hat Enterprise Linux 9.8 |
| SASHome | Host-bound `registry.xml` and supplied installation facts | /app/sas/sashome | /app/sas/sashome |
| Configuration root | Literal `CATALINA_BASE` before `/Web/WebAppServer/`, in each supplied `setenv*.sh` | /app/sas/config/Lev2 | /app/sas/config/Lev1 |
| Installed primary components | Host-bound `registry.xml`: `base`, `lasr`, `erssvr`, `tcsvr`, `biprepmid`; source names and package versions retained | 5 components | 5 components |
| Configured web instances | `setenv1_1.sh`, `setenv2_1.sh`, `setenv12_1.sh`: `CATALINA_BASE` | SASServer1_1, SASServer2_1, SASServer12_1 | SASServer1_1, SASServer2_1, SASServer12_1 |
| Other service placement and relationships | Component-specific local configuration plus read-only Metadata machine/server associations | To be confirmed, yellow | To be confirmed, yellow |

Files are under the respective environment directory:

- `/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/Collect_Info/Preprod/`
- `/mnt/Lab/ViyaDocSAS/cases/sas94/LLoydsLex/Collect_Info/Prod/`

The deployment assertion is recorded in
`cases/sas94/LLoydsLex/report-context-single-machine-20261105.json`.
Each delivery contains `Page_10_Mapping.json/md` with exact source paths,
hashes, line/XML locators, evidence classes, host attribution and transformations.
The source data and all registry components remain in `collection.json`.
The diagram is an architecture overview, not a replacement for the complete
installed-product inventory or the previously reviewed licence list.

## Exclusions and remaining evidence

The supplied plan contains two planned machines. Those are not added as deployed
machines. The supplied Metadata endpoint extracts contain 37 entries per
environment. They are retained in the evidence but not drawn as 37 services or
extra physical machines. In Pre-production, the endpoint name
`trnvapprd.onprem.cloud.test.group` differs from the observed Linux hostname.
An alias/association must be established before connecting those objects to the
observed machine. A single-machine declaration does not establish that alias.

The licence's SAS Metadata Server entry does not establish a configured local
Metadata service. Its placement, Object Spawner/Workspace placement and complete
service relationships remain yellow. No default Metadata port, network speed,
CPU quantity, shared filesystem or remote host is invented. A registry package
version is not the global SAS maintenance level or proof that a service runs.

## Collector mapping

The existing POSIX collector 5.2.9 already gathers the needed input categories.
No new software, password question or operator action is introduced for this
page. Run it on each source host with the actual SASHome/configuration roots.

| Required evidence | Existing collection mechanism | Use / limitation |
|---|---|---|
| Host/FQDN and distribution | Linux hostname/FQDN probes and `/etc/os-release` or release file | Physical observed identity and OS |
| Installed packages | `file_catalog.tsv`: `registry_xml`, `registry_xml_variant`; `parse_sas94_files.awk` registry projection | Names, package versions and installation paths, bound to collecting host |
| Web instance roots | Catalogue `web_jvm`; safe literal Shell parser | `CATALINA_BASE` exported without executing `setenv.sh` |
| Metadata placement | `metadata_oma`, `metadata_oma_variant`; local component discovery | `SASMeta/MetadataServer/omaconfig.xml` or custom context equivalent |
| Object Spawner | `spawner_cfg`, `spawner_metadata`, `spawner_omr`, `spawner_start` | Local paths and permitted connection parameters; scripts never executed |
| Workspace and other contexts | Existing dynamic discovery and context CFG projections | Actual custom context paths; mere product presence is insufficient |
| Server/host relationships | Existing read-only SAS Metadata queries | Preserve object IDs and machine associations; endpoints alone do not establish physical placement |

The current page renderer consumes normalized host identities, registry entries
and literal web configuration. It does not yet render the collector's complete
`discovered_components` graph or certify Metadata relationships. Those records
remain in the package for further review; this page is explicitly **partial**.
Receiving new evidence must therefore include reviewing its graph mapping, not
merely replacing a yellow label manually. Missing/inaccessible files and
collector limits remain evidence gaps.

## Generation and preservation

Implementation: `app/platforms/sas94/architecture.py`. Shared deployment rules
were extracted unchanged from the cover into `deployment.py`; the cover and
architecture use the same topology decisions without coupling diagram generation
to the cover's product-line capacity.

```sh
.venv/bin/python -m app.platforms.sas94.cli architecture \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery
```

Full generation uses the same mapping and renderer. Pillow 12.2.0 is a report
workstation/container dependency, pinned in runtime/development/browser locks.
Its bundled font makes the diagram independent of system fonts and external
graphics programs. The SAS host collector remains POSIX Shell without Python.

Only the section 3.4 body range and `word/media/template-architecture.png` change
in targeted revision. Other ZIP members and XML before/after the range are
byte-identical. Original styles, relationships, margins and picture geometry
remain unchanged. The template file and previous deliveries remain unchanged.

**Necessary layout correction:** the previous floating picture extended beyond
the bottom of physical page 8. A page break before the section 3.4 heading puts
the complete original-size drawing on the next page. Subsequent pagination may
change; subsequent section content is not edited. The formatting audit accepts
this exception only on that exact heading.

The original slot supports at most four host cards, six primary component lines
and five web instance lines in the single-host overview. Oversized layouts or
labels fail explicitly for layout review; machines or entries are never silently
truncated. Larger deployment diagrams need a reviewed presentation adjustment.

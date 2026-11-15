# Utilities reference review — 11 November 2026

## Owner-authorized provisional Lloyds preview

After the evidence-backed v36 delivery, the owner explicitly requested using
this Utilities reference with Lloyds paths for review. The separate v37
`preproducao-v37-utilities-preview` and `producao-v37-utilities-preview` deliveries
implement that exception for **4.1.6 only**. Earlier restrictions below describe
the evidence-backed baseline, which remains unchanged.

Fourteen existing relative log destinations per environment now have provisional
absolute paths, highlighted yellow. Three use explicit reference roots (Metadata
journal and two WIP log files); eleven require proposed directory joins. The
Lloyds filenames, aliases and existing absolute values are retained. Unknown
product log destinations remain unknown. No products, versions, ports or
topology from the reference installation are transferred.

`Utilities_Review_Changes.json` and `Utilities_Review_Mapping.md` in each preview
record original values, source keys/lines/hashes, prefix substitutions and
additional assumptions. No mixed-customer collection.json is created, and this
exception does not change automatic collection or report evidence rules.
The original template and all report content outside 4.1.6 remain unchanged.

## Evidence-backed reference review

Source: `/mnt/Lab/ViyaDocSAS/cases/sas94/Utilities/`.
The owner explicitly identified this as a different installation, not Lloyds.
Its structures and property names inform reusable collection rules. Its values,
products, topology, server names, versions and paths must not populate Lloyds.
No Lloyds document or evidence bundle was changed by this review.

## Actual contents and observed limitations

147 files, 22,707,462 bytes: 75 properties files, three XML files, two launch
scripts and 67 vendor script/template/support files. The properties contain 47
unique log-related keys, with 49 distinct key/value pairs over 1,308 repeated
observations. Repetition is not independent confirmation of current state.

Many component files are broad Deployment Wizard snapshots with thousands of
inherited properties. A filename such as metadatasrv.configuration.properties
is not proof that every property inside belongs to Metadata or is active.
For example, Workspace and Pooled Workspace patterns differ between SASApp and
SASAppFM. Preserve source file, component, application context and snapshot
identity. Deduplicate equal observations without losing provenance; resolve
conflicting or differently scoped observations explicitly.

The primary file defines flags for fifteen numbered web servers, of which five
are true in this snapshot. It also contains product-to-server assignments for
products not necessarily installed. Neither fifteen definitions nor five true
flags proves the number of running/local instances. Corroborate with registry,
configured directories, local process/service evidence and Metadata deployment.

## How these files help the report

| Report section | Useful files/keys | What is established | Additional evidence |
|---|---|---|---|
| 3.5 Software installation distribution | Dated plan.*.xml copies | Planned products, machines and deployment design | Keep registry as installed-product evidence; identify the selected original plan separately |
| 4.1.1 General Information | configuration.properties: sas.home.dir, config.lev.dir, recorded host/component settings | Recorded installation/configuration roots | CPU/RAM/OS still require the real host collector |
| 4.1.2 Product Bundle / Installation Folder | *.install.dir in properties | Additional recorded installation references | Do not replace installed registry records with a global/default property catalogue |
| 4.1.4 Key Configuration Files | config.lev.dir and component config.dir.name fields | Root and component directory naming clues | Relative components need explicit context; inventory actual files and instances |
| 4.1.5 Product Repositories | iomsrv.httpserver.repository.dir; iomsrv.metadatasrv.backup.dir; svrbakupevm.shared.vault.dir; bihpgrdc.autoload.*.dir | Repository and backup configuration | This reference has relative Metadata Backups and a blank shared vault; neither is an absolute verified destination |
| 4.1.6 Location of SAS log files | configuration.properties and Metadata/Spawner/Workspace/Pooled/Stored/Batch/jps/webinfdsvrc/bihpgrdc component files | Explicit log directories and configured filenames/patterns | Some entries remain relative; collect original logging configurations and launcher references |
| 4.1.7 Port assignments | iomsrv.*.port, spawner.*.port, webappsrv.*.port/port.actual | Recorded component port values | Distinguish base/default and actual/offset values, disabled definitions and listening ports |
| 4.1.8 Applications by Web Application Server | webappsrv.<product>.server, webappsrv.server*.name, webappsrv.server*.is_enabled | Configured assignment and enabled/disabled flags | Filter generic candidates through actual configured/deployed products and instances |
| Service definitions, VA, product URLs, backups | Service properties, webapp.*.url, component hosts, VA paths, backup settings | Additional candidate configuration fields | Empty/default values and unavailable host/component association remain unresolved |
| Collector question/rule design | configBundle.xml property owner/type/prompt/depends/rule | Deployment Wizard field definitions and dependencies | This is schema/UI metadata, not the selected installation values; do not execute rule expressions |
| Startup interpretation | configure.sh, launchconfigtarget.sh, script_templates/* | Vendor launch/generation mechanisms | Never execute these files during collection; templates with blank variables do not establish actual launch/log paths |

## Direct findings for 4.1.6

The following line references refer to the supplied configuration.properties;
all are examples from the non-Lloyds installation, not values to copy:

| Property | Line | Relevance |
|---|---:|---|
| config.lev.logs.dir | 1591 | Explicit level log root |
| config.lev.web.logs.dir | 1605 | Explicit web log root |
| iomsrv.metadatasrv.log.file.name | 3141 | Metadata filename pattern |
| iomsrv.workspacesrv.log.file.name | 3256 | Workspace pattern for the source context |
| services.rmi.log.file.name | 4564 | Remote Services filename, requiring its base directory |
| spawner.objectspawnr.log.file.name | 4629 | Object Spawner filename pattern |
| webinfdsvrc.config.logs.dir | 7061 | Explicit WIP Data Server log directory |
| webinfdsvrc.logs.dir | 7088 | Another explicit WIP Data Server log-directory property |
| bihpgrdc.autoload.applications.logs.dir | 517 | Explicit VA application/AutoLoad log directory |
| bihpgrdc.autoload.logfile.name | 524 | AutoLoad filename/rotation pattern |

These are useful new source candidates, especially WIP Data Server and VA log
roots. They do not complete every web application's log filename. Existing
DocB projections already share seventeen log keys with this Utilities source.
The Lloyds copies of Utilities are needed to extract their actual remaining
values. Do not produce them by replacing /opt/... with /app/... or Lev1/Lev2.

## Collector verification and change

The existing catalogue already covers:

```text
<SASConfig level>/Utilities/configuration.properties
<SASConfig level>/Utilities/*.configuration.properties
<SASConfig level>/Utilities/metadata.connection.properties
<SASConfig level>/Utilities/plan*.xml
<SASConfig level>/Utilities/configBundle.xml
```

The actual AWK parser was tested against twelve supplied properties files.
It previously omitted bihpgrdc.autoload.logfile.name. It also did not retain
important web enablement and product/server-assignment keys. Version 5.2.16
adds these narrow fields, preserving false/no flags and rejecting executable or
unresolved strings. All selected log fields from the twelve files now retain
the exact source value. Some component snapshots contain unresolved web fields
and correctly receive partial diagnostics; this is not a failed log extraction.

49 regression/focused tests pass, including the original BIC response files,
secret omission, four installed AWK command variants, dynamic values, custom
web names and report mappings. No SAS batch, live Metadata or original vendor
script was executed. No new prompt is needed: the supplied SAS configuration
root is sufficient to search Utilities within existing bounds. Sensitive
properties are filtered; do not use an indiscriminate raw-directory archive as
the collection mechanism.

The report-side use of new web flags/assignments and additional log-directory
keys still needs section-specific ownership/resolution rules. This collector
change exports evidence; it does not claim complete report mapping or invent
product/locality associations.

Detailed selected observations, hashes, parser-before/after results and the
reproducer are under:
`diagnostics/operations/sas94-utilities-reference-20261111/`.

## Subsequent integration — collector 5.2.17 and report v36

The initial review above describes the 5.2.16 change. The subsequent report
work adds host-scoped enabled-server/product assignments, explicit application
context roots, configured ports, backup settings and VA/account fields through
the shared report resolver. Sources and restrictions for each section are in
`REMAINING_SECTIONS.md`; the local properties collector and selected Metadata
query retain these fields without requiring Python on the client.

Lloyds values in v36 come from its own evidence, including its DocB exports.
The Utilities reference remains outside both Lloyds evidence bundles. Its
defaults, paths, products and topology have not been substituted into either
report. It cannot resolve a missing Lloyds log root or establish hardware,
running services, successful backups or support entitlement.

Final validation: 824 tests passed, 18 skipped and one deselected; the packaged
5.2.17 collector also passed an actual `/bin/sh` run with no Python in PATH and
output archive verification. SAS/Metadata query execution remains simulated.
See `REMAINING_SECTIONS_VALIDATION.md` for the complete validation boundaries.

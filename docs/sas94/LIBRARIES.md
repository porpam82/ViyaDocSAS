# Chapter 5 — SAS Libraries Assigned in Metadata

Use the original chapter introduction and three columns: SAS Library, SAS Engine,
Location/Connection. The December 2026 owner amendment authorizes widths of
32%, 14% and 54% respectively, preserving table style and standard text. Do not add libref,
host, validation or provenance columns without an explicit template change.

| Field | Source | Rule |
|---|---|---|
| SAS Library | SASLibrary.Name | Preserve actual configured label; do not substitute libref or registry product name. |
| SAS Engine | SASLibrary.Engine | Preserve the recorded engine, including BASE and SASIOLA. |
| Location | SASLibrary.UsingPackages -> Directory.DirectoryName | Preserve configured path and provenance; resolve relative values only using the owning Workspace associations and a proved configured base. Never prefix SASConfig by convention. |
| Connection | SASLibrary.LibraryConnection -> SASClientConnection.RemoteAddress or HostName; Port; optional Name and Service | Use the owning library's explicit object relationship. Address conflicts and missing/invalid ports remain unresolved. TCPIPConnection uses HostName. Avoid duplicating an existing Connection: prefix. |
| Database | SASLibrary.UsingPackages -> DatabaseSchema.SchemaName; owning DatabaseCatalog.Name | Preserve explicit schema/catalogue associations and sanitized connection identifiers. Do not expose authentication information. |

Each rendered value keeps source file/hash/XML locator and fact IDs. A chapter
review additionally records library/connection/directory IDs and libref in its
sidecar evidence. Configured library presence does not prove runtime assignment,
data availability, connectivity or creation date during the engagement.

The owner's December 2026 amendment supersedes the previous rule that highlighted
all relative paths. A confirmed configured relative path remains confirmed and
is not yellow merely because its execution base is unavailable. An XML
IsRelative=0 flag does not make Data or Data/valib absolute. Missing or conflicting
source values still require field-level confirmation.

Every referenced directory and library connection contributes to completeness.
One valid member cannot conceal another missing or conflicting member. Preserve
the known locations, add a yellow `To be confirmed` fragment for unresolved
members, and retain their object IDs and source evidence in structured diagnostics.
The aggregate location is partial; known paths remain unhighlighted.

Resolution follows explicit SASLibrary.DeployedComponents -> ServerContext ->
UsingComponents LogicalServer -> UsingComponents Workspace ServerComponent edges.
Each owning Workspace must have one unambiguous base, established by its selected
WorkingDirectory property or its LaunchScript and complete bounded startup chain.
One resolved server must not conceal another unresolved server. Distinct proved
server locations remain separate values; repeated values collapse with all
context, host, library IDs and source evidence retained in the mapping.

The Collector projects selected assignments (LEVEL_ROOT, APPSERVER_ROOT,
CONFIGDIR), source edges and cd statements from WorkspaceServer.sh and its
usermods, appservercontext_env.sh and its usermods, level_env.sh and its usermods,
and optional hadoop_env.sh. Read-only file observations establish the standard
conditional context-level and Hadoop source choices in both extracts and original
content modes. Absence from an incomplete inventory never establishes absence.
No sourced script, arbitrary expression, eval or customer autoexec is executed.

The static grammar accepts only literal/simple variable paths and the exact
standard Workspace argument-quoting tail. Unknown commands, missing/truncated
files, source cycles, changed hashes, unsupported readonly/mutation expressions,
single-quoted variable literals and unquoted word splitting prevent resolution.
Every source must have a content hash, path, host and capture timestamp; joins
remain inside the original package (or explicitly bounded original-file capture)
and the same host/timestamp. Metadata launcher provenance must match that capture.

This proves the configured launch working directory, not the effective directory
of an existing SAS session. Results retain runtime_verified=false and the original
configured relative value. An uninspected autoexec or runtime override can still
affect an individual session; the report does not claim runtime verification.

The Collector requests SASLibrary Name/Engine/Libref/IsPreassigned and
DeployedComponents/UsingPackages/LibraryConnection; Directory DirectoryName and
IsRelative; connection HostName/RemoteAddress/Port. The shell generates and runs
the Metadata query automatically when authorized/available. Its existing CFG,
appserver autoexec and context collection can support review of a relative base;
those source files must not be executed merely to resolve a path. A local batch
LIBNAME list is not a substitute for the Metadata library inventory.

Pre-production review v58: eight libraries, three LASR connections populated from
RemoteAddress, no empty template cells; Data and Data/valib remain yellow for base
resolution. Source: DocB_SASLibraries_05NOV2026.xml. Report and exact mapping:
cases/sas94/LLoydsLex/reports/preproducao-v58-metadata-libraries/.
That historical review predates the December amendment and is not the current
highlighting acceptance rule. The implementation is in library_locations.py,
called by remaining_data.py and both full/targeted renderers; synthetic coverage
is in test_sas94_library_locations.py and test_sas94_remaining_sections.py.
The fix applies to subsequent customers/environments;
no client-specific host, port, library or instance names are embedded in the code.

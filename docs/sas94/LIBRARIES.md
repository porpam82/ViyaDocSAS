# Chapter 5 — SAS Libraries Assigned in Metadata

Use the original chapter introduction and three columns: SASLIBRARY, SAS Engine,
Location/Connection. Preserve its layout and standard text. Do not add libref,
host, validation or provenance columns without an explicit template change.

| Field | Source | Rule |
|---|---|---|
| SASLIBRARY | SASLibrary.Name | Preserve actual configured label; do not substitute libref or registry product name. |
| SAS Engine | SASLibrary.Engine | Preserve the recorded engine, including BASE and SASIOLA. |
| Location | SASLibrary.UsingPackages -> Directory.DirectoryName | Retain exact path; do not borrow another library's directory or prefix SASConfig by convention. |
| Connection | SASLibrary.LibraryConnection -> SASClientConnection.RemoteAddress or HostName; Port; optional Name | Use the owning library's explicit object relationship. Address conflicts and missing/invalid ports remain unresolved. TCPIPConnection uses HostName. Avoid duplicating an existing Connection: prefix. |

Each rendered value keeps source file/hash/XML locator and fact IDs. A chapter
review additionally records library/connection/directory IDs and libref in its
sidecar evidence. Configured library presence does not prove runtime assignment,
data availability, connectivity or creation date during the engagement.

Relative paths stay yellow unless a supported base is established. An XML
IsRelative=0 flag does not make strings such as Data or Data/valib absolute.
Keep the recorded value and request/review the associated application-context
and session working-directory evidence before composing a full path.

Collector 5.2.30 already requests SASLibrary Name/Engine/Libref/IsPreassigned and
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
The fix is in remaining_data.py and applies to subsequent customers/environments;
no client-specific host, port, library or instance names are embedded in the code.

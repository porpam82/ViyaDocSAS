# Section 7 — SAS Solution Configuration Information

Keep all original paragraphs, headings and table labels. Replace dynamic values
only. This section records configuration; it does not prove running services,
physical paths or that a setting was created during this engagement.

| Template row | Source and mapping | Limits / collection |
|---|---|---|
| Host name of SAS LASR monitor | Hostname of an explicit valid bihpgrdc.hpmc.url | Existing Metadata query. When all recorded SASIOLA servers have SMPMODE=1, data server type is None and no endpoint is configured, the distributed monitor is inapplicable. An invalid URL remains unresolved. Ask for the actual monitor URL/host or an explicit non-applicability confirmation if inaccessible. |
| Host name of SAS LASR root node | bihpgrdc.lasrserver.host | Retains the configured LASR host reference in the original row; does not assert a separate distributed root role in SMP mode. |
| Host name of SAS LASR worker node | Every collected SASIOLA ServerComponent must have explicit SMPMODE=1 before displaying Not applicable (non-distributed LASR) | Collector 5.2.33 requests SMPMODE via Properties. Missing, conflicting, distributed or mixed modes require topology/worker-host evidence. The global Single Machine answer is not enough. |
| LASR data server type | bihpgrdc.lasrserver.dataserver.type | Preserve literal None when actually recorded; no inferred absence. |
| LASR path | bihpgrdc.lasrserver.path; SASIOLA INSTALL values retained as corroboration | Configured path, not filesystem existence. Do not replace it with the sigfiles path. |
| Protocol | Common explicit scheme of evidenced VA application endpoints | Mixed/missing protocols remain unresolved. Current case uses GetTCPConnections.log. |
| Visual Analytics High-Performance - Product Repository | bihpgrdc.lasrserver.sigfiles.path; SASIOLA PATH values retained as corroboration | Record the repository path literally; no invented installation-root substitution. |
| Visual Analytics Services - Version | The SAS Visual Analytics Services product's own registry display version | Existing registry collection; do not reuse the Foundation version. |
| Visual Data Builder - Version | The SAS Visual Data Builder product's own registry display version | Existing registry collection; do not copy another product's version. |

Implementation: solution_configuration.py, report_metadata.py, RemainingData.va()
and the shared renderer. Both direct DOCB and portable CSV input retain the owning
SASIOLA object and property source. Unknown Property values and unrelated component
SMPMODE fields cannot establish a LASR mode. Existing generic resolver fallbacks
were corrected: monitor no longer falls back to lasr.host, and LASR path no longer
uses the unrelated sigfiles setting.

## Collector and missing information

Collector 5.2.33 extends the finite technical Property-value list with SMPMODE,
INSTALL and PATH. The report requires an explicit ServerComponent/SASIOLA
Properties edge. The portable parser rejects invalid modes and nonliteral paths;
existing credential filters and read-only budgets remain in force. No raw Notes,
service commands or SAS data-table reads are introduced. Python is not required
on the client.

For distributed/mixed configurations, a separate worker list and its owner/server
association are still required. No general worker-list parser or real LASR runtime
validation is claimed in this release. An authenticated Metadata collection must
be complete enough for the relevant server scope; unobserved servers remain out
of scope. Additional paths must be supplied to bounded discovery when inaccessible
or outside the confirmed roots. Configuration path values alone do not prove that
the collector inspected those directories.

For distributed or unresolved LASR topology, obtain the monitor URL or explicit owner confirmation. The
existing targeted report answer mechanism supports
visual_analytics.monitor_host and visual_analytics.worker_hosts[].name; any answer
must retain attribution. The current collector does not add a mandatory monitor
question or invent a value after finding an empty URL.

## Lloyds Pre-production v62

The two recorded LASR servers have SMPMODE=1 in both supplied component DOCB
exports. Workers are therefore non-applicable for these configured servers.
The monitor remains yellow: bihpgrdc.hpmc.url is explicitly empty. /opt/TKGrid is
recorded in both the VA configuration and each server INSTALL property; its
physical existence and use have not been tested. The repository is
/app/sas/config/Lev2/AppData/SASVisualAnalytics/VisualAnalyticsAdministrator/sigfiles.
VA Services and Visual Data Builder both have recorded display version 7.53.

Eight of nine cells are mapped, counting the source-supported non-applicable
worker field. The remaining monitor field prevents a complete-coverage claim.
Exact sources and empty-field evidence accompany the delivery:
cases/sas94/LLoydsLex/reports/preproducao-v62-solution-configuration/.
All other sections and the original template are preserved. Offline and simulated
checks do not establish successful SAS execution or complete live topology.

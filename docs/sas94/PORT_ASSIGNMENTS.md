# 4.1.7 — configured SAS product ports

Implementation: `port_rules.py` selects properties; `report_metadata.py` projects DocB and portable query records; `port_assignments.py` resolves component ownership; `RemainingData.ports` combines these with existing connection/instance rows. Full and targeted document generation use the same mapping. The original template supplies layout and standard text only, never port values.

## Exact component property catalogue

All keys below refer to the owning object’s `Notes/TextStore/@StoredText`. The collector exports only these selected values plus their host/enablement keys, preserving Note ID and property line. No default port values are used.

| Metadata class | Property | Report product | Endpoint host property | Purpose |
|---|---|---|---|---|
| globalroot | server.mailsrv.port | E-Mail Server | server.mailsrv.host | External SMTP dependency |
| globalroot | midtier.multicast.port | Multi-Cast port | Owning machine/container or explicit deployment-level relationship | Multicast |
| globalroot | vfabrcersvrc.server.http.port | SAS Web Server | vfabrcersvrc.host | Front-end HTTP |
| globalroot | vfabrcersvrc.server.https.port | SAS Web Server | vfabrcersvrc.host | Front-end HTTPS |
| globalroot | webappsrv.jms.server.port | SAS Web Application Server | webappsrv.jms.server.host | JMS broker |
| globalroot | webappsrv.jms.server.jmxport | SAS Web Application Server | webappsrv.jms.server.host | JMS broker JMX |
| jps | services.rmi.port | SAS Foundation Services | services.rmi.host | Remote Services RMI |
| wipschedsvcs | wipschedsvcs.cache.locator.port | SAS Web Infrastructure Platform Scheduling Services | wipschedsvcs.cache.locator.host | Cache locator |
| vfabrchyperc | vfabrchyperc.server.multicast.port | SAS Environment Manager Configuration | Owning machine/container or explicit deployment-level relationship | Multicast |
| vfabrchyperc | vfabrchyperc.server.database.server.port | SAS Environment Manager Configuration | vfabrchyperc.dbms.host | Database dependency |
| vfabrchyperc | vfabrchyperc.server.webapp.port | SAS Environment Manager Configuration | Owning machine/container or explicit deployment-level relationship | Management console HTTP |
| vfabrchyperc | vfabrchyperc.server.webapp.secure.port | SAS Environment Manager Configuration | Owning machine/container or explicit deployment-level relationship | Management console HTTPS |
| hyperagntc | hyperagntc.agent.setup.agentPort | SAS Environment Manager Agent | Owning machine/container or explicit deployment-level relationship | Agent endpoint |
| sasinfrastructuredata | iomsrv.webinfdsvrc.port | SAS Web Infrastructure Platform Data Server | iomsrv.webinfdsvrc.host | Database endpoint |
| (ServiceComponent) | server.dproserver.port | SAS Deployment Tester - Server | server.dproserver.host | Deployment Tester |
| iom spawner | spawner.objectspawnr.portbank.port1 | SAS Object Spawner | spawner.objectspawnr.host | Port bank 1 |
| iom spawner | spawner.objectspawnr.portbank.port2 | SAS Object Spawner | spawner.objectspawnr.host | Port bank 2 |
| iom spawner | spawner.objectspawnr.portbank.port3 | SAS Object Spawner | spawner.objectspawnr.host | Port bank 3 |
| bihpgrdc | bihpgrdc.lasrserver.port | SAS Visual Analytics High-Performance Configuration | bihpgrdc.lasrserver.host | LASR |
| bihpgrdc | bihpgrdc.autoload.server.port | SAS Visual Analytics High-Performance Configuration | Owning machine/container or explicit deployment-level relationship | AutoLoad LASR |
| txainfretsrv | txainfretsrv.pipeline.server.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | pipeline.server.port |
| txainfretsrv | txainfretsrv.query.server.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | query.server.port |
| txainfretsrv | txainfretsrv.proxy.server.web.admin.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | proxy.server.web.admin.port |
| txainfretsrv | txainfretsrv.index.builder.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | index.builder.port |
| txainfretsrv | txainfretsrv.query.web.server.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | query.web.server.port |
| txainfretsrv | txainfretsrv.proxy.server.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | proxy.server.port |
| txainfretsrv | txainfretsrv.server.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | server.port |
| txainfretsrv | txainfretsrv.pipeline.server.admin.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | pipeline.server.admin.port |
| txainfretsrv | txainfretsrv.qs.server.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | qs.server.port |
| txainfretsrv | txainfretsrv.pipeline.server.web.admin.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | pipeline.server.web.admin.port |
| txainfretsrv | txainfretsrv.proxy.server.admin.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | proxy.server.admin.port |
| txainfretsrv | txainfretsrv.qs.server.udp.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | qs.server.udp.port |
| txainfretsrv | txainfretsrv.crawler.admin.port | SAS Information Retrieval Studio for SAS | txainfretsrv.server.host | crawler.admin.port |

## Other port sources

- `TCPIPConnection` / `SASClientConnection`: `HostName`, `Port` and product `SourceConnections` / `ProviderConnections` ownership.
- Enabled `webappsrv.server*.{http,https}.port.actual` and `jmx.port`, with the recorded `name`, `host` and `is_enabled`. Instance identifiers are not a fixed numeric list.
- Configured application `webapp.<id>[.<subapplication>].port`, own host/protocol/enablement and container/deployment relationships. The application ID must match its Metadata class or the explicit aliases `themes → theme`, `sagemid → vae`, `webinfpltfm → preferences`. Product labels come from the registry, legal name or Metadata identity.

## Ownership, interpretation and validation

- Local endpoint host properties take priority. Components without one require an owning machine/container or their explicit `DependsOnComponents → levdirroot → os.localhost.fqdn.host.name` edge. The query host and a global single-host assumption never supply missing ownership.
- External SMTP is a dependency of its configured deployment; its remote host is retained and is not treated as a local listener. Published application endpoints may point to a load balancer; internal SASServer connectors remain separate. Multicast is not merged with a TCP product merely because its number matches.
- Require integers 1–65535 and explicit enablement where the source has an enablement switch. Disabled definitions are excluded. Conflicts, invalid ports, unknown web property ownership and unresolved component hosts are reported as issues. Missing properties do not establish product absence.
- Equal product/port rows merge their contributing sources and retain all `port_assignments` (property, object, purpose, protocol, endpoint host, report host). TCP/UDP roles remain distinguishable in provenance even if the original two-column table shows one row.
- Every populated port retains source file/hash, XML locator or SAS query source, object/property and property line. File configuration is not proof of an active listener, firewall access or successful service operation.
- Do not import template-only DataFlux, Compliance Solutions or SAS/CONNECT endpoints without that environment’s configured product evidence. Additional sites/topologies require their own sources. The collector remains bounded; no completeness claim follows from a full-looking table.

## Preventing collector/report drift

`scripts/sync_sas94_port_rules.py` generates the bounded SAS/AWK allowlist fragments from the same rule catalogue. After changing a rule, run:

```sh
.venv/bin/python -m scripts.sync_sas94_port_rules
.venv/bin/python -m scripts.sync_sas94_port_rules --check
.venv/bin/python -m pytest -q tests/test_sas94_port_assignments.py
```

The client package contains the generated SAS/AWK text; Python is only a workstation maintainer tool. Tests cover every selected property through DocB and the actual AWK importer, class/type ownership, changed port numbers, remote hosts, disabled/invalid/conflicting inputs, secret exclusion, deduplication, and targeted Word preservation. SAS execution remains unvalidated without a real SAS installation.

## Targeted report revision

```sh
.venv/bin/python -m app.cli sas94 remaining-sections \
  /absolute/path/collection.json '/absolute/path/current-report.docx' \
  /absolute/path/new-review-directory --section ports
```

Use a freshly parsed collection when additional Note fields have been added: an older projection cannot contain properties it previously excluded. Reparse the retained originals; do not invent missing values or alter sealed collector packages. The targeted revision verifies all other body XML and DOCX parts remain unchanged. The longer table can move later content to subsequent PDF pages without changing it.

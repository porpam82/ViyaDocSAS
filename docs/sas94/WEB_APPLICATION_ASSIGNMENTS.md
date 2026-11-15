# 4.1.8 — SAS Applications by Web Application Server

This section retains the original template introduction and two columns:
`SAS WebAppServer` and `SAS Product`. It lists configured installed products.
An inventory of individual WAR modules can contain several modules belonging
to one product; its count is not the number of product rows required here.

## Required evidence for each row

1. The host's installation registry supplies the product ID and display name:
   `Registry/Key[@name="Machine"]/Key[@name="INSTALL"]/Key/Key/Key`,
   with `Value[@name="displayname"]/@data`. The containing product key identifies
   the product independently of its display label.
2. A collected `SoftwareComponent.ClassIdentifier` matches that installed
   product ID. A registry entry by itself does not prove configuration on a
   particular application server.
3. Its `DependsOnComponents` edge identifies the owning `webappsrv` component.
   The web component's machine or host properties must match the report host
   through the evidence-backed host/alias rules.
4. `globalroot` Notes identify `webappsrv.<product-id>.server`, whose value is
   a server definition key such as `server2` or a custom identifier.
5. That owning web component's Notes supply
   `webappsrv.<definition>.name` and `.is_enabled`. The report displays the
   recorded logical name. It never copies instance names from the template.

Every row retains the registry source, Metadata properties and association
locators, with hashes and property line numbers. Product labels remain those
of the registry even when a WAR's presentation label is different. Missing,
conflicting or disabled definitions must not become confirmed assignments.
The current resolver excludes unsupported associations; review diagnostics
must distinguish exclusion from a verified absence of configuration.

The source model combines collected assignment observations. Multiple exported
global roots with conflicting assignment values remain unresolved; it does not
guess which deployment a global value belongs to. Obtain complete deployment
relationships or separate the evidence by installation to resolve that case.

## Physical instance and WAR inventory

The portable collector inventories each local
`Web/WebAppServer/<instance>/sas_webapps/<application>.war` boundary, including
custom names and replicas. `CATALINA_BASE` in that instance's `setenv.sh` records
its physical configuration location. This corroborates local presence; it is
not a live deployment or service health test.

Keep the logical server definition (`SASServer1`, for example) distinct from
physical replica directories such as `SASServer1_1`. Never use a loose prefix
match: SASServer1 must not match SASServer12. Naming/catalogue associations are
not proof that a particular installed product owns every similarly named WAR.
Maintain the detailed inventory alongside the product table for traceability.

## Collector coverage and remaining evidence

Collector 5.2.21 already exports the selected `ReportProperty:` assignments,
names, enablement, host properties, component classes and relationships. It
also collects installation registry evidence and bounded WAR inventory in
`collection/sas_configuration/web-inventory.jsonl`. No additional interactive
question, dependency or collector release is required for these mapped fields.

The original source files are read only. Raw Notes, credentials and executable
configuration are not exported. Metadata access failures and collection limits
remain relevant; a complete-looking table does not prove complete visibility.

If a registry product and a global assignment exist without a corresponding
configured component/owning-container edge, record that candidate separately.
The current collector's `DeployedComponent`, `DescriptiveComponent` and
`DependsOnComponents` queries may supply the missing relationship in a complete
authorized collection. An application deployment/context descriptor with its
original host/path can also provide additional evidence. Do not infer that
relationship from a generic Shared Services or WAR name alone.

## Review workflow

`RemainingData.webapps` is shared by full generation and the targeted renderer.
Use `remaining-sections --section webapps` only when the sources justify a
document change. If the current table already equals the verified mapping,
preserve the Word bytes and deliver a section preview, mapping and validation.
Do not rewrite correct pages solely to create another revision.

Relevant tests: `test_sas94_web_product_logs.py`,
`test_sas94_remaining_sections.py`, `test_sas94_web_application_names.py`.
These cover actual source joins, custom names, local replicas, host separation,
disabled/uninstalled definitions and original document preservation. They do
not establish live SAS availability.

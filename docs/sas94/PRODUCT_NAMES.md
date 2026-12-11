# Shared product presentation names

This implements the December 2026 report-quality naming instruction using the
existing `assets/web-application-names.json` catalogue. It supersedes only the
historical generic title-casing fallback in `LOG_LOCATIONS.md`; the established
host/instance binding and evidence rules remain in force.

`product_names.canonical_name()` recognizes exact known aliases and narrowly
defined versioned component names. `normalize_product_record()` keeps the original
name and catalogue hash in an internal naming audit without changing sources,
field status, highlighting, host, component or fact identifiers. Custom names
remain literal. A known WAR does not override an unrelated recorded legal name.
Missing values are not filled by record normalization.

The same rules are applied at the product-folder, configuration, repository and
log presentation boundaries, and to Metadata product/URL labels. Existing edit
keys are resolved before presentation normalization. Equal canonical product/URL
pairs merge with all source references, fact IDs and naming audits preserved;
different hosts, entry paths and product components remain separate. Naming does
not change URL configuration validity, runtime availability or field highlights.

These are presentation mappings, not proof of installation, ownership, licensing,
service dependencies, logging destinations or endpoint validity. Supplied SID
names and the complete licence product inventory are preserved. Parent products,
installed components and application instances are not merged based on name
similarity. No Internet lookup or AI is involved at runtime.

Service controls use a separate `services` catalogue context. Their presentation
labels are `SAS Web Server`, `SAS Environment Manager Server` and
`SAS Environment Manager Agent`. The corresponding deployment labels ending in
`Configuration` remain unchanged in product inventory evidence. This rule applies
only to a service-name field, after resolving its existing manual-answer key;
the original value, sources, status and highlighting remain intact. Unknown or
custom display names are preserved. The catalogue audit records the alias and
rule used. The report gate independently rejects a known configuration-component
alias in the service column. `test_sas94_service_presentation.py` verifies this
boundary, manual-key preservation and the actual generated DOCX.

| Application identifier | Canonical application/component label | Authoritative naming evidence |
|---|---|---|
| `sas.dm.lineage.war` | SAS Lineage | [SAS Lineage support/documentation](https://support.sas.com/en/software/lineage-support.html); deployed `/SASLineage` context. Registry Lineage Mid-Tier and BI Lineage components remain distinct. |
| `sas.enterpriseminer.download.war` | SAS Enterprise Miner Mid-Tier Client Download | Metadata `webapp.dminemid.download.legal.name`; deployed top-level `web.xml` display name confirms Client Download. |
| `sas.enterpriseminer.svcs.war` | SAS Enterprise Miner Mid-Tier Services | Metadata `webapp.dminemid.svcs.legal.name`; deployed `web.xml` display name. Parent Mid-Tier and Local Services names are not aliases for this component. |
| `sas.eventsgenerationframework.war` | SAS BI Dashboard - Event Generator | Metadata `webapp.bidashmid.event_gen.legal.name`; top-level `web.xml` display name SAS BI Dashboard Event Generator; context `/SASBIDashboardEventGen`. “Events Generation Framework” is an internal identifier, not an independently established product name. |
| `sas.factoryminer.client.war` | SAS Factory Miner | [SAS Factory Miner Administration Guide](https://support.sas.com/content/dam/SAS/support/en/documentation/factory-miner/factory-miner-141-admin-guide.pdf), application name; deployed `/SASFactoryMiner` context. The registry Mid-Tier, Data and Server Configuration components retain their distinctions. |
| `sas.factoryminer.svcs.war` | SAS Factory Miner Services API | Same Administration Guide, installation and Model Creation Properties sections; registry/Metadata Services API name and deployed services context. |
| `sas.forecasting.soap.war` | SAS Forecast Server: SOAP Service | [SAS Forecast Server 14.2 Administration Guide](https://support.sas.com/documentation/onlinedoc/forecast/14.2/fsag.pdf), printed page 218, “The Status Page for the SAS Forecast Server: SOAP Service”; deployed Forecast Server display name and `/SASForecastServerSoap` context. |
| `sas.modelmanager.jca.war` | SAS Model Manager Java Client Access | Actual top-level `web.xml` display name; Metadata `webapp.mmapi.jca.legal.name` and client-access connection identify the abbreviated alias `Model Manager JClntAccss`. |
| `sas.modelmanager.jsvcs.war` | SAS Model Manager Mid-Tier Java Services | Metadata `webapp.mmapi.jsvcs.legal.name` and the registered services connection identify the abbreviated `Model Manager JavaSvcs` alias. Client access and parent components remain distinct. |
| `sas.modelmanager.rest.war` | SAS Model Manager Mid-Tier | Metadata `webapp.mmapi.rest.legal.name` for the observed REST component. |
| `sas.svcs.logon.war` | SAS Logon Manager | Registered versioned Logon Manager Name and `webapp.svcslogon.legal.name`, linked by the same deployed/descriptive component and connection associations. |
| `sas.preferences.war` | SAS Preferences Manager | Registered versioned Preferences Manager Name and `webapp.preferences.legal.name`, with the same owning deployment/connection chain. |
| `sas.storedprocess.war` | SAS Stored Process Web Application | Registered versioned Stored Process Web App Name and `webapp.storedprocess.legal.name`, with the same owning deployment/connection chain. |
| `sas.wip.admin.war` | SAS Web Administration Console | Registered versioned Web Administration Console Name and `webapp.wipadmin.legal.name`, with the same owning deployment/connection chain. |
| Metadata/registry product `tsxmid` | SAS Time Series Studio Mid-Tier | Registry display name and the same Metadata SoftwareComponent's Name, `tsxmid` class and legal-name property establish the hyphenation alias. The catalogue's separate `products` entry invents no WAR filename. |

Documentation was consulted during development. Exact real-environment source
paths, hashes and line locators are retained privately. The catalogue records the
generic property/descriptor association; it does not represent that association
as a newly observed fact on another deployment. A deployment's unambiguous,
host-bound legal label remains preferred over a catalogue-only label.

The five additional aliases above were confirmed from original Metadata
attributes and association rows, with the Time Series display name cross-checked
against the installation registry. URL equality was only a candidate filter.
Forecast Server versus its Mid-Tier and Visual Analytics Services versus the
Hyperlink Service remain distinct. Version suffix matching is limited to the
named component; custom extensions and unrelated products remain literal.
`tests/test_sas94_verified_url_aliases.py` also inspects the actual Word URL table,
both retained sources, unchanged highlighting and supplied-licence labels.

`tests/test_sas94_product_names.py` covers the seven reported identifiers, known
aliases, acronym casing, controlled versions, custom names, separate products,
source/status preservation, immutable inputs, SID protection and actual DOCX log
table content, as well as Metadata/installation projection and URL alias
deduplication. `tests/test_sas94_web_application_names.py` retains host-specific
legal-name precedence and multiple-instance evidence tests.

# Section 9 — SAS Product URLs

## Field evidence and root endpoints — December 2026

The current owner instruction separates URL configuration, display-name evidence,
audience classification and HTTP availability. Audience uncertainty remains in
the selection audit; it no longer adds yellow to a confirmed configured URL.
Genuinely inferred/conflicting URL values keep their own highlight. An unknown
product label remains unresolved independently. No HTTP request is made, and
authentication requirements or untested response codes do not change this rule.

A generic `webapp.*.url` containing only an origin is retained in the inventory
but needs additional product-endpoint evidence before inclusion in Word. The
same application's explicitly configured `/` context, an owned registered
TCPIPConnection with `Service=/`, or the typed Environment Manager console
property can establish a legitimate root entry. Contexts, origins and ports are
never invented. Another application's root context cannot establish this one.
The selection audit identifies omitted origin-only rows with their exact sources.
Known APIs/resources continue to follow the approved audience policy below.

The shared product naming catalogue consolidates verified aliases before URL
deduplication, preserving the contributing sources and distinct hosts, paths and
components. It also maps Model Manager's abbreviated Java client-access and Java
services labels using deployed descriptor/Metadata legal names; these remain
separate from each other and the parent Mid-Tier.

`tests/test_sas94_url_quality.py` reproduces the reported highlighting/origin
defects, checks configured and derived values, genuine uncertainty, root-context
ownership, alias/component separation and the actual generated DOCX without
network requests. The historical paragraph below which says unknown endpoints
are highlighted is superseded for the URL field itself.

Retain the original two-column table (SAS Product / URL) and exact introduction:
“The following table contains the URLs for the SAS Products in this installation.
This information is presented by SAS Product.” Only source-backed dynamic rows
change. Do not copy products, hostnames or example URLs from the reference client.

## Current audience rule — all human web interfaces, including administration

Owner clarification, 2026-11-13: end user means any person accessing a web
application, regardless of profile. Include administrator/developer/business
applications, monitoring, theme/template editing, login, preferences, permissions
and content-entry interfaces. Administration must never be excluded merely because
it requires an administrative profile. This supersedes the narrower review below.

The section 9 renderer applies `url_audience.select_web_interfaces()` using
`assets/url-audience.json`. The collector and RemainingData.urls() retain all
endpoints. Known APIs/services/resources are omitted only from this report table,
with every excluded row, its original sources and the reason retained in the
selection audit. Unknown/custom contexts remain visible and highlighted for review.
Matching uses complete context boundaries and explicit entry paths, not substrings.
Recorded administration pages under service contexts take precedence; for example
/SASContentServer/dircontents.jsp is eligible if actually collected. No such URL
is created merely because the parent service exists.

Functional labels from known contexts can replace generic missing names while
remaining inferred/highlighted; formal Metadata ownership is not fabricated.
The catalogue is functional guidance, not a permissions or HTTP test.

An explicit owner confirmation can approve a display name for an exact collected
URL through the persistent `report.url_product_names` declaration (`Product |
URL; Product | URL`). It is recorded as provided/manual, not automatic Metadata
ownership. Confirmations never create URLs, never match by row number and do not
apply to another host merely because the context path matches. In v68 the owner
approved Notification Template Editor and Permission Manager for Pre-production;
their names no longer require yellow highlighting. The underlying query gap is
not represented as a completed Metadata query.

Lloyds v67 retains 21 interactive URL rows from the 40-row inventory, including
administration/support interfaces. Nineteen technical endpoints remain in the
inventory and audit. Notification Template Editor and Permission Manager have
inferred functional labels. No new collector query or release is needed; 5.2.35
continues to collect all endpoint evidence without filtering by user profile.

| Value | Source and rule | Validation |
|---|---|---|
| Product for a typed connection | Connection SourceConnections owner; DeployedComponent.DescriptiveComponent → SoftwareComponent; explicit class/registry or legal name | Require a collected relationship, not a matching port or a guess from URL spelling. |
| Product for a legacy URL-only log | Exact contextroot path boundary on an explicitly assigned component/host, or exact URL already identified by a configured product | Unmatched or conflicting names remain unresolved. |
| Complete URL | GetTCPConnections.log line; or collected TCPIPConnection protocol, host, port and service; or webapp.*.url | Only valid HTTP(S), no credentials, whitespace, query strings or fragments. No request is executed. |
| URL from app configuration | Same object's same webapp prefix: contextroot, host, port, protocol | All four parts required; no default port/path. Require host assignment and no explicit disabled/conflicting enablement. |
| Root-relative app URL | webapp.*.url plus this app's contextroot and unique origin from a collected endpoint on the evidenced host | Join only /context/... to that context. Remote or competing origins remain gaps. |
| Environment Manager console | vfabrchyperc.server.url on the vfabrchyperc component | Distinct from SASEnvironmentMgrMidTier. Do not infer the console from port 7444. |

Deduplicate equal product/URL pairs while preserving all sources. Keep distinct
entry paths such as /SASStoredProcess and /SASStoredProcess/do. Registered
configuration is not proof of reachability, successful authentication or operation.
Coverage describes the supplied records, not guaranteed complete Metadata access.

## Lloyds Pre-production v66

Sources: GetTCPConnections.log, DocB_SoftwareComponents_05NOV2026.xml,
DocB_ServerComponents_05NOV2026.xml, installation registry and previously supplied
host/configuration identity evidence in collection.json. No Production or
laboratory values are substituted.

- Environment Manager console: https://trnvapprd.onprem.cloud.test.group:7444/
  from SoftwareComponent A5S6V2DI.A900001L, vfabrchyperc.server.url; corroborated
  by GetTCPConnections.log line 83.
- Preferences entry: /SASPreferences/entryPoint.do from A5S6V2DI.A900000I;
  the same app's context and collected endpoint establish its unique origin.
- Themes: explicit contextroot/host/port/protocol fields on A5S6V2DI.A900000Z
  provide Flex Themes, Theme Content Service, Theme Designer and Theme Designer
  for Flex. Malformed log lines 102–103 remain invalid evidence and are not edited;
  the valid URLs come independently from those four DOCB properties.

Forty URL rows are retained. Five product labels remain unresolved for paths
/SASIdentityServices, /SASPermissionManager, /SASTemplateEditor, /SASTheme_default
and /SASVisualAnalyticsServices. Related component names, archive/app names and
partial reference IDs are insufficient to prove which object owns each URL.
Full connection attributes and owning associations are required. The URL-only log
does not retain connection IDs, and the DOCB exports contain unresolved references.

## Collector and implementation

Collector 5.2.35 adds the class-scoped Environment Manager URL to both the generated
SAS query and POSIX AWK projection. Existing queries already supply the other
app fields, TCPIPConnection identities/attributes, SourceConnections and
DescriptiveComponent relationships. No new question or Python dependency on the
client. Preserve metadata-objects.csv, metadata-attributes.csv,
metadata-associations.csv and metadata-status.csv via the normal collection package.
Connection/query errors, permissions and limits remain explicit caveats.

Workstation: remaining_data.RemainingData.urls(), product_urls.py and the shared
report_metadata projection. Focused tests include portable AWK results, explicit
origin binding, multiple hosts, missing parts, disabled apps, malformed URLs,
credential exclusion and exact product joins. SAS batch compilation and actual
client URL availability still require an authorized real SAS environment.

## Historical audience review — superseded by the owner's broader definition

The owner asked why recognizable URL contexts were yellow and which entries
serve end users. Formal Metadata product ownership and functional interpretation
are distinct. Recognizable default contexts can have an inferred functional label
without asserting an uncollected product relationship. Yellow in v66 refers to
that missing relationship, not an invalid URL.

Normal roles: SAS Home, Studio, VA Designer/Explorer/Viewer/Graph Builder, Visual
Data Builder and Stored Process are primary interactive end-user applications
(for authorized business users, analysts, developers or content authors).
Login/preferences/permissions are supporting components. SASVisualAnalytics is
a content/report hyperlink entry, not an independent homepage. Environment
Manager, VA Administrator, Web Administration Console and theme/template editors
are administration/customization. APIs, transport/authorization services and
shared resources are not primary application landing pages.

The 40-row functional assessment is recorded in
cases/sas94/LLoydsLex/reports/url-audience-review-20261113/Product_URLs_Audience.json
and its Markdown companion. Nine primary URL rows represent eight applications;
Stored Process has two recorded paths. Classification is explicitly review
assessment; five functional product labels are inferred from recognized contexts.
Unknown/custom contexts must remain unclassified for review. PublicType=Application
also appears on technical components, and Internal/External URI describes endpoint
placement, not its intended audience. Neither is a reliable end-user-only flag.

The collector must preserve all endpoint evidence. Audience filtering belongs
after collection and must retain excluded technical/admin URLs in the inventory.
Collector 5.2.35 needs no extra query merely to classify known standard contexts.
Actual per-user entitlements and URL availability have not been tested.
No Word/PDF filtering was applied in this explanatory review.

# ViyaDocSAS handover · 12 December 2026

## Production and working tree

- GitHub `porpam82/ViyaDocSAS`, branch `main`, deployed commit `2bfda4a9b1aa137b5c7b0248b6541dbb69b0467f`.
- Coolify finished webhook deployment `mror1wnuxnftthx0qistu57x` for that commit. The production healthcheck returned HTTP 200 with `{"status":"ok"}`. [Production healthcheck](https://viyadocsas.porpamtech.com/health)
- The repository and deployed Compose file default `JOB_TIMEOUT_SECONDS` to 1800. An explicit production override takes precedence. The available Coolify token could not read its value. Effective production timeout remains unverified.
- Approved release commits on `main` are `c94d40a` (Collector), `e0ee5a3` (JVM highlighting and log tests), `49530d1` (logo fit) and `d9927f5` (installation intake). The untracked `collectors/sas94/SAS94-RESULTADOS_SingleMachine/` holds private collection data. Keep it local and out of staging.

## Cover and installation intake changes

- Production manual acceptance confirmed upload, report generation, Word download, automatic customer logo acquisition and correct TOC page numbers on the deployed version. The new aspect-ratio correction centers the original PNG within the cover slot. Horizontal, vertical and square synthetic images rendered in Writer PDF at the measured ratios 4:1, 1:4 and 1:1.
- The initial form asks for installation name, platform and collection archives. The existing editor retains supplementary uploads and source corrections. A failed multi-archive submission can be corrected by excluding incompatible saved archives while retaining their originals.
- SAS 9.4 derives catalogue identity and topology from resolved report fields, machine evidence and host roles. Grid requires a sourced Grid role. Multiple machines with unverified tier distribution are labelled accordingly. A lone partial host capture leaves topology open. The editor also exposes the sourced customer website and accepts a justified correction.
- Viya combines compatible captures for one namespace using a shared namespace UID or observed application host. Explicit report metadata, node roles, deployed component names and compatible collected licence facts populate the review. Conflicting field values retain their sources. Catalogue labels are saved with publication; historical versions and operator-labelled installations retain their existing context.
- Focused validation covered browser controls, authenticated uploads, extraction, conflict review, catalogue labels, logo placement and an immutable synthetic Viya Word download. No Collector run or customer report regeneration. The owner completed manual production acceptance on `2bfda4a` and confirmed the simplified installation form, automatic metadata extraction, corrected logo proportions and Word output.

## Processing progress

- The installation detail page and its authenticated status endpoint show the current worker stage and elapsed minutes and seconds from the attempt's database claim. Retries start a fresh timer. Queue time is excluded. Reloading resumes the same timer.
- The worker records collection processing, Word generation, document verification, evidence storage and publication. Polling shows the latest stage, so short stages can pass between updates. Errors identify the failed operation without exposing raw exceptions. Existing timeout limits and publication gates still apply.
- Four focused tests passed using synthetic jobs, including stage order, retry timing, authenticated detail/status rendering, legacy records and sanitised failures. Browser and production acceptance of progress remain pending.

## Completed corrections and validation

- Fixed the installation detail HTTP 500 when a SAS 9.4 conflict contained a plain string. Existing immutable report versions can open without regeneration.
- SAS 9.4 CLI and browser publication share Writer/UNO pagination. The image includes the renderer, fonts and measurement script. The worker passes its interpreter setting to the child. Publication requires clickable, measured TOC caches that match the final layout, with automatic field updates on opening disabled.
- A declared official website supplies a deterministically selected header logo. Acquisition validates public HTTPS destinations, bounds requests and image size, and records the source, locator and hashes. The generator embeds the validated PNG and can run offline with saved assets. An optional fallback image is supported.
- The original browser DOCX had two empty body paragraphs and a manual page break before a chapter with an automatic break. Cleanup now removes that redundant spacing and preserves the bookmark and both headings. The inspected boundary contained no empty outline heading. Native Word Navigation behaviour still requires user confirmation.
- The final-image browser acceptance used an existing real archive, published a version and downloaded identical stored bytes. Integrity, logo provenance, 42 clickable TOC references across 66 Writer pages and the effective outline passed. No AI credentials were used. This was automated Writer validation. The user subsequently confirmed the production logo acquisition and TOC page numbers.
- The successful acceptance used a 1500-second test limit. Container lifetime through final verification was 11 min 46 s. Exact worker duration and peak memory were not recorded. The earlier 600-second attempt timed out. Subsequent targeted tests covered the spacing correction and both wall-clock and CPU timeout diagnostics. Prior versions and source files were preserved.
- Prior validated report decisions remain in force, including distinct license evidence, grouped log destinations, historical configuration exclusions, evidenced JVM settings, LASR applicability, host-scoped local vaults, confidentiality and DOCX publication gates. Preserve the approved section specifications under `docs/sas94/`.

## GitHub Actions and next tasks, in order

1. **Current hosted CI.** Run 49033657742 for `2bfda4a` succeeded in 32m 44s. Pytest reported 4,600 passed, 9 skipped, 3 deselected and 3 warnings. Microsoft Open XML SDK validation passed all 20 checks on the untouched SAS 9.4 and Viya DOCX outputs. Native Microsoft Word was outside the scope of this run. The Node.js deprecation warning is deferred to future maintenance. [Run 49033657742](https://github.com/porpam82/ViyaDocSAS/actions/runs/49033657742)

   **Previous run.** Commit `65ce37a` fixed the missing `argon2` dependency by installing both existing lock files and including both in the pip cache key. Clean Python 3.12 collection selected 4,600 tests with 3 deselected and zero collection errors. Hosted run `49025837249` completed with exit code 1 in the synthetic suite after dependency installation succeeded. Pytest reported 81 failed, 4,510 passed, 9 skipped and 3 deselected. Failures included BusyBox awk reporting “Call to undefined function”. The Microsoft Open XML build and validation were skipped. The conditional release of the local cover and form changes did not proceed. [GitHub Actions run](https://github.com/porpam82/ViyaDocSAS/actions/runs/49025837249)
2. **Production UAT complete.** The effective production timeout remains unverified.
3. **Services Created, section 4.1.10.** Wait for the user's Word review and authorization before implementing the dependency and ordering refinements below.
4. **Deferred collection scope.** A report-driven manifest was discussed only. Retain direct and indirect evidence dependencies. There is no authorization to redesign or optimise collection.
- The older generic processing failure remains unresolved. If separately requested, read only the affected installation's stored error and scoped `report.failed` audit event. Runtime logs alone did not establish its cause.

## Owner decisions and local corrections for run 49025837249

| Cases | Confirmed decision and implementation |
| ---: | --- |
| 77 | Preserve Collector output and compatibility with BusyBox awk, GNU awk and mawk. Parenthesize the left operand in the affected AWK concatenations, including inline shell AWK and the results and system parsers. Keep the interpreter matrix and byte-guard assertions. |
| 2 | Missing yellow JVM heap highlighting was an application regression. The owner requires the whole JVM Change Text cell to retain yellow highlighting for complete and partial settings. Preserve source units, the observed-setting label and the existing file-specific qualification for missing options. The generated Word tests verify the highlight and require validation to reject its removal. |
| 1 | PostgreSQL Word output shows the resolved log filename once. Keep the redundant same-component directory in the internal evidence and record its omission as `directory_covered_by_configured_file`. |
| 1 | An unmapped WAR stays in the internal inventory with its exact host, instance and path. Omit it from Word as `unmapped_deployment_artifact`. A mapped WAR in the same fixture must render with its logical name, exact destination and non-splitting table row. |

The failed hosted run used Ubuntu 22.04 with GNU awk 5.1.0 and BusyBox 1.30.1-7ubuntu3.1. The production Dockerfile installs mawk. All 81 exact failing pytest cases passed locally in 40.36 seconds using synthetic fixtures and the hosted BusyBox package. Another 27 directly affected test executions passed across the interpreter and JVM formatting checks.

## Service inventory, dependencies, order and verified paths

- Build the inventory dynamically per host, configuration level and instance from actual selected startup branches, controller guards and local scripts. Preserve separately evidenced Web Application Server and Cache Locator instances. Include Deployment Agent separately from the controller. An incomplete inventory stays visible. Site-specific reviews and exclusions apply only to their recorded scope.
- Resolve real paths from the collection. Relevant controls are `<level>/sas.servers`, its invoked `sas.servers.pre` and `sas.servers.mid`, the sourced `level_env*.sh`, individual service scripts and matched OS units. Deployment Agent uses the evidenced `<SASHome>/SASDeploymentAgent/9.4/agentadmin.sh`. Environment Manager's active helper is selected by the wrapper's sibling `conf/rollback.properties` and literal `set.HQ_AGENT_BUNDLE`. Keep actual path, host, hash and source locator. Never substitute example roots or historical backups.
- Preserve clean product names and verified public operands. Render Deployment Agent `start, stop, stat up` only with supporting installed-script evidence. Establish Run As from effective process identity or matching execution configuration. Keep management-script identity distinct.
- Local configured relationships take precedence. Preserve the semantics of systemd Requires, Wants and After. Apply official SAS 9.4 Table 6.1 rules only to evidenced versions and installed components. Keep recommended order, documented prerequisite, full-functionality guidance, no listed dependency and unknown distinct. [SAS guide](https://go.documentation.sas.com/api/docsets/bisag/9.4/content/bisag.pdf#page=84)
- Current documented rules place Metadata before OLAP, Object Spawner, CONNECT Spawner, Deployment Tester and DIP Job Runner. Web Application Server lists Cache Locator. Environment Manager needs WIP Data Server and Web Application Server for full functionality. Cache Locator guidance depends on tier and topology. Starting the locator before DIP can avoid log errors. Preserve the qualifications in `app/platforms/sas94/service_dependencies.py`.
- “None listed by SAS” currently covers Metadata, WIP Data Server, JMS Broker, Web Server, Environment Manager Agent, Deployment Agent and a middle-tier locator with local Web. Apply case-specific Metadata, WIP, JMS, Web Server or locator relationships only with evidence for the affected deployment and instance.
- Presentation uses existing prerequisite rows first. A sourced, host-specific `report.service_order` breaks ties; otherwise retain stable inventory order. Pre/main/mid controller flow can inform presentation. Report missing targets, conflicts and cycles without inventing or dropping rows. The deployed implementation orders rows **before** applying documented dependencies, so review that sequencing in the approved service phase. See `service_order.py`, `service_configuration.py` and `docs/sas94/SERVICE_CREATED.md`.

## Architecture, deployment and working restrictions

- Work only in `/opt/ViyaDocSAS`. Retain the secondary copy until the user validates the browser report. Use the existing GitHub CLI credential helper for the Linux account. Keep credentials out of commands, output, source and Git.
- Normal workflow is interactive `sh collect_sas94.sh` from `collectors/sas94/`, followed by authenticated browser upload, automatic background processing, immutable version publication and Word download. SAS 9.4 and Viya 4 use deterministic code. AI is confined to development. Online logo acquisition precedes offline-capable document generation.
- Production runs on remote Coolify, application `viyadocsas`, UUID `7leouze9pnqm7txkcdxs9qkb`, Compose service `viya-reports`. Preserve the existing domain, Cloudflare routing, authentication, SQLite, external persistent volume mounted at `/data`, installations, collections and all report versions.
- Obtain explicit approval before commit, push or deployment. Scope staging to approved software files, push `main` and allow the existing webhook to deploy once. Verify the exact deployed SHA, application health, runtime errors and GitHub Actions independently. The existing Git rollback tag is `backup-before-uat-20261212`.
- Use one agent. Reuse existing evidence, specifications and collections. Make one scoped correction at a time and run directly affected tests only. Preserve SAS 9.4 Single Machine, Multi-Tier and Grid, Viya 4, existing CLI/web interfaces and Word templates. A shared Word change warrants a minimal Viya smoke check.
- SAS inspection stays read-only. Do not execute service controls, repeat collection, regenerate reports, perform broad audits, change infrastructure or redesign the interface without authorization. Never send private archives, customer documents or configuration to GitHub. Follow `AGENTS.md` and `docs/sas94/HOST_IDENTITY.md` for identification and delivery gates.
- The earlier handover is preserved in Git at the deployed commit. Existing approved decisions and case-specific boundaries remain documented there and in the section specifications.

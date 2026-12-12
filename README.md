# SAS Installation Reports

A Python application for producing controlled SAS installation reports. **Viya 4 generation is supported through the web interface and CLI. SAS 9.4 has a reusable Linux collector and CLI workflows for evidence analysis, consolidation and experimental report generation.**

The generators preserve controlled Word formatting and record the origin of populated content. The Viya workflow also embeds deployment HTML and supports incremental questionnaires. SAS 9.4 reports use source evidence and identified answers; example installation values in the reference Word are never input data.

The SAS 9.4 draft covers [all remaining sections through support and training](docs/sas94/REMAINING_SECTIONS.md). Current Lloyds reports: Pre-production v80 / Production v51. Production v51 still uses the short machine name; the newly verified machine FQDN must be applied in the next revision. All future deliveries must pass the [machine identity gate](docs/sas94/HOST_IDENTITY.md). See [HANDOVER.md](HANDOVER.md) for delivery details, provenance and validation limits.

## Repository map

| Location | Responsibility |
| --- | --- |
| `app/documents/` | Shared Word/OOXML, Excel and embedded-HTML mechanics |
| `app/platforms/viya4/` | Viya extraction, fields, resolution, template mapping and validation |
| `app/platforms/sas94/` | SAS 9.4 parsers, evidence model, consolidation, template contract and experimental report CLI |
| `app/web/` | HTTP routes, browser security, HTML templates and static resources |
| `app/cli.py`, `app/workflows.py` | Application commands and workflows |
| `app/config.py`, `app/db.py`, `app/jobs.py` | Environment settings, SQLite and persistent queue |
| `report-templates/viya4/`, `report-templates/sas94/` | Controlled Word templates; private filled examples belong in cases |
| `cases/viya4/`, `cases/sas94/` | Private operator-managed inputs, references and report deliveries |
| `app-state/` | Local persistent state managed by the web application |
| `diagnostics/tests/`, `diagnostics/operations/` | Generated verification output and operational evidence |
| `tests/` | Automated tests, fixtures and synthetic builders |
| `collectors/sas94/` | Standalone operator scripts for Linux, Windows and configured SAS sessions |
| `scripts/` | Maintainer utilities only |
| `requirements/` | Dependency declarations and pinned environments |
| `docs/` | Architecture, operating instructions and reporting rules |

Private cases, application state and diagnostics are excluded from Git and the Docker build context. Historical handovers, unsupported templates, old questionnaire exports and complete snapshots are preserved outside the working repository. See [storage](docs/STORAGE.md) and the [migration report](docs/migrations/2026-10-architecture.md).

## Local execution

Use Python 3.12 or later. On Debian/Ubuntu, install the matching Python venv support if the system interpreter does not include ensurepip.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements/runtime.lock
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For SAS 9.4 CLI and web publication, install the same Writer, UNO, font and SVG packages listed in the Dockerfile. The measurement helper uses `/usr/bin/python3` by default. Set `VIYADOCSAS_PAGINATION_PYTHON` to an alternative interpreter with system UNO when needed. Publication checks the cached TOC against the final Writer layout.

Open `http://127.0.0.1:8000`. The default local `DATA_DIR` is `./app-state`, resolved from the project root. Run one application process/worker and one replica: the recoverable SQLite queue is owned by a worker thread in that process.

Configuration is read from environment variables by `app/config.py`. `.env.example` documents the available deployment values; direct Python execution does not automatically load a `.env` file.

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATA_DIR` | project-root `app-state/` | Persistent database, originals and generated versions |
| `REPORT_TEMPLATE` | supported DOCX under `report-templates/viya4/` | Explicit template override; its structure must be supported |
| `MAX_UPLOAD_MB` | `250` | Collection upload limit |
| `MAX_EXPANDED_MB` | `2048` | Expanded collection limit |
| `COOKIE_SECURE` | `false` | Secure cookies for HTTPS deployments |
| `FORWARDED_ALLOW_IPS` | Uvicorn setting | Trusted reverse-proxy addresses |

## Command-line generation

Run commands from the project root. The command interfaces are module entry points, so they need no `sys.path` manipulation.

```bash
.venv/bin/python -m app.cli generate \
  cases/viya4/my-installation/input/CS0000000_collection.tgz \
  cases/viya4/my-installation/reports/report-v1.docx \
  --deployment cases/viya4/my-installation/input/deployment.html
```

For incremental questionnaire review and a complete Word/Excel/provenance delivery, use a case containing exactly one `CS000*.tgz`. The example below assumes an edited workbook from an earlier `review` delivery in `revision-1/`, with its adjacent `provenance.json`; the simple `generate` command produces a Word report and compact provenance, but no questionnaire. For an initial review, supply an existing full questionnaire with `--complement`, or keep exactly one `.xlsx` in the input folder. Optional ARK files must use the `viya_deployment_report_*.html` and `viya_deployment_report_data_*.json` naming patterns.

```bash
.venv/bin/python -m app.cli review \
  cases/viya4/my-installation/input \
  cases/viya4/my-installation/reports/revision-2 \
  --version 2 \
  --complement cases/viya4/my-installation/reports/revision-1/installation-questionnaire-v1.xlsx
```

The `review` workflow loads adjacent `provenance.json` for incremental questionnaires, or accepts `--base-provenance`. The simpler `generate` command retains its original direct-import semantics; it does not reconstruct omitted historical answers. Use `review` for subsequent missing-fields questionnaire rounds. Mixed-source comparison remains an explicit operation using `--retain-questionnaire-context`, only when the case has that authorization. Existing output files/directories are never silently replaced.

The existing private Viya comparison case is `cases/viya4/source-comparison-01/`; its latest delivered revision remains `reports/revisao-v23/`. Placing files in a local case does not create a web installation or trigger generation.

## SAS 9.4 collection and reporting

Run the standalone POSIX Shell collector on each Linux SAS host. It needs no Python or installed packages on the target server. Bundled AWK parsers and the existing SAS executable supply structured evidence; optional tools are detected and unavailable observations are recorded. The menu supports multiple server roles, automatic discovery and confirmation of additional components before collection.

```bash
sh collectors/sas94/collect_sas94.sh
```

Version 5.2.58 identifies the server and asks for tiers before environment, report identity and paths. Client, website, author, Depot and Deployment Plan are requested only for Metadata or Single Machine. Grid/LSF has an independent condition; SAS Foundation is requested only for applicable tiers. Discovery still inventories additional local components for confirmation. Keep the bundled Shell libraries, `.awk`, `.sas` and catalogue beside the main script. The TAR/JSONL package includes inventories, provenance and separate SUCCESS, NOT_APPLICABLE, SKIPPED, WARNING and FAILED outcomes. The previous Python v3 collector remains available separately.

The default destination is `SAS94-RESULTADOS_<tiers>` beside the collector, with a manual override on every interactive run. Each collection creates a unique directory and TAR using the hostname, selected tiers, timestamp, PID and sequence. Credentials are not passed as process arguments or environment variables; the private Metadata driver is removed after execution. In original mode, available batch logs and command streams are preserved in the restricted output package. Linux collection still produces a package when SAS is omitted or unavailable; an exclusively Middle Tier server does not require Foundation.

Automatic execution starts a local batch session using the inherited site environment and normal SAS startup defaults. Explicit batch configuration and TLS overrides remain supported. Its runtime options and assigned libraries can differ from an existing Workspace session. A remote Metadata connection provides visible metadata; it does not collect the remote host's hardware. `--skip-sas` avoids launching SAS; `--offline` also disables Linux and Grid probes. Automated runs require explicit `--non-interactive --yes`. Metadata can use a supported literal `metaparms.sas`; the manual credential fallback uses an interactive terminal with echo disabled. Queries run after final confirmation. The previous Python collector's `--sas-results` option is a separate compatibility interface.

Transfer the resulting packages to the private case and use the application environment to consolidate them:

```bash
.venv/bin/python -m app.cli sas94 consolidate /path/to/new-consolidation \
  /path/to/metadata.tar.gz /path/to/compute.tar /path/to/middle-tier.tar.gz
.venv/bin/python -m app.cli sas94 generate /path/to/new-consolidation /path/to/new-delivery
```

Existing source files can be analyzed directly. For the user-supplied BIC case:

```bash
.venv/bin/python -m app.cli sas94 review cases/sas94/bic \
  cases/sas94/bic/reports/new-revision --client BIC --environment unknown
```

The delivery includes Word, the complete template matrix, evidence inventory, coverage, gaps and provenance. **Por confirmar** values are black on yellow. Generic text and supported values retain their formatting. Server/licence blocks follow the observed topology, so table/page counts can differ from the filled reference example. BIC's environment remains unknown until confirmed. Inputs/reference/reports are separate from application state and earlier deliveries are preserved.

Fill the response column in a copy of `Gap_Analysis.xlsx`, then generate a new delivery using `--answers /path/to/answers.xlsx`. Row-specific identifiers prevent an answer about one configuration file or URL from applying to every row. JSON evidence retains hashes, file/command locators, server scope and observation classes. Registry, planned, configured, supplied-licence and live facts are distinguished.

The current portable collector is [5.2.58](dist/SAS94_Collector_v5.2.58.tar.gz), with an adjacent [SHA-256 checksum](dist/SAS94_Collector_v5.2.58.tar.gz.sha256). Its [changelog](collectors/sas94/CHANGELOG.md), [question matrix](collectors/sas94/MATRIZ_PERGUNTAS.md) and [validation](collectors/sas94/VALIDACAO.md) document the release. The importer accepts report identity supplied only by the Metadata package and preserves it during multi-host consolidation. Local validation passed 640 distinct tests; live SAS/LSF/PM validation remains pending.

It retains the authentication-phase arguments of pam_faillock.so. [Section 4.1.10](docs/sas94/SERVICE_CREATED.md) uses sas.servers startup membership plus the separately evidenced Deployment Agent; Metadata launchers and file presence do not establish membership. It retains selected component port properties and their ownership for [section 4.1.7](docs/sas94/PORT_ASSIGNMENTS.md), alongside per-instance WAR/log inventory, Scheduling/Remote Services/WIP sources and supported Log4j destinations. Configuration is never executed. The [4.1.6 mapping](docs/sas94/LOG_LOCATIONS.md) distinguishes application logs from container logs; [4.1.9](docs/sas94/CUSTOM_CONFIGURATION.md) records source settings and user-authorized reporting defaults. The [remaining-section mapping](docs/sas94/REMAINING_SECTIONS.md) records collection limits and checks requiring a real SAS installation.

See [SAS 9.4 workflow](docs/sas94/COLLECTION_WORKFLOW.md) and the [collector guide](collectors/sas94/README.md). See [All-in-One inventory review and current validation](docs/sas94/ALLINONE_INVENTORY_VALIDATION.md). Existing PowerShell and SAS-session programs remain available. No collector uses `Instructions.html`, executes discovered programs or changes SAS services. SAS/LSF session checks still require the actual installation; local parsing does not prove operational availability. SAS94 selection is not yet exposed in the web interface.

The current BIC review remains `cases/sas94/bic/reports/validacao-automatizada-v2/`; the historical 5.2 collector is preserved at `cases/sas94/coletor-sas94-v5.2/SAS94_Collector_v5.2.tar`. See the [Shell file inventory](docs/sas94/SHELL_FILE_INVENTORY.md) and [All-in-One coverage](docs/sas94/ALLINONE_INVENTORY_VALIDATION.md) and [content and executable validation](docs/sas94/COLLECTION_CONTENT_VALIDATION.md) for coverage and acceptance limits. The [v4 feature comparison](docs/sas94/SHELL_FEATURE_MATRIX.md), [v4 validation](docs/sas94/SHELL_VALIDATION.md) and earlier [report implementation validation](docs/sas94/VALIDATION.md) remain historical evidence.

## Tests

```bash
.venv/bin/python -m pip install -r requirements/dev.lock
.venv/bin/python -m pytest -q
```

The ordinary suite uses synthetic inputs and temporary directories. Marked private-fixture tests use the local Viya regression archive (or `VIYA_SAMPLE_TGZ`) and BIC source files when present; they skip when absent. A clean checkout therefore does not imply coverage of those real inputs. SAS94 tests include multi-host consolidation, conflicts, integrity checks, secret omission, manual answers and Word preservation.

Collector fixture tests use an available `pwsh` executable, optionally selected with `PWSH`; they skip if it is absent. These exercise PowerShell over synthetic files and mocked Windows queries. SAS program checks are static; automatic-launch tests use a simulated executable to exercise prompts, subprocess control, credential handling and package import. Neither replaces execution on SAS 9.4.

Browser verification is explicit:

```bash
.venv/bin/python -m pip install -r requirements/browser.lock
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q -m e2e
```

It starts a disposable server, exercises upload/regeneration/download behavior, and writes run-specific screenshots and a server log under `diagnostics/tests/`.

## Docker and operation

```bash
docker compose up --build -d
```

The image preserves `app.main:app`, the non-root UID/GID 10001, one worker, port 8000 and `/health`. The named volume is mounted at `/data`; `DATA_DIR=/data` keeps this container contract independent of the local folder name. The Docker build context admits only application code/resources, the runtime lock and both controlled Word templates. Remote collectors and private cases are excluded.

For production, use the Docker Compose build pack in Coolify with `compose.yaml`
and route the HTTPS domain to the service's internal port `8000`. Compose exposes
that port to the Docker network without publishing it on the host. It defaults to
secure cookies and trusts forwarded headers for a deployment whose backend
network contains only trusted peers; restrict `FORWARDED_ALLOW_IPS` to the actual
proxy IPs/CIDRs on shared networks. Retain the existing `/data` volume on every
redeployment. Cloudflare supplies DNS and HTTPS proxying with Full (strict) TLS;
this application is not deployed by running `npx wrangler deploy`.

See [deployment](docs/DEPLOYMENT.md) for persistent storage, reverse-proxy settings and retention; [development](docs/DEVELOPMENT.md) for dependencies/tests; [architecture](docs/ARCHITECTURE.md) for module boundaries; and [reporting rules](docs/REPORT_RULES.md) for provenance and preservation. Start with [HANDOVER.md](HANDOVER.md) to resume current project work.

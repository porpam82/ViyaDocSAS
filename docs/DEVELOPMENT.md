# Development and validation

Use Python 3.12 or later and run from the project root. The project remains a flat application package; `python -m app.cli` and `app.main:app` do not require path manipulation or package installation. Tests use explicit package imports, shared helpers in `tests/support.py`, and fixtures registered by `conftest.py`.

## Environments

Runtime declarations are in `requirements/runtime.txt`; dev/browser declarations include the required preceding environment. The corresponding `.lock` files are generated, pinned installation inputs. Do not duplicate dependency declarations in project metadata.

```bash
.venv/bin/python -m pip install -r requirements/dev.lock
.venv/bin/python -m pytest -q
.venv/bin/python -m pip install -r requirements/browser.lock
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q -m e2e
```

The default suite excludes the browser marker. The private real-collection test is included when its local collection is available; it otherwise reports a skip. Use `VIYA_SAMPLE_TGZ` for an explicitly selected private package. Synthetic fixtures remain the default source of portable coverage.

Run the complete suite, including browser tests, with `python -m pytest -q -m ""`. SAS94 pipeline tests cover file parsing, source ownership, multi-host consolidation, package integrity, row-specific answers, secret omission and Word format/provenance. A private BIC test independently checks its source counts when that case exists. The standalone Linux collector has fixture, subprocess-limit, menu and certificate tests; Python 3.6 syntax compatibility is checked separately from actual execution on Python 3.12. Neither synthetic probes nor a run on the development host constitute SAS/LSF execution on a customer server.

`tests/test_sas94_single_entry.py` exercises the Linux v3 interactive workflow through a real subprocess using a simulated SAS executable. It covers an operator-chosen output directory, hidden password input, private temporary files, argument/environment isolation, selected-output filtering, failures, timeout/cancellation and automatic evidence packaging. A fake executable does not validate SAS syntax, Metadata authentication, `LOGCONFIGLOC`/`PROC PRINTTO` behavior or deployment visibility. These remain target-server checks documented in [single-command validation](sas94/SINGLE_ENTRY_VALIDATION.md). The collector starts a fresh local UTF-8 batch with installation autoexecs disabled; tests and documentation must retain that scope.

`tests/test_sas94_collectors.py` executes standalone PowerShell over synthetic files and mocked Windows probes. Set `PWSH` to a PowerShell executable, or put `pwsh` on `PATH`; those tests report skips if neither is available. The SAS source checks are static. PowerShell on Linux cannot validate Windows CIM/registry behavior, Windows PowerShell 5.1 compatibility or SAS execution. Validate those on the target infrastructure before interpreting the resulting evidence. Collectors add no Python or Docker runtime dependency.

## Updating locks

Use a separate tooling environment with pip-tools. Review updates before installing them into development or deployment environments. The migration's new dev/browser locks were constrained to the versions already used for its passing baseline; application dependencies were not upgraded.

```bash
pip-compile --no-header --no-annotate --output-file requirements/runtime.lock requirements/runtime.txt
pip-compile --no-header --no-annotate --constraint requirements/runtime.lock --output-file requirements/dev.lock requirements/dev.txt
pip-compile --no-header --no-annotate --constraint requirements/dev.lock --output-file requirements/browser.lock requirements/browser.txt
```

For a change unrelated to dependencies, preserve the existing runtime lock. If bootstrapping a system Python environment fails because ensurepip is absent, install the distribution's matching venv support or bootstrap pip into an isolated environment; do not change the application's dependency versions to fix tooling availability.

## Maintainer catalogue refresh

`scripts/fetch_documentation_catalog.py` fetches a candidate SAS documentation catalogue. It refuses to overwrite an existing output. Write candidates under a new diagnostics run, review the source/release mapping, and preserve the previous snapshot before replacing `app/platforms/viya4/assets/sas-documentation-catalog.json`. Normal report generation does not make network requests.

Report verification must include template preservation, independent provenance/embedding validation and comparison of generated DOCX members when refactoring. Passing unit tests alone does not prove Word pagination or Windows attachment activation; retain those separate evidence records.

## Portable Shell collector

The remote collector is POSIX Shell plus bundled AWK and SAS templates; Python remains only in the application/test environment. `tests/test_sas94_shell_entry.py` runs the actual `/bin/sh` entrypoint with a PATH excluding Python and optional tools, uses a PTY for hidden-input/confirmation tests and launches POSIX fake-SAS processes. Parser tests run on available mawk/gawk/BusyBox implementations; package tests exercise strict tar/JSONL validation, optional hashes and multi-host Word generation. These simulations do not validate real SAS syntax/authentication or LSF. See [current collector validation](sas94/ALLINONE_INVENTORY_VALIDATION.md) and [historical v4 validation](sas94/SHELL_VALIDATION.md).

The v5 tests add real Shell runs for isolated, mixed, Grid, VAAR, custom and partially configured layouts; role selection cannot hide discovered components. `test_sas94_discovery.py` covers extraction authorization, multiple roots, custom services and Metadata failures. `test_sas94_component_metadata.py` verifies local/remote classification from explicit graph evidence; classifier tests verify unknown components and limits. Process/service/Metadata fixtures are simulations and must not be described as acceptance on a real SAS host.

The v5.1 All-in-One tests add Apache fragments, PostgreSQL/HBA/ident, Linux limits/nsswitch and lifecycle handling. Scanner tests use synthetic trees to exercise multiple roots, large directories, reference/history and narrowly deferred web payloads. The real input is a path listing without file contents; structural traversal models and synthetic parser inputs must be labelled accordingly. Keep previous BIC/Viya outputs as regression evidence, and compare source-scoped facts and decompressed DOCX members after collector changes.

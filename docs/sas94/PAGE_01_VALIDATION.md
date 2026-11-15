# Page 01 mapping and collector 5.2.1 — validation

## Other option removed — 5.2.4

The Other option was removed from the interactive menu at the user's request. Remaining option numbers are unchanged. Selecting the removed number is rejected instead of falling through to legacy CLI numbering. Automatic discovery of custom components remains available. The 7 focused menu/revision tests passed, including rejection of 8 followed by successful automatic selection. The extracted distribution passed shell syntax, version and checksum checks. No report content was changed in this update.

## Single Machine menu and Lloyds declaration — 5.2.3

On 2026-11-05, the user instructed that the Lloyds case should be treated as Single Machine. The instruction is preserved in the case's `report-context-single-machine-20261105.json` and attributed separately to Pre-production and Production. The v5-page01 reports render `Single Machine Deployment` with status `provided`, not as an automatic infrastructure observation.

Menu 7 now selects Single Machine (All in One), records the declaration with locator `role_selection:all-in-one; scope=complete_environment`, and skips the separate deployment question. Menu 5 is labelled Grid Node. Other (8), automatic detection (9), and all local components (A) are explained in the dialogue. LASR discovery remains supported. Tests verify that 8/9/A do not declare single-machine topology and do not suppress additional component collection. Named CLI All in One has the same declaration semantics; a conflicting explicit multi-machine selection fails before collection. Legacy numeric CLI role meanings remain separate from the interactive menu.

Validation runs: 32 cover/page/menu tests passed; after adding the textual-origin mapping regression, all 8 menu/revision tests passed (7 repeated); another 74 shell-entry, discovery, branding/deployment and command-example tests passed. This covers 107 distinct passing tests across these runs. The complete repository suite was not repeated. Reusing an existing sourced logo collection is tested without duplicating source records.

The 5.2.3 archive was extracted and executed without Python in PATH; its Single Machine operator declaration survived package validation and import. Both cover PDFs contain the deployment label, all eight products, logo, Version and Date on page 1, with no missing-value cover markers. The pre-production cover was visually inspected. Only cover text changes relative to v4: all other DOCX parts, including the logo, and the document XML after the cover remain byte-identical. New and preceding delivery checksums verify successfully. Shell syntax and Git whitespace checks pass. These tests do not demonstrate live SAS/Metadata connectivity.

## Website and automatic deployment update — 5.2.2

On 2026-11-05, the targeted suite passed **96 tests** covering the cover, website/logo provenance, automatic deployment, shell entry, report generation, Metadata evidence, architecture and command examples. The 13 branding/deployment tests were repeated successfully after the alias-merging refinement. These are local and simulated tests, not proof of live SAS/Metadata connectivity.

The new collector archive was extracted and executed with `/bin/sh` in offline mode with no Python in PATH. The official website fact imported with manual provenance and no host scope. The SAS-side script makes no website request.

Both LloydsLex covers were generated with the official website logo. The downloaded page reports an Internet Banking error but includes the logo in `#logo img` as an inline SVG. The archived page, SVG, PNG and manifest retain the retrieval URL, page title/status, selector, hashes and rendering transformation. The report customer name remains Lloyds Banking Group; the provided website's mark is Lloyds Bank.

Both reports suggest Single Machine Deployment from one observed machine with SAS evidence. This remains inferred, pending complete environment scope confirmation. The pre-production plan conflict remains excluded. Automatic Multi-Machine Deployment is tested using two consolidated observed SAS machines; explicit aliases and Linux-only hosts are not over-counted. A manual single-machine declaration contradicting observed multiple machines is flagged.

Both new cover PDFs contain all eight products, Version and Date on page 1. The pre-production cover with its real logo was visually inspected. The logo frame, position and geometry are unchanged; only its image bytes and description change. Document XML after the cover remains byte-identical. New and previous delivery manifests and the original template hash verify successfully. No later page was revised.

The deployment declaration-only description below documents the previous stage and is superseded by the automatic evidence rules in COVER.md.

Date: 2026-11-05. Scope: cover fields, traceability and the corresponding collector inputs. No later report page was revised.

The selected suite passed **76 tests**:

```sh
.venv/bin/python -m pytest -q \
  tests/test_sas94_cover.py tests/test_sas94_page01_collection.py \
  tests/test_sas94_shell_entry.py tests/test_sas94_supplied_license_adapter.py \
  tests/test_sas94_collection_report.py tests/test_sas94_pipeline.py \
  tests/test_command_examples.py tests/test_architecture.py
```

After adding the legacy-placeholder regression, the cover suite passed **20 tests** (19 previously included plus one new test). Total: **77 distinct passing tests** across these runs. The full repository suite was not repeated for this focused change.

Verified behaviours:

- Both exact deployment labels survive actual POSIX-shell collection, package validation, Python import at the report workstation and cover resolution. The target shell PATH contains no Python, jq or xmlstarlet.
- The deployment assertion has manual provenance and no host scope. Missing unattended input produces a supported `not_available` event. Conflicting/unsupported declarations never produce a deployment label. Local host counts are not used.
- Interactive selection is exercised through a pseudo-terminal. Existing credential, cancellation, missing-tool and shell-entry regressions pass.
- SID product names retain individual absolute source lines through the shell importer. Licensing remains separate from installation evidence.
- Missing cover fields are highlighted in English. The known Portuguese missing-logo bitmap is replaced only when its cover ownership is verified. Other resources and the document XML following the cover are unchanged.
- Both LloydsLex cover revisions were generated from the existing normalized evidence. Their source-file hashes and previous-report hashes were checked. The original supplied template hash remains `67a4b0abafe7a0109850bf8dc0713c24e09b5d9f9d1b897e12bf2f18ed22d2b5`.
- Both covers were rendered once with LibreOffice using Carlito/Liberation Sans Narrow as declared metric-compatible substitutes. All eight products, Version and Date remain on page 1. The master DOCX was not saved by the renderer. English placeholder text was visually inspected in the pre-production preview.
- Both delivery manifests and SHA256SUMS verify successfully.
- The built `dist/SAS94_Collector_v5.2.1.tar.gz` was extracted and executed with `/bin/sh`, no Python in PATH, in offline mode. Its package imported successfully with the environment deployment assertion intact. `/bin/sh -n` and Git whitespace checks pass.

The complete environment deployment and approved customer logo remain missing for both LloydsLex reports. SID names establish licensed products only. These checks do not demonstrate connectivity to a real SAS/Metadata server, complete installation coverage, or identical pagination in every Microsoft Word environment.

The ongoing review should resolve one page's mapping and collector gaps at a time, reuse normalized evidence and run relevant tests. Full collection or rendering is needed only when changed inputs or formatting justify it.

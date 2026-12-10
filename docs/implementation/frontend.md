# Option B interface implementation

Implemented 2026-12-10 on the local enterprise branch. No production deployment.

## Scope and design

The existing FastAPI/Jinja/vanilla JavaScript architecture remains. A shared
base and macros implement the approved Portuguese navigation: Início,
Instalações, Relatórios, Coletores, Ajuda and Definições. The initial password
change is isolated from normal workspace navigation.

Design uses the approved SAS-inspired blue/navy/grey palette, documented light
and dark surfaces/text/actions, moderate table/form density, system fonts,
consistent controls and real operator identity. Claro/Escuro/Sistema persists
only the non-sensitive theme preference. No answers, tokens or drafts are
written to localStorage. There are no external runtime fonts/scripts/services.

Desktop sidebar and equivalent mobile disclosure navigation retain all links.
The mobile menu moves focus into navigation on opening and returns it to the
trigger on Escape. A skip link, landmark headings, labelled controls, native
fieldsets/details, semantic tables and complete tablist keyboard behavior are
provided. Without JavaScript, navigation and all detail panels remain available.

## Implemented workflows

- Unified authenticated installation catalogue, search/platform filters and
  pagination; report catalogue refers to the same immutable versions.
- Creation supports Viya main TGZ with optional ARK, and multiple SAS94
  collections with explicit Single/Multi-Tier/Grid selection.
- Both platforms expose complete generated field groups with notes and evidence
  alongside values. Source-controlled identities and standard Word text are
  read-only; their notes remain editable. Other filled or missing fields support
  manual correction without changing the original observations.
- Save and generate are separate actions. Hidden edit revision supports CAS.
  A 409 response preserves submitted values, shows current values separately
  and disables reapplication until explicit comparison confirmation.
- Empty values preserve data; clearing an answer/note is an explicit action.
  Scope confirmation is exposed for preserved answers after source changes.
- Evidence alternatives, origin references and hashes remain accessible on
  mobile. SAS94 server identities and original collections have separate views.
- Excel exists only inside Advanced Options / compatibility on applicable Viya
  forms. There are no new SAS94 Excel controls.
- New Word policy state, unverified historic artifacts, restricted provenance
  and original downloads are distinguished. Missing identity evidence marks
  the SAS94 document as a draft; word generation alone is not final acceptance.
- Real upload progress, server processing stages, last heartbeat and reconnect
  messages replace invented percentages. No sensitive browser draft persistence.
- Collector downloads/checksums, pinned official Viya references, concise help,
  account/password controls and theme settings are wired to actual endpoints.

## Changed components

`app/web/templates/{base,macros,index,new,detail,reports,collectors,help,settings,error}.html`,
`app/web/static/{style.css,app.js,theme.js,icons.svg}`. Existing login/password
forms reuse the shared system and retain their authentication field contracts.
`tests/test_frontend.py` covers navigation/routes, escaping and explicit 409
reapplication, complete notes/provenance and separate save/generate controls.

## Verification evidence

All runtime/UI data used here is synthetic. Screenshots and machine-readable
checks are under `diagnostics/implementation/frontend/`, outside source-control
(the project's existing diagnostics exclusion). Important outcomes are retained
here so they do not rely only on temporary files:

- 64 actual browser page/theme/viewport combinations: eight application pages,
  light/dark, widths 320/390/768/1440. No document horizontal overflow or clipped
  active controls in the measured states; no JavaScript page errors.
- Keyboard menu open/Escape/return focus, tab ArrowLeft/ArrowRight/Home/End,
  mobile evidence origin visibility and System media preference changes passed.
  Selected tabs remain visible in their horizontal container after selection
  and viewport resize, without changing the vertical page position.
- Seven focused HTTP/rendering/field-label tests passed, including escaped
  stale-edit input, unchanged server-side data after 409, HTTP400 recovery, full
  native label coverage and unchanged answer keys/provenance.
- axe-core 4.10.3 WCAG 2.0/2.1/2.2 A/AA tagged checks: 25 representative states,
  zero automated violations. Manual-review items were empty input contrast and
  offscreen scrollable tabs; a generic aria-label was replaced with a labelled
  list. Text/control token checks pass (normal text >=4.5:1, borders >=3:1).
- Visual inspection found a narrow mobile theme label; widened the selector and
  rechecked the responsive states. Representative desktop and mobile/dark
  screenshots show the actual running app, not static mockups.

These checks are not a complete WCAG certification. Actual assistive-technology
user testing, target-browser/Word production behavior and production deployment
remain distinct acceptance work.

## Artifact handling

`index.html` in the screenshot folder links only screenshots and verification
reports. Do not bundle the local fixture session pointer, start script runtime
state or temporary synthetic authentication data in a user delivery. The app
source never contains production credentials. No original customer data was used.

## Final integrated F4/F5 follow-up

The new `app/web/field_labels.py` presentation helper translates SAS94 native
field/group names into readable Portuguese labels, shows evidenced FQDN host
context and uses presentation row ordinals instead of opaque row identifiers.
The native answer keys, source locators and hashes remain unchanged. Focused
coverage includes every field in the native template contract. The coordinator
integrated the helper in both coverage and preserved-answer display paths.

Viya creation/correction accepts the existing ARK sources and the implemented
optional project ZIP, licence JWT/TXT and PROC SETINIT text sources. The editor
requires explicit project selection and preserves the selection through save
and error recovery. Inventories clearly distinguish compatible candidates,
selected projects, unverified licence signatures and unverified execution.
Original supplemental files remain separate authenticated downloads.

SAS94 supports adding attributed table rows from the current editor. Choosing
a global table clears/disables the host control; host-scoped tables offer only
source-identified hosts. No HTML required constraint on these optional controls
blocks ordinary Save/Generate. The append action saves existing edits and notes;
400/409 responses preserve the table/host selections. Readonly source values
still accept notes. Report history distinguishes per-version machine identity
readiness from DOCX confidentiality validation.

Settings shows the last 25 supplied account/installation events, with translated
labels and authorized installation links. Unknown events use a neutral label;
raw answers/passwords are not rendered. Desktop/light and mobile/dark screenshots
were refreshed after this table was implemented.

Actual browser checks on the final integrated source passed explicit Viya
selection/save, source inventory visibility without horizontal overflow, SAS94
row scope switching/append preserving a readonly field note, and Settings
activity display. The screenshot gallery now also includes Viya sources in both
themes and the mobile SAS94 add-row panel. Screenshots contain synthetic data.

### R22 local performance evidence

Five consecutive authenticated Chromium navigations per route on loopback
Uvicorn, two synthetic installations (including five Grid hosts), no network or
CPU throttling. Timing uses Navigation Timing `loadEventEnd - startTime`.

| Page | Median load | Maximum of five |
| --- | ---: | ---: |
| Home | 57.5 ms | 80.6 ms |
| Viya review | 102.3 ms | 238.5 ms |
| Five-host Grid review | 447.1 ms | 542.9 ms |
| Settings | 67.6 ms | 94.6 ms |

Samples are preserved in `diagnostics/implementation/frontend/integrated-results.json`.
These modest local measurements are not a production SLO, concurrency/load test,
or evidence about remote network performance. The coordinator's broader test
process was active on the same development machine.

The targeted UI suite passed 7 tests; no skips or unresolved failures in that
scope. The previous first-`.advanced` selector was too broad once the optional
Viya sources disclosure existed; the corrected test locates Excel's containing
disclosure and asserts both approved headings, retaining the compatibility
requirement. It does not relax application behavior. Full regression and
production acceptance are reported separately by the coordinator.

Independent frontend review is included in the coordinator's final F3/F5 review;
its conclusion is recorded separately to preserve reviewer independence.

Independent reviewer reported no blocking issue in labels, readonly fields, row
recovery or the Excel locator. Their combined native/Viya/label/frontend suite
passed 45 tests (overlapping the focused counts above), plus an authenticated
row-to-Word integration preserving notes/author and historical v1. They inspected
the list-local tab scroll change; its resize visibility is verified by the final
64-state browser run. No unresolved frontend failures remain in this scope.
The synthetic browser server was stopped and temporary credential/session/PID
pointers were removed; only synthetic screenshots and verification reports remain.

## F6 native Playwright end-to-end test

Updated the existing `tests/e2e/test_browser.py` to the approved authentication
and native form contract, without changing application runtime or dependencies.
Executed explicitly with `-m e2e`: **1 passed in 17.78 seconds**, zero skipped or
unexecuted tests in that invocation. The final test verifies:

- Unauthenticated redirect, temporary-password login, enforced first change,
  revoked initial session and normal login with the changed random password.
- Approved navigation and native TGZ + ARK HTML/data multipart upload.
- Actual DOCX download and byte-exact authenticated original ARK downloads.
- Native `Name | Role` entry and both values in the same actual Word table row.
- Optional support cases remain blank; v1/v2 history remains available.
- SHA-256 of both published versions remains unchanged after a native no-JS
  note save; the note persists without generating a third version.
- Desktop/mobile overflow, mobile menu, native no-JS catalogue/form/history,
  and absence of browser JavaScript errors.

Results: `diagnostics/implementation/browser-e2e.xml` and `browser-e2e.log`.
Actual run screenshots/server diagnostics: `diagnostics/tests/20261210T122549Z-cd6qmi9m/`.
A disposable server uses an isolated temporary DATA_DIR and random credentials
passed through subprocess environment only. It terminates and removes its data
on test exit; credentials are never written to screenshots or documentation.

During adaptation, two test-harness issues were corrected: an unavailable
python-docx import was replaced by the existing lxml/ZIP parser, and a descendant
summary selector was narrowed to the group's direct child summary. Neither was
an application regression. Independent read-only review confirmed that the
original functional assertions were preserved and strengthened. The final hash
assertion was then added for both versions and the exact test passed again.

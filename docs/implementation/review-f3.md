# F3 targeted cross-platform review

This is a focused review of the new web/platform integration, publication and
SAS94 identity/editor contracts. It does not repeat the comprehensive audit and
does not use customer cases or production data.

## Findings and corrections

| Finding | Resolution |
|---|---|
| Verified identity/diagram references retained an absolute attempt-directory path after atomic publication renamed that directory. | Root publication code now normalizes references before writing/hash publication metadata. The independent regression reopens the published identity manifest and SVG and reruns the final Word identity gate. |
| Selecting the observed value could still render the conflicting manual SAS94 answer. | Explicit observed/manual/unresolved decisions share native resolver semantics. Original observations, rejected manual values and justifications remain in provenance. Existing CLI answers without an explicit decision retain provided-answer behavior. |
| Configuration/repository/log edits could save successfully but never reach their specialized Word tables; multiple rows shared one answer key. | Native table models consume scoped edits with stable row keys, preserve legacy aliases where unambiguous, and emit independent row coverage. Actual Word text and structured output are checked. |
| Remaining-section observed resolution could lose the original table row because it attempted generic lookup without row context. | Resolution now receives the actual observed row. Reordering does not change the stable key. |
| Coverage offered source identity and fixed template paragraphs as ordinary editable text. | Coverage explicitly marks source-controlled identity, registry product lists, fixed template prose, generated history mappings and withheld installation keys as read-only, with a reason. Missing ordinary configuration fields remain editable. |
| Tables could not represent additional manually supplied services, ports, libraries or evidence rows. | Ordinary manual-answer keys with explicit persistent row IDs append native rows. Blank cells remain visible and unresolved; rows carry operator attribution and cannot create physical hosts. |
| Diagram roles and installation narrative roles could disagree after a web role correction. | Both consume the explicit host-scoped `web.roles` declaration, retain prior source observations and label the correction as operator declared. Unknown host/role scope is rejected. |
| Media/plan/SID observed decisions did not reconstruct the mapped automatic value. | Installation distribution resolves the real scoped observation before applying the decision. Physical hostname evidence is never replaced by a free text declaration. |

The review also confirmed the existing identity helper verifies original file
hashes and exact lines, distinguishes physical names from aliases, and never
opens an arbitrary server-side path supplied by collection metadata. Final Word
and diagram identity checks occur after output mutations. A missing original
identity capture remains an explicit draft limitation, not delivery approval.

## Native append API

`app.platforms.sas94.web_editing.web_row_schemas(bundle)` supplies table IDs,
labels, host/global scope and columns. `row_schema(bundle, table_id, host)` checks
the table and exact known host and returns scoped native fields. Supported tables
are customer contacts, SAS contacts, ports, web applications, custom configuration,
services, libraries, identities, groups, load balancing, URLs, configuration
files, repositories and logs.

An added row uses one identifier across its columns:

```text
servers[observed-host].services.item.service_type@row:manual-<opaque-row-id>
servers[observed-host].services.item.script_location@row:manual-<same-row-id>
```

The web layer stores ordinary attributed answer records, including empty cells;
the native engine materializes them in the existing Word table. Different tables
and hosts cannot collide. Existing observations and historical versions are not
rewritten. Collection replacement still requires review of old answer scope.

Source-only fields retain their collection/import route. In particular a manual
table row, service role or endpoint does not establish a new physical machine,
prove runtime operation or authorize invented infrastructure relationships.

## Validation evidence

- Original cross-platform web integration: 6 tests passed (Viya replacement and
  metadata/tab behavior, SAS94 Single/Multi-Tier/Grid, original/version history,
  and authenticated Collector download).
- Directed initial native decision/table regressions: 68 tests passed.
- History/engagement compatibility correction plus independent tests: 30 passed.
- `tests/test_f3_independent.py` checks actual generated Word table values,
  observed/unresolved semantics, source-only identity, role provenance,
  single-machine contradictions, stable rows, published identity artifacts and
  denial of unclaimed legacy originals/versions.
- Final directed run: **64 passed**, including two appended rows in every
  supported native table, exact source-host binding, empty-row visibility,
  installation distribution, remaining sections, history and engagement
  compatibility. The final release regression independently rechecks these
  modules together with the integrated web routes/templates.

These runs overlap; their counts must not be added as distinct test totals.
All fixtures are synthetic. No SAS runtime execution, PowerShell, customer-data
validation or production migration is claimed.

## Review independence

The reviewer initially reviewed root-authored platform/publication/routes and the
separate SAS specialist's diagram/identity work. After reproducing defects, the
root assigned this reviewer implementation of the native SAS94 decision/table
corrections. Those corrected native modules therefore require the root or final
independent reviewer to review their changes; this document is not independent
sign-off of the reviewer's own fixes.

A separate read-only check of `scripts/validate_local_release.py` and the deployment
runbook found the local smoke bounded to an explicit isolated Docker socket,
verified separate engine storage, unique synthetic volumes and protected temporary
secrets. It preserves post-upgrade work before demonstrating a restore and
distinguishes the smoke from production validation. No execution or production
access was performed as part of that review.

The native corrections above subsequently received a separate independent review.
See [the final F3/F5 review](review-final-f3-f5.md) for its precise scope, directed
test results and production-validation limits; the original authorship disclosure
above remains applicable.

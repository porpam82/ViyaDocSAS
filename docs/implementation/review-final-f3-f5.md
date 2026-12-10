# Final independent F3/F5 review

## Conclusion and scope

No unresolved blocker was found within the local F3/F5 scope reviewed here:
native SAS 9.4 web editing and Word materialization, source-backed multi-host
identity/diagrams, Viya web supplements, and the corresponding frontend contracts.
This is a focused independent review, not a repeat of the comprehensive audit.
All executed checks used synthetic data. No production access, customer-data
inspection, commit, push or deployment was performed by this reviewer.

The reviewer did not implement the native SAS 9.4 corrections documented in
`review-f3.md`, the Viya supplement implementation, or the frontend changes.
Those runtime changes were inspected read-only. This reviewer added the two
cross-boundary regressions in `tests/test_final_cross_platform_review.py`.
Earlier review work on authentication and reliability is documented separately;
this document does not claim independent authorship or reapproval of that work.

## Findings

- Native observed/manual/unresolved decisions retain the underlying observations,
  rejected values and operator provenance. Added rows become actual native Word
  table content. Exact table and known-host validation prevents a manual row from
  creating an invented physical machine.
- Read-only source identity cannot be overwritten through the authenticated
  editor or generation route. Its notes remain editable. A row append preserves
  notes and document metadata, and later generation preserves the original
  report-version bytes.
- Human-readable frontend labels preserve native answer keys and provenance.
  The row editor, source-only fields, project selector and Excel compatibility
  disclosure remain aligned with the backend contracts.
- Viya retained supplements are checked against their registered SHA-256 before
  their facts are used. Rendered project ZIPs remain candidates until explicit
  compatible selection; namespace alone is insufficient ownership evidence.
  JWT payloads remain unsigned/unverified evidence, not entitlement certification.
- Real SAS 9.4 Word generation succeeds for synthetic installations containing
  1, 3, 5 and 10 hosts. The directed checks validate identities against original
  evidence, panel dimensions, unchanged immutable template parts and rejection
  of post-finalization diagram tampering. Source identities remain distinct from
  service aliases; manual role declarations do not establish new machines.
- Original collections and historical reports are retained. The authenticated
  regression verifies that editing and generating version 2 does not rewrite
  the downloaded bytes of version 1.

The final frontend tab-visibility change was also inspected: selection and
resize adjust the tablist's horizontal `scrollLeft`. This reviewer did not
independently execute the frontend specialist's browser assertion at 390 px.

## Executed validation

Each command ran from the repository with bytecode and pytest cache writes
disabled. These are separate runs, not an aggregate suite count; do not add them
to overlapping phase or release-regression totals.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  tests/test_f3_independent.py tests/test_viya_web_sources.py \
  tests/test_field_labels.py tests/test_frontend.py -q -p no:cacheprovider
```

Result: **45 passed in 61.12 s**. Warnings were two Starlette deprecations and
one intentional duplicate ZIP-entry fixture warning.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  tests/test_final_cross_platform_review.py -q -p no:cacheprovider
```

Result: **2 passed in 19.67 s**. Exact new tests:

- `test_authenticated_row_append_preserves_readonly_note_and_reaches_native_word`
- `test_viya_adapter_rejects_changed_supplement_before_using_its_facts`

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  tests/test_sas94_multihost_word.py -q -p no:cacheprovider \
  -k 'final_word_contains'
```

Result: **4 passed, 4 deselected in 64.30 s**, covering host counts 1, 3, 5 and
10. The four deselected tests are outside this directed final subset. The command
output was collected from completed execution session `78446`; no separate
JUnit/log artifact was created by this reviewer for these focused runs.

## Limits

Production migration, production deployment and live SAS runtime behavior remain
untested by this reviewer. Passing synthetic tests is not full WCAG 2.2 AA
certification or approval of a customer delivery. A real delivery still requires
the final evidence/identity checks and visual review prescribed by
`docs/sas94/HOST_IDENTITY.md` against its exact final artifacts. The release-wide
regression, isolated Docker smoke and final acceptance record belong to the root
release validation and must be reported with their own observed results.

## Subsequent full-regression finding: Software Order provisional policy

The release-wide regression subsequently exposed a defect outside the initial
focused selections: generic manual-answer handling dropped the specialized
Software Order provisional highlight during full Word generation. The original
`test_provisional_size_is_case_specific_and_yellow_in_both_generation_paths`
assertion was retained unchanged and reproduced the problem.

The native implementation owner corrected `report.py` to delegate Software
Order fields to their specialized model. `SoftwareOrderData` now applies the
shared explicit decision rules to original observations while retaining its
provisional highlight, commercial placeholder rejection and legacy supersession
policy. Ordinary installation-key handling remains withheld. This reviewer
inspected that correction read-only; no runtime correction was authored here.

Independent review also identified a precedence edge in the initial patch:
commercial mail covering only some licensed orders produces a non-None record
with `not_found` status. The implementation owner restored the exact prior
non-None supersession condition so that a legacy provisional estimate cannot
hide that gap. Explicit manual selection still retains the chosen provisional
value with its highlight and previous observation; observed and unresolved
decisions preserve their respective evidence and conflict states.

The reviewer added `tests/test_final_software_order_review.py`: ten cases covering
the incomplete multi-order commercial context and four decision paths, rejection
of three commercial placeholders, and installation-key withholding for all three
explicit decisions. Fixtures contain real synthetic source files and the
multi-order evidence bundle passes its native validation. The implementation
owner's four additional parity cases inspect actual full/revised Word contents,
highlighting, provenance and unchanged input answers; they do not weaken the
original tests.

Independent execution after the runtime correction stabilized:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  tests/test_final_software_order_review.py \
  tests/test_sas94_software_order.py tests/test_sas94_order_email.py \
  -q -p no:cacheprovider \
  --junitxml=diagnostics/implementation/software-order-independent.xml
```

Result: **39 passed in 35.42 s**. JUnit evidence is
`diagnostics/implementation/software-order-independent.xml`. This run overlaps
other phase/regression runs and is not an additional aggregate release count.
No unresolved Software Order blocker remains in this reviewed scope. The legacy
Collector log-inventory discrepancy was not changed or reclassified by this
review; the root owns its separate baseline investigation. Production and live
SAS validation remain unclaimed, and Docker validation must use the corrected
runtime rather than the earlier image.

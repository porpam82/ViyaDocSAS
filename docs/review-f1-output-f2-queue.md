# Independent F1 output / F2 queue review — 2026-12-10

This phase review used directed source inspection and synthetic regressions. It
did not repeat the comprehensive audit, access production/private collections,
run PowerShell or change frontend files. The reviewer added acceptance tests;
the root implementer corrected the reported core findings.

## Reproduced findings and corrections

| ID | Independently reproduced issue | Correction reviewed |
|---|---|---|
| OUT-01 | A typed `docProps/custom.xml` property named `Password` retained its nested `vt:lpwstr` secret, and the confidentiality gate accepted it. Variants `userPassword`, `db.password`, `api_key` and `metaPass` also escaped the initial narrow fix. | Remove sensitive custom properties as a whole and share the normalized secret-key predicate with the main redactor. All five property-name regressions pass. |
| OUT-02 | Standalone `stringData` / `binaryData` fragments with arbitrary keys retained their payload when `kind: Secret` was absent. A manual-answer path therefore needed protection as well as full Kubernetes resources. | Project these sensitive/ambiguous containers conservatively, including partial fragments. The real Viya Word regression excludes the manual-answer sentinel from every ZIP member. |
| OUT-03 | A `.png` filename authorized arbitrary opaque bytes without decoding. Valid PNG textual metadata and an unrecognized JPEG APP15 segment also survived the original gate. | Decode unknown artwork, project untrusted raster content, remove opaque metadata/trailing data, and restrict opaque vector artwork to exact shipped-template hashes. PNG metadata, non-image payload and JPEG APP15 regressions pass. |
| QUEUE-01 | A real child exited with code 91 after the final-directory rename and before SQLite publication. The parent cleared `job_token`, leaving one finalized manifest, zero versions, and no recovery key. | Reconcile finalized publications before clearing a failed/timed-out child's fence. Preserve the token after a post-rename exception. The actual child-crash regression now publishes once and remains idempotent on another recovery pass. |
| QUEUE-02 | The isolated child's environment discarded `MAX_EXPANDED_MB` and `REPORT_TEMPLATE`, silently restoring processing defaults. | Forward an explicit safe processing-policy allowlist while excluding bootstrap/recovery secrets. The regression checks both positive configuration propagation and secret exclusion. |
| QUEUE-03 | Capturing the parent PID only after interpreter startup allowed an already-reparented child to treat its new parent as legitimate. | Pass the expected parent PID from the worker and check it before/after installing the Linux parent-death signal. A real subprocess with a mismatched parent exits before touching storage. |

## Executed regression evidence

The durable independent tests are in `tests/test_independent_output_queue.py`.
They also check:

- A stale answer revision cannot publish over newer answers.
- A real timeout terminates the child and preserves the original collection and
  previous report/version bytes.
- A finalized report altered after hashing is rejected during recovery.
- Source confidentiality projection remains accepted only after sanitization.

Final focused command:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/test_independent_output_queue.py tests/test_confidentiality_policy.py -q -p no:cacheprovider
```

Result: **38 passed in 17.42 s**. This includes the existing structural Secret,
SAS credential, split-run, comments, relationships, OLE, malformed XML and
original-byte-preservation policy tests, plus the independent regressions above.

The final Linux guard correction was then checked separately with
`pytest tests/test_independent_output_queue.py -q -p no:cacheprovider -k runner`:
**2 passed, 16 deselected in 0.29 s**. One of these is an additional regression
forcing `prctl` to return `-1`; no job is processed in that case.

During the review, the newly added JPEG test initially failed while the other
11 independent tests passed; the root fix removed the APP15 payload and the
subsequent combined runs passed. Findings were not hidden by skips or xfails.

## Acceptance and boundaries

- **F1 output-policy gate: PASS** for the tested secret structures, typed
  properties, metadata, original-embedding policy and generated Word behavior.
- **F2 queue gate: PASS** for the tested revision fence, crash-after-rename
  reconciliation, tamper rejection, timeout preservation and child environment.
- **Linux child guard: PASS.** The implementation explicitly checks `prctl`'s
  return value and fails closed on rejection or an unavailable guard. The
  independent failure-path regression confirms that no job starts afterward.

These are local phase results, not production approval. They do not certify a
real Coolify volume, live HTTPS/proxy configuration or production backup/restore.
The output policy recognizes specified secret structures and excludes opaque
originals; it does not identify arbitrary sensitive prose or information drawn
into image pixels. Exact shipped-template artwork is a documented trust boundary,
not a claim that every possible image has been semantically inspected.

SAS94 topology, host-identity and complete frontend accessibility acceptance
remain covered by their own specialized phase tests. No historical report or
original collection was rewritten by these independent tests.

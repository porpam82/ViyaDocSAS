# Independent proxy, resource admission and audit review — 2026-12-10

Directed continuation of the F1/F2/F6 local acceptance review. No production,
customer data, external deployment, commit or push was involved. Changes by this
reviewer are tests and review documentation; the root implementer owns the core
resource/admission corrections.

## HTTPS and authentication behind the proxy

`tests/test_coolify_proxy.py` now logs in through the real authentication endpoint
and checks both the pre-login cookie and authenticated session. Secure,
HttpOnly, SameSite=Lax and no-store expectations replace the obsolete anonymous
workspace/SameSite=Strict assumptions.

The tests retain the actual Uvicorn proxy-header middleware and verify trusted
peer/CIDR operation, HTTPS Origin and CSRF checks, rejection of spoofed host or
untrusted forwarded scheme, persistent authenticated access after restart, and
minimal internal HTTP health checks. The wildcard case tests an explicitly
configured capability; it is not a recommendation to trust arbitrary peers.

Command: `pytest tests/test_coolify_proxy.py -q -p no:cacheprovider`

Result: **5 passed in 14.70 s**.

## Resource findings resolved during this review

| Finding | Correction and independent evidence |
|---|---|
| Regeneration without new files bypassed queue and storage admission. | Generation now undergoes admission even without uploads. Tests set queue capacity/storage capacity to zero and verify no revision is queued, while the previous report remains downloadable unchanged. |
| Separate preflight checks allowed concurrent requests to over-admit. | A lifespan-scoped write lock serializes HTTP create/edit through admission and CAS. Two simultaneous generations under capacity one enqueue exactly one job. |
| The former reservation used only the main archive allowance. | Admission accounts for actual aggregate parsed upload sizes, including supplements, and reserves the configured generation budget for active/new jobs. The single-process worker/HTTP deployment remains the supported ownership model. |
| Polling a staging directory alone could miss a fast oversized publication. | The child verifies staged bytes before rename/publication; the parent also monitors disk usage/free space. A synthetic one-byte budget prevents publication without changing the original source. `MAX_JOB_DISK_MB` is included in the child's safe processing environment. |
| Storage termination was incorrectly labelled as a timeout. | Resource termination has a distinct `resource_limit` stage/reason; the disk-overrun test verifies termination, token clearing and original preservation. |

A separate subprocess probe installs the real Linux RLIMIT_AS/RLIMIT_CPU values.
With a 96 MiB address-space limit, a 128 MiB allocation raises `MemoryError`; the
configured CPU soft/hard limits are confirmed as 3/4 seconds. The test does not
consume three seconds of CPU merely to verify the configured limit.

## Migration 4 and operational audit

The additive audit table remains in the existing SQLite database. Login,
password changes/recovery, publication and retention claim events use safe
identifiers and small allowlisted details. Retention claims are recorded in the
same transaction as the lifecycle claim and survive deletion of the installation.

The review identified absent failure/retention emissions and the unexpected-child
exit omission. The root added these hooks with safe reason codes. Independent
tests verify sensitive/nested detail fields are rejected, eligible retention
produces exactly its claim event, and unexpected exits/resource limits emit
failure events without raw diagnostics. Existing legacy retention holds remain
effective.

## Executed focused checks

All commands used `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`.

| Selection | Actual result |
|---|---|
| Proxy scenarios | 5 passed, 14.70 s |
| Admission/audit + retention preservation + migrations 1–4 | 15 passed, 22.60 s |
| Final disk monitor, unexpected exit and fast-publication budget regressions | 3 passed, 5 deselected, 6.23 s |
| Safe child environment, including generation disk budget and excluded auth secrets | 1 passed, 17 deselected, 0.24 s |

The last selection overlaps the earlier disk-monitor test; these counts must not
be added as if every execution were a distinct case. The existing Starlette
test-client dependency emits two deprecation warnings; no failure was suppressed.

## Acceptance

**PASS for the reviewed local proxy/authentication, admission/resource and
migration/audit gates.** Actual Coolify trusted-peer addresses, persistent-volume
identity, TLS and production backup/restore remain operational checks requiring
the separately authorized deployment. These tests do not claim that production
has been changed or validated.

# Deterministic runtime and private processing

The Collector, CLI, web background worker, diagram renderer and Word generator
use explicit parsing, source mappings and deterministic presentation rules. They
do not require AI credentials, subscriptions, agents, models, embedding services
or GPU support. Historical provenance labels such as `ai_created` describe
imported review metadata; they do not invoke an inference service.

The runtime dependencies are declared in `requirements/runtime.txt` and the
locked deployment file. `Dockerfile`, `compose.yaml` and `.env.example` contain
no AI service or model configuration. The website's authentication secret is
application authentication, not an AI credential.

## Executable release checks

`tests/test_ai_runtime_independence.py` checks production imports, literal dynamic
imports, runtime service endpoints/credential names, dependency lists, Collector
commands and container configuration. Negative fixtures inject SDKs, inference
commands, credentials, endpoints and GPU images and must be rejected. The finite
source guard is a regression check, not a proof about arbitrary obfuscated code.

The same test file also performs actual processing in a separate Linux network
namespace with an empty inherited environment. An external connection must fail,
then the test performs:

- Two-host SAS 9.4 archive consolidation and CLI Word generation.
- SAS Viya CLI Word generation.
- Authenticated uploads, actual background child processing and report downloads
  through the web application for both platforms.
- Generated diagram, DOCX integrity and synthetic secret-exclusion checks.

These are synthetic runtime tests, distinct from the private real-installation
acceptance. They supply no technical manual answers and modify no generated Word
document. The HTTP test transport is ASGI TestClient; it runs the normal lifespan,
queue and separate worker subprocess, rather than calling the worker manually.

`bubblewrap` is a QA-only dependency for this network isolation check, not a
production requirement. Linux release validation must install it and execute
the offline test successfully. A non-Linux or missing-tool skip does not establish
offline acceptance and must not be reported as one. Internal Metadata connectivity
during Collector execution is separate from offline archive processing.

## Collection confidentiality

The POSIX Collector preserves authorised current sources and command
outputs in a private archive by default. It excludes dedicated credential
stores, process arguments and operational log bodies. Wizard hints, backup
credentials and selected Environment Manager inputs retain narrow projections.
Recognised sensitive values are removed from file copies. Ambiguous sensitive
sources are withheld. Sanitised copies carry both source and payload digests.
Pattern matching cannot guarantee that all secrets have been found. Restrict
access, transfer and retention for every package. Keep document confidentiality
validation independent. The server verifies both legacy extracts and original
packages before deterministic interpretation. No collected code is executed.

Collector default-mode negative fixtures include passwords, tokens and private
keys. `tests/test_confidentiality_policy.py` and the document-validation tests
check complete generated packages, including prohibited embedded content.
Only synthetic fixtures belong in source control. Real collections, reports and
validation evidence remain in restricted private storage.

## Worker memory protection

Before loading uploaded evidence, `app/job_runner.py` sets the hard core-dump
limit to zero and clears Linux process dumpability. Protection failure stops
the job. The hard core limit is inherited by ordinary parser/diagram children;
an `exec` can reset process dumpability, so this is not presented as a sandbox
for arbitrary external programs. `tests/test_private_execution_contract.py`
checks actual kernel state and inherited limits without causing a crash or
creating a core file. Private real-environment validation additionally uses its
reviewed subprocess containment wrapper.

No private core dump is needed for these tests or for report generation.

### SAS 9.4 authorised private Word field · 16 December 2026

The narrow [T05 exception](sas94/SOFTWARE_ORDER.md) leaves archive screening,
ordinary imports, public metadata and general redaction unchanged. Only a
trusted, case-bound original supplied separately to private generation may
populate this cell. The key must occur only there. Block mismatches and
repeated values, including split XML runs. Never export the key in mappings,
logs, diagnostics, field presentations or PDFs. Use restricted Word staging
and bookmark-only measurement. All other secrets remain prohibited.

# Viya supplementary evidence in the web workflow

The existing Viya engines can inspect rendered project ZIP files, supplied
licence JWT payloads and PROC SETINIT text. `web_sources.apply_web_sources`
provides the same capabilities to the web adapter without requiring Excel,
executing imported files, or placing originals in the generated Word.

## Adapter contract

```python
apply_web_sources(
    extracted,
    [
        {"kind": "project_zip", "path": managed_path, "name": display_name},
        # Optional: kind="license" or kind="procsetinit".
    ],
    answers=None,
    selected_project=None,
    installation_customer=None,
)
```

The caller validates ownership and immutable upload digests, calls the helper
after the primary TGZ extraction and ARK preparation, and keeps the source files
in restricted persistent storage. It returns an independent, sanitized
extraction. `web_sources` contains project candidates, licence and PROC SETINIT
inventories, context problems, conflicting values, URL candidates and the
explicit selected project. `source_records` adds source IDs and SHA-256 hashes.
Pass the installation's recorded customer as `installation_customer`; it is
checked alongside collected/customer-answer evidence without rewriting answers.
Collection dates are unknown unless evidenced; upload time is not a collection
date.

Each of `project_zip`, `license` and `procsetinit` is optional and accepts one
file. Their maximum compressed/input sizes are 50 MiB, 1 MiB and 10 MiB.
Project selection is a stable ID derived from the ZIP digest and project root,
not its display filename. Store it with the project attachment metadata so a
job/version uses the exact selected source set.

## Context and promotion

Projects remain separate candidates until an operator explicitly selects an
eligible one. A matching namespace alone is insufficient: a matching recorded
SAS order, customer, or explicitly collected application host is also needed.
Known namespace, order and customer contradictions always block selection;
explicit namespaces within rendered resources must also agree. Multiple
projects are never merged automatically.

Selected fields retain their source and are marked as configuration requiring
review, not proof of deployed runtime state. New fields may fill gaps. A
different existing value produces visible alternatives and an empty unresolved
value; the most recent upload does not win silently. Raw-text URL searches
produce a separate inventory and never invent application endpoints.

A supplied licence payload must match the collected SAS order and must not
contradict the recorded customer before its allowlisted holder/product/site
facts are used. Different eligible payloads which disagree remain unresolved.
Decoding a JWT does **not** validate its signature, licensing rights or product
entitlement. The UI inventory and report notes explicitly retain that limit.
PROC SETINIT site/holder must match an eligible supplied licence; otherwise its
inventory stays separate. Reading its text does not prove that SAS executed it.

## Confidentiality and limits

Only technical fields already supported by the engines are projected. The
SITEDEFAULT configuration reader exports its LDAP allowlist and never emits
passwords or unrelated Secret values. JWT source/signature/opaque fields and
unrecognized PROC SETINIT lines are not copied to the report. Original bytes
and historical artifacts are untouched; final Word validation uses the shared
confidentiality policy and source references.

The whole ZIP is validated before reading selected members: at most 10,000
entries, 200 MiB expanded, 25 MiB per member, bounded path lengths/depth, and no
absolute/traversal/backslash paths, canonical duplicates, symlinks, special
files or encrypted members. Files are read in memory without extraction.
YAML parsing rejects aliases, duplicate keys, unsafe tags and excessive depth
or node counts. Parser errors do not quote confidential source lines.

The web job runner additionally bounds address space to 2,048 MiB and CPU/wall
time to 600 seconds by default. File/parser limits remain necessary even inside
that isolated worker. Collector execution, external network lookups, new Excel
formats and external services are not part of this adapter.

## Verification

Synthetic tests generate an actual Word using a TGZ plus selected project ZIP,
licence JWT and PROC SETINIT, with no workbook. They verify useful fields,
source digests, no raw attachments or secret sentinels in any package member,
unchanged source bytes, cross-context rejection, explicit multi-project
selection, bounded archive/YAML parsing and unverified URL inventories.

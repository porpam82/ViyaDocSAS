# New report confidentiality and answer compatibility

Policy identifier: `vds-confidentiality-v1`.

New Word reports from the web and CLI must pass the same final DOCX package
validation. They contain selected, sanitized evidence and source identity,
SHA-256, recorded collection date when available, and policy version. They do
not contain original HTML/OLE attachments, raw collection archives, custom XML
source copies, review comments, deleted or hidden text, active content, or
unsafe external document relationships. Missing evidence dates remain unknown;
the generation timestamp is never presented as a collection timestamp.

The Viya renderer replaces the old embedded-HTML section with evidence
references and the existing allowlisted ARK summary. Unrecognized attachments
remain restricted originals and produce an explicit summary omission. The OLE
utility remains available for compatibility and its byte-preservation tests
remain; production report generation no longer calls it.

Source files, their digests, historical reports and binary Word templates are
not rewritten or deleted. Sanitization affects a newly generated document.
Full provenance, answers JSON and any original companion files in a local CLI
working bundle remain confidential working artifacts. A safe Word does **not**
make its complete working directory or delivery ZIP safe to share.

## Recognized secrets and conservative omission

The common projection handles Kubernetes `Secret.data`, `stringData`,
`binaryData`, nested YAML/JSON documents, strategic patches, JSON patches to
secret data and Secret-targeted patches. Secret generator literals are
redacted; source kustomization exports omit secret definitions. Recognized
SAS/configuration passwords, credential options, XML properties, private keys,
authorization headers and credentials in URLs are projected as well.

Structured parsing is bounded by size, depth and node count; YAML aliases,
malformed or ambiguous sensitive fragments are omitted. Original evidence is
retained independently. This is not a claim that regex or a parser can identify
every confidential fact hidden in arbitrary prose or image pixels. Renderers
must use allowlisted facts, identify unavailable summaries, and keep original
files outside reports. Tests inspect all archive members, XML properties,
comments, relationships and object payloads rather than only visible text.

`sanitize_docx(parts, source_records=())` projects the generated package in
memory and returns an external audit. `validate_docx_confidentiality(path)`
rejects a package requiring further transformation. Publication must occur only
after this gate and platform document/provenance/identity validation pass.

## Answer JSON and preserved Excel compatibility

Viya `generate` and `review` accept `--answers PATH.json`. No workbook is
required. The web envelope is accepted:

```json
{
  "schema": "viyadocsas-answers-v1",
  "schema_version": 1,
  "platform": "viya4",
  "context": {"namespace": "example", "order_number": "example-order"},
  "answers": {
    "engagement.issues_encountered": {
      "value": "Reviewed issue",
      "note": "Operator note",
      "source": "Provided by technician"
    }
  }
}
```

Plain answer maps are also accepted. Supplied namespace/order context must
match the collection; unknown schemas/platforms and invalid records are
rejected. JSON does not silently delete omitted fields. Notes, metadata,
original response text and evidence associations are preserved. A changed
current value is attributed separately and its previous record is retained in
`response_history`; stale `original_response` no longer overrides presentation
of the edited value. Explicit conflict decisions are `manual` or `observed`,
with `decision_reason` retained and unselected evidence preserved.

`review` writes `answers.json` for further editing and accepts
`--base-provenance` for incremental continuation. Existing XLSX inputs, readers
and missing-information outputs stay compatible. XLSX input retains the
existing workbook output; JSON/no-answer review does not produce a workbook
unless `--excel-output` requests the existing optional output. No SAS94 Excel
feature or new workbook format is introduced.

Focused tests use synthetic inputs and temporary destinations. No client
collections, live credentials or production storage are required.

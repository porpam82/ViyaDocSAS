# Section 4.1.2 — literal original-template correction

The owner explicitly prohibits additions or paraphrases without a contrary
instruction. The table-based example in the original Word contains, in order:

1. The section heading, with the dynamic server identity.
2. The complete original standard paragraph (body child 341).
3. The original blank paragraph.
4. The product/folder table (body child 343).
5. The next section heading, SAS Product Hot Fixes installed (body child 344).

The original paragraph is retained **verbatim** in
`app/platforms/sas94/assets/product-folders-standard.json`, with the original
template SHA-256 and source location. No customer values occur in this paragraph.

Earlier generation abbreviated it and appended three root-path paragraphs from
body children 389–391. Those belong to a separate no-registry example and must
not be appended to this table-based example. The v29 correction removes that
transplantation from full generation and existing reports. The underlying
installation-path evidence remains in the collection and applicable original
fields; it does not authorize additional paragraphs.

Product names and installation folders continue to come from the same host-bound
registry product's `Value[@name="displayname"]/@data` and
`Value[@name="location"]/@data`. Every source row is retained. Sort by Product
Bundle Name as the original paragraph specifies; do not group/filter technical
components or replace their names. Missing dynamic values use the existing
yellow marker. Static template labels and formatting remain unchanged.

Both full generation and the isolated revision use the same original paragraph.
On the report workstation:

```sh
.venv/bin/python -m app.cli sas94 product-folders \
  /absolute/path/collection.json \
  '/absolute/path/current-report.docx' \
  /absolute/path/new-delivery
```

The isolated revision requires the existing product/path cells to match their
evidence before ordering them. It removes only the recognized transplanted
three-paragraph block; unexpected extra content raises an error. All other
document body XML and ZIP members are preserved byte for byte. The original
template file is never edited.

Each new delivery has `Product_Folders_Review.json` and
`Product_Folders_Mapping.json`. The Lloyds v29 deliveries retain all 184
product/path rows independently checked against each environment's registry.
The continuous PDF excerpt includes all of 4.1.2 and 4.1.3. Earlier versions remain
available as history and must not be presented as the corrected template text.

No collector executable change or new prompt is needed: the existing registry
projections already contain these values. This correction does not review or
approve later document sections. Diagnostics are in
`diagnostics/operations/sas94-template-v29-20261111/`.

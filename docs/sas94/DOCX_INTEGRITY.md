# DOCX integrity regression and acceptance

The December 2026 investigation reproduced a Microsoft Open XML SDK 3.5.1
schema failure in `word/settings.xml`: `w:updateFields` followed properties
that must come after it. Both the unchanged controlled SAS 9.4 template and
the preserved original failing report produced
`Sch_UnexpectedElementContentExpectingComplex` under Office 2010 and Microsoft
365 validation. Private input hashes and detailed SDK output remain with the
restricted acceptance artifacts; they are not fixtures committed to the project.

The earlier correction documented in
[SESSION_RECOVERY_2026-11-13.md](SESSION_RECOVERY_2026-11-13.md) was in
`word_review.structural_repair`, a separately invoked utility. Normal SAS 9.4
generation fixed placement only when `updateFields` was absent, leaving an
inherited incorrectly placed element unchanged. Viya generation appended this
element at the end. The prior property-order check covered document/header/footer
formatting and omitted settings. Opening the ZIP or parsing XML did not detect
this schema violation.

Both generators now construct `updateFields` in its full schema position through
`app.documents.integrity.set_update_fields`. Its boolean behavior is preserved:
automatic generation requests field updates, while the explicitly invoked legacy
pagination review disables them. The approved template binary is unchanged.
Unrelated invalid settings are rejected rather than silently reordered.

The shared runtime integrity gate checks package paths, required parts, XML safety,
content types, relationship targets and references, settings ordering and singleton
properties, and body section ordering. It never repairs a serialized document.
All generators and targeted Word revision writers use it. SAS 9.4's existing
content, evidence, confidentiality and identity checks continue to run. Temporary
files remain private until validation finishes; publication is atomic. Interrupted
or rejected generation cannot replace an existing valid DOCX.

The focused tests are `tests/test_docx_integrity_gate.py`. They reproduce the
existing-element failure, protect both platform generators and template hashes,
check malformed packages, and exercise concurrency and interrupted publication.
The existing specification regression suite remains mandatory.

The additional CI gate builds `scripts/openxml/Validator.csproj` and runs
`scripts/openxml_regression.py`. It requires zero SDK errors for untouched
synthetic SAS 9.4 and Viya reports under Office 2010 and Microsoft 365, including
empty/large inventories, long paths, Unicode, repeated generation, multi-host
architecture images, template tables, headers/footers, sections and TOC fields.
No errors are suppressed. .NET is a development/CI dependency only.

Official references:

- [Microsoft: validate a Word processing document](https://learn.microsoft.com/en-us/office/open-xml/word/how-to-validate-a-word-processing-document)
- [Microsoft: OpenXmlValidator](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.validation.openxmlvalidator)
- [Microsoft SDK settings schema, pinned source](https://github.com/dotnet/Open-XML-SDK/blob/3139fdfd27414548a41555f7848d5728f6e71a42/data/schemas/schemas_openxmlformats_org_wordprocessingml_2006_main.json)

These checks establish structural evidence, not native Microsoft Word acceptance.
The untouched downloaded report must still open in licensed Microsoft Word with
no recovery warning. Until that test runs, native compatibility remains explicitly
unverified. LibreOffice, PDF conversion and python-docx are complementary checks.

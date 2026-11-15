# SAS 9.4 controlled report template

`SAS94_Installation_Report_Template.docx` is consumed by
`app.platforms.sas94.report.generate_report`. Its SHA-256 and structural contract
are in `app/platforms/sas94/assets/template-contract.json`; a different Word
resource is rejected until its contract is reviewed.

The resource preserves the supplied reference's styles, numbering, theme,
generic text, table properties and manufacturer artwork. The example's private
installation values, customer graphics, document properties and private link
targets were removed. Its 307 variable field identifiers, all 610 original body
elements and all 1,611 physical body table cells have an explicit classification.
The original 63 body tables and two header/footer tables remain in this resource.

Report generation repeats a complete family of server tables for each explicit
host and repeats the licence block for each supplied licence context. Additional
summary labels and root-path paragraphs are reused from the other original
server examples. Configuration groups become rows in the same configuration
table family. Therefore an actual report's table count depends on its topology;
it is not forced to contain four example machines. No role is inferred from a
hostname or directory name.

Unknown values are rendered as **Por confirmar**, black on yellow. Known values
and generic guidance retain their original formatting. The installation-key
field is explicitly withheld. Template defaults and generic backup prose never
serve as evidence of the installation's configuration.

Each generated report returns field provenance, stable row-specific answer
keys, completeness information and checks of formatting against the original
prototypes. Page fields and the table of contents are marked for update. A PDF
preview may be exported independently; the master DOCX must not be rewritten by
a conversion tool merely to update pagination.

The BIC LibreOffice preview exposes a limitation in the preserved reference
cover spacing: the date starts on a separate second page. No margins, styles or
blank layout paragraphs are changed to hide that renderer-dependent issue.
The paginated document therefore still needs a visual review in the recipient's
Word environment; structural formatting checks are not a pagination guarantee.

This is an experimental, evidence-driven SAS 9.4 report workflow. Successful
rendering and a PDF preview do not establish operational health or acceptance
of the installation.

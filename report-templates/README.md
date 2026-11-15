# Supported Word report templates

`viya4/SAS_Viya_Platform_Installation_Report_Template_v2.docx` is the supported Viya template. Its structural mapping belongs to `app/platforms/viya4/`. The application records the template filename/hash in each report audit and accepts an explicit `REPORT_TEMPLATE` override only within the supported structural contract.

The existing template bytes remain approved for the current workflow; directory placement alone does not establish publication clearance. Review literal environment/author values before publishing a template. Any sanitized revision must be separately preserved, mapped and validated; do not silently replace the approved original.

`sas94/SAS94_Installation_Report_Template.docx` is the neutral resource used by the experimental SAS94 generator. Its complete contract belongs to `app/platforms/sas94/assets/template-contract.json`. It retains original formatting/generic text while replacing installation-specific values and images. Repeated server/licence blocks adapt to actual evidence. Never reintroduce example installation facts as fallback data.

Filled references belong with their private case, not here. The original supplied SAS94 Word remains under `cases/sas94/instalacao-01/reference/`. Older authoring drafts are preserved diagnostics, not runtime resources. The unsupported old Viya template is retained in the external preservation archive and is not included in the runtime image.

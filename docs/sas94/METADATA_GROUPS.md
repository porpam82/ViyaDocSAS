# Metadata groups — separate repository inventory

These groups do not populate report section 6.2, which the owner clarified is for
OS groups. Their previous use in that table was corrected in v63. The Metadata
query and mapping remain available through RemainingData.metadata_groups().

Selected sources remain IdentityGroup.Name/Desc, oma.identitygroup.<role>.group
name/display.name/description, legacy oma.group fields and the owning VA
component group references. group_data.py and generated SAS/AWK selectors retain
exact names/descriptions, source provenance, duplicate handling and conflicts.
No effective permissions or creation date are inferred from those properties.

The Lloyds DOCB supplied seven repository group names. They remain in the evidence
bundle and Metadata_Groups_Separate_Inventory.json in the v63 delivery. None is
assumed to be a Linux/NSS group. Manual report.group_purposes input now applies to
the OS group section and is not mixed into this Metadata group inventory.

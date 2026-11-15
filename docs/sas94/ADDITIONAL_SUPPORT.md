# Section 11 — Additional Support and SAS Training

Preserve the complete original template text, table structure, hyperlinks,
contacts, resource list and training paragraph. The template is the source for
standard presentation text, not the client's licence or contract information.

| Element | Source / rule | Validation and limitation |
|---|---|---|
| Technical-support inclusion statement | Exact original template sentence, approved by the owner as standard text for all future reports | Always preserve the wording without yellow highlighting or a confirmation question. Map it as standard/template_standard, not an automatically verified contract fact. |
| Technical Support Site Number | SID SITEINFO SITE; corroborate with the same order's order.xml sid/@setnumid and order email technical-site block | Do not substitute the commercial contract site, template sample or a discrepant plan site. Deduplicate actual supplied licence sites across tiers; missing groups remain partial. |
| Web, email and telephone contacts | Exact reference-template table and hyperlink relationships | Standard SAS contacts, not client configuration. No live availability/current contact-policy verification is implied. |
| Additional Resources | Exact reference-template links and labels | Preserve all five entries. Do not insert installation endpoints or update standard URLs without an explicit request. |
| SAS Training | Exact original public-courses paragraph and training link | General information, not confirmation that training was purchased, scheduled or delivered. No client training claim is added. |

## Lloyds Pre-production source review — v69, 2026-11-13

The applicable technical-support site is **70224307**, for order **9D4N6S**.

- SAS94_9D4N6S_70224307_LINUX_X86-64.txt: SITEINFO SITE, source line 19.
- 9D4N6S/order.xml: /order/sids/sid/@setnumid.
- SAS order email (.msg): “Information for Tech Support Site 70224307”, decoded
  plain-body line 35; order-context match to 9D4N6S.

The supplied plan.xml contains **70224306** at
/Metadata/Group/Properties/Property[5]/@DefaultValue. Record the discrepancy;
the plan value is not the support site used in this section because the actual
SID, order XML and order email agree on 70224307. Do not carry the reference
template's 70341738/70341739 sites into this client report.

In v70 the owner clarified that this is always the default standard sentence and
requested removal of its highlight. This supersedes v69's confirmation question:
“Technical support is included with this SAS software license.” is retained without
highlighting for every report. The rule concerns document wording; it does not
manufacture a contractual observation in the collection. The dynamic licence site
continues to require its own evidence. Contacts/training remain standard content.

## Collector and generator

RemainingData.support_sites() uses LicenseData groups; remaining_sections.render
fills the standard support fragment. The existing collector reads the SID/order
sources. Collector 5.2.36 removes the interactive support-entitlement question.
The optional --support-entitlement yes|no|unknown flag remains compatible and
records an observation only; it does not control the standard report wording.
No Python dependency is introduced on the client.

The selected-source audit retains paths, hashes, precise line/XML locators and
the reason for excluding the conflicting plan site. Structural checks compare
the new document with the latest delivery outside this section and preserve all
ZIP resources. Static template text and original hyperlinks are separately
identified in the mapping; they are not fabricated client observations.

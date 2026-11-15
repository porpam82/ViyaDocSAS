# Page 10 correction — original standard text

The report owner requires all static template text to remain literal. Only
environment-specific fields may change; diagnostic narratives cannot replace
the original report prose. This correction restores the two introductions
visible beside the architecture section, without changing the diagram or
advancing into the per-server installation tables.

## Exact standard paragraphs

Section 3.5:

> The SAS software, and the required third party software, installations were performed using the SAS installation account ({{sas.installer_account}}) on the {{deployment.environment}} servers.

The original two trailing spaces are retained in the Word paragraph and in the
catalogue. The generic plural `servers` is preserved as written in the template;
it is not a physical machine count.

Section 3.5.1:

> The installation and configuration of {{sas.release}}, Rev. {{sas.revision}} was distributed among the following machines and configurations:

The original trailing space is retained. No wording, punctuation, grammatical
construction or static spacing is rewritten. Both original paragraph properties
and the three original text runs of the second paragraph are restored.

| Variable | Source | Current Lloyds values |
|---|---|---|
| Installation account | Environment's `registry.xml`: `/Registry/Key[@name="Machine"]/Key[@name="COMMON"]/Value[@name="install_user"]/@data` | `sas` in both environments |
| Environment | Existing collector/project environment answer | Pre-production / Production |
| SAS release | Existing installed-release resolver, registry/runtime evidence | SAS 9.4 TS1M9 |
| Revision | `order.xml /order/@ship_event`, matched to the installed registry's order and maintenance level | 940_26w38 |

The original template's account, customer hostnames and media revision are never
installation defaults. If a dynamic value is missing/conflicting, only that
value is replaced with yellow `To be confirmed`; the sentence remains intact.
The installer must be supported for every report host. Conflicting installation
accounts remain unresolved instead of borrowing one account for every tier.
The collecting Linux user is not evidence of who performed the installation.

## Implementation and collection

`app/platforms/sas94/assets/installation-standard.json` contains the two original
paragraphs with only the four dynamic substitutions neutralized, including
their Word run/paragraph formatting and original-template hash/locators.
`app/platforms/sas94/installation.py` supplies the shared resolver and targeted
revision. Full report generation uses the same paragraphs and field rules.
Previous free-form `deployment.distribution_summary` observations remain in the
evidence bundle but cannot override this standard text.

The current Shell collector already exports registry `install_user` as
`sas.installer_recorded`; the workstation normalizes it to
`sas.installer_account`. Environment, registry release and order ship_event are
also already collected. No new collector question or dependency is needed.
An attributed installer answer is supported if the registry is unavailable.

```sh
.venv/bin/python -m app.platforms.sas94.cli installation-introductions \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery
```

Lloyds deliveries are `preproducao-v20-page10` and `producao-v20-page10` under
`cases/sas94/LLoydsLex/reports/`. `Page_10_Installation_Mapping.json/md` gives
per-variable evidence. Earlier architecture/page mappings remain available.
Only these two paragraphs change from v19; all other body XML and ZIP members
remain byte-identical. The template and previous deliveries remain unchanged.

## Validation

43 tests passed in 17.37 seconds: installation introductions, architecture,
engagement and targeted formatting. Tests cover exact static sentences and
spaces, missing-field highlighting, conflicting/unbound installation accounts,
protection against narrative overrides, original runs, unchanged body children
and identical full/targeted generation results. These are local generation and
parsing checks, not live installation validation.

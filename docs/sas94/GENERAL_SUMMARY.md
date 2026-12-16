# Configuration Details — General Summary

On 16 December 2026 the owner approved the provisional yellow SAS Authentication
default in native Word. Improved detection remains deferred. Keep the complete
processor model, including any clock explicitly present in that text. A virtual
CPU MHz sample alone cannot establish nominal speed.

Historical correction (v27, 11 November 2026). the owner confirmed the three
previously yellow Lloyds paths. Their values are unchanged; the confirmation
is persisted as host-specific operator evidence and removes their highlighting.
This does not confirm conventional paths for other customers or assert a new
filesystem test. The existing collector checks remain unchanged.

The **SAS web authentication provider** now defaults to **SAS Authentication**,
always yellow pending visual verification. This is a report-owner default,
not an inference from `webappsrv.authentication.type`. That property's existing
SAS BI Web Services observation remains in `related_observations` in the mapping.
An explicitly confirmed provider can override the default in a future review.
No additional collector question is necessary for this editorial default.
The two historical deliveries were `preproducao-v27-general-summary` and
`producao-v27-general-summary`; 16 focused tests passed in 12.71 seconds.

The page-by-page review now covers **4.1.1 General Summary**, including the
preceding Name/Tier lines and the continuation of its existing table. It stops
before **SAS Product Bundle installation folders**. In the current Lloyds
reports this section spans physical PDF pages 15–17; the long registry product
list on earlier pages means template page numbers are not report page numbers.

Keep the original table labels, styles, widths, margins and this exact sentence:

> This section documents the general settings used in the installation of the SAS software on this machine.

Only dynamic installation values change. Report text is English; missing values
read **To be confirmed**, in black on yellow. Unverified conventional paths are
also yellow and explicitly `inferred` in the mapping. The original Word is a
formatting/prose reference and never an installation-data source. Existing
summary rows inherited from the original host layouts remain present.

## Field mapping and collector requirements

Every generated `General_Summary_Mapping.json`/`.md` contains the actual value,
status, source path, hash when available, locator/line, source host and collection
time through its source records/catalogue. Manual assertions retain attribution.

| Field | Source and rule | Collector / missing action |
|---|---|---|
| Name | Host-scoped FQDN; fall back to observed hostname. An alias is not silently replaced. | `hostname -f`, `uname -n`; preserve operator alias declarations. |
| Tier | Concise scoped role; `Single Machine Deployment` only for the sole host in an explicitly declared single-machine environment. | Existing roles and deployment questions; `auto`/`all` are not tier names. |
| Machine Name | Observed hostname, or installer hostname joined to the same report host by an explicit alias assertion. | Linux identity; same-source `install.properties` identity and scoped operator aliases. |
| Machine Manufacturer/Model | Prefer the observed Hypervisor vendor for virtual machines; otherwise DMI vendor/product. VMware identifies the virtual platform, not a chassis model. | Optional `lscpu`, or the supplied `cpu.txt`; DMI fallback with no automatic sudo. |
| Platform (O/S) | Observed Linux distribution/version. | `/etc/os-release`, fallback `/usr/lib/os-release`; supplied release captures. |
| CPU Count | Only the OS-visible core count, for example `8 cores`. Virtual guest cores are not physical hypervisor cores. | `/proc/cpuinfo` unique socket/core pairs; `lscpu` Socket(s) × Core(s) per socket. Never logical CPUs, licence limits or SAS CPUCOUNT. |
| Processor Speed | The complete **Model name**, per the owner's 11 November correction. The original label is retained; this field is not claimed as a measured frequency. | `/proc/cpuinfo` model name; optional `lscpu` or supplied `cpu.txt` Model name. |
| Memory (RAM) | MemTotal bytes converted to GiB; rounded captures remain approximate. | `/proc/meminfo`; supplied `free -h`. |
| Disk Storage Space | All filesystem rows: device, mount, size, used, available and usage percentage. Include tmpfs and non-SAS mounts; no filtering or truncation. | `df -P -T -k`, fallback `df -P -k`; all six columns of supplied `disk.txt` (`df -h`), preserving displayed precision. |
| IP Address | Actual interface/address observations or supplied IP capture. Missing addresses remain explicit. | `ip -o address show`; both Shell and legacy Python capture shapes supported. |
| Network Domain | DNS suffix of observed FQDN; not evidence of AD/domain membership. | Derive from the existing FQDN capture; IP literals are excluded. |
| SAS Technical Support Site Number | `order.xml` SID `setnumid`, joined to the host's installed registry order; matching supplied SID fallback. | Existing order and SID parsers. Never use a different order's site. |
| SAS O/S | SAS platform in supplied SID matched to installed order. Distinct from the Linux distribution. | Existing SID parser. Supplied SID does not prove active licensing. |
| SAS Order Number | Host-bound registry order. | `registry.xml` `last_order` projection. |
| SAS Order Description | `/order/description/@v` from the same order source as `/order/@number`. | Existing `order.xml` parser. |
| SAS Release | Host-bound installed release plus matching `/order/@ship_event`, with maintenance check. | Registry/runtime release and order `maint_level`; no licence-date conversion. |
| SAS HotFix directory | Prefer observed path; default `<SASHome>/InstallMisc/HotFixes`, yellow until verified. Case-sensitive Linux spelling matters. | Collector checks directory access. Presence does not prove applied hotfixes. |
| SAS web authentication provider | **SAS Authentication**, yellow / inferred until confirmed, from the report-owner rule in `assets/general-summary-standard.json`. | Existing host-bound responsefile settings remain separate supporting observations. They do not establish the global provider or validate this default. |
| SAS Root directory | Base SAS installation location from the host-bound registry, or an explicit SASROOT observation. | Existing registry/session collection. Multiple roots require instance selection. |
| SAS Executable | Prefer verified selected launcher; default `<SASHome>/SASFoundation/9.4/sas` in yellow. | Existing executable question/detection and accessibility check; batch execution is not implied. |
| SAS Configuration file | Prefer verified batch selection, then verified Foundation file; default `<SASHome>/SASFoundation/9.4/sasv9.cfg` in yellow. This is a Foundation default, not a universal active server config. | Existing question / `--sas-config`. 5.2.12 also checks `SASFoundation/9.4/sasv9.cfg` and `SASFoundation/9.4/nls/en/sasv9.cfg`; never executes their content for discovery. |

New path observations are omitted in offline mode: local staging directories
must not become customer installation evidence. Missing/inaccessible paths are
`not_found`; no directory or configuration is created on the SAS installation.
No extra prompts or Python requirement is introduced. `lscpu` is optional,
bounded and read-only; its absence does not stop other collection.

## Current Lloyds evidence

| Item | Pre-production | Production |
|---|---|---|
| Order / support site | 9D4N6S / 70224307 | 9D4N6R / 70224306 |
| Order description | LBG LEX PRE-PROD VA | LBG LEX PROD VA |
| Release / media revision | SAS 9.4 TS1M9 Rev. 940_26w38 | SAS 9.4 TS1M9 Rev. 940_26w38 |
| Machine platform | VMware, `cpu.txt` Hypervisor vendor, line 17 | VMware, `cpu.txt` Hypervisor vendor, line 17 |
| CPU Count | 8 cores | 32 cores |
| Processor Speed | Intel(R) Xeon(R) 6730P | Intel(R) Xeon(R) Gold 6248 CPU @ 2.50GHz |
| Disk rows | All 35 supplied rows | All 34 supplied rows |
| Web authentication | SAS Authentication, yellow default | SAS Authentication, yellow default; original SAS BI Web Services host setting retained in diagnostics |
| Hotfix directory, executable and Foundation config | Three existing paths confirmed by the owner in v27, unhighlighted / provided | Three existing paths confirmed by the owner in v27, unhighlighted / provided |

Current naming rule (15 November 2026): [HOST_IDENTITY.md](HOST_IDENTITY.md)
supersedes the historical Name/Machine Name presentation below. Use the machine
FQDN supported by original evidence in both fields, with aliases kept separate.

The earlier Pre-production dialogue showed a rejected executable path; typing a
conventional pathname does not prove that it was available. The owner now asks
for defaults to be shown. The three paths are therefore populated, retaining
their SASHome provenance and inferred status. Verified custom selections take
precedence; conflicting selections remain unresolved. The actual active SAS
configuration may be selected by `-config`, by a server context, or by an NLS
configuration include, so it is not asserted to always be the Foundation file.

The corrected raw-capture parser retains CPU Model name / Hypervisor vendor and
every disk row with its source line. Existing source hashes and host bindings
were reused to reparse the unchanged Lloyds captures; earlier filtered summaries
remain in the evidence bundle but no longer control the disk field. This was
offline parsing of supplied files, not new Linux execution on the customer hosts.

The original supplied files, prior reports and all 184 registry product names
per environment remain unchanged. Production `appluva860` uses the report
owner's existing hostname/alias assertion; the Name line retains the supplied
`trnvaprd.onprem.cloud.group` alias. Linux observations retain their original
source identity and are not rebound globally.

## Execution and validation

Full generation and targeted revision use
`app/platforms/sas94/general_summary.py`. The neutral original XML/prose is in
`assets/general-summary-standard.json`, tied to the controlled template hash.

```sh
.venv/bin/python -m app.platforms.sas94.cli general-summary \
  /absolute/path/collection.json \
  /absolute/path/current-report.docx \
  /absolute/path/new-delivery
```

`--answers` accepts attributed host-specific field corrections. Targeted
revision preserves all other DOCX members and all body XML outside the five
General Summary nodes per host. Word is never resaved by LibreOffice; PDF
export is a preview. Pagination may change with dynamic content or rendering.

Local tests cover cross-host/order separation, conflicts, units, hardware
source restrictions, both network formats, missing/default highlights, original
prose and formatting, unchanged surrounding XML, host mismatch rejection, and
actual `/bin/sh` runs with Python absent from PATH. These runs use synthetic SAS
paths; they do not validate a live customer SAS installation.

Run evidence and final test results are under
`diagnostics/operations/sas94-summary-v26-20261111/`. The two case deliveries
are `preproducao-v26-general-summary` and `producao-v26-general-summary`, under
`cases/sas94/LLoydsLex/reports/`. Their validation files include independent
comparison against the previous DOCX and the PDF page numbers for review.

Historical v25 validation: baseline **54 passed**; final relevant selection **103
unique tests passed** (102 in the initial run, followed by one successful rerun
after correcting an outdated interactive test's answers to existing prompts).
Both reports changed only body children 341, 342, 343, 344 and 346. Independent
checks validated 30 source references in Pre-production and 35 in Production;
there are respectively six and four unresolved fields. Both summary pages and
their table continuations were inspected visually.

The archived Production v24 PDF has 38 pages. Re-exporting its unchanged DOCX
with the current renderer yields 39 pages, as does v25; their first 14 PDF pages
have identical text. The Word content outside General Summary is byte-identical.
This renderer difference is not claimed as a change to the Word's layout design.

The portable delivery `dist/SAS94_Collector_v5.2.11.tar.gz` contains the same 12
companion files as the preceding release, with updated source and instructions.
Every member was compared byte-for-byte to its source and a SHA-256 sidecar was
written. No Python file or customer material is included.

The v26 follow-up uses collector **5.2.12**. Its test results and independent
Word/PDF/disk-row comparison are in
`diagnostics/operations/sas94-summary-v26-20261111/` and each delivery's
`General_Summary_Validation.json`. Only the same summary elements are eligible
for modification; the expanded disk list accounts for the additional page.

V26 validation: **66 passed in 31.87 seconds**. Only the General Summary table
(body child 346) differs from each v25 DOCX; all other body XML and ZIP members
are byte-identical. All 35/34 rows and six disk columns were checked against
their original source and rendered PDF. Both three-page summary previews were
visually checked. The three defaults are yellow and inferred; the evidenced
CPU, VMware and disk fields are not highlighted. No real SAS execution occurred.

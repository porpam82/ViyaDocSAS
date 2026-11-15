# 6.1 — User IDs assigned to SAS Products

Retain the original introduction and SAS Usage / User_ID columns. Use configured
account-purpose properties and preserve user IDs literally, including case and
@saspw. Do not substitute public Person names, OS logins or the collector operator
for a documented product account. Passwords and raw Metadata Notes are excluded.

## Sources and rules

| Component class | Selected Metadata property | SAS Usage |
|---|---|---|
| Role property | oma.person.installer.login.userid | Installation UserID |
| Role property | oma.person.admin.login.userid | SAS Administrator |
| Role property | oma.person.demo.login.userid | SAS Demo User |
| Role property | oma.person.trustusr.login.userid / oma.person.trusteduser.login.userid | SAS Trusted User |
| Role property | oma.person.gensrvusr.login.userid | SAS General Servers |
| Role property | oma.person.webanon.login.userid | SAS Anonymous Web User |
| sasinfrastructuredata | iomsrv.webinfdsvrc.userid | SAS Web Infrastructure Platform Database Administrator |
| webappsrv | webappsrv.dbms.admin.userid | SAS Web Infrastructure Platform Database Administrator |
| webinfpltfm | dbms.biservmid.admin.userid | SAS Web Infrastructure Platform Database Administrator |
| webappsrv | webappsrv.dbms.userid | SAS Web Infrastructure Platform Database User |
| webinfpltfm | dbms.biservmid.userid | SAS Web Infrastructure Platform Database User |
| flexthemes | webapp.flexthemes.db.userid | SAS Flex Application Themes Database User |
| searchsas | searchsas.login.userid | SAS Search Service User |
| bisrvmid | webapp.bisrvmid.dbms.userid | SAS Visual Analytics Services Database User |
| bidbldmid | bidbldmid.dbms.userid | SAS Visual Data Builder Database User |
| vfabrchyperc | vfabrchyperc.server.admin.userid | SAS Environment Manager Administrator |
| hyperagntc | hyperagntc.admin.userid | SAS Environment Manager Administrator |
| vfabrchyperc | vfabrchyperc.server.database.user | SAS Environment Manager Database User |
| vfabrchyperc | vfabrchyperc.server.database.userid | SAS Environment Manager Database User |
| vfabrchyperc | vfabrchyperc.dbms.admin.userid | SAS Environment Manager Database Administrator |
| evmkitevp | evmkitevp.db.userid | SAS Environment Manager Enablement Kit Database User |
| vfabrcersvrc | vfabrcersvrc.response.user | SAS Web Server Configuration User |
| 620963ee-32bf-4128-bf5f-4b0df8ff90eb | iomsrv.workspacpool.gensrvusr.login.userid | SAS General Servers |
| 15931e31-667f-11d5-8804-00c04f35ac8c | iomsrv.storprocsrv.gensrvusr.login.userid | SAS General Servers |
| 440196d4-90f0-11d0-9f41-00a024bb830c | iomsrv.workspacesrv.gensrvusr.login.userid | SAS General Servers |

Only sourced rows are included. The labels above do not establish that an account
exists in every installation. The generic class-owned forms <class>.dbms.userid,
<class>.db.userid, <class>.dbms.admin.userid and <class>.login.userid (also with a
webapp. prefix) use the configured component name and corresponding account
purpose. Unrelated class fields, contact emails and secret keys are excluded.
Unknown person purposes and conflicting values remain unresolved for review.

Identical purpose/user rows merge while retaining every source. Different uses
of the same ID remain separate. Short administrator names are aliases only when
the matching full-name property on the same object supports the relationship:
- vfabrchyperc.server.short.admin.userid -> vfabrchyperc.server.admin.userid
- hyperagntc.short.admin.userid -> hyperagntc.admin.userid

Preserve object/TextStore IDs, XML locator, internal property line, file hash and
original value. Configured accounts do not prove current permissions, successful
authentication or the effective process owner. vfabrcersvrc.response.user is the
Web Server configuration account, not an assertion about a child process user.

## Reusable implementation and collection

account_rules.py is the shared catalogue. report_metadata.py projects the allowed
properties and identity_data.py maps purposes and aliases for RemainingData.
Collector 5.2.31 generates selected account queries for SoftwareComponent,
ServerComponent, LogicalServer and ServiceComponent Notes. LogicalServer account
records now pass the portable AWK parser. This fixes a previous collection gap.
Raw Notes and password fields are never exported. No new mandatory prompt.

Maintainers regenerate the SAS/AWK selectors with
`.venv/bin/python -m scripts.sync_sas94_account_rules` and verify their parity in
tests/test_sas94_account_rules.py. This is workstation tooling; the distributed
collector is POSIX Shell plus SAS/AWK and contains no Python dependency.
Unusual identifiers unsupported by the existing portable value filters may still
require reviewed evidence; the real SAS query remains to be tested on a server.

## Lloyds Pre-production correction v60

The v59 review verified four values, but its coverage assessment was incomplete.
DocB_SoftwareComponents_05NOV2026.xml and DocB_ServerComponents_05NOV2026.xml supply
16 purpose/account rows representing 14 distinct IDs. Additional IDs are sassrv,
dbmsowner, SharedServices, tdadm, sassearch@saspw, vatadm, vdbadm, sasevs@saspw,
EVManager and sasevdb. The four existing rows are retained. The short sasevs
name is preserved as an alias. The installer sas is also corroborated by
install.properties os.localhost.userid (line 140).

Anonymous login is recorded disabled; no web-anonymous ID is supplied. No default
saswebanon is inserted. odbc.ini line 308 contains Username=corporateread in
SQLServerTESTIAN_PPRD; its SAS product purpose is not established, so it remains
visible in Additional_Account_Observations.json rather than an invented product
row. This is not a full census of Metadata Person/Login, OS or database users.

Delivery and exact evidence:
cases/sas94/LLoydsLex/reports/preproducao-v60-product-accounts/.
Only section 6.1 is corrected; 6.2 remains pending. Actual DOCB extraction and
simulated portable parsing are development tests, not a live SAS login test.

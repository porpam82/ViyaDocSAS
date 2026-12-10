# Existing Cloudflare / Coolify network readiness

2026-12-10. Focused source and existing-evidence review; no network configuration
was changed, no large upload was attempted, and this workstream did not repeat
the coordinator's public HTTP requests. This is not a production-authentication
pass: the new release is not yet running on the public domain.

## Verified versus pending

| Item | Evidence / state |
|---|---|
| Public `https://viyadocsas.porpamtech.com/health` | Coordinator received 200 and `status: ok`, `Cache-Control: no-store`, Cloudflare `DYNAMIC`. |
| Public TLS | Certificate validation passed for the requested hostname; TLS 1.3. The certificate includes the domain's wildcard and expires 2027-02-09. This proves browser-to-edge encryption only. |
| Existing HTTP redirect | HTTP health redirected once to the same hostname over HTTPS, then 200. No loop observed on that path. |
| New login page | `/login` currently returns 404. Do not describe the new authentication as deployed. |
| Coolify access | Public health responds; applications API returned 401 without credentials. Current application settings have not been read through the authenticated API. |
| Origin/Tunnel/Cloudflare plan | Not verified: the public headers/DNS addresses cannot reveal origin TLS mode, Tunnel routing, effective request-size limit or proxy trust. |

Source evidence: `diagnostics/release/public-connectivity-before.json` and
`network-before.json`. Preserve the existing **HTTP domain inside Coolify** and
external HTTPS. Nothing here requests switching that domain to HTTPS, changing
global `porpamtech.com` TLS settings or creating a second application.

## Operator checks in the existing dashboards

Read and record these values before changing anything; do not include secrets in
screenshots or shared logs.

1. Cloudflare dashboard → the existing account → **porpamtech.com → DNS →
   Records**: inspect the `viyadocsas` record, record type, target and proxy state.
   Keep the working record. A proxied public address alone does not establish
   whether its actual origin is a Tunnel or a directly reachable server.
2. **SSL/TLS → Overview**: record the current encryption mode. **SSL/TLS → Edge
   Certificates** and any existing redirect rule establish the current HTTPS
   redirection. Do not change the zone-wide mode: other sites may depend on it.
3. If the existing DNS/server configuration uses Cloudflare Tunnel, inspect that
   existing tunnel in **Cloudflare One → Networks → Connectors → Cloudflare
   Tunnels** (some dashboard versions label this **Networks → Tunnels**). Inspect
   its published application/public-hostname route and connector placement.
   Do not enable a new Tunnel, Zero Trust policy or paid service for this release.
   Never print a `cloudflared` command/environment containing its tunnel token.
4. **porpamtech.com → Network → Maximum Upload Size**: record the effective
   configured allowance and units. A subscription's headline maximum can be
   lowered by this setting. Also inspect the existing proxy's request/body limits.
5. **Caching → Cache Rules**, plus any legacy **Rules → Page Rules**, must not
   force caching of authenticated HTML, JSON, originals or reports. Record any
   rule that overrides origin cache headers. Do not assume `DYNAMIC` on health
   proves every protected path is safe.
6. Coolify → existing application **viyadocsas**: retain its working HTTP domain,
   Docker Compose service and internal port 8000. The application image already
   listens on `0.0.0.0:8000`; no public host-port publication is necessary.

An encrypted Tunnel terminating on this server, followed by HTTP over loopback
or a suitably controlled private Docker network, is different from unencrypted
traffic crossing a public origin network. The former can preserve the working
HTTP-in-Coolify design. If inspection proves that passwords/customer collections
cross an untrusted/public network in plaintext, that is a deployment security
blocker requiring a narrowly scoped approved remedy. Do not infer either case
from the public certificate and do not prescribe a global TLS change blindly.

## Trusted headers and secure cookies

The actual request chain must preserve the public Host and HTTPS scheme into
Uvicorn. `form_data()` compares the submitted Origin's **scheme and authority**
to the effective request URL before checking CSRF. A Secure cookie by itself
does not prove that Uvicorn sees HTTPS, so a healthy `/health` alone cannot close
this gate.

The old Compose default for `FORWARDED_ALLOW_IPS` was `*`; the new default is
`127.0.0.1`. A separate Coolify proxy container is normally not loopback. Do not
silently accept the new default or erase an explicit working value. Inspect the
actual network and proxy header handling, then configure the approved peers.

In the existing **Coolify → Servers → selected server → Terminal**, list only
safe metadata and select the actual application/proxy/connector containers:

```sh
docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Ports}}'
read -r -p 'Existing application container ID: ' VD_APP
read -r -p 'Existing reverse-proxy container ID: ' VD_PROXY
docker inspect --format '{{json .NetworkSettings.Networks}}' "$VD_APP" "$VD_PROXY"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$VD_APP"
```

These are read-only metadata commands, not proof of forwarded-header contents.
Privately inspect the existing proxy configuration for its trusted incoming
forwarded-header peers and routing behavior. Record the actual immediate peer
that reaches Uvicorn and the trusted chain from the edge/Tunnel. Public Cloudflare
DNS addresses are not automatically the peers to place in `FORWARDED_ALLOW_IPS`.
Trust exact proxy IPs or a verified restricted proxy subnet; `*` is acceptable
only if every possible peer is a trusted proxy. Avoid trusting a whole shared
application network merely because all containers run on one server.

The app relies on Uvicorn's effective client address for client throttling and
does not independently trust `CF-Connecting-IP`. The proxy must constrain direct
origin access and sanitize forwarded headers from untrusted clients. Preserve
existing working routing; investigate a demonstrated incompatibility before
proposing configuration changes. Recheck trust if the proxy's network/IP changes.

Production runtime constants are:

```dotenv
COOKIE_SECURE=true
MAX_EXPANDED_MB=2048
```

Set `FORWARDED_ALLOW_IPS` only to the inspected/approved value. Preserve existing
`SERVICE_URL_VIYA_REPORTS` and `SERVICE_FQDN_VIYA_REPORTS` routing values; the app
and repository Compose do not read them. There is no global `SESSION_SECRET`.
The complete variable table is in [production-data-auth.md](production-data-auth.md).

## Upload limit compatibility

`MAX_UPLOAD_MB` is implemented in **MiB**, despite the UI's short `MB` label.
It limits the aggregate primary collection files per request, not each server.
The body middleware admits at most `(MAX_UPLOAD_MB + 55) × 1,048,576` bytes,
including supplements and multipart/form data. Thus the default 250 admits a
305 MiB body; it must not be described as compatible with an unverified edge.

Let `B` be the smallest verified body limit across Cloudflare and the existing
proxy. Choose primary limit `M` such that `(M + 55) × 1,048,576 <= B`, retaining
practical margin. For a **confirmed 100,000,000-byte** edge/body limit and no
smaller proxy limit, this conservative configuration fits:

```dotenv
MAX_UPLOAD_MB=40
```

Its whole-body cap is 95 MiB / 99,614,720 bytes. This is conditional, not an
observation about this account or a setting already changed. `MAX_UPLOAD_MB=90`
would not protect a combined primary-plus-supplement request at that edge limit.
Keep `MAX_EXPANDED_MB` and the archive-security controls. Existing supplements
and additional collections can be submitted in separate revisions; no chunked
upload, object storage or new infrastructure is proposed. If the actual edge is
smaller than the app's fixed allowance, raise that concrete incompatibility for
resolution rather than claiming this example guarantees compatibility.

The UI's primary-upload text derives from `MAX_UPLOAD_MB`, so a correct runtime
value updates the advertised primary limit without a frontend change. Do not
perform a large production upload to discover the provider's setting.

## Safe post-deployment network/authentication checks

Run only after the new image, real volume, backup/migration and approved ownership
steps have been completed. No successful login, password change, original upload
or report generation is needed for these checks.

- Confirm public `/health` is 200 with the minimal readiness JSON and no-store.
  Confirm HTTP redirects to the same hostname over HTTPS without a loop, and
  redirects do not expose an internal host or downgrade to HTTP.
- GET `/login`: 200 and the login form. Inspect **attributes only** of the
  `viyadocsas_login_csrf` cookie: Secure, HttpOnly, SameSite=Lax, Path=/ and no
  unintended parent Domain. Do not print/store cookie values or CSRF fields.
- Anonymous GET `/installations`, `/reports`, `/collectors`, `/help`, `/settings`
  and a protected report URL must redirect to `/login` (303). Requests with
  `Accept: application/json`, `/api/…` or a status URL must return 401. Use actual
  existing report IDs privately when available; never download a body after an
  unexpected 200, and investigate before reopening access.
- Verify no-store on login, protected redirects and JSON errors and that proxy
  caching does not report a HIT. Successful protected content cache checks and
  actual login/logout cookie behavior remain covered by the isolated evidence
  until the user's first production login; do not claim those were executed
  publicly without authenticating.
- Read-only DB inspection should show initial `sas`, `must_change_password=1`
  and no sessions created by release validation. Do not export password/session
  hashes. The user's first login and mandatory password change remain theirs.

After deployment, the following **credential-free** scheme/Origin probe can
distinguish proxy misconfiguration without invoking `auth.login()`. It supplies
an intentionally invalid CSRF value and no username, password or cookie. The
verified source rejects in `form_data()` before any login reservation, session,
password or audit mutation. This procedure is prepared, **not executed here**:

```sh
python3 - <<'PY'
import json, urllib.error, urllib.request
origin = 'https://viyadocsas.porpamtech.com'
request = urllib.request.Request(origin + '/login', data=b'csrf=release-invalid',
    headers={'Origin': origin, 'Accept': 'application/json',
             'Content-Type': 'application/x-www-form-urlencoded'}, method='POST')
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    response = opener.open(request, timeout=15)
except urllib.error.HTTPError as error:
    response = error
body = response.read(4096)
try:
    detail = json.loads(body).get('detail', '')
except (ValueError, AttributeError):
    detail = ''
if response.status == 403 and detail == 'A sessão mudou. Atualize a página e tente novamente.':
    print('PASS: public HTTPS Origin accepted; invalid CSRF rejected before login.')
elif response.status == 403 and detail == 'A origem do pedido não é válida.':
    raise SystemExit('BLOCKED: public Origin does not match effective scheme/Host; inspect proxy trust.')
else:
    raise SystemExit('INCONCLUSIVE: unexpected response; inspect deployment/WAF without submitting credentials.')
PY
```

This probe establishes that the application's own-origin comparison accepts the
public HTTPS origin. It does not independently prove the entire client-IP chain,
origin encryption, successful authentication or all cache rules. A provider/WAF
403 must not be mistaken for the application's expected rejection.

**Network readiness remains conditional** on actual proxy/Tunnel/upload settings
and these new-release checks. No verified reason has been found to change the
working Coolify HTTP domain or the global Cloudflare TLS configuration.

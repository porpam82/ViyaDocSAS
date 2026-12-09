# Deployment

The existing runtime is a single FastAPI process with one worker thread that owns a persistent SQLite queue. Use one Uvicorn worker and one replica. A package/directory split does not make the queue safe for extra processes.

## Docker / Compose

The root Dockerfile installs `requirements/runtime.lock`, copies application resources and the controlled Viya/SAS94 Word templates, runs as UID/GID 10001, exposes port 8000 and checks `/health`. The build context uses an allowlist: private cases, application state, diagnostics, historical archives, tests, remote collectors, maintainer utilities, environment secrets and Git metadata are not admitted.

```bash
docker compose up --build -d
```

Compose retains the `viya-reports` service and `viya-reports-data` named volume. `/data` is the container mount and `DATA_DIR` value. Retain that persistent volume across rebuilds. The local default directory name is independent of this container contract.

The service uses `expose: ["8000"]` without publishing a host port. Uvicorn
listens on `0.0.0.0:8000` inside the container, so Coolify's reverse proxy can
reach it over the Docker network. `expose` is not a firewall: other peers on that
network may also reach the application. Local development without a proxy can
still use the Python command in the README, which binds to loopback.

## Coolify and Cloudflare

1. In Coolify, connect `porpam82/ViyaDocSAS`, branch `main`, and select the Docker
   Compose build pack using `/compose.yaml`. The build context is the repository
   root. This deployment does not use `npx wrangler deploy` or Cloudflare Workers
   Builds. Disable the previous Workers Builds integration for this repository
   if it is still configured to run that command on each push.
2. Assign the HTTPS domain to the `viya-reports` service and route the Coolify
   proxy to container port `8000`. Keep one service instance and the existing
   single Uvicorn worker. Use `/health` for the health check.
3. Preserve the volume already mounted at `/data`. Keep the same Compose
   project/resource identity when redeploying: the physical volume name normally
   includes the project prefix. If moving an existing installation into a new
   Coolify resource, attach its existing volume explicitly instead of accepting
   a new empty volume. Do not remove the volume during redeployment.
4. Keep `COOKIE_SECURE=true` in Coolify. Existing environment values override the
   new Compose default, so update an older `false` value explicitly. Workspace
   cookies retain `HttpOnly` and `SameSite=Strict`; CSRF and same-origin checks
   remain enabled.
5. Configure `FORWARDED_ALLOW_IPS` as described below. Update an older
   `127.0.0.1` value when the Coolify proxy connects from another container.
6. Point the Cloudflare DNS record at the Coolify server. With Cloudflare proxying
   enabled, use **Full (strict)** TLS and a valid origin certificate on Coolify.
   Keep HTTPS enabled at the origin; do not use Flexible TLS for this setup.
   Bypass CDN caching for this application, including uploads, forms, status
   requests and downloads. Responses already send `Cache-Control: no-store`.

### Trusted proxy headers

The container starts Uvicorn with `--proxy-headers`. It reads
`FORWARDED_ALLOW_IPS` from the environment and uses `X-Forwarded-Proto` to recover
the browser's HTTPS scheme and `X-Forwarded-For` for the client address. The
proxy must preserve the public `Host` header. Correct scheme and host propagation
also allow the application's existing same-origin form checks to work.

Compose defaults to `FORWARDED_ALLOW_IPS=*` for the Coolify deployment. This
trusts **every peer that can reach Uvicorn**, and is appropriate only when access
to the backend network is restricted to trusted proxies/services. Do not publish
the backend port to the Internet. On a shared network, override this value with
the actual Coolify proxy IPs or CIDRs, separated by commas. The relevant peer is
the proxy directly connected to Uvicorn; Cloudflare's edge addresses alone do not
identify that Docker peer. Configure the proxy itself to reject untrusted
forwarded headers from external clients.

### Health and data verification

`/health` is available over internal HTTP without authentication or a browser
cookie. It returns `{"status":"ok"}` when the report worker is alive, or
`{"status":"starting"}` otherwise. The Docker health check requires both a
successful HTTP response and the `ok` value. Secure browser cookies do not
prevent this internal check.

After deployment, verify `/health` through the HTTPS domain, upload a test
collection, download its report, redeploy with the same volume, and confirm
that the same browser can still access its installation and version history.
The browser workspace cookie is required for access to its records; an empty
history in a new browser does not prove the volume is empty.

Cloudflare's request-body limit depends on the account plan. The proxy must
support the complete multipart request, which can exceed the collection size
when attachments are included. The application defaults remain 250 MiB per
collection and 2048 MiB expanded. If the edge/proxy limit is lower, choose a
supported upload limit or a suitable Cloudflare plan; changing the application
limit alone cannot raise the edge limit.

## Other runtime use

SAS94 is available through `python -m app.cli sas94` in the same image. Mount input packages read-only and a separate writable output directory owned by UID 10001 when invoking the CLI. Do not bake private sources into the image. The standalone collector runs on each SAS host outside this container; the web interface continues to serve its existing Viya workflow.

For another deployment platform, provide a writable persistent `/data` volume owned by UID/GID 10001, one replica, port 8000 and `/health`. Set `COOKIE_SECURE=true` behind HTTPS. Set `FORWARDED_ALLOW_IPS` to the actual trusted proxy addresses; use `*` only if the application port is reachable exclusively through that proxy. Check the proxy's upload limit against the application's configured limit.

Configuration comes from environment variables. An external `REPORT_TEMPLATE` must exist inside the container or an explicit mounted path and satisfy the supported Viya template structure. Never mount writable runtime state over application code/resources.

## Access and retention

Corporate authentication remains outside the current implementation. Browser cookies identify isolated workspaces; this is not a substitute for deployment access control. Original uploads are intentionally preserved and may contain private material. Recognized secrets are removed from generated report text, while the original HTML attachment retains its exact bytes by design.

The application retains installations for six months after the latest update, preserving version history during that window. Its cleanup owns only the configured state directory. Backups must protect the complete database and installation files, and preserve consistency with SQLite WAL mode. Logs normally go to stdout/stderr and the platform's log collector.

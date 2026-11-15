# Deployment

The existing runtime is a single FastAPI process with one worker thread that owns a persistent SQLite queue. Use one Uvicorn worker and one replica. A package/directory split does not make the queue safe for extra processes.

## Docker / Compose

The root Dockerfile installs `requirements/runtime.lock`, copies application resources and the controlled Viya/SAS94 Word templates, runs as UID/GID 10001, exposes port 8000 and checks `/health`. The build context uses an allowlist: private cases, application state, diagnostics, historical archives, tests, remote collectors, maintainer utilities, environment secrets and Git metadata are not admitted.

```bash
docker compose up --build -d
```

Compose retains the `viya-reports` service and `viya-reports-data` named volume. `/data` is the container mount and `DATA_DIR` value. Retain that persistent volume across rebuilds. The local default directory name is independent of this container contract.

SAS94 is available through `python -m app.cli sas94` in the same image. Mount input packages read-only and a separate writable output directory owned by UID 10001 when invoking the CLI. Do not bake private sources into the image. The standalone collector runs on each SAS host outside this container; the web interface continues to serve its existing Viya workflow.

For another deployment platform, provide a writable persistent `/data` volume owned by UID/GID 10001, one replica, port 8000 and `/health`. Set `COOKIE_SECURE=true` behind HTTPS. Set `FORWARDED_ALLOW_IPS` to the actual trusted proxy addresses; use `*` only if the application port is reachable exclusively through that proxy. Check the proxy's upload limit against the application's configured limit.

Configuration comes from environment variables. An external `REPORT_TEMPLATE` must exist inside the container or an explicit mounted path and satisfy the supported Viya template structure. Never mount writable runtime state over application code/resources.

## Access and retention

Corporate authentication remains outside the current implementation. Browser cookies identify isolated workspaces; this is not a substitute for deployment access control. Original uploads are intentionally preserved and may contain private material. Recognized secrets are removed from generated report text, while the original HTML attachment retains its exact bytes by design.

The application retains installations for six months after the latest update, preserving version history during that window. Its cleanup owns only the configured state directory. Backups must protect the complete database and installation files, and preserve consistency with SQLite WAL mode. Logs normally go to stdout/stderr and the platform's log collector.

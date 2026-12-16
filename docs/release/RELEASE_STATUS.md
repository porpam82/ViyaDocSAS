# Production release · SAS94 Collector v5.2.65

The [handover](../../HANDOVER.md) records owner acceptance, validation and
remaining limits for implementation `4543f592e06791a9817dfdebf7f29693a60ebc45`.
Release CI 49908520606 and main CI 49920187808 passed. Coolify deployed
that revision automatically on 16 December 2026 UTC. Production health
and login responded successfully. The protected Collector archive and
checksum require authentication. The verified 23-file release package is
`SAS94_Collector_v5.2.65.tar.gz` with SHA-256
`34e52a5a884fea40c281831db5bb251723279a8ce69886960e7e45ed051814d1`.

## Historical deployment notes

The original 10 December observations below describe that earlier rollout.

# Production release execution — 2026-12-10

This release follows the user's explicit authorization to prepare a local commit
and deploy through the existing GitHub/Coolify application **after** all stated
production prerequisites are satisfied. It supersedes the earlier acceptance
turn's no-commit restriction, not the backup/ownership/migration safeguards.
No new design or functionality is being proposed.

## Current verified state

- Development repository: `/mnt/Lab/ViyaDocSAS`, branch
  `implementation/enterprise-web-20261210`; starting HEAD
  `340c6c5368208d4a51391511fc5f9f7e2a840326`.
- GitHub connector authenticated to the repository owner; remote `main` matches
  that starting HEAD. Native local Git HTTPS credentials are unavailable.
- The synthetic acceptance containers and dedicated local Docker daemon are
  stopped. Data, volumes, images, Word examples, screenshots and evidence remain.
  The old question about how to access localhost is withdrawn as superseded.
- Existing production `/health`: HTTP200, `status: ok`, `no-store`, Cloudflare
  `DYNAMIC`. `/login` is404: the new authenticated release is not deployed.
- Public TLS certificate verifies, TLS1.3; HTTP health redirects once to HTTPS,
  which returns200. No redirect loop observed on this read-only path.
- Coolify public health responds; applications API returns401 without credentials.
  No Coolify/Cloudflare API token or existing outgoing SSH configuration is
  available in this environment. The user has been asked for existing SSH access
  details or to execute the supplied commands in the remote Coolify server terminal.

These public checks do not establish the origin TLS mode, tunnel configuration,
proxy header trust, upload allowance, private Coolify settings or storage identity.
The existing HTTP domain configuration inside Coolify and global Cloudflare TLS
settings have not been changed.

## Final regression / publication gates

The complete relevant final-source regression finished: **1,669 passed, 18
PowerShell-dependent skips and one retained historical SAS94 operational-log
inventory failure**, including the separately executed successful browser E2E.
Nine private invocations remain unexecuted. The main invocation's ten
deselections include that separately executed browser case; do not count it as
unexecuted. The seven acceptance-correction cases are included, with no new
failure identified. Exact commands, XML and scope are recorded in `qa-results.md`.
PowerShell was not installed and the historical test was not weakened.

The source/index secret scan and publication inventory are in `git-readiness.md`.
The final local commit and allowlisted maintenance archive identities are recorded
outside Git in `diagnostics/release/local-release.json` and `source-bundle.json`.
This avoids claiming a commit's own SHA inside its content. The archive is built
from committed runtime/operator paths and verified against the corrected-image
manifest; it contains no acceptance database, collections or private case files.
It can be transferred securely and built on the existing remote Docker server
before any update of `main`; no running local Docker preview is required.

Before any push capable of deploying `main`, obtain and record:

1. Final source/scan/commit and independent release assessment (local evidence).
2. Actual production container/image/Compose configuration and persistent mount.
3. SQLite schema, installation/workspace/version/file inventory and permissions.
4. Exact reviewed ownership mapping (or explicitly verified empty inventory).
5. Protected authentication/proxy/upload environment settings.
6. Approved maintenance window; every old writer stopped for the consistent backup.
7. Validated production SQLite plus corresponding full file backup, isolated
   restore rehearsal, migration/association and post-migration comparisons.
8. Previous image/configuration and matching DB/file rollback procedure.

No production database, ownership, environment, proxy or DNS setting has been
modified. No source has yet been pushed, and no deployment is claimed.
The local synthetic backup/restore evidence does not replace the real backup.

## Specific operator handoff

The missing access is the existing remote server's SSH host/user and an available
authorized key, or operator execution through **Coolify → Servers → existing
server → Terminal**. Do not paste passwords, tokens or private keys into chat.
The read-only starting command is:

```sh
docker ps -a --filter label=com.docker.compose.service=viya-reports --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

Then transfer the reviewed `scripts/release/inspect_remote.py` from this release
and follow [the explicit inventory commands](production-data-auth.md#remote-read-only-inventory--first-operator-step).
Select the actual existing application container; do not guess a volume name.
The full [runtime variable table and Coolify steps](production-data-auth.md#exact-environment-variables)
and [backup/restore commands](backup-recovery-review.md#concrete-commands-for-the-approved-maintenance-window)
are ready. Actual ownership mapping and the maintenance window are presented for
the user's specific confirmation after inventory, before production writes.

## Existing evidence and bounded risks

Use `../acceptance/PREPRODUCTION_ACCEPTANCE.md` and its linked artifacts for the
corrected image, the three acceptance fixes, cross-platform reports, source hashes,
196-file backup/restore, restart and independent review. Do not rerun manual audits
or regenerate mockups. The nine private cases leave real-input parser/inventory
and sanitization coverage unverified. The historical SAS94 log discrepancy and
PowerShell skips retain their agreed non-blocking classification unless the new
regression reveals a mandatory-workflow impact. SAS94 cover/TOC presentation and
Microsoft Word field refresh remain document-review limitations; automated axe
results are not complete WCAG certification.

## Actual specialist execution

The coordinator used the maximum available four concurrent execution slots,
rotating nine actual specialist agents across the following workstreams:

| Agent | Contribution |
|---|---|
| `release_git` | Repository/remote synchronization, reviewed index, ignore rules and local Gitleaks scan. |
| `release_security_storage` | Actual authentication/environment contract and initial remote inventory/operator procedure. |
| `release_sqlite_migration` | Independent migration/ownership review; inspector recovery/retention-state correction. |
| `release_coolify_docker` | Existing Compose/Docker compatibility and concrete Coolify interface settings. |
| `release_cloudflare_networking` | HTTPS/proxy/CSRF/upload constraints and anonymous post-deployment checks. |
| `release_sas_platforms` | Both-platform staged runtime completeness and existing Word/diagram evidence. |
| `release_qa` | Complete relevant final-source regression plus actual browser E2E. |
| `release_backup_recovery` | Independent quiesced backup, isolated restore, permission and rollback procedure. |
| `release_independent_review` | Independent integration assessment of source evidence and production gates. |

No agent was represented as having inspected production storage or configuration
without access. Detailed results remain in their corresponding documents here.

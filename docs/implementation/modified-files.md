# Modified component inventory

Local changes relative to baseline `340c6c5368208d4a51391511fc5f9f7e2a840326`.
Branch `implementation/enterprise-web-20261210`. No commit, merge, push or
deployment was performed. Diagnostics remain in `diagnostics/implementation/`.
Word template binaries and Collector source files are unchanged.

## Backend, security and platform engines

| Status | File |
|---|---|
| Modified | `app/cli.py` |
| Modified | `app/config.py` |
| Modified | `app/db.py` |
| Modified | `app/jobs.py` |
| Modified | `app/platforms/sas94/architecture.py` |
| Modified | `app/platforms/sas94/deployment.py` |
| Modified | `app/platforms/sas94/document_history.py` |
| Modified | `app/platforms/sas94/general_summary.py` |
| Modified | `app/platforms/sas94/host_identity.py` |
| Modified | `app/platforms/sas94/installation_distribution.py` |
| Modified | `app/platforms/sas94/key_configuration.py` |
| Modified | `app/platforms/sas94/log_locations.py` |
| Modified | `app/platforms/sas94/physical_diagram.py` |
| Modified | `app/platforms/sas94/product_repositories.py` |
| Modified | `app/platforms/sas94/remaining_sections.py` |
| Modified | `app/platforms/sas94/report.py` |
| Modified | `app/platforms/sas94/software_order.py` |
| Modified | `app/platforms/viya4/collector.py` |
| Modified | `app/platforms/viya4/deployment.py` |
| Modified | `app/platforms/viya4/report.py` |
| Modified | `app/platforms/viya4/resolution.py` |
| Modified | `app/platforms/viya4/source_facts.py` |
| Modified | `app/platforms/viya4/validation.py` |
| Modified | `app/questionnaire.py` |
| Modified | `app/redaction.py` |
| Modified | `app/web/application.py` |
| Modified | `app/web/routes.py` |
| Modified | `app/web/security.py` |
| Modified | `app/workflows.py` |
| New | `app/auth.py` |
| New | `app/collector_download.py` |
| New | `app/documents/confidentiality.py` |
| New | `app/job_runner.py` |
| New | `app/migrations.py` |
| New | `app/platform_service.py` |
| New | `app/platforms/sas94/web_editing.py` |
| New | `app/platforms/viya4/web_sources.py` |
| New | `app/web/auth_routes.py` |

## Frontend

| Status | File |
|---|---|
| Modified | `app/web/static/app.js` |
| Modified | `app/web/static/style.css` |
| Modified | `app/web/templates/base.html` |
| Modified | `app/web/templates/detail.html` |
| Modified | `app/web/templates/error.html` |
| Modified | `app/web/templates/index.html` |
| New | `app/web/field_labels.py` |
| New | `app/web/static/icons.svg` |
| New | `app/web/static/theme.js` |
| New | `app/web/templates/collectors.html` |
| New | `app/web/templates/help.html` |
| New | `app/web/templates/login.html` |
| New | `app/web/templates/macros.html` |
| New | `app/web/templates/new.html` |
| New | `app/web/templates/password.html` |
| New | `app/web/templates/reports.html` |
| New | `app/web/templates/settings.html` |

## Tests and validation

| Status | File |
|---|---|
| Modified | `tests/conftest.py` |
| Modified | `tests/e2e/test_browser.py` |
| Modified | `tests/support.py` |
| Modified | `tests/test_app.py` |
| Modified | `tests/test_coolify_proxy.py` |
| Modified | `tests/test_deployment.py` |
| Modified | `tests/test_embedded_html.py` |
| Modified | `tests/test_sas94_architecture.py` |
| Modified | `tests/test_sas94_physical_diagram.py` |
| Modified | `tests/test_sas94_software_order.py` |
| New | `scripts/validate_local_release.py` |
| New | `tests/test_admission_audit_independent.py` |
| New | `tests/test_auth.py` |
| New | `tests/test_auth_concurrency.py` |
| New | `tests/test_confidentiality_policy.py` |
| New | `tests/test_f3_independent.py` |
| New | `tests/test_field_labels.py` |
| New | `tests/test_final_cross_platform_review.py` |
| New | `tests/test_final_software_order_review.py` |
| New | `tests/test_frontend.py` |
| New | `tests/test_independent_output_queue.py` |
| New | `tests/test_migrations.py` |
| New | `tests/test_retention_preservation.py` |
| New | `tests/test_review_json.py` |
| New | `tests/test_sas94_multihost_word.py` |
| New | `tests/test_viya_web_sources.py` |
| New | `tests/test_web_platforms.py` |
| New | `tests/test_web_rows.py` |

## Deployment and dependencies

| Status | File |
|---|---|
| Modified | `.dockerignore` |
| Modified | `.env.example` |
| Modified | `Dockerfile` |
| Modified | `compose.yaml` |
| Modified | `requirements/runtime.lock` |
| Modified | `requirements/runtime.txt` |

## Documentation

| Status | File |
|---|---|
| Modified | `docs/sas94/HOST_IDENTITY.md` |
| New | `docs/IMPLEMENTATION_PROGRESS.md` |
| New | `docs/implementation/RELEASE_REPORT.md` |
| New | `docs/implementation/auth-migration.md` |
| New | `docs/implementation/confidentiality.md` |
| New | `docs/implementation/deployment-runbook.md` |
| New | `docs/implementation/frontend.md` |
| New | `docs/implementation/known-deviations.md` |
| New | `docs/implementation/modified-files.md` |
| New | `docs/implementation/phase-acceptance.md` |
| New | `docs/implementation/review-f1-f2.md` |
| New | `docs/implementation/review-f3.md` |
| New | `docs/implementation/review-final-f3-f5.md` |
| New | `docs/implementation/review-proxy-resources-audit.md` |
| New | `docs/implementation/sas94-diagrams.md` |
| New | `docs/implementation/viya-web-parity.md` |
| New | `docs/review-f1-output-f2-queue.md` |

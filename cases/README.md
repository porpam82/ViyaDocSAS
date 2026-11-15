# Private operator-managed cases

Only this guide belongs in Git. All case directories are private and are excluded from the Docker context.

Use `cases/viya4/<case>/` or `cases/sas94/<case>/` with original evidence in `input/`, filled example documents in `reference/`, and versioned deliveries plus their questionnaire/provenance in `reports/`. Keep original filenames and describe the case purpose/source ownership in `notes.md`.

The existing Viya source comparison is `viya4/source-comparison-01/`. The supplied SAS 9.4 Word and XML are in `sas94/instalacao-01/`. The private OpenShift regression archive is under `viya4/openshift-regression/input/`. These folders are operator-managed; they do not create web jobs automatically.

A clean checkout will not contain private case material. See `docs/STORAGE.md` for ownership and retention.

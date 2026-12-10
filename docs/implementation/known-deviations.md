# Preserved SAS94 operational-log inventory discrepancy

The user explicitly required this historical discrepancy to remain documented
unless resolving it becomes necessary for the mandatory documentation workflows.
It remains an active failing test, not an `xfail`, deleted assertion or hidden
skip.

Test:
`tests/test_sas94_web_log_inventory.py::test_actual_shell_inventories_rotated_large_old_logs_and_extracts_logging_xml`.
The assertion at line93 expects each operational log path, including rotated,
old and oversized examples, in `evidence/files.jsonl`. The shell Collector
produces the package successfully but does not list `Portal.log` as expected.

On 2026-12-10 the coordinator reproduced the same assertion failure in an
isolated detached checkout of the unchanged baseline
`340c6c5368208d4a51391511fc5f9f7e2a840326` (4.92seconds). This checkout contains
only tracked source/templates, and the test creates synthetic logs. No private
case or production collection was read. The enterprise implementation's full
regression reproduces the same failure. Collector source and this assertion
remain unchanged.

Evidence:

- `diagnostics/implementation/baseline-log-discrepancy.log`
- `diagnostics/implementation/baseline-log-discrepancy.xml`
- `diagnostics/implementation/regression.log`
- `diagnostics/implementation/regression.xml`

This release does not claim complete automatic operational-log inventory.
SAS94 report log locations can be reviewed, corrected and supplemented through
attributed native web rows without importing log contents into Word or requiring
Excel. The mandatory Single Machine/Multi-Tier/Grid documentation workflows are
separately exercised. This retained discrepancy is the previously approved
legacy exception, not a successful test result.

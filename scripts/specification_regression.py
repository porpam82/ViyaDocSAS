#!/usr/bin/env python3
"""Run the existing synthetic suite and enforce requirement execution coverage.

This is a development/release tool. It does not collect an installation, contact
a service, deploy, or add a dependency to normal report generation.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / 'docs/sas94/SPECIFICATION_TRACEABILITY.json'
OFFLINE_TEST = 'tests/test_ai_runtime_independence.py::test_cli_and_authenticated_web_workflows_run_without_external_network'
REQUIRED_SCENARIOS = {
    'cover.complete_catalogue', 'cover.original_boundary', 'cover.automatic_pagination',
    'cover.supplied_licence_precedence', 'cover.source_separation', 'cover.targeted_revision',
    'inventory.verified', 'inventory.no_independent_directory', 'inventory.optional_missing',
    'inventory.mandatory_missing', 'inventory.duplicate', 'inventory.different_paths', 'inventory.different_hosts',
    'configuration.exists', 'configuration.empty', 'configuration.contents_excluded',
    'configuration.configured_unverified', 'configuration.missing', 'configuration.highlight', 'configuration.multiple_contexts',
    'repository.absolute', 'repository.relative_known_base', 'repository.relative_unknown_base',
    'repository.optional_missing', 'repository.mandatory_missing', 'repository.duplicate', 'repository.diagnostics',
    'repository.aggregate_source_provenance',
    'logging.absolute_directory', 'logging.absolute_file', 'logging.dynamic_filename', 'logging.relative',
    'logging.variables', 'logging.unresolved_directory', 'logging.filename_only', 'logging.same_destination_appenders',
    'logging.alternative_configuration', 'logging.non_file_appender', 'logging.component_attribution',
    'logging.duplicate', 'logging.diagnostics', 'logging.configuration_as_destination',
    'confidentiality.password', 'confidentiality.token', 'confidentiality.private_key',
    'confidentiality.configuration', 'confidentiality.diagnostics', 'confidentiality.embedded_artifact',
    'source_bytes.configuration_rejection', 'source_bytes.configuration_preservation',
    'source_bytes.literal_filename', 'source_bytes.guard_failure_closed',
    'source_bytes.results_rejection', 'source_bytes.results_preservation',
    'source_bytes.busybox_execution', 'source_bytes.xml_reference_rejection',
    'runtime.no_ai_credentials', 'runtime.no_ai_services', 'runtime.word_offline', 'runtime.diagram_offline',
    'runtime.web_no_agents', 'runtime.cli_no_agents', 'runtime.repeatability', 'runtime.cli_web_equivalence',
    'runtime.native_archives', 'runtime.multiple_uploads', 'runtime.viya_preserved',
    'runtime.cli_publication_provenance',
    'topology.single', 'topology.multitier', 'topology.grid', 'identity.original_sources',
    'docx.structure', 'docx.order', 'docx.provenance', 'docx.automatic_gate',
    'docx.review_highlight_preservation', 'docx.exact_field_occurrence', 'manual.optional_review',
    'docx.settings_sequence', 'docx.package_integrity', 'docx.atomic_publication',
    'docx.interrupted_generation', 'docx.concurrent_generation',
    'docx.shared_platform_gate', 'docx.targeted_revision_gate',
    'docx.remaining_table_contracts', 'docx.core_utc_seconds', 'docx.final_package_identity',
    'docx.row_flag_enum', 'docx.populated_viya_catalogue', 'docx.table_border_margin_order',
    'cover.installed_sid_discovery',
    'logging.utility_filename_exclusion', 'logging.genuine_bin_destination',
    'logging.filename_projection_docx',
    'product_names.canonical_aliases', 'product_names.unknown_preserved',
    'product_names.licence_preserved', 'product_names.url_alias_dedup', 'product_names.docx_labels',
    'services.clean_fields', 'services.public_operands', 'services.field_evidence',
    'services.unsupported_usage', 'services.no_execution', 'services.docx_formatting',
    'services.instance_enumeration', 'services.instance_source_scope',
    'services.effective_account', 'services.runtime_capture_isolation',
    'services.pid_race', 'services.account_conflict', 'services.runtime_docx',
    'services.disabled_branch', 'services.negated_guard', 'services.else_branch', 'services.terminated_flow',
    'services.controller_variable_mutation', 'services.unknown_controller_effect',
    'services.readiness_inherited_mutation', 'services.readiness_temporal_scope',
    'services.source_complete_chain', 'services.source_mutation_rejection',
    'services.source_capture_isolation', 'services.optional_source_presence', 'services.source_minimization',
    'services.source_assessment_provenance', 'services.actual_controller_precedence',
    'services.current_controller_scope', 'services.unresolved_assignment_projection',
    'services.readiness_success_path', 'services.readiness_rejection', 'services.readiness_docx',
    'services.direct_projection_effects',
    'services.successful_start_path', 'services.pid_probe_scope', 'services.executable_evidence',
    'services.instance_family_preservation', 'services.runtime_projection_sources',
    'services.visible_incomplete_inventory', 'services.no_empty_docx_row',
    'manual.readonly_identity_notes', 'manual.pending_service_row',
    'services.opaque_nonselection_boundary', 'services.pid_hostname_provenance',
    'services.literal_guard_observation',
    'services.vendor_control_collection',
    'services.partial_dispatch_documentation', 'services.literal_dash_aliases',
    'services.lexical_opaque_boundaries', 'services.literal_command_help',
    'services.selected_delegate_branch', 'services.delegate_path_observation',
    'services.delegate_capture_isolation', 'services.service_context_names',
    'services.repeated_header_and_row_integrity',
    'library.context_base', 'library.partial_base', 'library.multiple_locations',
    'library.configured_relative', 'library.connection', 'library.capture_isolation',
    'library.shell_semantics', 'library.collector_sources', 'library.docx_formatting',
    'libraries.partial_member_evidence', 'libraries.conflicting_member_evidence',
    'urls.configured_validity', 'urls.independent_evidence', 'urls.origin_exclusion',
    'urls.explicit_root_endpoint', 'urls.scoped_ownership', 'urls.component_aliases', 'urls.docx_formatting',
    'backup.confirmed_common_absence', 'backup.failed_query_gap', 'backup.common_local_separation',
    'backup.owner_scope', 'backup.explicit_retention', 'backup.conflict',
    'backup.local_capture_isolation', 'backup.no_defaults', 'backup.minimal_collection',
    'backup.original_mode_minimization', 'backup.docx_formatting',
    'backup.parent_root_discovery',
}


def validate_traceability(matrix, root=ROOT):
    """Reject orphaned fields, invented tests and incomplete acceptance links."""
    errors = []
    contract = json.loads((root/'app/platforms/sas94/assets/template-contract.json').read_text())
    expected = set(contract['fields'])
    fields = Counter()
    ids = Counter()
    scenarios = set()
    test_names = {}
    requirements = matrix.get('requirements', [])
    if matrix.get('schema') != 'sas94-specification-traceability-v1':
        errors.append('Unsupported traceability schema')
    for row in requirements:
        ident = row.get('id', '<missing>')
        ids[ident] += 1
        for key in ('section', 'expected_information', 'authoritative_source', 'normalization_rule',
                    'expected_formatting', 'approval_status', 'validation_status'):
            if not row.get(key):
                errors.append(f'{ident}: missing {key}')
        for key in ('specification', 'collector_implementation', 'parser_implementation', 'word_mapping'):
            references = row.get(key, [])
            if not references:
                errors.append(f'{ident}: missing {key}')
            for reference in references:
                path = reference.split('#', 1)[0]
                candidate = (root/path).resolve()
                if not candidate.is_relative_to(root) or not candidate.is_file():
                    errors.append(f'{ident}: nonexistent {key}: {reference}')
        fields.update(row.get('fields', []))
        if set(row.get('field_requirements', {})) != set(row.get('fields', [])):
            errors.append(f'{ident}: field requirement detail differs from assigned template fields')
        scenarios.update(row.get('scenarios', []))
        tests = row.get('tests', [])
        if not tests:
            errors.append(f'{ident}: no behavioral test')
        for nodeid in tests:
            parts = nodeid.split('::')
            if len(parts) != 2 or not parts[0].startswith('tests/'):
                errors.append(f'{ident}: invalid test node: {nodeid}')
                continue
            path, name = parts
            if path not in test_names:
                candidate = root/path
                test_names[path] = {node.name for node in ast.walk(ast.parse(candidate.read_text()))
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_')
                } if candidate.is_file() else set()
            if name not in test_names[path]:
                errors.append(f'{ident}: nonexistent test: {nodeid}')
        if not set(row.get('must_execute_without_skip', [])).issubset(tests):
            errors.append(f'{ident}: strict execution rule references an unlinked test')
        if row.get('scenarios') and set(row.get('must_execute_without_skip', [])) != set(tests):
            errors.append(f'{ident}: mandatory scenario tests must execute every case without skip')
    for ident, count in ids.items():
        if count != 1:
            errors.append(f'Duplicate requirement: {ident}')
    for field in sorted(expected | set(fields)):
        if field not in expected or fields[field] != 1:
            errors.append(f'Template field must be assigned exactly once: {field} ({fields[field]})')
    missing = REQUIRED_SCENARIOS - scenarios
    if missing:
        errors.append('Missing mandatory scenarios: ' + ', '.join(sorted(missing)))
    strict = {node for row in requirements for node in row.get('must_execute_without_skip', [])}
    if OFFLINE_TEST not in strict:
        errors.append('Offline workflow must execute and may not skip')
    if matrix.get('template_field_count') != len(expected):
        errors.append('Template field count changed without matrix review')
    return errors


def junit_results(path):
    results = defaultdict(list)
    tree = ET.parse(path)
    for case in tree.iter('testcase'):
        classname = case.get('classname', '')
        filename = classname.replace('.', '/') + '.py'
        name = re.sub(r'\[.*$', '', case.get('name', ''))
        state = ('failed' if case.find('failure') is not None or case.find('error') is not None else
                 'skipped' if case.find('skipped') is not None else 'passed')
        results[filename+'::'+name].append(state)
    return results


def evaluate_results(matrix, results):
    """A parametrized selector needs a passing case; every failure blocks.

    Optional executable variants may skip when another variant passes. Strict
    acceptance selectors (all mandatory scenarios) may never skip. A wholly skipped or absent
    selector never proves a requirement, even if pytest exits successfully.
    """
    records = []
    for requirement in matrix['requirements']:
        missing, skipped, failed = [], [], []
        strict = set(requirement.get('must_execute_without_skip', []))
        for nodeid in requirement['tests']:
            states = results.get(nodeid, [])
            if not states:
                missing.append(nodeid)
            elif 'failed' in states:
                failed.append(nodeid)
            elif 'passed' not in states or (nodeid in strict and 'skipped' in states):
                skipped.append(nodeid)
        records.append({'id':requirement['id'], 'status':'failed' if missing or skipped or failed else 'passed',
                        'not_executed':missing, 'skipped_required':skipped, 'failed_tests':failed})
    return records


def render_markdown(matrix):
    """Readable index of the complete machine-readable requirement matrix."""
    lines = [
        '# SAS 9.4 specification-to-test traceability', '',
        'This matrix recovers the existing specification; it does not replace it. '
        'The [complete JSON matrix](SPECIFICATION_TRACEABILITY.json) records each requirement, '
        'all literal template fields, authoritative sources, Collector/parser implementations, '
        'normalization, Word mapping, expected formatting and exact behavioral test selectors.', '',
        matrix['specification_source'], '',
        f"Coverage: **{matrix['template_field_count']} literal template fields**, **11 chapters**, "
        f"**{len(matrix['requirements'])} requirements** and "
        f"**{len({test for row in matrix['requirements'] for test in row['tests']})} behavioral test selectors**. "
        'Repeated server/licence fields are assigned exactly once; runtime host counts are not limited by template slots.', '',
        '## Recovered approval boundaries', '',
    ]
    lines.extend('- '+gap for gap in matrix['approval_gaps'])
    lines += ['', '## Executable release gate', '',
        'Run from the project root, using the installed development dependencies:', '',
        '```sh', 'ulimit -c 0',
        'python scripts/specification_regression.py --output /absolute/private/path/specification-regression',
        '```', '',
        'The default runs the complete existing non-browser pytest suite. `--requirements-only` '
        'runs the linked behavioral tests for focused iteration. Both produce `regression.xml` and '
        '`specification-results.json`, which provide the execution status per requirement. '
        'The matrix is a coverage definition; it does not claim that a test was executed or passed.', '',
        matrix['execution_policy'], '',
        'The offline test requires Linux and bubblewrap and runs real CLI and authenticated background web '
        'workflows in a separate network namespace with no AI credentials. A missing prerequisite blocks '
        'release validation instead of silently counting the skip as acceptance. CI uses only synthetic '
        'fixtures and does not upload reports, collection archives or private acceptance artifacts.', '',
        'The structural matrix tests detect missing/duplicate field assignments, nonexistent source/test links '
        'and removed mandatory scenarios. They supplement the listed behavioral tests and are not behavioral proof.', '',
        '## Requirement index', '',
        '| Requirement | Report section | Template fields | Source specification | Implementation | Behavioral tests |',
        '|---|---|---:|---|---|---|',
    ]
    for row in matrix['requirements']:
        docs = ', '.join(f'[{Path(p).stem}]({Path(p).name})' if p.startswith('docs/sas94/') else
                         f'[{Path(p).stem}](../../{p})' for p in row['specification'][1:])
        implementation = row['parser_implementation'][0]
        test_files = sorted({node.split('::')[0] for node in row['tests']})
        links = ', '.join(f'[{Path(p).stem}](../../{p})' for p in test_files)
        lines.append(f'| {row["id"]} | {row["section"]} | {len(row["fields"])} | {docs} | '
                     f'[{Path(implementation).stem}](../../{implementation}) | {links} ({len(row["tests"])}) |')
    lines += ['', '## Mandatory scenario index', '', '| Scenario | Requirement |', '|---|---|']
    for row in matrix['requirements']:
        lines.extend(f'| {scenario} | {row["id"]} |' for scenario in sorted(row['scenarios']))
    lines += ['', '## Complete template field assignment', '', '| Template field | Requirement |', '|---|---|']
    for field, ident in sorted((field, row['id']) for row in matrix['requirements'] for field in row['fields']):
        lines.append(f'| `{field}` | {ident} |')
    return '\n'.join(lines)+'\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='Private/local output directory for JUnit and requirement results.')
    parser.add_argument('--requirements-only', action='store_true', help='Run the linked behavioral selectors rather than the entire default suite.')
    args = parser.parse_args(argv)
    if sys.platform == 'linux':
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    matrix = json.loads(MATRIX.read_text())
    errors = validate_traceability(matrix)
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 2
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    junit = output/'regression.xml'
    # Never read stale passing XML after a failed/interrupted pytest invocation.
    junit.unlink(missing_ok=True)
    selectors = sorted({node for row in matrix['requirements'] for node in row['tests']}) if args.requirements_only else ['tests']
    command = [sys.executable, '-m', 'pytest', '-q', *selectors, '--junitxml='+str(junit)]
    completed = subprocess.run(command, cwd=ROOT)
    results = junit_results(junit) if junit.is_file() else {}
    requirements = evaluate_results(matrix, results)
    passed = completed.returncode == 0 and all(row['status']=='passed' for row in requirements)
    report = {'schema':'sas94-specification-execution-v1', 'status':'passed' if passed else 'failed',
        'scope':'synthetic automated regression; real acceptance and visual PDF review remain separate',
        'matrix_sha256':hashlib.sha256(MATRIX.read_bytes()).hexdigest(),
        'pytest_exit_code':completed.returncode, 'requirements':requirements,
        'test_cases':dict(Counter(state for states in results.values() for state in states))}
    (output/'specification-results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'Specification gate: {report["status"]}; results: {output / "specification-results.json"}')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())

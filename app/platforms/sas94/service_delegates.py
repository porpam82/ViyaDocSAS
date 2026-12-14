"""Join an explicitly selected service helper to its captured outer control.

No script or property expression is executed. A helper only supplies documented
arguments for its own literal wrapper branch, never a new service or account.
"""
from pathlib import PurePosixPath
import re

from .remaining_data import rec


CONTRACT = 'hq_agent_selected_bundle_v1'
WRAPPER = re.compile(r'.*/Web/SASEnvironmentManager/agent-[^/]+/bin/hq-agent\.sh')
BUNDLE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
BRANCHES = [
    {'first_argument_equals': 'set-property', 'helper_relative_path': 'bin/hq-agent-nowrapper.sh'},
    {'first_argument_not_equals': 'set-property', 'helper_relative_path': 'bin/hq-agent.sh'},
]
DELEGATE = {
    'contract': CONTRACT, 'selector_relative_path': '../conf/rollback.properties',
    'selector_key': 'set.HQ_AGENT_BUNDLE', 'bundle_root_relative_path': '../bundles',
    'branches': BRANCHES, 'forwards_all_arguments': True,
    'working_directory': 'wrapper_parent', 'runtime_tested': False,
    'path_resolution_conditions': ['absolute_wrapper_invocation',
                                   'symlink_free_wrapper_and_parent_chain',
                                   'whitespace_free_wrapper_path'],
}


def selected_delegate_operands(model, host, row, evidence):
    """Require same-capture wrapper, selector and every used helper source."""
    from .service_details import ordered_operands, PUBLIC_OPERAND

    script = row['script']
    path = script.get('value')
    if (not isinstance(path, str) or not WRAPPER.fullmatch(path) or re.search(r'\s',path)
            or script.get('mapping_basis') not in {'static_declared_reference','configured_instance'}):
        return None
    capture = tuple(script.get('declaration_capture') or ())
    wrapper = evidence.file(capture, path, script.get('observed_script_sha256'))
    if wrapper is None:
        return None

    def sourced(records, source_path, digest):
        return [fact for fact in records
                if fact.get('status') in model.scope.accepted
                and fact.get('source', {}).get('path') == source_path
                and fact.get('source', {}).get('sha256') == digest
                and evidence.capture(fact) == capture]

    def facts(key, source_path, digest):
        return sourced((fact for fact in model.r.facts if fact.get('key') == key), source_path, digest)

    delegates = facts('sas.service.delegate', path, wrapper['value']['sha256'])
    if not delegates:
        return None
    if any(fact.get('value') != DELEGATE for fact in delegates):
        return None
    observations = facts('sas.service.delegate_path_observation',path,wrapper['value']['sha256'])
    delegate_lines = {fact['source']['line'] for fact in delegates}
    # Legacy captures predate the optional path probe. Permit only a branch-specific
    # documented static interface, never override direct or failed observations.
    legacy = (not observations and not row['operands'].get('value')
              and not any(f.get('source',{}).get('path') == path and model.scope.belongs(f.get('scope',{}).get('host'),host)
                          for f in model.r.facts_by_key({'sas.service.delegate_path_observation'}))
              and any(p.get('collection_id') == capture[0] and p.get('sha256') == capture[2]
                      and p.get('collector_version') == '5.2.58' for p in evidence.packages))
    if ((not observations and not legacy) or any(observation.get('evidence_class') != 'filesystem_observation'
            or observation['source']['line'] not in delegate_lines
            or not isinstance(observation.get('value'),dict)
            or observation['value'].get('schema') != 'service-delegate-path-v1'
            or observation['value'].get('path') != path
            or observation['value'].get('observer') != 'collector_account'
            or observation['value'].get('content_read') is not False
            or any(observation['value'].get(flag) is not True for flag in
                   ('absolute_path','symlink_free','parent_chain_searchable','regular_file',
                    'whitespace_free','probe_completed','fingerprint_stable')) for observation in observations)):
        return None
    root = PurePosixPath(path).parent.parent
    selector_path = str(root / 'conf' / 'rollback.properties')
    selector_file = evidence.file(capture, selector_path)
    if selector_file is None:
        return None
    selectors = facts('sas.service.bundle_selector', selector_path, selector_file['value']['sha256'])
    values = [fact.get('value') for fact in selectors]
    if not values or any(not isinstance(value, dict) or value.get('contract') != CONTRACT
                         or value.get('property') != 'set.HQ_AGENT_BUNDLE'
                         or type(value.get('compatible_match_count')) is not int
                         or value['compatible_match_count'] != 1
                         or value.get('runtime_tested') is not False
                         or not isinstance(value.get('bundle'), str)
                         or not BUNDLE.fullmatch(value['bundle']) for value in values):
        return None
    bundles = {value['bundle'] for value in values}
    if len(bundles) != 1:
        return None
    selected = next(iter(bundles))
    sources = [wrapper, *delegates, *observations, selector_file, *selectors]
    public, branches = set(), []
    for branch in BRANCHES:
        helper_path = str(root / 'bundles' / selected / branch['helper_relative_path'])
        helper_file = evidence.file(capture, helper_path)
        records = sourced(model.r.inventory.get('service_actions', []), helper_path,
                          helper_file['value']['sha256']) if helper_file else []
        # A partial dispatcher or a neighbouring helper cannot document this
        # branch's public interface. Conflicting Usage sets remain unresolved.
        usage = [item for item in records
                 if item.get('record_scope', item.get('scope_kind')) == 'documented_public_usage'
                 and isinstance(item.get('actions'), list) and item['actions']
                 and all(isinstance(value, str) and PUBLIC_OPERAND.fullmatch(value)
                         for value in item['actions'])]
        signatures = {frozenset(item['actions']) for item in usage}
        if len(signatures) != 1:
            branches.append({**branch, 'helper': helper_path, 'status': 'unresolved'})
            continue
        matching = {value for value in next(iter(signatures))
                    if (value.split(' ', 1)[0] == 'set-property') == ('first_argument_equals' in branch)}
        public.update(matching)
        sources.extend([helper_file, *usage])
        branches.append({**branch, 'helper': helper_path, 'status': 'documented',
                         'actions': sorted(matching)})
    if not public:
        return None
    # Use the same deterministic public-argument order as direct controls.
    result = rec(', '.join(ordered_operands(public)), sources,
                 'Documented arguments of explicitly selected captured helpers, restricted to their wrapper branches. Scripts not executed.')
    result.update(mapping_basis='documented_selected_delegate_usage', complete=False,
                  runtime_tested=False, delegation_branches=branches,
                  branch_coverage='partial' if any(branch['status']=='unresolved' for branch in branches) else 'documented')
    if legacy:
        result.update(mapping_basis='configured_delegate_usage', path_verified=False)
    if result['branch_coverage'] == 'partial':
        model.issues.append({'section': 'services', 'host': host,
                             'service': row['type'].get('value'), 'kind': 'partial_delegate_usage',
                             'branches': branches,
                             'reason': 'Only source-bound documented helper branches supply operands.'})
    return result

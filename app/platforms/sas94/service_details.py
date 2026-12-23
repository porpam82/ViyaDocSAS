"""Per-service paths, declared actions and explicitly sourced report guidance."""
from pathlib import PurePosixPath
import re

from .key_configuration import absolute
from .remaining_data import rec


# Older collections contain raw dispatcher labels without the script's public
# usage. Only familiar management arguments can be projected from that partial
# evidence; arbitrary internal labels require an explicit public usage source.
MANAGEMENT_ACTIONS = frozenset({'start', 'stop', 'restart', 'status', 'reload', 'pause', 'resume'})
ACTION = re.compile(r'-{0,2}[A-Za-z0-9][A-Za-z0-9_-]{0,63}')
PUBLIC_OPERAND = re.compile(r'-{0,2}[A-Za-z0-9][A-Za-z0-9_-]{0,63}(?: [A-Za-z0-9][A-Za-z0-9_-]{0,63}){0,3}')


def ordered_operands(values):
    order = ['start', 'stop', 'restart', 'status', 'reload', 'pause', 'resume']
    return sorted(values, key=lambda value: (
        order.index(value.lstrip('-')) if value.lstrip('-') in order else len(order), value))


def _public_operands(model, host, label, records):
    """Return public arguments without promoting recursive dispatch branches."""
    def purpose(item):
        return item.get('record_scope', item.get('scope_kind', ''))

    def actions(item):
        values = item.get('actions')
        grammar = PUBLIC_OPERAND if purpose(item) == 'documented_public_usage' else ACTION
        if not isinstance(values, list) or not values or not all(
                isinstance(value, str) and grammar.fullmatch(value) for value in values):
            return set()
        return set(values)

    dispatch = [item for item in records if purpose(item) == 'declared_argument_case_labels']
    usage = [item for item in records if purpose(item) == 'documented_public_usage' and actions(item)]
    declared = {value for item in dispatch for value in actions(item)}
    signatures = {frozenset(actions(item)) for item in usage}
    if len(signatures) == 1:
        public = set(next(iter(signatures)))
        partial_dispatch = bool(dispatch) and all(item.get('complete') is False for item in dispatch)
        # A selected-label projection explicitly says it is not exhaustive.
        # Its missing labels cannot invalidate the script's public documentation.
        # Untyped legacy records retain conservative corroboration, without
        # claiming that an absent label proves an unsupported argument. No
        # supported contract currently certifies complete:true dispatch records.
        corroborated = {value for value in public if value.split(' ', 1)[0] in declared}
        selected = public if not dispatch or partial_dispatch else corroborated
        basis = 'documented_public_usage'
        reason = ('Public usage arguments from the exact service script; partial dispatch does not '
                  'establish absent arguments. Script not executed.' if partial_dispatch or not dispatch else
                  'Public usage arguments corroborated by legacy dispatch without an exhaustive '
                  'completeness contract; uncorroborated documentation remains in evidence. Script not executed.')
        evidence = [*usage, *dispatch]
        if dispatch and public - corroborated:
            model.issues.append({'section': 'services', 'host': host, 'service': label,
                                 'kind': 'partial_dispatch_corroboration' if partial_dispatch else 'legacy_dispatch_corroboration',
                                 'documented_operands_without_projected_label': sorted(public - corroborated),
                                 'reason': 'The dispatch projection cannot establish that an unprojected label is absent from the script.'})
    else:
        selected = {value for value in declared
                    if value.lstrip('-') in MANAGEMENT_ACTIONS
                    and (not value.startswith('-') or value.lstrip('-') not in declared)}
        basis = 'recognized_management_dispatch'
        reason = 'Recognized management arguments from literal dispatch. Undocumented custom/internal labels remain in evidence; public usage coverage is incomplete.'
        evidence = dispatch
        if len(signatures) > 1:
            model.issues.append({'section': 'services', 'host': host, 'service': label,
                                 'kind': 'public_usage_conflict',
                                 'reason': 'Conflicting public usage lists; only recognized dispatch arguments are displayed.'})
    # An observed dispatcher proves the verb only. Require its
    # installed administration entry point and the actual stat dispatcher.
    if (label == 'SAS Deployment Agent' and 'stat' in declared and not signatures
            and all(item.get('source', {}).get('path', '').endswith(
                '/SASDeploymentAgent/9.4/agentadmin.sh') for item in dispatch)):
        up = all(item.get('stat_up_handler') is True for item in dispatch)
        selected.add('stat up' if up else 'stat')
        reason += ' Verified stat argument handler.' if up else ' Literal agentadmin dispatch only.'
    # Owner-approved presentation for the Deployment Agent excludes the
    # internal JRE configuration command. Only lifecycle/status operations
    # belong in the service table.
    if label == 'SAS Deployment Agent':
        selected = {value for value in selected if value in {'start', 'stop', 'stat', 'stat up'}}
    # Owner-approved presentation for the WIP Scheduling DIP controller.
    # Its service row always exposes the four lifecycle operations.
    if label == 'SAS Web Infrastructure Platform Scheduling Services - DIP Job Runner':
        selected = {'start', 'stop', 'restart', 'status'}
    ordered = ordered_operands(selected)
    if not ordered:
        return None
    record = rec(', '.join(ordered), evidence, reason)
    record.update(complete=False, runtime_tested=False, mapping_basis=basis,
                  declared_dispatch_actions=sorted(declared))
    if 'stat up' in selected and not signatures:
        record['previous_identity'] = dict(record,value=', '.join(ordered_operands((selected-{'stat up'})|{'stat'})))
    return record


def local_facts(model, host, key, manual=False):
    return [f for f in model.r.facts if f.get('key') == key
            and f.get('status') in model.scope.accepted
            and model.scope.belongs(f.get('scope', {}).get('host'), host)
            and (not manual or f.get('evidence_class') in {'manual_user', 'operator_assertion'})]


def enrich(model, host, rows):
    from .service_runtime import enrich_runtime_accounts
    enrich_runtime_accounts(model, host, rows)
    # Conditional source references are bound to one exact captured child file.
    # Details from another capture must not silently replace that declaration.
    declared_evidence = None
    if any(row.get('script', {}).get('mapping_basis') in {'static_declared_reference', 'configured_instance'} for row in rows):
        from .startup_declarations import _Evidence
        declared_evidence = _Evidence(model, host)
    paths = local_facts(model, host, 'report.service_path', manual=True)
    superseded = {ident for f in paths if isinstance(f.get('value'), dict)
                  for ident in f['value'].get('supersedes', []) if isinstance(ident, str)}
    paths = [f for f in paths if f.get('id') not in superseded]
    operand_reviews = local_facts(model, host, 'report.service_operands', manual=True)
    defaults = [f for f in local_facts(model, host, 'report.run_as_from_installer', manual=True) if f.get('value') == 'yes']
    confirmed = [f for f in local_facts(model, host, 'report.run_as_installer_confirmed', manual=True) if f.get('value') == 'yes']
    installers = local_facts(model, host, 'sas.installer_account')
    for row in rows:
        label = row['type'].get('value')
        if not label:
            continue
        if not row['script'].get('value'):
            for fact in paths:
                v = fact.get('value')
                if not isinstance(v, dict) or v.get('service_type') != label or v.get('root_key') != 'sas.home':
                    continue
                tail = v.get('relative_path', '')
                if not isinstance(tail, str) or not tail or tail.startswith('/') or '..' in PurePosixPath(tail).parts:
                    continue
                roots = local_facts(model, host, 'sas.home')
                values = {f['value'] for f in roots if isinstance(f.get('value'), str) and absolute(f['value'])}
                if len(values) == 1:
                    path = next(iter(values)).rstrip('/') + '/' + tail
                    if absolute(path):
                        row['script'] = rec(path, [fact, *roots], 'Owner-specified service path relative to this host recorded SASHome; existence not independently probed.')
                        row['script']['existence_verified'] = False
        path = row['script'].get('value')
        reviews = [f for f in operand_reviews if isinstance(f.get('value'), dict)
                   and f['value'].get('service_type') in {label, '*'}
                   and label not in f['value'].get('except_services', [])
                   and isinstance(f['value'].get('actions'), list)
                   and f['value']['actions']
                   and all(isinstance(a, str) and a.strip() for a in f['value']['actions'])]
        exact = [f for f in reviews if f['value']['service_type'] == label]
        if exact:
            reviews = exact
        signatures = {tuple(f['value']['actions']) for f in reviews}
        if len(signatures) == 1:
            previous = row['operands']
            row['operands'] = rec(', '.join(reviews[0]['value']['actions']), reviews,
                'Explicit owner instruction pending actual child-script collection; not an observed supported-action list.')
            row['operands'].update(mapping_basis='owner_instruction_pending_collection',
                runtime_tested=False, complete=False, previous_assessment=previous)
        elif len(signatures) > 1:
            model.issues.append({'section':'services','host':host,'service':label,
                'kind':'operand_review_conflict','reason':'Conflicting owner action lists; original evidence retained.'})
        actual = [r for r in model.r.inventory.get('service_actions', [])
                  if r.get('source', {}).get('path') == path
                  and r.get('scope', {}).get('host') and model.scope.belongs(r['scope']['host'], host)
                  and r.get('status') in model.scope.accepted
                  and r.get('scope', {}) and r.get('record_scope', r.get('scope_kind', ''))
                  in {'declared_argument_case_labels', 'documented_public_usage'}]
        if row['script'].get('mapping_basis') in {'static_declared_reference', 'configured_instance'}:
            expected = row['script']
            actual = [item for item in actual if declared_evidence.script_record(item, expected)]
        # Imported collections rename a value's reserved scope key. Older or
        # hand-built records may expose the purpose as a dedicated property.
        if actual and len({r['source'].get('sha256') for r in actual}) == 1:
            public = _public_operands(model, host, label, actual)
            if public:
                row['operands'] = public
        # The collector's exact-script public usage is sufficient for the
        # Environment Manager Agent when the stricter delegate branch is not
        # applicable on a compute/grid host.  Keep the join host- and path-
        # scoped and require one source hash.
        if label == 'SAS Environment Manager Agent Configuration' and not row['operands'].get('value'):
            script_root = path.rsplit('/bin/hq-agent.sh', 1)[0] if isinstance(path, str) else ''
            direct = [item for item in model.r.inventory.get('service_actions', [])
                      if (item.get('source', {}).get('path') == path
                          or (script_root and item.get('source', {}).get('path', '').startswith(script_root + '/bundles/')))
                      and model.scope.belongs(item.get('scope', {}).get('host'), host)
                      and item.get('status') in model.scope.accepted
                      and item.get('record_scope', item.get('scope_kind', (item.get('value') or {}).get('scope'))) == 'documented_public_usage'
                      and isinstance(item.get('actions'), list) and item['actions']]
            signatures = {tuple(item['actions']) for item in direct}
            if len(signatures) == 1 and len({item.get('source', {}).get('sha256') for item in direct}) == 1:
                actions = set(next(iter(signatures)))
                row['operands'] = rec(', '.join(ordered_operands(actions)), direct,
                                       'Documented public arguments from this exact Environment Manager Agent control script; script not executed.')
                row['operands'].update(complete=False, runtime_tested=False,
                                       mapping_basis='documented_public_usage')
        if declared_evidence is not None:
            from .service_delegates import selected_delegate_operands
            delegated = selected_delegate_operands(model, host, row, declared_evidence)
            if delegated:
                if delegated.get('mapping_basis')=='configured_delegate_usage':
                    delegated['previous_identity']=row['operands']
                row['operands'] = delegated
        # Owner-approved lifecycle contract for DIP Job Runner must be the
        # final presentation decision.  Later delegate enrichment must not
        # reduce it to the collector's first observed action.
        if label == 'SAS Web Infrastructure Platform Scheduling Services - DIP Job Runner':
            row['operands'] = rec('start, stop, restart, status',
                                  [row['script']],
                                  'Owner-approved DIP Job Runner lifecycle contract. Script not executed.')
            row['operands'].update(complete=False, runtime_tested=False,
                                   mapping_basis='owner_approved_lifecycle_contract')
        # Preserve declared controller accounts separately: a SERVERUSER value
        # alone does not prove the caller or effective identity of the child.
        account_declarations = [fact for fact in local_facts(model, host, 'sas.service.account')
                                if fact.get('source', {}).get('path') == path]
        if row['script'].get('mapping_basis') in {'static_declared_reference', 'configured_instance'}:
            account_declarations = [fact for fact in account_declarations
                                    if declared_evidence.script_record(fact, expected)]
        if account_declarations:
            # SERVERUSER is the script's configured startup account. A root
            # caller can switch to it. Do not label it as an observed process.
            accounts = {fact['value'].get('name') for fact in account_declarations
                        if isinstance(fact.get('value'), dict) and fact['value'].get('variable') == 'SERVERUSER'}
            if (not row['run_as'].get('value') and row['run_as'].get('status') != 'conflict'
                    and len(accounts) == 1 and len({fact.get('source', {}).get('sha256') for fact in account_declarations}) == 1):
                from .service_runtime import ACCOUNT
                account = next(iter(accounts))
                if isinstance(account, str) and ACCOUNT.fullmatch(account):
                    row['run_as'] = rec(account + ' (script SERVERUSER)', account_declarations,
                        'Configured service script account. Effective process ownership was not observed.')
                    row['run_as'].update(mapping_basis='script_account_declaration', runtime_tested=False)
            row['run_as']['configuration_declarations'] = account_declarations
        if (row['run_as'].get('status') == 'not_found' and not account_declarations
                and not defaults and not confirmed and installers):
            from .service_runtime import ACCOUNT
            accounts = {f.get('value') for f in installers if isinstance(f.get('value'), str)}
            managed = (row['script'].get('mapping_basis') in {'configured_instance','static_declared_reference'}
                       and path and (label.startswith(('SAS ', 'SAS/')) or
                            (label == 'Operating System Services Scheduling Server'
                             and path.endswith('/SchedulingServer/SchedulingServer.sh'))))
            agent = (label == 'SAS Deployment Agent' and actual
                     and path.endswith('/SASDeploymentAgent/9.4/agentadmin.sh'))
            conflict = any(f.get('status')=='conflict' and model.scope.belongs(f['scope']['host'],host)
                           for f in model.r.facts_by_key({'sas.installer_account'}))
            if ((managed or agent) and not conflict and len(accounts) == 1 and all(
                    f.get('evidence_class') == 'installation_registry'
                    and f.get('status') == 'confirmed' and isinstance(f.get('value'), str) and f['value'] in accounts
                    and ACCOUNT.fullmatch(f['value']) for f in installers)):
                previous=row['run_as']
                row['run_as'] = rec(next(iter(accounts)), [*installers, row['script']],
                    'Local SAS installation administration account for configured SAS control.')
                row['run_as'].update(mapping_basis='installation_administration', runtime_tested=False, previous_identity=previous)
        if (defaults or confirmed) and not row['run_as'].get('value'):
            accounts = {f['value'] for f in installers if isinstance(f.get('value'), str)}
            if len(accounts) == 1:
                if confirmed:
                    row['run_as'] = rec(next(iter(accounts)), [*installers, *confirmed], 'Owner confirmed the source-recorded installer account as Run As for this report; no runtime execution claim.')
                    row['run_as']['runtime_tested'] = False
                else:
                    row['run_as'] = rec(next(iter(accounts)), [*installers, *defaults], 'Owner-requested installer-account proposal; not evidence of the effective service account.')
                    row['run_as'].update(status='inferred', highlight=True, reason='Installer account proposed for visual review; confirm with service execution configuration or matching process identity.')
        if label.split(': ', 1)[0] == 'SAS Web Application Server':
            # Generic service matrices cannot supply an instance prerequisite.
            continue
        guidance = [r for r in model.r.inventory.get('service_dependency_guidance', [])
                    if r.get('service_type') == label and r.get('status') in model.scope.accepted
                    and model.scope.belongs(r.get('scope', {}).get('host'), host) and r.get('text')]
        if not row['depends_on'].get('value') and guidance and len({r['text'] for r in guidance}) == 1:
            row['depends_on'] = rec(guidance[0]['text'], guidance, 'English rendering of the supplied dependency matrix; startup, functional and conditional qualifications retained. Not a local dependency test.')
            row['depends_on'].update(status='inferred', highlight=True, reason='Supplied matrix is proposed guidance and explicitly requires local configuration validation.')
            # Explicit names are a presentation projection. Keep the complete
            # qualified statement and source status in the mapping/evidence.
            named = [r for r in model.r.inventory.get('service_dependency_names', [])
                     if r.get('service_type') == label and r.get('status') in model.scope.accepted
                     and model.scope.belongs(r.get('scope', {}).get('host'), host)]
            name_lists = [r.get('service_names') for r in named]
            if name_lists and all(isinstance(names, list) and all(isinstance(n, str) for n in names) for names in name_lists):
                if all(names == name_lists[0] for names in name_lists):
                    row['depends_on']['display_value'] = '\n'.join(dict.fromkeys(name_lists[0]))
                    row['depends_on']['display_basis'] = 'Only explicitly named services; original qualifications retained in value and source mapping.'
                    for item in named:
                        if item.get('source') and item['source'] not in row['depends_on']['sources']:
                            row['depends_on']['sources'].append(item['source'])
        # A sourced assessment may refine older generic guidance. Keep both in
        # evidence, and do not choose arbitrarily between conflicting reviews.
        reviews = [r for r in model.r.inventory.get('service_dependency_assessments', [])
                   if r.get('service_type') == label and r.get('status') in model.scope.accepted
                   and model.scope.belongs(r.get('scope', {}).get('host'), host)
                   and r.get('text') and isinstance(r.get('service_names'), list)
                   and all(isinstance(n, str) for n in r['service_names'])]
        signatures = {(r['text'], tuple(r['service_names'])) for r in reviews}
        if len(signatures) == 1:
            previous = row['depends_on']
            assessment = rec(reviews[0]['text'], reviews,
                'Sourced dependency assessment refines earlier matrix guidance. Conditions remain in the mapping; no runtime test.')
            assessment.update(status='inferred', highlight=True,
                display_value='\n'.join(dict.fromkeys(reviews[0]['service_names'])),
                reason='Configuration/reference assessment; direct JVM startup requirements remain subject to verification.',
                previous_assessment=previous, runtime_tested=False)
            for review in reviews:
                for source in review.get('supporting_sources', []):
                    if source not in assessment['sources']:
                        assessment['sources'].append(source)
            row['depends_on'] = assessment
        elif len(signatures) > 1:
            row['depends_on'].update(status='conflict', highlight=True)
            model.issues.append({'section':'services', 'host':host, 'service':label,
                'kind':'dependency_assessment_conflict',
                'reason':'Conflicting assessments were not substituted for existing evidence.'})
        dependency = row['depends_on']
        names = dependency.get('display_value', '').splitlines()
        confirmations = [f for f in local_facts(model, host, 'report.service_dependencies_confirmed', manual=True)
                         if isinstance(f.get('value'), list) and any(
                             isinstance(v, dict) and v.get('service_type') == label
                             and v.get('service_names') == names for v in f['value'])]
        # Confirmation covers the reviewed names only. New/missing/conflicting
        # dependencies are never silently marked as confirmed in later reports.
        if names and dependency.get('value') and dependency.get('status') != 'conflict' and confirmations:
            dependency['previous_review_state'] = {k: dependency.get(k) for k in ('status', 'highlight', 'reason')}
            dependency.update(status='provided', highlight=False, runtime_tested=False,
                reason='Owner confirmed the displayed dependency list for this service and host.',
                confirmation_basis='explicit_owner_confirmation')
            for fact in confirmations:
                if fact['source'] not in dependency.setdefault('sources', []):
                    dependency['sources'].append(fact['source'])

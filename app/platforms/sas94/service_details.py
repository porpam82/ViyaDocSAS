"""Per-service paths, declared actions and explicitly sourced report guidance."""
from pathlib import PurePosixPath

from .key_configuration import absolute
from .remaining_data import rec


def local_facts(model, host, key, manual=False):
    return [f for f in model.r.facts if f.get('key') == key
            and f.get('status') in model.scope.accepted
            and model.scope.belongs(f.get('scope', {}).get('host'), host)
            and (not manual or f.get('evidence_class') in {'manual_user', 'operator_assertion'})]


def enrich(model, host, rows):
    # Conditional source references are bound to one exact captured child file.
    # Details from another capture must not silently replace that declaration.
    declared_evidence = None
    if any(row.get('script', {}).get('mapping_basis') == 'static_declared_reference' for row in rows):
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
                  and r.get('scope', {}) and r.get('record_scope', r.get('scope_kind', '')) == 'declared_argument_case_labels']
        if row['script'].get('mapping_basis') == 'static_declared_reference':
            expected = row['script']
            actual = [item for item in actual
                      if list(declared_evidence.capture(item) or ()) == expected.get('declaration_capture')
                      and item.get('source', {}).get('sha256') == expected.get('observed_script_sha256')]
        # Imported collections rename a value's reserved scope key. Older or
        # hand-built records may expose the purpose as a dedicated property.
        if actual and len({r['source'].get('sha256') for r in actual}) == 1:
            actions = {a for r in actual for a in r.get('actions', []) if isinstance(a, str)}
            order = ['start', 'stop', 'restart', 'status', 'reload']
            ordered = [a for a in order if a in actions] + sorted(actions - set(order))
            if ordered:
                row['operands'] = rec(', '.join(ordered), actual, 'Literal argument-dispatch labels from this exact service script; bodies were not executed and additional delegated/dynamic options may exist.')
                row['operands'].update(complete=False, runtime_tested=False)
        if (defaults or confirmed) and not row['run_as'].get('value'):
            accounts = {f['value'] for f in installers if isinstance(f.get('value'), str)}
            if len(accounts) == 1:
                if confirmed:
                    row['run_as'] = rec(next(iter(accounts)), [*installers, *confirmed], 'Owner confirmed the source-recorded installer account as Run As for this report; no runtime execution claim.')
                    row['run_as']['runtime_tested'] = False
                else:
                    row['run_as'] = rec(next(iter(accounts)), [*installers, *defaults], 'Owner-requested installer-account proposal; not evidence of the effective service account.')
                    row['run_as'].update(status='inferred', highlight=True, reason='Installer account proposed for visual review; confirm with service execution configuration or matching process identity.')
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

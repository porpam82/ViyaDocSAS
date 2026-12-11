"""Bind selected, stable Linux process observations to exact captured services."""
from pathlib import PurePosixPath
from collections import defaultdict
import re

from .engagement import missing
from .key_configuration import absolute
from .remaining_data import rec
from .startup_declarations import _Evidence


ACCOUNT = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.@\\$-]{0,127}')


def _matches(script, item):
    path = item.get('binding_path')
    if not absolute(path):
        return False
    control, observed = PurePosixPath(script), PurePosixPath(path)
    if item.get('binding_kind') == 'directory' and item.get('process_name') == 'java':
        if control.name == 'tcruntime-ctl.sh' and control.parent.name == 'bin':
            return control.parent.parent == observed and '/Web/WebAppServer/' in script
        if control.name == 'hq-server.sh' and control.parent.name == 'bin':
            return (control.parent.parent / 'hq-engine/hq-server' == observed
                    and re.search(r'/Web/SASEnvironmentManager/server-[^/]+/bin/hq-server[.]sh$', script))
    # A process's arbitrary -config file in a service directory is insufficient
    # to attribute that process to its launcher. Preserve the observation for
    # diagnostics until an exact captured launcher/config relationship exists.
    return False


def enrich_runtime_accounts(model, host, rows):
    evidence = _Evidence(model, host)
    observations = []
    for item in model.r.inventory.get('service_runtime_identities', []):
        capture = evidence.capture(item)
        if (capture is None or item.get('status') not in model.scope.accepted
                or item.get('evidence_class') != 'live_process_identity'
                or item.get('identity_stable') is not True
                or item.get('observation_basis') != 'selected_proc_fields_and_ps_effective_identity'
                or not isinstance(item.get('effective_user'), str) or not ACCOUNT.fullmatch(item['effective_user'])
                or not isinstance(item.get('pid'), int) or isinstance(item['pid'], bool) or item['pid'] <= 0
                or not isinstance(item.get('effective_uid'), int) or isinstance(item['effective_uid'], bool)
                or item['effective_uid'] < 0 or not re.fullmatch(r'[0-9]+', str(item.get('start_ticks', '')))):
            continue
        observations.append((capture, item))
    bindings = defaultdict(set)
    for capture, item in observations:
        bindings[capture, item['pid'], item['start_ticks']].add((item.get('binding_kind'), item.get('binding_path')))
    observations = [(capture, item) for capture, item in observations
                    if len(bindings[capture, item['pid'], item['start_ticks']]) == 1]
    for row in rows:
        script = row['script'].get('value')
        if not absolute(script):
            continue
        expected = row['script'].get('declaration_capture')
        selected = [(item, evidence.file(capture, script)) for capture, item in observations
                    if (not expected or list(capture) == expected) and evidence.file(capture, script)
                    and _matches(script, item)]
        if not selected:
            continue
        identities = {(item['effective_uid'], item['effective_user']) for item, _ in selected}
        accounts = {account for _, account in identities}
        if len(identities) != 1:
            row['run_as'] = missing('Matching live processes have conflicting effective identities.')
            row['run_as'].update(status='conflict', highlight=True,
                                 runtime_observations=[item for item, _ in selected])
            model.issues.append({'section':'services', 'host':host, 'service':row['type'].get('value'),
                                 'kind':'runtime_account_conflict', 'reason':'Matching processes have conflicting effective identities.'})
            continue
        previous = row['run_as']
        value = rec(next(iter(accounts)), [source for pair in selected for source in pair],
                    'Effective Linux account observed on a stable process bound to this captured service configuration; not the script caller or installer account.')
        value.update(status='confirmed', highlight=False, mapping_basis='observed_effective_process_identity',
                     runtime_tested=True, configured_account_verified=False,
                     runtime_observations=[item for item, _ in selected], previous_assessment=previous)
        row['run_as'] = value

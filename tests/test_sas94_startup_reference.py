"""An approved common structure cannot manufacture target services or paths."""
import json
from copy import deepcopy

import pytest

from tests.test_sas94_service_configuration import file_evidence, model, startup_facts, controller
from tests.test_sas94_shell_files import parse, values


def prepared(host='node-a', status='confirmed', *, extra_facts=()):
    approval = {'key':'report.startup_reference_confirmed',
                'value':{'membership_basis':'local_service_control_inventory','source_ids':['ref']},
                'host':host,'status':status,'evidence_class':'operator_assertion','method':'manual',
                'source':{'file':'owner.json','locator':'Owner confirmation of common controller structure'}}
    paths=['/customer/Lev9/Web/WebAppServer/SASServer77_3/bin/tcruntime-ctl.sh',
           '/customer/Lev9/SASApp/WorkspaceServer/WorkspaceServer.sh']
    m=model([approval,*(file_evidence(p) for p in paths),*extra_facts])
    raw='''LEVELDIR=/laboratory/Lev1
STARTCMD=start
STOPCMD=stop
SASWEBAPPSRV_DIR="$LEVELDIR/Web/WebAppServer"
SASWEBAPPSRV_CMD="bin/tcruntime-ctl.sh"
start_web()
{
"$SASWEBAPPSRV_DIR/$SASWEBAPPINSTANCE/$SASWEBAPPSRV_CMD" $STARTCMD >> "$LEVELDIR/logs/run.log" 2>&1
}
stop_web()
{
"$SASWEBAPPSRV_DIR/$SASWEBAPPINSTANCE/$SASWEBAPPSRV_CMD" $STOPCMD
}
'''
    rows,_=parse(raw,'startup',source='/laboratory/Lev1/sas.servers.mid')
    m.r.inventory['startup_reference_statements']=[{**r['value'],'status':'confirmed',
        'source':{'source_id':'ref','path':r['source']['file'],'line':r['source']['line'],'sha256':'a'*64},
        'evidence_class':'reference_configuration'} for r in rows if r['key']=='sas.startup.statements']
    return m,paths


def test_owner_confirmed_structure_maps_local_instance_and_sourced_operands():
    m,paths=prepared()
    rows=m.services('node-a')
    assert len(rows)==1
    row=rows[0]
    assert row['type']['value']=='SAS Web Application Server: SASServer77_3'
    assert row['type']['membership_status']=='operator_confirmed'
    assert row['type']['status']=='provided' and not row['type'].get('highlight')
    assert row['script']['value']==paths[0]
    assert row['operands']['value']=='start, stop' and row['operands']['status']=='provided'
    assert any(s.get('line')==8 for s in row['operands']['sources'])
    assert row['run_as']['value'] is None and row['depends_on']['value'] is None
    assert '/laboratory' not in ' '.join(str(v.get('value')) for v in row.values())
    assert not m.issues


def test_reference_requires_same_host_owner_confirmation_and_matching_source_ids():
    for host,status in [('other','confirmed'),('node-a','conflict')]:
        m,_=prepared(host,status)
        assert not any(r['script']['value'] for r in m.services('node-a'))
    m,_=prepared()
    m.r.inventory['startup_reference_statements'][0]['source']['source_id']='unapproved'
    for r in m.r.inventory['startup_reference_statements']:r['source']['source_id']='unapproved'
    assert all(r['operands']['value'] is None for r in m.services('node-a'))


def test_actual_controller_supersedes_reference_membership():
    actual='/customer/Lev9/ObjectSpawner/ObjectSpawner.sh'
    # Include the complete captured source/catalog/graph/file evidence rather
    # than copying a detached claim into an unrelated normalized collection.
    m,paths=prepared(extra_facts=startup_facts(controller(actual)))
    rows=m.services('node-a')
    assert any(r['script']['value']==actual for r in rows)
    assert not any(r['script']['value']==paths[0] for r in rows)


@pytest.mark.parametrize('authority', ['reference', 'provisional'])
@pytest.mark.parametrize('kind', ['disabled', 'unknown_effect', 'empty', 'source_only_service',
                                  'source_only_assessment', 'inventory_only'])
def test_captured_unqualified_controller_suppresses_reference_without_promoting_membership(kind, authority):
    actual='/customer/Lev9/ObjectSpawner/ObjectSpawner.sh'
    raw=controller(actual)
    if kind=='disabled':
        raw='ENABLED=NO\n'+raw.replace('"'+actual+'" $STARTCMD >/dev/null 2>&1',
            'if [ "$ENABLED" = "YES" ]; then\n"'+actual+'" $STARTCMD\nfi')
    elif kind=='unknown_effect': raw='unknown_command\n'+raw
    elif kind=='empty': raw='# Captured controller without a qualified startup graph.\n'
    facts=startup_facts(raw)
    if kind=='source_only_service': facts=[fact for fact in facts if fact['key']=='sas.startup.services']
    elif kind=='source_only_assessment': facts=[fact for fact in facts if fact['key']=='sas.startup.assessment']
    elif kind=='inventory_only':
        facts=[fact for fact in facts if fact['key']=='inventory.collection_files'
               and fact['value']['path'].endswith('/sas.servers')]
    m,paths=prepared(extra_facts=facts)
    if authority=='provisional':
        approval=next(fact for fact in m.r.facts if fact['key']=='report.startup_reference_confirmed')
        approval.update(key='report.startup_candidate_review',value='yes')
    rows=m.services('node-a')
    assert not any(row['script']['value'] for row in rows)
    assert any(all(cell['value'] is None for cell in row.values()) for row in rows)
    assert any('actual controller was captured' in issue.get('reason','') for issue in m.issues)


@pytest.mark.parametrize('kind', ['detached_claim', 'foreign', 'source_hash_mismatch',
                                  'reference', 'historical', 'missing_inventory',
                                  'unreadable_inventory', 'historical_inventory',
                                  'reference_inventory_fact', 'reference_inventory_source',
                                  'reference_inventory_catalog',
                                  'configuration_reference_only'])
def test_unavailable_or_noncurrent_controller_does_not_suppress_authorized_reference(kind):
    actual='/customer/Lev9/ObjectSpawner/ObjectSpawner.sh'
    facts=startup_facts(controller(actual),host='other' if kind=='foreign' else 'node-a')
    # These are deliberately source-only legacy observations, with an explicit
    # file observation only when testing its precedence over the legacy claim.
    selected=[fact for fact in facts if fact['key']=='sas.startup.services']
    if kind=='reference':
        for fact in selected:fact['evidence_class']='reference_configuration'
    elif kind=='historical':
        for fact in selected:fact['value']['lifecycle']='historical_candidate'
    elif kind in {'missing_inventory','unreadable_inventory','historical_inventory',
                  'reference_inventory_fact','reference_inventory_source','reference_inventory_catalog'}:
        observation=deepcopy(next(fact for fact in facts if fact['key']=='inventory.collection_files'
                                  and fact['value']['path'].endswith('/sas.servers')))
        if kind=='historical_inventory':observation['value']['lifecycle']='historical_candidate'
        elif not kind.startswith('reference_inventory_'):
            observation['value']['status']=kind.removesuffix('_inventory')
        selected.append(observation)
    elif kind=='configuration_reference_only':
        selected=[file_evidence('/customer/Lev9/sas.servers')]
    m,paths=prepared(extra_facts=() if kind=='detached_claim' else selected)
    if kind=='detached_claim':
        detached=model(selected)
        m.r.inventory['startup_services']=deepcopy(detached.r.inventory['startup_services'])
    elif kind=='source_hash_mismatch':
        for row in m.r.inventory['startup_services']:row['source']['sha256']='f'*64
    elif kind.startswith('reference_inventory_'):
        observation=next(fact for fact in m.r.facts if fact['key']=='inventory.collection_files'
                         and fact['value']['path'].endswith('/sas.servers'))
        if kind=='reference_inventory_fact':observation['lifecycle']='reference'
        elif kind=='reference_inventory_source':observation['source']['lifecycle']='reference'
        else:
            catalog=next(source for source in m.r.bundle['sources']
                         if source['id']==observation['source']['source_id'])
            catalog['lifecycle']='reference'
    rows=m.services('node-a')
    assert any(row['script']['value']==paths[0] for row in rows)
    assert not any(row['script']['value']==actual for row in rows)


def test_redirect_parser_does_not_accept_extra_arguments_or_execute_substitutions(tmp_path):
    marker=tmp_path/'must-not-execute'
    data=f'''/customer/control.sh start >> "$LOG_DIR/run.log" 2>&1
/customer/control.sh stop >> "$(touch {marker})"
/customer/control.sh status --password SECRET_SENTINEL >> /safe/log
/customer/control.sh start >> /safe/log; touch {marker}
'''
    rows,text=parse(data,'startup',source='/customer/sas.servers')
    refs=[r for r in values(rows,'sas.startup.statements') if r['kind']=='command_reference']
    assert len(refs)==1 and refs[0]['text']=='/customer/control.sh start'
    assert not marker.exists() and 'SECRET_SENTINEL' not in text
    assert not values(rows,'sas.startup.services')

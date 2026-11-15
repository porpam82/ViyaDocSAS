"""An approved common structure cannot manufacture target services or paths."""
import json

from tests.test_sas94_service_configuration import file_evidence, model, startup_facts, controller
from tests.test_sas94_shell_files import parse, values


def prepared(host='node-a', status='confirmed'):
    approval = {'key':'report.startup_reference_confirmed',
                'value':{'membership_basis':'local_service_control_inventory','source_ids':['ref']},
                'host':host,'status':status,'evidence_class':'operator_assertion','method':'manual',
                'source':{'file':'owner.json','locator':'Owner confirmation of common controller structure'}}
    paths=['/customer/Lev9/Web/WebAppServer/SASServer77_3/bin/tcruntime-ctl.sh',
           '/customer/Lev9/SASApp/WorkspaceServer/WorkspaceServer.sh']
    m=model([approval,*(file_evidence(p) for p in paths)])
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
    m,paths=prepared()
    # Re-use the normalization helper to obtain a real direct member.
    actual=model(startup_facts(controller('/customer/Lev9/ObjectSpawner/ObjectSpawner.sh')))
    m.r.inventory['startup_services']=actual.r.inventory['startup_services']
    assert not any(r['script']['value']==paths[0] for r in m.services('node-a'))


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

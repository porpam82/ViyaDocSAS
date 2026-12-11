"""Additional data-server Metadata properties remain owner scoped and secret free."""
import json

import pytest

from app.platforms.sas94.account_rules import account_note_allowed
from app.platforms.sas94.port_rules import port_note_allowed
from tests.test_sas94_port_assignments import component, model


@pytest.mark.parametrize('prefix,port_key,host_key,user_key,product', [
    ('aacmndbsvrc', 'server.aacmndbsvrc.port', 'server.aacmndbsvrc.host',
     'aacmndbsvrc.dbms.admin.userid', 'SAS Advanced Analytics Common Data Server'),
    ('dcmcomdsvrc', 'dcmcomdsvrc.port', 'dcmcomdsvrc.host',
     'dcmcomdsvrc.admin.userid', 'SAS Decision Manager Common Data Server'),
])
def test_data_server_properties_reach_ports_and_accounts_only_for_bound_owner(
        tmp_path, prefix, port_key, host_key, user_key, product):
    values=[(port_key,'16432'),(host_key,'node-b'),(user_key,'synthetic-db-admin'),
            (prefix+'.password','PRIVATE_SECRET_SENTINEL')]
    data=model(tmp_path,[component('Database','sasinfrastructuredata',values,
                                   host='node-b',typ='ServerComponent')])
    rows=data.ports('node-b')
    assert len(rows)==1 and not data.ports('node-a')
    assert rows[0]['port']['value']=='16432'
    assert rows[0]['product']['value']==product
    references=rows[0]['port']['sources']
    assert any(source.get('property')==port_key and source.get('property_line')==1
               and source.get('sha256') and source.get('locator') for source in references)
    identities=data.identities()
    assert any(row['user'].get('value')=='synthetic-db-admin'
               and row['usage'].get('value')==product+' Administrator' for row in identities)
    assert 'PRIVATE_SECRET_SENTINEL' not in json.dumps(data.r.inventory)
    assert not port_note_allowed(port_key,'unrelated-component')
    assert not account_note_allowed(user_key,'unrelated-component')
    assert not account_note_allowed(prefix+'.password','sasinfrastructuredata')


def test_new_data_server_port_cannot_imply_a_local_host_or_accept_credentials(tmp_path):
    data=model(tmp_path,[component('Unknown','sasinfrastructuredata',[
        ('server.aacmndbsvrc.port','16432')],host='',typ='ServerComponent'),
        component('Sensitive','sasinfrastructuredata',[
        ('dcmcomdsvrc.port','password=PRIVATE_SECRET_SENTINEL'),('dcmcomdsvrc.host','node-a')],typ='ServerComponent')])
    assert not data.ports('node-a') and not data.ports('node-b')
    assert 'PRIVATE_SECRET_SENTINEL' not in json.dumps(data.r.inventory)

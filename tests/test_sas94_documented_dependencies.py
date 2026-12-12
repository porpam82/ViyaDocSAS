from app.platforms.sas94.service_dependencies import apply_documented_dependencies
from tests.test_sas94_service_configuration import model
from tests.test_sas94_service_order import row


def test_94_documentation_is_scoped_to_observed_components_and_preserves_local_settings():
    version = {'key':'sas.version', 'value':'9.4', 'host':'node-a', 'status':'confirmed',
               'source':{'file':'runtime.log','line':1}, 'evidence_class':'live_system'}
    data = model([version])
    names = ['SAS Metadata Server','SAS Object Spawner','SAS Deployment Agent',
             'SAS Web Application Server: Blue','SAS Web Infrastructure Platform Data Server',
             'SAS Environment Manager Configuration','SAS JMS Broker']
    rows = [row(name) for name in names]
    for item in rows:
        item['type'].update(status='confirmed',source={'path':'services.txt'})
        item['script']['value'] = '/example/script'
        item['depends_on'].pop('display_value')
    rows[-1]['depends_on']['value'] = 'Requires: configured.service'
    apply_documented_dependencies(data,'node-b',rows)
    assert rows[1]['depends_on']['value'] is None
    apply_documented_dependencies(data,'node-a',rows)
    values = [item['depends_on']['value'] for item in rows]
    assert values[1] == 'SAS prerequisite: SAS Metadata Server'
    assert values[2] == 'None listed by SAS'
    assert values[3] is None and rows[3]['depends_on']['display_value'] == 'Not established'
    assert values[5].startswith('For full functionality:')
    assert values[6] == 'Requires: configured.service'
    assert 'Table 6.1' in rows[1]['depends_on']['documentation']['locator']

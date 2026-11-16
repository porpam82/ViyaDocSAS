"""PostgreSQL launcher settings remain source values, never executed settings."""
import pytest

from tests.test_sas94_shell_files import parse, values


def test_launcher_data_path_and_port_are_read_without_credentials_or_expansion():
    rows, text = parse('PGDATA=/srv/custom/cluster\nPGPORT=15432\n'
                       'PGPASSWORD=DO_NOT_EXPORT_52\nPGDATA="$ROOT/data"\n',
                       'service_control', source='/srv/custom/aacmndbsvrc.sh')
    settings = {r['key']: r['value'] for r in values(rows, 'sas.configuration')}
    assert settings == {'PGDATA': '/srv/custom/cluster', 'PGPORT': '15432'}
    assert values(rows, 'sas.ports')[0]['value'] == '15432'
    assert values(rows, 'sas.configuration.expressions') == []
    assert any(r.get('key') == 'PGDATA' for r in values(rows, 'sas.configuration.unresolved'))
    assert 'DO_NOT_EXPORT_52' not in text
    assert all(r['effective_state_verified'] is False for r in values(rows, 'sas.configuration'))


@pytest.mark.parametrize('port', ['0', '65536', '-1', 'not_a_port', '$PORT', '$(touch /tmp/invalid)'])
def test_invalid_or_dynamic_port_is_not_reported_as_a_configured_number(port):
    rows, _ = parse('PGPORT="' + port + '"\n', 'service_control',
                    source='/srv/custom/dcmcomdsvrc.sh')
    assert values(rows, 'sas.configuration') == []
    assert values(rows, 'sas.ports') == []
    assert rows[-1]['value']['status'] == 'partial'

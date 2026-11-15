"""Utilities snapshot extraction, with synthetic values and no SAS execution."""
import json
import pytest
from tests.test_sas94_shell_files import parse, values


@pytest.mark.parametrize('engine', ['awk', 'mawk', 'gawk', 'busybox'])
def test_utilities_fields_preserve_disabled_candidates_and_custom_names(engine):
    import shutil
    if not shutil.which(engine): pytest.skip(engine + ' unavailable')
    command = ['busybox','awk'] if engine == 'busybox' else [engine]
    rows, text = parse('''webappsrv.server1.is_enabled=true
webappsrv.server15.is_enabled=false
webappsrv.proxy.is_enabled=no
webappsrv.server1.name=SASServer1
webappsrv.serverBlue.name=CustomerWeb
webappsrv.serverBlue.is_enabled=true
webappsrv.studiomid.server=serverBlue
bihpgrdc.autoload.logfile.name=AutoLoad_#Y.#m.#d_#H.#M.#s.log
webappsrv.password.server=PRIVATE_SENTINEL
metadata.password=PRIVATE_SENTINEL
''', 'properties', executable=command)
    fields = {r['key']:r['value'] for r in values(rows,'sas.configuration')}
    assert fields['webappsrv.server15.is_enabled'] == 'false'
    assert fields['webappsrv.proxy.is_enabled'] == 'no'
    assert fields['webappsrv.serverBlue.name'] == 'CustomerWeb'
    assert fields['webappsrv.studiomid.server'] == 'serverBlue'
    assert fields['bihpgrdc.autoload.logfile.name'] == 'AutoLoad_#Y.#m.#d_#H.#M.#s.log'
    assert 'PRIVATE_SENTINEL' not in text
    assert not values(rows, 'sas.products') and not values(rows, 'sas.components')


@pytest.mark.parametrize('setting', [
 'webappsrv.server1.is_enabled=maybe',
 'webappsrv.studiomid.server=$(touch PRIVATE_SENTINEL)',
 'webappsrv.server1.name=@unresolved@',
 'webapp.custom.contextroot=$(touch PRIVATE_SENTINEL)',
])
def test_unknown_or_dynamic_utilities_settings_are_explicitly_partial(setting):
    rows,text = parse(setting + '\n', 'properties')
    assert not values(rows, 'sas.configuration')
    assert rows[-1]['value']['status'] == 'partial'
    assert 'PRIVATE_SENTINEL' not in text

"""Source and portable collector paths; no live SAS/JVM execution."""
import json

import pytest

from app.platforms.sas94.evidence import analyze_sources, _adapt_collection
from app.platforms.sas94.log_locations import LogData, WEB_APPLICATION_LOG_PROPERTY
from app.platforms.sas94.report import Resolver
from tests.test_sas94_shell_files import parse


def model(tmp_path, sources, portable):
    facts = []
    bindings = {}
    for number, (host, text) in enumerate(sources):
        name = f'setenv{number + 100}_1.sh'
        path = tmp_path / name
        path.write_text(text)
        bindings[name] = host
        if portable:
            rows, _ = parse(text, 'shell_env', host=host, source=str(path))
            facts.extend(rows)
    if portable:
        bundle = _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
                                  'facts':facts}, {'path':'portable.json','sha256':'a'*64})
    else:
        bundle = analyze_sources(tmp_path, client='Example', environment='TEST', source_bindings=bindings)
    assert 'PRIVATE_SENTINEL' not in json.dumps(bundle)
    return LogData(Resolver(bundle, {}))


@pytest.mark.parametrize('portable', [False, True])
def test_custom_instances_use_their_own_explicit_application_log_roots(tmp_path, portable):
    sources = []
    for host, instance in [('node-a','SASServer14_2'),('node-a','PaymentsWeb'),('node-b','SASServer14_2')]:
        root = f'/site/{host}/custom/{instance}'
        logs = f'/separate/{host}/application-logs/{instance}'
        sources.append((host, f'CATALINA_BASE={root}\nJAVA_OPTS="-Xmx4G -D{WEB_APPLICATION_LOG_PROPERTY}={logs} -Dpassword=PRIVATE_SENTINEL"\n'))
    m = model(tmp_path, sources, portable)
    for host, expected in [('node-a',2),('node-b',1)]:
        rows = [r for r in m.rows(host) if r.get('property') == WEB_APPLICATION_LOG_PROPERTY]
        assert len(rows) == expected
        for row in rows:
            assert row['path']['value'] == '/separate/'+host+'/application-logs/'+row['component_id'].split('/')[-1]
            assert row['path']['status']=='confirmed' and not row['path']['highlight']
            assert row['path']['existence_verified'] is False
            assert any(s.get('line')==2 for s in row['path']['sources'])


@pytest.mark.parametrize('portable', [False, True])
def test_conflicting_snapshots_do_not_fall_back_to_container_logs(tmp_path, portable):
    m=model(tmp_path,[('node-a',f'CATALINA_BASE=/site/instance\nJAVA_OPTS="-D{WEB_APPLICATION_LOG_PROPERTY}={v}"\n')
                      for v in ['/logs/one','/logs/two']],portable)
    row,=[r for r in m.rows('node-a') if r.get('property')==WEB_APPLICATION_LOG_PROPERTY]
    assert row['path']['status']=='conflict' and row['path']['value'] is None
    assert row['path']['candidates']==['/logs/one','/logs/two']


@pytest.mark.parametrize('portable', [False, True])
@pytest.mark.parametrize('invalid', ['$UNKNOWN/logs','relative/logs','/logs/../elsewhere','/logs/$(touch PRIVATE_SENTINEL)'])
def test_unresolved_paths_are_not_confirmed_or_executed(tmp_path, portable, invalid):
    m=model(tmp_path,[('node-a',f'CATALINA_BASE=/site/instance\nJAVA_OPTS="-D{WEB_APPLICATION_LOG_PROPERTY}={invalid}"\n')],portable)
    assert not any(r.get('property')==WEB_APPLICATION_LOG_PROPERTY for r in m.rows('node-a'))
    assert not (tmp_path/'PRIVATE_SENTINEL').exists()

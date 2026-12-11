"""Recognized application text/build resources stay out of configuration data."""
import hashlib
import json

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path


SAMPLE = 'Web/WebAppServer/Custom_1/sas_webapps/sas.storedprocess.war/input/Samples/stphello/stphello.properties'
SENCHA = 'Web/SASEnvironmentManager/server-5.8.0-EE/hq-engine/hq-server/webapps/ROOT/js/.sencha/workspace/sencha.cfg'
PLACEHOLDER = 'Web/WebAppServer/Custom_1/sas_webapps/sas.workflow.war/WEB-INF/local-jps_pl_XX.properties'


@pytest.mark.parametrize('content', ['extracts','original'])
@pytest.mark.parametrize('relative,text', [
    (SAMPLE, 's1.txt=PRIVATE_UI_TEXT_SENTINEL\ns2.txt=Presentation only\n'),
    (SENCHA, 'workspace.build.dir=${workspace.dir}/build\next.dir=ext\nworkspace.cmd.version=5.1\n'),
    (PLACEHOLDER, '# PRIVATE_UI_TEXT_SENTINEL\n'),
])
def test_reference_text_is_classified_before_copy_or_configuration_parse(tmp_path, content, relative, text):
    config=tmp_path/'Synthetic Level'
    source=put(config,relative,text)
    current=put(config,'SASApp/WorkspaceServer/sasv9.cfg','-MEMSIZE 4G\n')
    result,output=run(tmp_path,'--offline','--config-root',config,'--file-content',content,
                      tools=tools_path(tmp_path,optional=('sha256sum',)))
    assert result.returncode==0,result.stderr
    directory,_,bundle=package(output)
    inventory={r['path']:r for r in records(directory/'evidence/files.jsonl')}
    row=inventory[str(source)]
    assert row['outcome']=='SKIPPED' and row['diagnostic_class']=='expected_exclusion'
    assert row['sha256']==hashlib.sha256(text.encode()).hexdigest()
    assert row['bytes']==len(text.encode())
    assert row['original_content'] is None and row['collected_content'] is None
    assert inventory[str(current)]['status']=='completed'
    assert any(f['key']=='collection.file_classification' for f in bundle['facts'])
    assert not any(f['key'].startswith('sas.') and f.get('source',{}).get('file')==str(source)
                   for f in bundle['facts'])
    assert all(b'PRIVATE_UI_TEXT_SENTINEL' not in p.read_bytes() for p in directory.rglob('*') if p.is_file())


@pytest.mark.parametrize('kind', ['explicit','unknown_key','unknown_path'])
def test_operator_selection_or_unknown_content_preserves_original(tmp_path,kind):
    config=tmp_path/'Synthetic Level'
    relative=SAMPLE if kind!='unknown_path' else 'CustomApplication/config.properties'
    text='s1.txt=PRIVATE_UI_TEXT_SENTINEL\n'
    if kind=='unknown_key':text+='hostname=active.fixture.example\n'
    source=put(config,relative,text)
    extra=('--additional',source.parent) if kind=='explicit' else ()
    result,output=run(tmp_path,'--offline','--config-root',config,'--file-content','original',*extra,
                      tools=tools_path(tmp_path,optional=('sha256sum',)))
    assert result.returncode==0,result.stderr
    directory,_,_=package(output)
    row=next(r for r in records(directory/'evidence/files.jsonl') if r['path']==str(source))
    assert row['diagnostic_class']!='expected_exclusion'
    assert row['original_content'] is not None
    assert (directory/row['original_content']['path']).read_text()==text

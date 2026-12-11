"""Runtime scan roots do not become recursive operator source overrides."""
import hashlib
import shlex

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_nonxml_reference_collection import SAMPLE, SENCHA
from tests.test_sas94_shell_entry import package, run, tools_path
from tests.test_sas94_xml_reference_collection import DESCRIPTOR


REFERENCES = [
    pytest.param('Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml',
                 DESCRIPTOR, id='xml'),
    pytest.param(SAMPLE, 's1.txt=PRIVATE_REFERENCE_SENTINEL\ns2.txt=Presentation only\n', id='properties'),
    pytest.param(SENCHA, 'workspace.build.dir=${workspace.dir}/build\next.dir=ext\nworkspace.cmd.version=5.1\n',
                 id='cfg'),
]


def simulated_service(tmp_path, working, executable):
    tools = tools_path(tmp_path, optional=('sha256sum',))
    (tools / 'ps').unlink()
    (tools / 'ps').write_text('#!/bin/sh\nexit 0\n')
    (tools / 'ps').chmod(0o700)
    service = tools / 'systemctl'
    service.write_text('''#!/bin/sh
case $1 in
 list-unit-files|list-units) printf 'sas-fixture.service enabled\\n';;
 show)
  printf 'Id=sas-fixture.service\\nActiveState=active\\nWorkingDirectory=%s\\n' __WORKING__
  printf 'ExecStart={ path=%s ; argv[]=fixture ; }\\n' __EXE__;;
 *) exit 9;;
esac
'''.replace('__WORKING__', shlex.quote(str(working)))
        .replace('__EXE__', shlex.quote(str(executable))))
    service.chmod(0o700)
    return tools


@pytest.mark.parametrize('relative,text', REFERENCES)
@pytest.mark.parametrize('reference', ['level', 'direct_directory', 'direct_directory_trailing',
                                        'exact_file', 'operator_level', 'operator_level_trailing', 'unrelated'])
def test_runtime_ancestor_preserves_scan_without_overriding_source_classification(tmp_path, relative, text, reference):
    config = tmp_path / 'Synthetic Level'
    source = put(config, relative, text)
    controller = put(config, 'sas.servers', '#!/bin/sh\ntouch MUST_NOT_EXECUTE\n')
    other = put(config, 'Control/control.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE\n')
    if reference == 'level':
        working, executable = config, controller
    elif reference in {'direct_directory', 'direct_directory_trailing'}:
        working = str(source.parent) + ('/' if reference.endswith('_trailing') else '')
        executable = other
    elif reference == 'exact_file':
        working, executable = other.parent, source
    else:
        working, executable = other.parent, other
    extra = ('--additional', str(config) + ('///' if reference.endswith('_trailing') else '')) \
        if reference in {'operator_level', 'operator_level_trailing'} else ()
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    result, output = run(tmp_path, '--skip-sas', '--config-root', config,
                         '--file-content', 'original', *extra,
                         tools=simulated_service(tmp_path, working, executable))
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    row = next(r for r in records(directory / 'evidence/files.jsonl') if r['path'] == str(source))
    overridden = reference in {'direct_directory', 'direct_directory_trailing', 'exact_file',
                               'operator_level', 'operator_level_trailing'}
    assert (row['diagnostic_class'] != 'expected_exclusion') == overridden
    assert (row['original_content'] is not None) == overridden
    if overridden:
        assert (directory / row['original_content']['path']).read_text() == text
    else:
        assert row['outcome'] == 'SKIPPED' and row['sha256'] == before
        assert any(f['key'] == 'collection.file_classification'
                   and f['source'].get('path') == str(source)
                   and f['value']['decision'] == 'expected_reference' for f in bundle['facts'])
        assert not any(f['key'].startswith('sas.') and f['source'].get('path') == str(source)
                       for f in bundle['facts'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before
    assert not (tmp_path / 'MUST_NOT_EXECUTE').exists()


@pytest.mark.parametrize('relative,text', REFERENCES)
def test_extracts_reference_exclusion_survives_runtime_level_root(tmp_path, relative, text):
    config = tmp_path / 'Synthetic Level'
    source = put(config, relative, text)
    controller = put(config, 'sas.servers', '#!/bin/sh\ntouch MUST_NOT_EXECUTE\n')
    result, output = run(tmp_path, '--skip-sas', '--config-root', config,
                         tools=simulated_service(tmp_path, config, controller))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    row = next(r for r in records(directory / 'evidence/files.jsonl') if r['path'] == str(source))
    assert row['diagnostic_class'] == 'expected_exclusion' and row['outcome'] == 'SKIPPED'
    assert row['sha256'] == hashlib.sha256(text.encode()).hexdigest()
    assert row['original_content'] is None and row['collected_content'] is None
    assert all(b'PRIVATE_REFERENCE_SENTINEL' not in p.read_bytes()
               and b'UI_REFERENCE_SENTINEL' not in p.read_bytes()
               for p in directory.rglob('*') if p.is_file())
    assert not (tmp_path / 'MUST_NOT_EXECUTE').exists()

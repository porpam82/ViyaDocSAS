"""Observed service source roots override a proven XML reference classification."""
import shlex

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path
from tests.test_sas94_xml_reference_collection import DESCRIPTOR


@pytest.mark.parametrize('runtime_reference', [False, True])
def test_observed_service_reference_preserves_xml_source(tmp_path, runtime_reference):
    config = tmp_path / 'Synthetic Level'
    source = put(config, 'Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml',
                 DESCRIPTOR)
    other = put(config, 'Control/control.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE\n')
    working = source.parent if runtime_reference else other.parent
    tools = tools_path(tmp_path, optional=('sha256sum',))
    # No live process/service inventory or installed service command is used.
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
        .replace('__EXE__', shlex.quote(str(other))))
    service.chmod(0o700)
    result, output = run(tmp_path, '--skip-sas', '--config-root', config,
                         '--file-content', 'original', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    row = next(row for row in records(directory / 'evidence/files.jsonl')
               if row['path'] == str(source))
    if runtime_reference:
        assert row['original_content'] is not None
        assert row['diagnostic_class'] != 'expected_exclusion'
        assert (directory / row['original_content']['path']).read_text() == DESCRIPTOR
    else:
        assert row['original_content'] is None
        assert row['diagnostic_class'] == 'expected_exclusion'
    assert not (tmp_path / 'MUST_NOT_EXECUTE').exists()

"""Selected Plan path and actual content delivery through the POSIX entrypoint."""
import hashlib
import json

import pytest

from app.platforms.sas94.installation_distribution import DistributionData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_shell_entry import run, package, tools_path, assert_no_secret


PLAN = '''<Metadata><Group Name="Selected customer plan"><Members>
<SoftwareComponent Id="c1" Name="Fixture component" ProductName="Fixture product"/>
<Machine Id="m1" Name="Planned machine"/>
</Members><Properties><Property Name="Password" DefaultValue="FOREIGN_SECRET_94"/>
</Properties></Group></Metadata>'''


@pytest.mark.parametrize('offline', [False, True])
def test_explicit_custom_plan_is_collected_before_discovery_without_python(tmp_path, offline):
    root=tmp_path/'selected configuration';root.mkdir()
    plan=root/'customer-chosen-name.xml';plan.write_text(PLAN)
    (root/'sasbin.responsefile').write_text('CUSTOMIZED_PLAN_PATH=/stale/installation/plan.xml\n')
    tools=tools_path(tmp_path,optional=('sha256sum',))
    result,destination=run(tmp_path,'--config-root',root,'--plan',plan,'--skip-sas',
                           *(['--offline'] if offline else []),tools=tools)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(destination)
    assert archives and bundle['package_verification']['verified'] is True
    entries=[json.loads(line) for line in (directory/'evidence/files.jsonl').read_text().splitlines()]
    selected=[row for row in entries if row['path']==str(plan)]
    assert len(selected)==1
    row=selected[0]
    assert row['rule']=='explicit_plan' and row['content_status']=='sanitized_fields'
    assert row['sha256']==hashlib.sha256(plan.read_bytes()).hexdigest()
    assert row['collected_content']['original_copy'] is False
    assert row['collected_content']['path'].startswith('evidence/configuration/000001-')
    content=[json.loads(line) for line in (directory/row['collected_content']['path']).read_text().splitlines()]
    assert any(f['key']=='sas.planned_components' and f['value']['name']=='Fixture component' for f in content)
    assert any(f['key']=='sas.planned_machines' and f['value']['name']=='Planned machine' for f in content)
    assert all(f['source']['file']==str(plan) and f['source']['sha256']==row['sha256'] for f in content)
    assert all(f['source'].get('locator') for f in content)
    if offline:
        assert not bundle['hosts']
        assert not any(f['key']=='sas.plan_file' and f['evidence_class']=='manual_user' for f in bundle['facts'])
    else:
        host=bundle['hosts'][0]['hostname']
        record=DistributionData(Resolver(bundle,{})).path('plan_file',host)
        assert record['value']==str(plan)
        assert any('operator-selected path' in s.get('locator','') for s in record['sources'])
    assert_no_secret(directory,result.stdout+result.stderr)


@pytest.mark.parametrize('problem', ['missing','oversized'])
def test_selected_plan_failure_is_explicit_and_does_not_discard_package(tmp_path, problem):
    plan=tmp_path/'chosen.xml'
    if problem=='oversized':plan.write_text(PLAN)
    result,destination=run(tmp_path,'--offline','--plan',plan,'--max-file-bytes','100')
    assert result.returncode==0,result.stderr
    directory,archives,_=package(destination)
    entries=[json.loads(line) for line in (directory/'evidence/files.jsonl').read_text().splitlines()]
    row=next(row for row in entries if row['path']==str(plan))
    assert archives and row['rule']=='explicit_plan'
    assert row['status']==('not_available' if problem=='missing' else 'partial')
    assert row['content_status']=='not_exported' and row['collected_content'] is None

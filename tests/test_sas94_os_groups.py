"""OS group membership fixtures; Metadata groups cannot fill section 6.2."""
import json
from pathlib import Path
from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_shell_system import parse


def model(facts):
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'fixture.local','facts':facts},
                       {'path':'os-groups.json','sha256':'e'*64})
    return RemainingData(Resolver(b,{}))


def membership(account,uid,gid,gids,host='fixture.local',complete='yes'):
    return list(parse('account_groups','account\t'+account+'\nuid\t'+str(uid)+'\nprimary_gid\t'+str(gid)+'\ngroup_ids\t'+gids+'\ncomplete\t'+complete+'\n',S94_HOST=host).values())


def test_primary_supplementary_groups_deduplicate_and_ignore_unrelated_users():
    facts=membership('sas',1001,200,'200 300')+membership('sasdemo',1002,200,'200')+membership('sassrv',1003,400,'400 300')
    facts+=list(parse('group','analysts:PRIVATE_HASH:200:\nshared:x:300:unrelated\nservices:x:400:\nnot-sas:x:999:unrelated\n').values())
    m=model(facts);rows={r['name']['value']:r for r in m.groups()}
    assert set(rows)=={'analysts','shared','services'}
    assert rows['analysts']['purpose']['value']=='Primary group for sas, sasdemo'
    assert rows['shared']['purpose']['value']=='Supplementary group for sas, sassrv'
    assert 'PRIVATE_HASH' not in json.dumps(m.r.facts)
    assert not m.issues


def test_missing_names_and_incomplete_supplementary_query_remain_visible_gaps():
    m=model(membership('sas',1001,200,'200',complete='no'))
    rows=m.groups();assert len(rows)==1 and rows[0]['name']['value'] is None
    assert rows[0]['name']['os_gid']=='200'
    assert any(issue.get('account')=='sas' for issue in m.issues)
    row=membership('sas',1001,200,'200 invalid')[0]
    assert row['value']['groups_complete'] is False


def test_same_group_gid_on_different_hosts_stays_separate():
    facts=[]
    for host in ('node-a','node-b'):
        facts+=membership('sas',1001,200,'200',host)
        facts+=list(parse('group','sas-group:x:200:\n',S94_HOST=host).values())
    rows=model(facts).groups();assert len(rows)==2
    assert {'node-a','node-b'}=={r['name']['os_host'] for r in rows}
    assert all('Host:' in r['purpose']['value'] for r in rows)


def test_metadata_groups_are_preserved_but_excluded_from_os_table(tmp_path):
    from tests.test_sas94_groups import model as metadata_model
    m=metadata_model(tmp_path,['<IdentityGroup Id="A" Name="Metadata Administrators" Desc="Manage Metadata"/>'])
    assert len(m.metadata_groups())==1
    assert not m.groups()
    assert m.issues[-1]['section']=='groups'


def test_actual_shell_queries_idle_accounts_without_python(tmp_path):
    from tests.test_sas94_shell_entry import tools_path,run,package
    tools=tools_path(tmp_path)
    (tools/'id').write_text('''#!/bin/sh
case "$1" in
-u) case "$2" in sas) echo 1001;; sasdemo) echo 1002;; sassrv) echo 1003;; *) exit 1;; esac;;
-g) case "$2" in sas|sasdemo) echo 200;; sassrv) echo 400;; *) exit 1;; esac;;
-G) case "$2" in sas) echo '200 300';; sasdemo) echo 200;; sassrv) echo '400 300';; *) exit 1;; esac;;
*) exit 1;; esac
''');(tools/'id').chmod(0o755)
    (tools/'getent').write_text('''#!/bin/sh
case "$1:$2" in
passwd:sas) echo 'sas:PRIVATE_HASH:1001:200::/home/sas:/bin/sh';;
passwd:sasdemo) echo 'sasdemo:PRIVATE_HASH:1002:200::/home/sasdemo:/bin/sh';;
passwd:sassrv) echo 'sassrv:PRIVATE_HASH:1003:400::/home/sassrv:/bin/sh';;
group:200) echo 'analysts:PRIVATE_HASH:200:';;
group:300) echo 'shared:PRIVATE_HASH:300:';;
group:400) echo 'services:PRIVATE_HASH:400:';;
*) exit 2;; esac
''');(tools/'getent').chmod(0o755)
    # No processes are needed to select sasdemo or sassrv.
    (tools/'ps').unlink();(tools/'ps').write_text('#!/bin/sh\nexit 0\n');(tools/'ps').chmod(0o755)
    result,destination=run(tmp_path,'--skip-sas',tools=tools)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(destination)
    m=RemainingData(Resolver(bundle,{}));rows=m.groups()
    assert {r['name']['value'] for r in rows}=={'analysts','shared','services'}
    assert 'PRIVATE_HASH' not in json.dumps(bundle)
    assert {f['value']['account'] for f in m.r.facts if f['key'].startswith('system.account_groups.')}=={'sas','sasdemo','sassrv'}

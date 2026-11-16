"""Product-account coverage, scope and portable projections; no real SAS login."""
import csv
import json
from xml.sax.saxutils import quoteattr

from app.platforms.sas94.account_rules import projection, account_note_allowed
from app.platforms.sas94.evidence import analyze_sources, _adapt_collection
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.remaining_data import RemainingData


def component(oid, cls, fields, typ='SoftwareComponent'):
    return '<'+typ+' Id="'+oid+'" Name="Example '+oid+'" ClassIdentifier='+quoteattr(cls)+'>\n<Notes><TextStore StoredText='+quoteattr('\n'.join(k+'='+v for k,v in fields))+'/></Notes></'+typ+'>'


def model(tmp_path, objects):
    p=tmp_path/'DocB.xml';p.write_text('<GetMetadataObjects><Objects>'+''.join(objects)+'</Objects></GetMetadataObjects>')
    return RemainingData(Resolver(analyze_sources(p,client='Example',environment='TEST'),{}))


def test_component_accounts_merge_equal_purposes_keep_different_uses_and_aliases(tmp_path):
    m=model(tmp_path,[component('W','webappsrv',[('webappsrv.dbms.admin.userid','dbadmin'),('webappsrv.dbms.userid','shared-db')]),
       component('D','sasinfrastructuredata',[('iomsrv.webinfdsvrc.userid','dbadmin')],'ServerComponent'),
       component('E','vfabrchyperc',[('vfabrchyperc.dbms.admin.userid','dbadmin'),('vfabrchyperc.server.admin.userid','monitor@saspw'),('vfabrchyperc.server.short.admin.userid','monitor')]),
       component('A','hyperagntc',[('hyperagntc.admin.userid','monitor@saspw'),('hyperagntc.short.admin.userid','monitor')]),
       component('L','620963ee-32bf-4128-bf5f-4b0df8ff90eb',[('iomsrv.workspacpool.gensrvusr.login.userid','sasrun')],'LogicalServer')])
    rows=m.identities();assert len(rows)==5
    assert sum(r['user']['value']=='dbadmin' for r in rows)==2
    monitor=next(r for r in rows if r['user']['value']=='monitor@saspw')
    assert len(monitor['user']['account_aliases'])==2
    assert not any(r['user']['value']=='monitor' for r in rows)
    assert any(r['usage']['value']=='SAS General Servers' and r['user']['value']=='sasrun' for r in rows)
    assert all(r['user']['sources'] and r['usage']['sources'] for r in rows)


def test_generic_ownership_conflicts_secrets_and_unknown_person_roles(tmp_path):
    m=model(tmp_path,[component('C','customeraddon',[('customeraddon.dbms.userid','custom-user'),('unrelated.dbms.userid','FOREIGN_SENTINEL'),
        ('customeraddon.dbms.password','SECRET_SENTINEL'),('customeraddon.admin.mail.account','contact@example.test')]),
       component('G','globalroot',[('oma.person.customrole.login.userid','custom-role-user')]),
       component('X','searchsas',[('searchsas.login.userid','first'),('searchsas.login.userid','second')])])
    rows=m.identities()
    assert any(r['usage']['value']=='Example C Database User' and r['user']['value']=='custom-user' for r in rows)
    assert next(r for r in rows if r['user']['value']=='custom-role-user')['usage']['value'] is None
    assert any(r['user']['status']=='conflict' for r in rows)
    assert not any(r['user'].get('value') in {'FOREIGN_SENTINEL','contact@example.test'} for r in rows)
    assert 'SECRET_SENTINEL' not in json.dumps(m.r.inventory)
    assert not account_note_allowed('webappsrv.dbms.admin.userid','unrelated')


def test_sas_awk_account_projection_is_synchronized():
    from scripts.sync_sas94_account_rules import sync
    sync(check=True)


def test_dynamic_sas_account_keys_use_comparisons_not_expressions_in_in_list():
    """DATA-step IN lists allow constants, not CATS function invocations."""
    import re
    from app.platforms.sas94.account_rules import sas_projection
    expression = sas_projection()
    dynamic = re.findall(r"repository_key=cats\(([^)]*)\)", expression)
    assert len(dynamic) == 8
    assert not re.search(r"\bin\s*\(\s*cats\s*\(", expression, re.I)
    # Both naming conventions must remain scoped to this component class.
    for component in ('customeraddon', 'anotheraddon'):
        projected = set()
        for clause in dynamic:
            parts = clause.split(',')
            projected.add(''.join(component if part == 'repository_class' else part.strip("'")
                                  for part in parts))
        expected = {prefix + component + '.' + suffix
                    for prefix in ('', 'webapp.')
                    for suffix in ('dbms.userid', 'db.userid', 'dbms.admin.userid', 'login.userid')}
        assert projected == expected
        assert not any(key.startswith('foreignaddon.') for key in projected)


def test_metadata_failure_header_exists_before_inventory_compilation_and_note_is_one_statement():
    from pathlib import Path
    program = (Path(__file__).resolve().parents[1] / 'collectors/sas94/Collect-SAS94-Metadata.sas').read_text()
    ready = program.index('%if &_s94m_ready=0')
    inventory = program.index('    length timestamp $32 host $256 source $512', ready)
    header = "put 'timestamp,host,phase,query_type,uri,probe,return_code,status,detail';"
    assert header in program[ready:inventory]
    note = next(line for line in program.splitlines() if '%put NOTE: Review metadata-status.csv' in line)
    assert note.count(';') == 1 and note.rstrip().endswith(';')


def test_portable_metadata_output_preserves_all_selected_account_fields_including_logical_servers(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files,parse,PREFIX
    files=metadata_files(tmp_path);expected=[]
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as f:
        writer=csv.writer(f)
        for i,(cls,keys) in enumerate(sorted(projection().items())):
            typ='LogicalServer' if cls[0].isdigit() else 'ServerComponent' if cls=='sasinfrastructuredata' else 'SoftwareComponent'
            oid='Account'+str(i);writer.writerow(PREFIX+[typ,oid,'ClassIdentifier',cls,'0','ok'])
            for j,key in enumerate(sorted(keys)):
                value='fixture-account-'+str(i)+'-'+str(j)
                writer.writerow(PREFIX+[typ,oid,'ReportProperty:'+key,value,'0','ok']);expected.append((oid,key,value))
            writer.writerow(PREFIX+[typ,oid,'ReportProperty:password','SECRET_SENTINEL','0','ok'])
        writer.writerow(PREFIX+['SoftwareComponent','Custom','ClassIdentifier','customeraddon','0','ok'])
        writer.writerow(PREFIX+['SoftwareComponent','Custom','ReportProperty:customeraddon.dbms.userid','custom-user','0','ok'])
        expected.append(('Custom','customeraddon.dbms.userid','custom-user'))
    result,facts=parse('metadata',files,salvage=True)
    assert 'SECRET_SENTINEL' not in result.stdout
    bundle=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                              {'path':'collector.json','sha256':'a'*64})
    m=RemainingData(Resolver(bundle,{}))
    for oid,key,value in expected:assert m.m.prop(oid,key)['value']==value,(oid,key)

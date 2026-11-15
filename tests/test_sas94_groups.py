"""Configured group evidence and portable query fixtures; no live SAS test."""
import csv
import json

from app.platforms.sas94.evidence import analyze_sources, _adapt_collection
from app.platforms.sas94.group_data import COMPONENT_GROUPS
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_account_rules import component


def model(tmp_path, objects):
    p=tmp_path/'groups.xml'
    p.write_text('<GetMetadataObjects><Objects>'+''.join(objects)+'</Objects></GetMetadataObjects>')
    return RemainingData(Resolver(analyze_sources(p,client='Example',environment='TEST'),{}))


def test_real_group_key_shapes_and_duplicates_keep_explicit_description(tmp_path):
    m=model(tmp_path,[component('G','globalroot',[
        ('oma.identitygroup.custom.group.name','Custom team'),
        ('oma.identitygroup.custom.group.display.name','Custom team'),
        ('oma.identitygroup.custom.group.description','Maintains the custom application.'),
        ('oma.group.legacy.display.name','Legacy team'),
        ('oma.identitygroup.unknown.group.name','Unknown purpose')]),
        component('V','bihpgrdc',[('bihpgrdc.data.builder.group','Custom team')]),
        '<IdentityGroup Id="I" Name="Custom team" Desc="Maintains the custom application."/>'])
    rows=m.metadata_groups();assert len(rows)==3
    team=next(r for r in rows if r['name']['value']=='Custom team')
    assert team['purpose']['value']=='Maintains the custom application.'
    assert len(team['name']['sources'])>=3
    assert sum(r['purpose']['value'] is None for r in rows)==2


def test_group_conflicts_and_secret_description_remain_unresolved(tmp_path):
    m=model(tmp_path,['<IdentityGroup Id="A" Name="Team" Desc="One purpose"/>',
        '<IdentityGroup Id="B" Name="Team" Desc="Different purpose"/>',
        '<IdentityGroup Id="C" Name="Private" Desc="password=SECRET_SENTINEL"/>',
        component('X','unrelated',[('vacommon.va.users.group','UNRELATED_SENTINEL')])])
    rows=m.metadata_groups();assert len(rows)==2
    assert next(r for r in rows if r['name']['value']=='Team')['purpose']['status']=='conflict'
    assert next(r for r in rows if r['name']['value']=='Private')['purpose']['value'] is None
    assert 'SECRET_SENTINEL' not in json.dumps(m.r.inventory)


def test_group_sas_awk_selectors_are_synchronized():
    from scripts.sync_sas94_group_rules import sync
    sync(check=True)


def test_portable_group_properties_and_identitygroup_description(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files,parse,PREFIX
    files=metadata_files(tmp_path)
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as f:
        w=csv.writer(f)
        w.writerow(PREFIX+['SoftwareComponent','G','ClassIdentifier','globalroot','0','ok'])
        for suffix,value in [('name','Fixture group'),('display.name','Fixture group'),('description','Recorded purpose')]:
            w.writerow(PREFIX+['SoftwareComponent','G','ReportProperty:oma.identitygroup.custom.group.'+suffix,value,'0','ok'])
        w.writerow(PREFIX+['IdentityGroup','I','Name','Direct group','0','ok'])
        w.writerow(PREFIX+['IdentityGroup','I','Desc','Direct description','0','ok'])
        for cls,keys in COMPONENT_GROUPS.items():
            w.writerow(PREFIX+['SoftwareComponent',cls,'ClassIdentifier',cls,'0','ok'])
            for key in keys:w.writerow(PREFIX+['SoftwareComponent',cls,'ReportProperty:'+key,key+' fixture','0','ok'])
    result,facts=parse('metadata',files,salvage=True)
    bundle=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                            {'path':'collector.json','sha256':'b'*64})
    m=RemainingData(Resolver(bundle,{}));rows=m.metadata_groups()
    assert any(r['name']['value']=='Fixture group' and r['purpose']['value']=='Recorded purpose' for r in rows)
    assert any(r['name']['value']=='Direct group' and r['purpose']['value']=='Direct description' for r in rows)
    assert all(m.m.prop(cls,key)['value']==key+' fixture' for cls,keys in COMPONENT_GROUPS.items() for key in keys)

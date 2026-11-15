"""Section 8 association and applicability regressions; synthetic Metadata only."""
from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.report import NS, Resolver
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render

WORKSPACE='440196D4-90F0-11D0-9F41-00A024BB830C'
METADATA='0217E202-B560-11DB-AD91-001083FF6836'


def model(tmp_path, objects):
    source=tmp_path/'DocB.xml'
    source.write_text('<GetMetadataObjects><Objects>'+objects+'</Objects></GetMetadataObjects>')
    return RemainingData(Resolver(analyze_sources(source,client='Example',environment='TEST'),{}))


def server(oid, cls=WORKSPACE, name='Custom Workspace', host='registered.example', edges=''):
    return f'''<ServerComponent Id="{oid}" Name="{name}" ClassIdentifier="{cls}">
    <AssociatedMachine><Machine Id="M{oid}" Name="{host}"/></AssociatedMachine>
    <SourceConnections><TCPIPConnection Id="C{oid}" HostName="{host}"/></SourceConnections>
    {edges}</ServerComponent>'''


def test_metadata_spawner_is_original_blank_not_a_gap(tmp_path):
    m=model(tmp_path,server('M',METADATA,'Custom Metadata'))
    row=m.balancing()[0]
    assert row['server']['value']=='Metadata Server'
    assert row['spawner']['status']=='not_applicable' and row['spawner']['sources']
    nodes,mapping=render('balancing',m)
    table=next(n for n in nodes if n.tag==etree.QName(NS['w'],'tbl'))
    cell=table.findall('w:tr',NS)[1].findall('w:tc',NS)[1]
    assert text_of(cell)=='' and not cell.findall('.//w:highlight',NS)
    assert mapping['pending_cells']==0


@pytest.mark.parametrize('direction',['forward','reverse','both'])
def test_either_explicit_edge_maps_spawner_with_source(tmp_path,direction):
    forward='<UsingComponents><ServerComponent Id="P"/></UsingComponents>' if direction!='reverse' else ''
    reverse='<UsedByComponents><ServerComponent Id="S"/></UsedByComponents>' if direction!='forward' else ''
    m=model(tmp_path,server('S',edges=forward)+f'<ServerComponent Id="P" Name="Custom Spawner" ClassIdentifier="IOM Spawner">{reverse}</ServerComponent>')
    row=m.balancing()[0]
    assert row['spawner']['value']=='Custom Spawner'
    assert row['host']['value']==row['machine']['value']=='registered.example'
    assert row['server']['value']=='SAS Workspace'
    locators=[s.get('locator','') for s in row['spawner']['sources']]
    assert any('UsingComponents' in s or 'UsedByComponents' in s for s in locators)
    assert any('AssociatedMachine' in s.get('locator','') for s in row['host']['sources'])


def test_unrelated_spawner_not_assigned_and_remote_context_not_lost(tmp_path):
    m=model(tmp_path,server('A',name='Local Context',host='local.example')+
            server('B',name='Remote Context',host='remote.example')+
            '<ServerComponent Id="P" Name="Some Spawner" ClassIdentifier="IOM Spawner"/>')
    rows=m.balancing()
    assert len(rows)==2 and {r['host']['value'] for r in rows}=={'local.example','remote.example'}
    assert all(r['spawner']['value'] is None for r in rows)
    assert render('balancing',m)[1]['pending_cells']==2


def test_multiple_spawners_retained_and_unnamed_relation_keeps_gap(tmp_path):
    edges='<UsingComponents><ServerComponent Id="P"/><ServerComponent Id="Q"/></UsingComponents>'
    objects=server('S',edges=edges)+'<ServerComponent Id="P" Name="One" ClassIdentifier="IOM Spawner"/>'
    m=model(tmp_path,objects+'<ServerComponent Id="Q" Name="Two" ClassIdentifier="IOM Spawner"/>')
    assert m.balancing()[0]['spawner']['value']=='One\nTwo'
    m=model(tmp_path,objects+'<ServerComponent Id="Q" ClassIdentifier="IOM Spawner"/>')
    row=m.balancing()[0]
    assert row['spawner']['value'] is None and row['spawner']['sources']


def test_machine_display_name_needs_connection_corroboration(tmp_path):
    objects=server('S').replace('HostName="registered.example"','HostName="different.example"')
    row=model(tmp_path,objects).balancing()[0]
    assert row['host']['value'] is None and row['machine']['value'] is None


def test_empty_metadata_keeps_explicit_section_gaps(tmp_path):
    m=model(tmp_path,'')
    assert m.balancing()==[]
    assert render('balancing',m)[1]['pending_cells']==5

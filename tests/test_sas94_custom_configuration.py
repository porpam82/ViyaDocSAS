"""Current configuration evidence never becomes an invented engagement change."""
from pathlib import Path
import json
from zipfile import ZipFile
import pytest
from app.platforms.sas94.evidence import _blank_bundle,_Output,_finish,consolidate,add_manual_answers,_adapt_collection
from app.platforms.sas94.shell_collection import ROW_KEYS
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import revise_remaining
from app.platforms.sas94.report import Resolver,generate_report
from tests.test_sas94_shell_files import parse


def reference(path,host='node-a'):
    b=_blank_bundle('Example','TEST');s={'id':'inventory-'+host,'path':'inventory-'+host+'.txt',
                                     'source_group':host,'relative_path':'inventory-'+host+'.txt','sha256':'b'*64,
                                     'status':'parsed','parser':'fixture_inventory'}
    b['sources'].append(s);out=_Output(b,s,host)
    out.record('configuration_file_references',{'path':path},line=1,evidence_class='filesystem_inventory')
    _finish(b);return b


def model(tmp_path,*,ref=True,remote=False):
    facts,_=parse('CATALINA_BASE=/customer/Web/WebAppServer/Payments14\nJVM_OPTS="-Xms2G -Xmx6G"\n',
                  'shell_env',host='node-a',source=str(tmp_path/'setenv100_1.sh'))
    facts=[{**f,'key':ROW_KEYS.get(f['key'],f['key'])} for f in facts]
    facts.append({'key':'system.hostname','value':'node-a','host':'node-a','status':'confirmed',
                  'evidence_class':'live_system','source':{'file':'/etc/hostname','sha256':'d'*64,'locator':'hostname','line':1}})
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                        {'path':'portable.json','sha256':'a'*64})
    parts=[b]
    if ref:parts.append(reference('/customer/Web/WebAppServer/Payments14/bin/setenv.sh','node-b' if remote else 'node-a'))
    return RemainingData(Resolver(consolidate(parts),{}))


def test_original_names_and_directories_are_mapped_without_claiming_changes(tmp_path):
    m=model(tmp_path);row,=m.custom('node-a')
    assert row['filename']['value']=='setenv.sh'
    assert row['directory']['value']=='/customer/Web/WebAppServer/Payments14/bin'
    assert row['type']['value']=='Current setting'
    assert row['reason']['value']=='Change not established'
    assert row['change']['value']=='xmx 6G\nxms 2G'
    observed,=m.custom_candidates('node-a')
    assert observed['current_settings']['-Xmx']['value']=='6G'
    assert observed['change_during_engagement_confirmed'] is False
    assert not m.custom('node-b')


@pytest.mark.parametrize('options',[{'ref':False},{'remote':True}])
def test_root_or_remote_inventory_alone_does_not_supply_original_file_location(tmp_path,options):
    row,=model(tmp_path,**options).custom('node-a')
    assert row['directory']['value'] is None
    assert row['filename']['value']=='setenv100_1.sh'


def test_source_snapshot_conflict_does_not_pick_an_arbitrary_instance(tmp_path):
    m=model(tmp_path);base=next(r for r in m.r.inventory['configuration'] if r.get('key')=='CATALINA_BASE')
    m.r.inventory['configuration'].append({**base,'value':'/other/Web/Unrelated'})
    row,=m.custom('node-a');assert row['directory']['value'] is None


def test_sas_cfg_values_are_candidates_not_proof_of_modification(tmp_path):
    from tests.test_sas94_shell_files import parse
    from app.platforms.sas94.evidence import _adapt_collection
    facts,_=parse('-WORK /scratch/work\n-MEMSIZE 7G\n-SORTSIZE 3G\n','cfg',host='node-a',source='/staging/sasv9_local.cfg')
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','facts':facts},
                        {'path':'capture.json','sha256':'c'*64})
    m=RemainingData(Resolver(b,{}))
    row,=m.custom('node-a');assert row['filename']['value']=='sasv9_local.cfg'
    assert row['directory']['value'] is None
    assert row['change']['value']=='-WORK /scratch/work\n-MEMSIZE 7G\n-SORTSIZE 3G'
    assert row['reason']['value'] is None
    observed,=m.custom_candidates('node-a')
    assert observed['current_settings']['MEMSIZE']['value']=='7G'


@pytest.mark.parametrize('value,expected', [('pw', False), ('pam', True), ('ldap', True), ('ext', True)])
def test_sasauth_default_pw_is_not_custom_configuration(value, expected):
    from app.platforms.sas94.custom_configuration import relevant
    row = {'key': 'methods', 'value': value}
    assert relevant('configuration', '/opt/sas/SASFoundation/9.4/utilities/bin/sasauth.conf', row) is expected


def test_sasauth_default_pw_remains_in_raw_inventory(tmp_path):
    b = _blank_bundle('Example', 'TEST')
    b['inventories']['configuration'] = [{'key':'methods', 'value':'pw',
        'status':'confirmed', 'scope':{'host':'node-a'},
        'source':{'path':'/opt/sas/SASFoundation/9.4/utilities/bin/sasauth.conf',
                  'sha256':'a'*64}}]
    assert any(r.get('key') == 'methods' and r.get('value') == 'pw'
               for rows in b['inventories'].values() if isinstance(rows, list)
               for r in rows)
    assert not RemainingData(Resolver(b, {})).custom('node-a')


def test_level_env_home_assignment_is_recovered_from_observed_component(tmp_path, monkeypatch):
    from app.platforms.sas94.custom_configuration import relevant
    b = _blank_bundle('Example', 'TEST')
    host = 'node-a'
    b['hosts'] = [{'hostname': host, 'roles': ['middle-tier']}]
    b['inventories']['discovered_components'] = [{
        'name': 'SASWebInfrastructurePlatform', 'host': host,
        'scope': {'host': host},
        'paths': {'root': '/opt/sas/sashome/SASWebInfrastructurePlatform'},
        'files': [{'path': '/opt/sas/sashome/SASWebInfrastructurePlatform/9.4/Static/wars/app.xml'}],
    }]
    b['inventories']['service_source_effects'] = [{
        'name': 'SASWebInfrastructurePlatform_HOME', 'expression': '',
        'status': 'confirmed', 'scope': {'host': host},
        'source': {'path': '/opt/sas/sasconfig/Lev1/level_env.sh', 'sha256': 'a'*64,
                   'line': 16},
    }]
    baseline_file = tmp_path / 'CONTENT_BASELINE' / 'level_env.sh' / 'variant-001' / 'level_env.sh'
    baseline_file.parent.mkdir(parents=True)
    baseline_file.write_text('SASROOT=/opt/sas/sashome/SASFoundation/9.4\n')
    monkeypatch.setenv('SAS94_BASELINE_ROOT', str(tmp_path))
    assert relevant('service_source_effects', '/opt/sas/sasconfig/Lev1/level_env.sh',
                    b['inventories']['service_source_effects'][0])
    # This assignment is standard on a Middle Tier installation. It remains
    # available in source evidence and is not published as a custom change.
    rows = RemainingData(Resolver(b, {})).custom(host)
    assert rows == []


def test_explicit_owner_change_takes_precedence_and_remains_manual(tmp_path):
    m=model(tmp_path);b=add_manual_answers(m.r.bundle,{'report.custom_changes':{
        'value':'Modification | /customer/bin | setenv.sh | -Xmx6G | Approved application sizing','host':'node-a'}})
    row,=RemainingData(Resolver(b,{})).custom('node-a')
    assert row['change']['value']=='-Xmx6G' and row['change']['status']=='provided'
    assert row['reason']['value']=='Approved application sizing'


def test_targeted_custom_revision_preserves_other_sections(tmp_path):
    m=model(tmp_path);base=tmp_path/'base.docx';generate_report(m.r.bundle,base)
    out=tmp_path/'custom.docx';result=revise_remaining(m.r.bundle,base,out,sections=['custom'])
    assert result['validation']['other_body_xml_byte_identical']
    assert [s['section'] for s in result['sections']]==['custom']
    with ZipFile(base) as a,ZipFile(out) as b:
        assert all(a.read(n)==b.read(n) for n in a.namelist() if n!='word/document.xml')


def test_environment_expressions_keep_order_without_becoming_resolved_paths(tmp_path):
    text='''export OPENSSL_PATH=/usr/lib64
export TKESSL_OPENSSL_LIB="${OPENSSL_PATH}/libssl.so.3"
export ODBCHOME=/srv/odbc
export ODBCINI=$ODBCHOME/odbc.ini
export LD_LIBRARY_PATH=$ODBCHOME/lib:$LD_LIBRARY_PATH
export ORACLE_HOME=/srv/oracle
export LD_LIBRARY_PATH=$ORACLE_HOME/lib:$LD_LIBRARY_PATH
'''
    facts,_=parse(text,'shell_env',host='node-a',source='/srv/SASFoundation/9.4/bin/sasenv_local')
    facts=[{**f,'key':ROW_KEYS.get(f['key'],f['key'])} for f in facts]
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','facts':facts}, {'path':'capture.json','sha256':'c'*64})
    m=RemainingData(Resolver(b,{}));row,=m.custom('node-a')
    assert row['change']['value'].splitlines()==[l.replace('export ','').replace('"','') for l in text.splitlines()]
    assert row['reason']['value'] is None
    assert len(b['inventories']['configuration_expressions'])==4
    assert not any('$' in r['value'] for r in b['inventories']['configuration'])
    assert all(s.get('line') for s in row['change']['sources'])


def test_metadata_directory_requires_own_trusted_peer_reference_and_inventory():
    path='/srv/Lev8/SASMeta/MetadataServer/sasv9_usermods.cfg'
    facts,_=parse('-netencryptalgorithm SSL\n-objectserverparms "protocol=bridge port=8562 trustsaspeer=\'/srv/Lev8/SASMeta/MetadataServer/trustedPeers.xml\'"\n',
                  'cfg',host='node-a',source='/staging/sasv9_usermods.cfg')
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','facts':facts}, {'path':'capture.json','sha256':'c'*64})
    m=RemainingData(Resolver(consolidate([b,reference(path)]),{}));row,=m.custom('node-a')
    assert row['directory']['value']=='/srv/Lev8/SASMeta/MetadataServer'
    assert 'port=8562' in row['change']['value']
    assert RemainingData(Resolver(b,{})).custom('node-a')[0]['directory']['value'] is None


def test_pam_extended_controls_and_arguments_survive_import():
    text='auth [default=1 ignore=ignore success=ok] pam_usertype.so isregular\nauth sufficient pam_sss.so forward_pass\n'
    facts,_=parse(text,'pam',host='node-a',source='/etc/pam.d/sasauth')
    facts=[{**f,'key':ROW_KEYS.get(f['key'],f['key'])} for f in facts]
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','facts':facts}, {'path':'capture.json','sha256':'c'*64})
    m=RemainingData(Resolver(consolidate([b,reference('/etc/pam.d/sasauth')]),{}));row,=m.custom('node-a')
    assert row['change']['value']==text.rstrip()
    assert row['directory']['value']=='/etc/pam.d'
    assert row['type']['value']=='Current setting'


def test_binding_requires_matching_snapshot_and_host(tmp_path):
    m=model(tmp_path,ref=False);c=m.custom_candidates('node-a')[0]
    binding={'copy_path':c['source_path'],'copy_sha256':c['source_sha256'], 'original_path':'/srv/web/bin/setenv.sh',
             'status':'confirmed','scope':{'host':'node-a'},'source':{'path':'owner.json','locator':'binding[0]'},'evidence_class':'operator_assertion'}
    m.r.inventory['configuration_source_bindings']=[binding]
    assert m.custom('node-a')[0]['directory']['value']=='/srv/web/bin'
    binding['copy_sha256']='0'*64
    assert m.custom('node-a')[0]['directory']['value'] is None
    binding['copy_sha256']=c['source_sha256'];binding['scope']['host']='node-b'
    assert m.custom('node-a')[0]['directory']['value'] is None


def test_setenv_reason_default_is_not_applied_to_other_jvm_configuration(tmp_path):
    from app.platforms.sas94.custom_configuration import custom_row
    m=model(tmp_path);candidate=m.custom_candidates('node-a')[0]
    candidate['filename']={**candidate['filename'],'value':'wrapper.conf'}
    assert custom_row(candidate)['reason']['value']=='Change not established'


def test_new_pam_projection_replaces_only_compatible_old_argument_omissions():
    from app.platforms.sas94.custom_configuration import setting_lines
    old={'pam_type':'auth','control':'sufficient','module':'pam_sss.so','arguments_exported':False,
         'status':'confirmed','source':{'path':'/etc/pam.d/sasauth','line':2,'sha256':'a'*64}}
    new={**old,'arguments_exported':True,'arguments':'forward_pass'}
    assert len(setting_lines([old,new]))==1
    assert setting_lines([old,new])[0]['value']=='auth sufficient pam_sss.so forward_pass'


def test_metadata_display_omits_banner_but_preserves_options_and_full_evidence(monkeypatch):
    text='/* configuration header {{literal}} */\n\n  -netencryptalgorithm "SSL"\n-sslcertloc "/srv/cert/server.pem"\n'
    monkeypatch.setenv('S94_SOURCE_BYTES',str(len(text.encode())))
    facts,_=parse(text,'cfg',host='node-a',source='/srv/MetadataServer/sasv9_usermods.cfg')
    facts=[{**f,'key':ROW_KEYS.get(f['key'],f['key'])} for f in facts]
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','facts':facts}, {'path':'capture.json','sha256':'c'*64})
    row,=RemainingData(Resolver(b,{})).custom('node-a')
    expected=text[text.index('  -netencryptalgorithm'):]
    assert row['change']['value']==expected
    assert b['inventories']['configuration_source_text'][0]['value']==text
    from app.platforms.sas94.remaining_sections import render
    from app.platforms.sas94.report import NS
    nodes,_=render('custom',RemainingData(Resolver(b,{})),'node-a')
    cell=next(n for n in nodes if n.tag.endswith('}tbl')).findall('w:tr',NS)[1].findall('w:tc',NS)[3]
    assert ''.join((n.text or '') if n.tag.endswith('}t') else '\n' for n in cell.xpath('.//w:t | .//w:br',namespaces=NS))==expected
    assert not row['change'].get('highlight')
    assert row['reason']['value'] is None


def test_observed_heap_units_and_explicit_change_review(tmp_path):
    m=model(tmp_path);c=m.custom_candidates('node-a')[0]
    from app.platforms.sas94.custom_configuration import custom_row
    c['current_settings']['-Xmx']['value']='8192m';c['current_settings']['-Xms']['value']='2048m'
    row=custom_row(c)
    assert row['change']['value']=='xmx 8192m\nxms 2048m'
    assert row['change']['highlight']
    b=add_manual_answers(m.r.bundle,{'report.custom_changes':{'host':'node-a','value':' | /srv/bin | setenv.sh | xmx 8192m | '}})
    row,=RemainingData(Resolver(b,{})).custom('node-a')
    assert row['type']['value']=='Modification' and row['reason']['value'] is None
    assert row['change']['highlight']


def test_observed_heap_lines_are_highlighted(tmp_path):
    from app.platforms.sas94.remaining_sections import render
    from app.platforms.sas94.report import NS
    nodes,_=render('custom',model(tmp_path),'node-a')
    table=next(n for n in nodes if n.tag.endswith('}tbl'))
    cell=table.findall('w:tr',NS)[1].findall('w:tc',NS)[3]
    from app.platforms.sas94.document_validation import _yellow_mask
    marked, black = _yellow_mask(cell)
    assert marked and all(marked) and all(black)
    assert ''.join((n.text or '') if n.tag.endswith('}t') else '\n' for n in cell.xpath('.//w:t | .//w:br',namespaces=NS))=='xmx 6G\nxms 2G'


@pytest.mark.parametrize('text',[
 '-WORK "/srv/contains/*literal*/path"\n',
 '/* inline comment */ -MEMSIZE 4G\n/* later banner */\n-SORTSIZE 2G\n',
])
def test_banner_removal_never_discards_inline_options_or_quoted_markers(text):
    from app.platforms.sas94.custom_configuration import usermods_display
    assert usermods_display({'value':text})['value']==text


def test_width_exception_is_limited_to_custom_configuration_table():
    from copy import deepcopy
    from lxml import etree
    from app.platforms.sas94.remaining_sections import catalog,custom_column_widths
    from app.platforms.sas94.report import NS,_format_audit
    before=next(n for n in (etree.fromstring(s.encode()) for s in catalog()['sections']['custom']['nodes']) if n.tag.endswith('}tbl'))
    after=deepcopy(before);custom_column_widths(after)
    assert _format_audit([before],[after])['status']=='passed'
    after.find('w:tr/w:tc/w:p/w:r/w:t',NS).text='Different table'
    with pytest.raises(ValueError,match='formatting differs'):_format_audit([before],[after])

def test_initial_heap_absence_requires_complete_same_file_evidence(tmp_path, monkeypatch):
    from app.platforms.sas94.custom_configuration import custom_row
    source = '/srv/agent/conf/wrapper.conf'
    content = 'wrapper.java.additional.1=-Xmx128m\n#wrapper.java.initmemory=3\n'
    monkeypatch.setenv('S94_SOURCE_BYTES', str(len(content.encode())))
    facts,_ = parse(content,'java_wrapper',host='node-a',source=source)
    b = _adapt_collection({'schema':'sas94-collection-v1','client':'Example',
                           'environment':'TEST','facts':facts}, {'path':'capture.json','sha256':'a'*64})
    candidate, = RemainingData(Resolver(b,{})).custom_candidates('node-a')
    assert custom_row(candidate)['change']['value'] == 'xmx 128m\nxms not explicitly set in this file'
    candidate['xms_absence'] = []
    row = custom_row(candidate)
    assert 'xms not established by this collection' in row['change']['value']
    assert row['change']['highlight']


def test_dynamic_file_directory_uses_the_rendered_prototype_and_local_content():
    from copy import deepcopy
    from lxml import etree
    from app.platforms.sas94.remaining_sections import catalog, custom_column_widths
    from app.platforms.sas94.report import NS, W, _format_audit
    from app.platforms.sas94.template import DEFAULT_TEMPLATE

    with ZipFile(DEFAULT_TEMPLATE) as archive:
        template = etree.fromstring(archive.read('word/document.xml'))
    # Multiple tables in the full template have the same header but different
    # vertical alignment. Repeated machine chapters all use the same source.
    spec = catalog()['sections']['custom']
    source = etree.fromstring(spec['nodes'][spec['original_indices'].index(372)].encode())
    directory = 'w:tr[2]/w:tc[2]/w:tcPr'
    width = '{'+W+'}w'
    assert source.find(directory+'/w:tcW', NS).get(width) == '2252'
    tables = []
    for length, expected in ((91, '1250'), (90, '1500')):
        table = deepcopy(source)
        table.find('w:tr[2]/w:tc[4]//w:t', NS).text = 'x'*length
        table.append(deepcopy(table.findall('w:tr', NS)[1]))
        custom_column_widths(table)
        props = table.find(directory, NS)
        assert props.find('w:tcW', NS).get(width) == expected
        assert props.find('w:vAlign', NS).get('{'+W+'}val') == 'center'
        tables.append(table)
    assert _format_audit([template], tables)['status'] == 'passed'
    for mutation in ('wrong_width', 'other_host_width', 'alignment', 'grid'):
        altered = deepcopy(tables[0])
        props = altered.find(directory, NS)
        if mutation == 'alignment':
            props.remove(props.find('w:vAlign', NS))
        elif mutation == 'grid':
            altered.find('w:tblGrid/w:gridCol', NS).set(width, '123')
        else:
            props.find('w:tcW', NS).set(width, '1500' if mutation == 'other_host_width' else '1251')
        with pytest.raises(ValueError, match='formatting differs'):
            _format_audit([template], [tables[1], altered])

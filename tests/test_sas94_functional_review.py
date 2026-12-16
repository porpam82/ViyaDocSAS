"""Owner-approved changes, exercised on isolated report fragments."""
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

from lxml import etree
from PIL import Image
import pytest

from app.documents.text_ranges import replace_paragraph, text_of
from app.platforms.sas94.cover import NS, W, translate_missing_logo
from app.platforms.sas94.custom_configuration import technical_purpose
from app.platforms.sas94.identity_data import cluster_admins, grid_accounts
from app.platforms.sas94.physical_diagram import render_pages
from app.platforms.sas94.report import _format_audit
from app.platforms.sas94.template import DEFAULT_TEMPLATE


@pytest.mark.parametrize('count,ratio,points', [
    (2, (4,1), 22), (13, (1,4), 22), (20, (1,1), 22),
    (27, (2,1), 20), (32, (1,2), 19), (37, (1,1), 18)])
def test_cover_preserves_all_products_and_proportions(count, ratio, points):
    with ZipFile(DEFAULT_TEMPLATE) as z:
        parts = {k: z.read(k) for k in z.namelist()}
    source = etree.fromstring(parts['word/document.xml'])
    tree = deepcopy(source)
    body = tree.find('w:body', NS)
    products = [deepcopy(body[13+i if i < 13 else 13]) for i in range(max(count, 13))]
    names = [f'Example solution {i}' for i in range(count)]
    for i, p in enumerate(products):
        replace_paragraph(p, names[i] if i < count else '')
    body[:] = list(body[:13]) + products + list(body[26:47])
    image = BytesIO()
    Image.new('RGB', ratio).save(image, format='PNG')
    translate_missing_logo(parts, tree, {'bytes':image.getvalue(), 'record':{'value':'Example logo'}})
    assert [text_of(p) for p in products if text_of(p)] == names
    assert {s.get('{'+W+'}val') for p in products[:count] for s in p.findall('.//w:sz', NS)} == {str(points)}
    extent = tree.find(".//wp:inline/wp:docPr[@name='customer.logo']/../wp:extent", NS)
    assert int(extent.get('cx')) / int(extent.get('cy')) == pytest.approx(ratio[0]/ratio[1], abs=.00001)
    assert _format_audit([source], [tree])['status'] == 'passed'
    from app.job_diagnostics import FormattingAuditError
    products[0].find('.//w:sz', NS).set('{'+W+'}val', '7')
    with pytest.raises(FormattingAuditError):
        _format_audit([source], [tree])


def test_cover_overflow_is_a_review_failure(monkeypatch):
    import json
    from hashlib import sha256
    from pathlib import Path
    from app.platforms.sas94.toc import measure_generated_pages
    def overflow(args, **opts):
        Path(args[-1]).write_text(json.dumps(dict(status='passed', source_unchanged=True,
            source_sha256=sha256(Path(args[2]).read_bytes()).hexdigest(), first_table_page=3)))
    monkeypatch.setattr("app.platforms.sas94.word_integrity.write_docx", lambda parts, path: path.write_bytes(parts["word/document.xml"]))
    monkeypatch.setattr('subprocess.run', overflow)
    with pytest.raises(ValueError, match='complete cover'):
        measure_generated_pages({'word/document.xml': b'<fragment/>'}, required=True)


def test_combined_roles_keep_independent_database_and_drop_versions():
    level = '/alternate/conf/Lev8'
    host = dict(hostname={'value':'data2.example.test'},
        operating_system={'value':'Microsoft Windows Server 2022 Standard'},
        roles=[dict(value='Metadata'), dict(value='Compute'), dict(value='Database', evidence_state='configured')],
        component_placement_evidence=[
            dict(type='workspace_server', paths={'context':level+'/Analytics','level':level}),
            dict(type='postgresql_data_server', paths={'level':level})],
        installed_components=[dict(value='Base SAS 9.4'),dict(value='SAS Web Server 9.52')])
    def labels():
        page, = render_pages({'hosts':[host]})
        return [r['text'] for r in page['plan']['labels']]
    assert {'SAS Application Server','SAS Metadata Server','Base SAS','SAS Web Server',
            'Microsoft Windows Server'} <= set(labels())
    assert 'Database' not in labels()
    host['roles'][-1]['corroborated_declaration'] = {'value':'Database'}
    assert 'Database' in labels()
    host['roles'] = [dict(value='Database')]
    assert 'Database' in labels()
    host['roles'] = [dict(value='Metadata')]
    assert 'Base SAS' not in labels()


def source(path, ident, host='compute4', digest='b'*64):
    return dict(id=ident, source_id=ident, collection_host=host, path=path, sha256=digest, line=4,
                hash_basis='source_content', package=dict(path='capture', sha256='d'*64))


def test_grid_purpose_requires_source_and_matching_local_context():
    directory = '/vol/cfg/Lev7/ObjectSpawner'
    script = source(directory+'/ObjectSpawner.sh', 'spawner')
    marker = source('/grid/conf/lsf.conf', 'grid')
    row = dict(status='confirmed', type='lsf_execution', scope={'host':'compute4'}, locality='local',
               identification_status='identified', evidence_class='component_discovery',
               source=marker, paths={'root':'/grid'}, files=[dict(marker, kind='file',lifecycle='runtime')])
    model = SimpleNamespace(r=SimpleNamespace(bundle={'sources':[script,marker]}, same_host=str.__eq__,
        inventory={'discovered_components':[row]}), scope=SimpleNamespace(belongs=str.__eq__,accepted={'confirmed'}))
    def purpose(text):
        reason = {'status':'not_found'}
        technical_purpose(({},dict(value=directory),dict(value='ObjectSpawner.sh'),
                          dict(value=text, sources=[script], status='confirmed'),reason),model,'compute4')
        return reason
    options = 'CMD_OPTIONS="-dnsmatch $'+'{HOSTNAME} -sspi"'
    setting = 'export SPWNNAME="Analytics Grid"\n' + options
    assert purpose(options)['highlight']
    assert purpose(setting)['value'] == 'Enable SAS Object Spawner for Grid operation.'
    assert not purpose(setting)['highlight']
    row['scope']['host'] = 'another'
    assert purpose(setting)['highlight']
    row['scope']['host'] = 'compute4'
    marker['package']['sha256'] = 'c'*64
    assert purpose(setting)['highlight']


def test_grid_assignments_require_original_current_unambiguous_declarations():
    cluster = b'Begin ClusterAdmins\n Administrators = op_one op_two # local\nEnd ClusterAdmins\n'
    assert list(cluster_admins(cluster)) == [('op_one op_two',2)]
    for raw in (cluster+cluster, b'#if TEST\n'+cluster, cluster.split(b'End')[0],
                cluster.replace(b'op_two', b'password=PRIVATE')):
        assert not list(cluster_admins(raw))
    js = source('/alternate/pm/conf/js.conf', 'js')
    lsf = source('/alternate/lsf/conf/lsf.cluster.example', 'cluster')
    catalog = {s['id']:s for s in (js,lsf)}
    facts = [dict(status='confirmed', evidence_class='file_configuration', scope={'host':'compute4'},
                  source=dict(ref), key='configuration.'+key, value=value) for ref,key,value in
             [(js,'JS_ADMINS','op_one,delegate'),(lsf,'LSF_CLUSTER_ADMINS','op_one op_two')]]
    model = SimpleNamespace(r=SimpleNamespace(facts_by_key=lambda keys:facts,same_host=str.__eq__))
    def pairs():
        return [(x['usage']['value'],x['user']['value']) for x in grid_accounts(model,catalog)]
    assert pairs()==[('Process Manager Administrator','op_one'),('Process Manager Administrator','delegate'),
                     ('LSF Cluster Administrator','op_one'),('LSF Cluster Administrator','op_two')]
    facts[0]['source']['sha256'] = 'f'*64
    facts.append(dict(facts[1], value='different'))
    assert not pairs()
    facts.pop()
    facts[1]['value'] = 'unsafe,token=PRIVATE'
    assert not pairs()


@pytest.mark.parametrize('filename,hosted', [('jdbc.properties',False),('postgresql.conf',True)])
def test_database_placement_needs_server_evidence(filename, hosted):
    from tests.test_sas94_architecture import example, model
    bundle = example('db-tester')
    root = '/alternate/Level/Data'
    ref = source(root+'/'+filename, 'database',host='db-tester')
    bundle['inventories']['discovered_components'] = [dict(
        type='postgresql_data_server', source=ref, status='confirmed', locality='local',
        evidence_class='component_discovery', identification_status='identified',
        paths={'root':root}, scope={'host':'db-tester'},
        files=[dict(ref, kind='file',lifecycle='runtime',status='completed')])]
    assert ('Database' in [item['value'] for item in model(bundle)['hosts'][0]['roles']]) == hosted

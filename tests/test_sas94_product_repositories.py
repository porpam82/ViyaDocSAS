"""Repository mappings use configuration evidence, not original example values."""
import csv
import hashlib
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources, consolidate, _adapt_collection
from app.platforms.sas94.product_repositories import RepositoryData, render, revise_repositories, METADATA_CLASS
from app.platforms.sas94.report import Resolver, generate_report, NS
from tests.test_sas94_key_configuration import sample


def docb(tmp_path, properties, host='node-a', associated=False):
    root = etree.Element('GetMetadataObjects'); objects = etree.SubElement(root, 'Objects')
    deployment = etree.SubElement(objects, 'SoftwareComponent', Id='D', ClassIdentifier='levdirroot')
    etree.SubElement(etree.SubElement(deployment, 'Notes'), 'TextStore', Id='TD',
                     StoredText='os.localhost.fqdn.host.name=' + host)
    owner = etree.SubElement(objects, 'SoftwareComponent', Id='VA', ClassIdentifier='bihpgrdc', Name='VA')
    if associated:
        etree.SubElement(etree.SubElement(owner, 'AssociatedMachine'), 'Machine', Id='M', DNSName=host)
    etree.SubElement(etree.SubElement(owner, 'Notes'), 'TextStore', Id='TVA', StoredText=properties)
    path = tmp_path / 'DocB.xml'; path.write_bytes(etree.tostring(root))
    return analyze_sources(path, client='Example', environment='TEST')


def test_explicit_custom_paths_sources_and_secret_omission(tmp_path):
    b = docb(tmp_path, 'password=PRIVATE_SENTINEL\n'
             'bihpgrdc.autoload.CustomerFeed.dir=/custom/feeds/CustomerFeed\n'
             'bihpgrdc.autoload.dir=/custom/feed-root\n'
             'bihpgrdc.autoload.password.dir=/PRIVATE_SENTINEL\n'
             'unrelated.setting=/PRIVATE_SENTINEL\n')
    assert 'PRIVATE_SENTINEL' not in json.dumps(b)
    rows = RepositoryData(Resolver(consolidate([sample(), b]), {})).rows('node-a')
    assert {r['path']['value'] for r in rows} == {'/custom/feeds/CustomerFeed', '/custom/feed-root'}
    for row in rows:
        assert row['path']['status'] == 'confirmed'
        e = row['evidence'][0]
        assert e['source']['locator'].endswith('/@StoredText')
        assert e['source']['sha256'] == hashlib.sha256((tmp_path / 'DocB.xml').read_bytes()).hexdigest()
        assert e['property_line'] in {2, 3}
        assert e['existence_verified'] is False


@pytest.mark.parametrize('associated', [False, True])
def test_multi_machine_needs_explicit_owner_not_deployment_or_query_host(tmp_path, associated):
    b = docb(tmp_path, 'bihpgrdc.autoload.dir=/a/repository', associated=associated)
    model = RepositoryData(Resolver(consolidate([sample(topology='Multi-Machine Deployment'),
                          sample('node-b', topology='Multi-Machine Deployment'), b]), {}))
    assert bool(model.rows('node-a')[0]['path'].get('value')) is associated
    assert model.rows('node-b')[0]['path'].get('value') is None
    assert len(model.mapping()['unassigned_properties']) == (0 if associated else 1)


def test_conflicting_duplicates_are_not_silently_selected(tmp_path):
    b = docb(tmp_path, 'bihpgrdc.autoload.dir=/one\nbihpgrdc.autoload.dir=/two\n')
    model = RepositoryData(Resolver(consolidate([sample(), b]), {}))
    row, = model.rows('node-a')
    assert row['path']['status'] == 'conflict' and row['path']['value'] is None
    assert row['path']['candidates'] == ['/one', '/two']
    nodes, _, _ = render(model, 'node-a')
    # The December 2026 owner amendment omits optional unresolved locations
    # from this technical table; the conflict and candidates remain above.
    assert not any(n.tag.endswith('tbl') for n in nodes)
    assert model.report_rows('node-a') == []
    assert model.mapping()['hosts'][0]['omitted_rows'][0]['row']['path']['status'] == 'conflict'
    assert model.mapping()['hosts'][0]['status'] == 'partial'


def test_local_configuration_conflict_with_unique_metadata_owner_is_visible(tmp_path):
    b = docb(tmp_path, 'bihpgrdc.autoload.dir=/metadata/path')
    local = tmp_path / 'sascfg.response'
    local.write_text('bihpgrdc.autoload.dir=/local/path\n')
    local_bundle = analyze_sources(local, client='Example', environment='TEST',
                                   source_bindings={local.name: 'node-a'})
    model = RepositoryData(Resolver(consolidate([sample(), b, local_bundle]), {}))
    row, = model.rows('node-a')
    assert row['path']['status'] == 'conflict'
    assert set(row['path']['candidates']) == {'/metadata/path', '/local/path'}


@pytest.mark.parametrize('multi', [False, True])
def test_generation_preserves_other_sections_and_original_prose(tmp_path, multi):
    bundle = consolidate([sample(topology='Multi-Machine Deployment' if multi else 'Single Machine Deployment'),
                          docb(tmp_path, 'bihpgrdc.autoload.dir=/custom/repository', associated=multi)])
    if multi:
        bundle = consolidate([bundle, sample('node-b', topology='Multi-Machine Deployment')])
    base = tmp_path / 'base.docx'; result = generate_report(bundle, base)
    assert result['product_repositories_mapping']['hosts'][0]['rows']
    target = tmp_path / 'revised.docx'; review = revise_repositories(bundle, base, target)
    assert review['validation']['other_body_xml_byte_identical']
    assert review['validation']['other_zip_members_byte_identical']
    with ZipFile(base) as old, ZipFile(target) as new:
        assert all(old.read(n) == new.read(n) for n in old.namelist() if n != 'word/document.xml')
        body = list(etree.fromstring(new.read('word/document.xml')).find('w:body', NS))
        start = next(i for i,n in enumerate(body) if text_of(n).strip() == 'Configuration Details')
        i = next(i for i in range(start+1,len(body)) if text_of(body[i]).startswith('SAS Product Repositories ('))
        assert text_of(body[i+1]) == ('The following table contains a list of SAS product repositories that were '
                                      'created during the SAS Installation engagement. This table is sorted by SAS Product Name.')
        assert '/custom/repository' in text_of(body[i+3])
        assert 'D:' not in text_of(body[i+3]) and 'SASAMLPRD' not in text_of(body[i+3])


def test_collector_sas_projection_import_and_unapproved_fields(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files, parse, PREFIX
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', newline='') as f:
        writer = csv.writer(f)
        for attr, value in [('ClassIdentifier', 'bihpgrdc'), ('Name', 'VA'),
                            ('RepositoryPath:bihpgrdc.autoload.Payments.dir', '/custom/payments'),
                            ('StoredText', 'PRIVATE_SENTINEL'),
                            ('RepositoryPath:bihpgrdc.autoload.password.dir', '/PRIVATE_SENTINEL')]:
            writer.writerow([PREFIX[0], 'node-a', 'METADATA_GETATTR TextStore:TVA StoredText; property_line=3',
                             'SoftwareComponent', 'VA', attr, value, '0', 'ok'])
    result, facts = parse('metadata', files, salvage=True)
    assert 'PRIVATE_SENTINEL' not in result.stdout
    imported = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                                 'hostname': 'node-a', 'facts': facts},
                                {'path': 'collector.json', 'sha256': 'a' * 64})
    # Synthetic collector output explicitly identifies the query session host.
    model = RepositoryData(Resolver(consolidate([sample(), imported]), {}))
    row, = [r for r in model.records if r.get('property') == 'bihpgrdc.autoload.Payments.dir']
    assert row['path'] == '/custom/payments'
    assert 'TextStore:TVA' in row['record_source']
    assert row['query_host'] == 'node-a' and row['registered_host'] is None


def test_actual_posix_shell_local_properties_feed_repository_resolver(tmp_path):
    from tests.test_sas94_shell_entry import package, run, tools_path
    from tests.test_sas94_discovery import write
    config = tmp_path / 'custom-config' / 'Lev9'
    path = write(config, 'Utilities/configuration.properties',
                 'svrbakupevm.shared.vault.dir=/custom/backups\n'
                 'iomsrv.httpserver.repository.dir=/custom/content\n'
                 'iomsrv.metadatasrv.backup.dir=/custom/metadata-backups\n'
                 'bihpgrdc.autoload.CustomerFeed.dir=/custom/feed\npassword=PRIVATE_SENTINEL\n')
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    result, output = run(tmp_path, '--config-root', config, '--roles', 'metadata',
                         '--skip-sas', tools=tools_path(tmp_path, optional=('sha256sum',)), timeout=60)
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(output)
    assert archives and bundle['package_verification']['verified']
    model = RepositoryData(Resolver(bundle, {}))
    rows = model.rows(bundle['hosts'][0]['hostname'])
    assert {r['path']['value'] for r in rows} == {'/custom/backups', '/custom/content', '/custom/feed', '/custom/metadata-backups'}
    assert all(r['path']['status'] == 'confirmed' and r['path']['sources'] for r in rows)
    assert all('PRIVATE_SENTINEL' not in p.read_text() for p in directory.rglob('*') if p.is_file())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


@pytest.mark.parametrize('associated', [False, True])
def test_metadata_backup_note_uses_explicit_path_and_host_not_a_default(tmp_path, associated):
    root = etree.Element('GetMetadataObjects'); objects = etree.SubElement(root, 'Objects')
    logical = etree.SubElement(objects, 'LogicalServer', Id='L', Name='Custom Metadata', ClassIdentifier=METADATA_CLASS.upper())
    etree.SubElement(etree.SubElement(logical, 'UsingComponents'), 'ServerComponent', Id='S')
    server = etree.SubElement(objects, 'ServerComponent', Id='S', ClassIdentifier=METADATA_CLASS.upper())
    if associated:
        etree.SubElement(etree.SubElement(server, 'AssociatedMachine'), 'Machine', Id='M', DNSName='node-b')
    etree.SubElement(etree.SubElement(logical, 'Notes'), 'TextStore', Id='T',
                     StoredText='password=PRIVATE_SENTINEL\niomsrv.metadatasrv.backup.dir=/customer/backups/metadata/Lev9\n')
    p = tmp_path / 'DocB.xml'; p.write_bytes(etree.tostring(root))
    b = analyze_sources(p, client='Example', environment='TEST')
    assert 'PRIVATE_SENTINEL' not in json.dumps(b)
    record, = b['inventories']['product_repositories']
    assert record['property_line'] == 2 and record['directory_purpose'] == 'metadata_backup'
    assert record['source']['locator'].endswith('/LogicalServer/Notes/TextStore/@StoredText')
    bundle = consolidate([sample(topology='Multi-Machine Deployment'),
                          sample('node-b', topology='Multi-Machine Deployment'), b])
    model = RepositoryData(Resolver(bundle, {}))
    assert model.rows('node-a')[0]['path'].get('value') is None
    row, = model.rows('node-b')
    assert row['path'].get('value') == ('/customer/backups/metadata/Lev9' if associated else None)
    if associated:
        assert row['product'] == 'SAS Metadata Server' and row['path']['status'] == 'confirmed'
        assert record['host_association_sources']
    else:
        assert len(model.mapping()['unassigned_properties']) == 1


@pytest.mark.parametrize('query_type,identifier,accepted', [
    ('LogicalServer', METADATA_CLASS.upper(), True),
    ('LogicalServer', 'unrelated-class', False),
    ('SoftwareComponent', METADATA_CLASS, False),
])
def test_metadata_backup_collector_projection_is_typed_and_host_scoped(tmp_path, query_type, identifier, accepted):
    from tests.test_sas94_shell_sas import metadata_files, parse, PREFIX
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', newline='') as f:
        w = csv.writer(f)
        for kind, uri, attr, value in [
            (query_type, 'L', 'ClassIdentifier', identifier),
            (query_type, 'L', 'RepositoryPath:iomsrv.metadatasrv.backup.dir', '/customer/metadata-backups'),
            ('ServerComponent', 'S', 'ClassIdentifier', METADATA_CLASS.upper()),
            ('Machine', 'M', 'DNSName', 'node-b'),
        ]:
            w.writerow(PREFIX + [kind, uri, attr, value, '0', 'ok'])
    with (tmp_path / 'metadata-associations.csv').open('a', newline='') as f:
        w = csv.writer(f)
        w.writerow(PREFIX + [query_type, 'L', 'UsingComponents', 'S'])
        w.writerow(PREFIX + ['ServerComponent', 'S', 'AssociatedMachine', 'M'])
    result, facts = parse('metadata', files, salvage=True)
    imported = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                                  'hostname': 'node-a', 'facts': facts}, {'path': 'collector.json', 'sha256': 'b' * 64})
    model = RepositoryData(Resolver(consolidate([sample(topology='Multi-Machine Deployment'),
                           sample('node-b', topology='Multi-Machine Deployment'), imported]), {}))
    found = [r for r in model.records if r.get('property') == 'iomsrv.metadatasrv.backup.dir']
    assert bool(found) is accepted
    if accepted:
        assert found[0]['registered_host'] == 'node-b'
        assert model.rows('node-b')[0]['path']['value'] == '/customer/metadata-backups'
        assert model.rows('node-a')[0]['path'].get('value') is None

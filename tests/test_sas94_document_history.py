"""Document-control provenance and isolation from installation data."""
from zipfile import ZipFile

from lxml import etree

from app.platforms.sas94.document_history import resolve_history, history_mapping, revise_document_history
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.documents.text_ranges import text_of
from app.documents.word import table_span
from tests.test_sas94_software_order import bundle


def test_history_uses_requested_defaults_but_never_invents_extraction_dates_or_authors(tmp_path):
    data = bundle(tmp_path)
    resolver = Resolver(data, {})
    resolver.now = '2026-11-05T00:00:00Z'
    mapping = history_mapping(resolver)
    assert mapping['template_page'] == 6 and mapping['section_id'] == 'document-history'
    assert sum(f['record']['status'] == 'not_found' for f in mapping['fields']) == 4
    assert resolve_history(resolver, 'document.status')['value'] == 'Draft — for review'
    assert resolve_history(resolver, 'document.reviewers[].date')['value'] is None
    assert resolve_history(resolver, 'document.author')['value'] is None
    assert resolve_history(resolver, 'document.reviewers[].version')['value'] == '1.00'
    assert resolve_history(resolver, 'document.distribution[].recipient')['value'] == 'SAS Project Team\nExample Customer Project Team'


def test_explicit_document_control_values_retain_attribution(tmp_path):
    resolver = Resolver(bundle(tmp_path), {'document.author': {'value': 'Report Owner',
        'provided_by': 'customer contact', 'source': {'path': '/answers.json', 'locator': 'answer:document.author'}}})
    record = resolver.resolve('document.author', {})
    assert record['value'] == 'Report Owner' and record['status'] == 'provided'
    assert record['sources'][0]['provided_by'] == 'customer contact'
    reviewer = resolve_history(resolver, 'document.reviewers[].name')
    assert reviewer['value'] == record['value']
    assert reviewer['sources'] == record['sources']
    assert reviewer['mapped_from'] == 'document.author'


def test_history_revision_changes_only_original_three_tables(tmp_path):
    data = bundle(tmp_path / 'inputs')
    base, result = tmp_path / 'base.docx', tmp_path / 'history.docx'
    generate_report(data, base)
    review = revise_document_history(data, base, result, manual_answers={'document.author': 'Report Owner'})
    assert review['validation']['changed_tables'] == ['T02', 'T03', 'T04']
    with ZipFile(base) as b, ZipFile(result) as r:
        for name in b.namelist():
            if name != 'word/document.xml':
                assert b.read(name) == r.read(name)
        before, after = b.read('word/document.xml'), r.read('word/document.xml')
        for i in (3, 2, 1):
            a, z = table_span(before, i); before = before[:a] + b'<w:tbl></w:tbl>' + before[z:]
            a, z = table_span(after, i); after = after[:a] + b'<w:tbl></w:tbl>' + after[z:]
        assert before == after
        tables = etree.fromstring(r.read('word/document.xml')).find('w:body', NS).findall('w:tbl', NS)
        text = ''.join(text_of(t) for t in tables[1:4])
        assert 'Report Owner' in text and 'Draft — for review' in text and 'Por confirmar' not in text
        assert sum(len(t.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) for t in tables[1:4]) == 3


def test_full_generation_publishes_history_and_order_as_distinct_sections(tmp_path):
    data = bundle(tmp_path / 'inputs')
    result = generate_report(data, tmp_path / 'report.docx')
    assert result['document_history_mapping']['template_page'] == 6
    assert result['software_order_mapping']['template_page'] == 7
    with ZipFile(tmp_path / 'report.docx') as z:
        tables = etree.fromstring(z.read('word/document.xml')).find('w:body', NS).findall('w:tbl', NS)
        assert sum(len(t.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) for t in tables[1:4]) == 5


def test_default_dates_are_english_extraction_month_and_yellow_in_both_paths(tmp_path):
    from app.platforms.sas94.document_history import report_filename
    data = bundle(tmp_path / 'inputs')
    answers = {'document.collection_date': {'value': '2026-11-05', 'provided_by': 'report owner',
               'source': {'path': '/context.json', 'locator': 'document.collection_date'}}}
    resolver = Resolver(data, answers)
    month = resolve_history(resolver, 'document.reviewers[].date')
    assert month['value'] == 'November 2026'
    assert month['highlight'] and month['validation_status'] == 'pending_visual_review'
    assert month['sources'][0]['path'] == '/context.json'
    title = resolve_history(resolver, 'document.name')['value']
    filename = report_filename(resolver)
    assert filename == title + '.docx'
    assert title == 'SAS® 9.4 Example Customer - Test - Post-Engagement Implementation Report v1.00'
    result = tmp_path / filename
    generate_report(data, result, manual_answers=answers)
    revised = tmp_path / 'revised' / filename
    revise_document_history(data, result, revised, manual_answers=answers)
    for path in (result, revised):
        with ZipFile(path) as z:
            tables = etree.fromstring(z.read('word/document.xml')).find('w:body', NS).findall('w:tbl', NS)
            assert text_of(tables[1].findall('w:tr', NS)[1].findall('w:tc', NS)[1]) == path.stem
            assert len(tables[3].findall('w:tr', NS)) == 3
            recipients = [text_of(r.findall('w:tc', NS)[2]) for r in tables[3].findall('w:tr', NS)[1:]]
            assert recipients == ['SAS Project Team', 'Example Customer Project Team']
            for table in tables[2:4]:
                for row in table.findall('w:tr', NS)[1:]:
                    cells = row.findall('w:tc', NS)
                    assert text_of(cells[0]) == '1.00'
                    assert text_of(cells[1]) == 'November 2026'
                    assert cells[1].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)
    assert month['status'] == 'generated'  # not a completed human review


def test_latest_collected_month_keeps_all_tier_sources(tmp_path):
    data = bundle(tmp_path)
    sample = data['facts'][0]
    data['facts'] += [dict(sample, key='document.collection_date', value=value, evidence_class='collection_execution')
                      for value in ('2026-10-31', '2026-11-01')]
    record = resolve_history(Resolver(data, {}), 'document.reviewers[].date')
    assert record['value'] == 'November 2026' and len(record['sources']) == 2
    assert record['validation_status'] == 'pending_visual_review'


def test_shell_author_and_extraction_date_feed_document_control_without_python(tmp_path):
    from tests.test_sas94_shell_entry import run, package
    result, output = run(tmp_path, '--offline', '--document-author', 'Named Consultant')
    assert result.returncode == 0, result.stderr
    _, _, data = package(output)
    author = resolve_history(Resolver(data, {}), 'document.author')
    assert author['value'] == 'Named Consultant'
    assert author['sources'][0]['path'] == 'operator_prompt'
    assert author['status'] == 'provided'
    fact = next(f for f in data['facts'] if f['key'] == 'document.author')
    assert fact['scope']['host'] is None and fact['evidence_class'] == 'manual_user'
    date = next(f for f in data['facts'] if f['key'] == 'document.collection_date')
    assert date['scope']['host'] is None and date['source']['command']
    rendered = resolve_history(Resolver(data, {}), 'document.distribution[].date')
    assert rendered['highlight'] and rendered['raw_collection_date'][:10] == date['value']

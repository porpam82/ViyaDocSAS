"""Collector session settings must not become operational server claims."""
from zipfile import ZipFile

from lxml import etree

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import _Output, _finish, _identifier
from app.platforms.sas94.general_summary import SummaryData, revise_summary
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_general_summary import sample


CONFIG = '/private/collector-run/safe-batch.cfg'
WORK = '/private/collector-run/session-work'
NOTE = 'Collector batch session only; active server configuration not verified.'


def session_bundle():
    bundle = sample()
    source = {'id': _identifier('isolated-runtime-scope'), 'path': '/capture/runtime-options.csv',
              'relative_path': 'runtime-options.csv', 'source_group': 'isolated-runtime',
              'sha256': 'c' * 64, 'parser': 'synthetic_runtime', 'status': 'parsed', 'bytes': 100}
    bundle['sources'].append(source)
    out = _Output(bundle, source)
    out.fact('sas.paths.batch_config', CONFIG, host='node-a', locator='selected batch configuration',
             evidence_class='live_system')
    out.fact('sas.paths.foundation_config', '/installed/SASFoundation/9.4/sasv9.cfg', host='node-a',
             locator='Foundation configuration exists', evidence_class='live_system')
    for key, value in [('CONFIG', CONFIG), ('WORK', WORK), ('MEMSIZE', '487654321'), ('CPUCOUNT', '61')]:
        out.fact('configuration.' + key, value, host='node-a', locator='GETOPTION:' + key,
                 evidence_class='sas_session')
    out.record('libraries', {'name': 'Private runtime WORK', 'libref': 'WORK', 'engine': 'V9', 'path': WORK},
               host='node-a', locator='SASHELP.VLIBNAM: assigned in this session', evidence_class='sas_session')
    _finish(bundle)
    return bundle


def document_text(path):
    with ZipFile(path) as archive:
        return text_of(etree.fromstring(archive.read('word/document.xml')))


def test_selected_batch_config_retains_raw_provenance_and_explicit_scope():
    bundle = session_bundle()
    record = SummaryData(Resolver(bundle, {})).resolve('sas_configuration_file', 'node-a')
    assert record['value'] == record['raw_value'] == CONFIG
    assert record['evidence_scope'] == 'collector_batch_session'
    assert record['scope_note'] == NOTE
    assert record['sources'] and record['fact_ids']
    assert SummaryData(Resolver(bundle, {})).resolve('sas_configuration_file', 'another-host')['value'] is None


def test_full_and_targeted_word_qualify_batch_config_without_runtime_library_claims(tmp_path):
    bundle = session_bundle()
    full, targeted = tmp_path / 'full.docx', tmp_path / 'targeted.docx'
    generated = generate_report(bundle, full)
    provenance = next(row for row in generated['provenance']['substitutions']
                      if row['normalized_field'] == 'servers[].summary.sas_configuration_file')
    assert provenance['value'] == CONFIG
    assert provenance['rendered'] == CONFIG + '\n' + NOTE
    revised = revise_summary(bundle, full, targeted)
    assert revised['validation']['other_body_xml_byte_identical']
    for path in (full, targeted):
        text = document_text(path)
        assert CONFIG in text and NOTE in text
        assert WORK not in text and 'Private runtime WORK' not in text
        assert '487654321' not in text
        with ZipFile(path) as archive:
            root = etree.fromstring(archive.read('word/document.xml'))
        cpu = next(row for row in root.findall('.//w:tr', NS)
                   if text_of(row.find('w:tc', NS)) == 'CPU Count')
        assert text_of(cpu.findall('w:tc', NS)[1]) == '4 cores'
    # Session observations remain available in the evidence inventory.
    assert any(row.get('path') == WORK for row in bundle['inventories']['libraries'])
    assert any(f['key'] == 'configuration.MEMSIZE' and f['value'] == '487654321' for f in bundle['facts'])

"""Independent review: one known library location cannot conceal another gap."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.document_validation import _yellow_mask
from app.platforms.sas94.report import MISSING, NS, generate_report
from tests.test_sas94_library_locations import model


@pytest.mark.parametrize('scenario', ['missing_directory', 'conflicting_directory'])
def test_unresolved_library_member_cannot_disappear_from_word_location(tmp_path, scenario):
    def change(xml):
        if scenario == 'missing_directory':
            return xml.replace('DirectoryName="/data/disputed"', '')
        return xml.replace('</Objects>',
                           '<Directory Id="P1" DirectoryName="/data/conflicting"/></Objects>')

    data = model(tmp_path, paths=('/data/known', '/data/disputed'), xml_transform=change)
    assert data.m.attr('P1', 'DirectoryName').get('value') is None
    output = tmp_path / (scenario + '.docx')
    result = generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    table = next(table for table in document.findall('.//w:tbl', NS)
                 if [text_of(cell).strip() for cell in table.find('w:tr', NS).findall('w:tc', NS)]
                 == ['SAS Library', 'SAS Engine', 'Location/Connection'])
    row = next(row for row in table.findall('w:tr', NS)[1:]
               if text_of(row.findall('w:tc', NS)[0]).strip() == 'Finance - DATA')
    cell = row.findall('w:tc', NS)[2]
    text = text_of(cell)
    assert '/data/known' in text
    assert MISSING in text
    marked, _ = _yellow_mask(cell)
    known = text.index('/data/known')
    unknown = text.index(MISSING)
    assert not any(marked[known:known + len('/data/known')])
    assert all(marked[unknown:unknown + len(MISSING)])
    assert any(issue.get('section') == 'libraries'
               for issue in result['remaining_sections_mapping']['issues'])
    assert result['validation']['document_validation']['publication_status'] == 'valid_draft'


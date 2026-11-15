from app.platforms.viya4.product_table import template_tables
import json
import os
from pathlib import Path
from zipfile import ZipFile

import pytest
from lxml import etree

from app.platforms.viya4.collector import extract
from app.platforms.viya4.report import generate, text_of, NS


@pytest.mark.private_fixture
def test_reference_openshift_package_end_to_end(tmp_path, pytestconfig):
    reference = pytestconfig.rootpath / 'cases' / 'viya4' / 'openshift-regression' / 'input' / 'CS0000000_20260623_011339.tgz'
    path = Path(os.environ['VIYA_SAMPLE_TGZ']) if os.environ.get('VIYA_SAMPLE_TGZ') else reference
    if not path.exists():
        pytest.skip('No local reference collection; customer archives are not stored in Git.')
    extracted=extract(path)
    assert extracted['summary']['platform']=='OpenShift'
    assert len(extracted['facts'])>=20
    assert extracted['facts']['identity.ldap.protocol']['value']=='LDAP'
    assert extracted['facts']['deployment.sas_work']['status']=='review'
    assert extracted['kustomization']['status']=='review'
    assert extracted['facts']['urls.studio']['status'] in {'observed', 'review'}
    assert 'PRIVATE KEY-----' not in json.dumps(extracted)
    output=tmp_path/'actual-report.docx'
    generate(extracted,{},output)
    with ZipFile(output) as z:
        root=etree.fromstring(z.read('word/document.xml'))
        tables=template_tables(root)
        protocol_row = next(row for row in tables[7].findall('w:tr', NS)
                            if text_of(row.find('w:tc', NS)) == 'Protocol')
        protocol_paragraphs = [text_of(p) for p in protocol_row.findall('w:tc', NS)[1].findall('w:p', NS)]
        assert 'LDAP' in protocol_paragraphs
        assert 'LDAPS' not in protocol_paragraphs
        assert len(tables[9].findall('w:tr',NS)) == 15  # Read-only template account table.
        assert '[KUSTOMIZATION NOT PROVIDED]' not in text_of(root)
        assert 'PRIVATE KEY-----' not in text_of(root)

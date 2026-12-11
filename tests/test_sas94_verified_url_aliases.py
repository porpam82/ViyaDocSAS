"""Metadata/registry verified aliases; common endpoints alone are insufficient."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.product_names import canonical_name, normalize_product_record, application_entry
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver, generate_report, NS
from tests.test_sas94_key_configuration import sample


ALIASES=[
    ('Logon Manager 9.4','SAS Logon Manager'),
    ('Preferences Manager 9.4','SAS Preferences Manager'),
    ('Stored Process Web App 9.4','SAS Stored Process Web Application'),
    ('SAS Time Series Studio Mid Tier','SAS Time Series Studio Mid-Tier'),
    ('Web Administration Console 9.4','SAS Web Administration Console'),
]


@pytest.mark.parametrize('alias,canonical',ALIASES)
def test_source_verified_alias_has_one_canonical_label(alias,canonical):
    assert canonical_name(alias)==canonical
    record={'value':alias,'status':'confirmed','sources':[{'path':'synthetic.xml','line':3}],
            'fact_ids':['synthetic-name'],'highlight':False}
    before=deepcopy(record)
    normalized=normalize_product_record(record)
    assert record==before and normalized['value']==canonical
    assert normalized['sources']==record['sources'] and not normalized['highlight']
    assert normalized['naming_audit'][0]['original_value']==alias
    record['evidence_class']='supplied_license'
    assert normalize_product_record(record)==record


@pytest.mark.parametrize('name',[
    'Logon Manager 9.4 Custom','Preferences Manager 9.4 - Customer',
    'Stored Process Web App 9.4 API','Web Administration Console 9.4 Extension',
    'SAS Time Series Studio','SAS Time Series Studio Server',
    'SAS Forecast Server','SAS Forecast Server Mid-Tier',
    'SAS Visual Analytics Services','Visual Analytics Hyperlink Service 7.5',
])
def test_distinct_or_custom_components_remain_distinct(name):
    assert canonical_name(name)==name


def alias_bundle():
    bundle=sample()
    bundle['sources'].append({'id':'synthetic-endpoints','path':'synthetic-endpoints.xml',
                              'sha256':'a'*64,'parser':'synthetic_fixture'})
    bundle['inventories']['endpoints']=[]
    for index,(alias,canonical) in enumerate(ALIASES):
        for line,name in enumerate((alias,canonical),1):
            bundle['inventories']['endpoints'].append({
                'product':name,'url':f'http://node-a:7980/component{index}',
                'status':'confirmed','fact_id':f'endpoint-{index}-{line}',
                'source':{'source_id':'synthetic-endpoints','path':'synthetic-endpoints.xml',
                          'sha256':'a'*64,'line':index*2+line}})
    return bundle


def test_canonical_url_dedup_retains_both_sources_and_no_war_is_invented():
    bundle=alias_bundle()
    before=deepcopy(bundle)
    rows=RemainingData(Resolver(bundle,{})).urls()
    assert bundle==before and len(rows)==5
    for row in rows:
        assert len(row['product']['sources'])==2
        assert len(row['url']['sources'])==2
        assert len(row['product']['fact_ids'])==2
        assert row['product']['naming_audit']
        assert row['url']['status']=='confirmed' and not row['url'].get('highlight')
    assert application_entry('tsxmid')=={}
    assert application_entry('sas.timeseriesstudio.war')=={}


def test_actual_word_table_contains_each_canonical_endpoint_once_without_yellow(tmp_path):
    output=tmp_path/'verified-aliases.docx'
    generate_report(alias_bundle(),output)
    with ZipFile(output) as package:
        root=etree.fromstring(package.read('word/document.xml'))
    table=next(table for table in root.findall('.//w:tbl',NS)
               if tuple(text_of(cell) for cell in table.findall('w:tr',NS)[0].findall('w:tc',NS))
                  ==('SAS Product','URL'))
    rows=table.findall('w:tr',NS)[1:]
    assert len(rows)==5
    assert {text_of(row.find('w:tc',NS)) for row in rows}=={name for _,name in ALIASES}
    assert not table.findall('.//w:highlight',NS)

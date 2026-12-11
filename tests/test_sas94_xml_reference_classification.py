"""Reference exclusion needs a complete schema/location proof, not a filename."""
import json
import os
import subprocess

import pytest

from tests.test_sas94_essential_xml import engine_command
from tests.test_sas94_shell_files import HELPER, PARSER, parse


WAR = '/synthetic/Lev7/Web/WebAppServer/Custom_3/sas_webapps/vendor.tool.war/WEB-INF/classes/node.xml'
DOC = '/synthetic/Lev7/Web/geode/javadoc/javadoc-images/example-cache.xml'
NODE = '''<!DOCTYPE Component SYSTEM "file:///NEVER_READ_PRIVATE_DTD">
<Component type="model" name="node" icon="node.png" resource="node.properties">
 <PropertyDescriptors><Property name="Port" type="String" initial="PRIVATE_DEFAULT">
  <Control><Dialog class="editor"><![CDATA[PRIVATE_CODE_AND_TEXT]]></Dialog></Control>
 </Property></PropertyDescriptors>
</Component>'''
THEME = '''<Themes><Theme name="standard"><Styles><StyleSheet file="theme.css"/></Styles>
<Templates><Template name="page" file="page.html"/></Templates>
<Images><Image name="icon" file="icon.png"/></Images></Theme></Themes>'''
VALIDATION = '''<Validation><SASLibrary><Attributes><Name ValidationType="regex"
ValidationValue="PRIVATE_PATTERN" ErrorMsg="PRIVATE_ERROR"/></Attributes></SASLibrary></Validation>'''
CACHE = '''<cache xmlns="http://schema.pivotal.io/gemfire/cache"
xmlns:schema="http://www.w3.org/2001/XMLSchema-instance"
schema:schemaLocation="http://schema.pivotal.io/gemfire/cache file:///NEVER_READ_PRIVATE_SCHEMA">
<region name="sample"><region-attributes><cache-loader><class-name>PRIVATE_CLASS</class-name>
</cache-loader></region-attributes></region></cache>'''


def classify(text, source=WAR, *, engine='awk', extra_env=None):
    env = dict(os.environ, LC_ALL='C', S94_SOURCE=source, S94_SOURCE_SHA='a' * 64,
               S94_HOST='observed.example', S94_COLLECTED_AT='2026-12-10T00:00:00Z')
    env.update(extra_env or {})
    run = subprocess.run(engine_command(engine) + ['-f', str(HELPER), '-f', str(PARSER),
                         '-v', 'mode=xml_classification'], input=text.encode(),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=30)
    assert run.returncode == 0, run.stderr.decode()
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(rows) == 1 and rows[0]['key'] == 'collection.file_classification'
    assert rows[0]['source']['file'] == source and rows[0]['source']['sha256'] == 'a' * 64
    assert rows[0]['source']['line'] == 1
    assert 'PRIVATE_' not in run.stdout.decode()
    return rows[0]['value']


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
@pytest.mark.parametrize('text,source,family', [
    (NODE, WAR, 'ui_node_definition'),
    (THEME, WAR, 'ui_theme_definition'),
    (VALIDATION, WAR, 'deployment_name_validation_definition'),
    (CACHE, DOC, 'geode_documentation_example'),
    ('<client-cache><pool name="sample"><locator host="example" port="10334"/></pool><region name="sample"/></client-cache>',
     DOC.replace('example-cache', 'example2-cache'), 'geode_documentation_example'),
])
def test_classification_projects_only_reference_purpose(engine, text, source, family, tmp_path):
    sidecar = tmp_path / 'endpoints.txt'
    value = classify(text, source, engine=engine, extra_env={'S94_COMPONENT_OBSERVATIONS': str(sidecar)})
    assert value == {'decision': 'expected_reference', 'family': family,
                     'reason': 'reference_schema_validated', 'configuration_values_exported': False,
                     'external_resources_loaded': False}
    assert not sidecar.exists()


@pytest.mark.parametrize('source', [
    '/synthetic/active.xml', WAR.replace('/sas_webapps/', '/conf/'),
    WAR.replace('.war/', '.war.backup/'), WAR.replace('/Web/WebAppServer/', '/Other/WebAppServer/'),
    WAR.replace('/WEB-INF/', '/../'), 'relative' + WAR,
])
def test_same_ui_shape_outside_exact_vendor_application_location_is_retained(source):
    assert classify(THEME, source)['decision'] == 'retain'


@pytest.mark.parametrize('source', [
    DOC.replace('/javadoc/javadoc-images/', '/config/'),
    DOC.replace('example-cache.xml', 'cache.xml'),
    DOC.replace('/Web/geode/', '/Web/custom/'),
])
def test_real_or_arbitrary_cache_config_is_retained(source):
    assert classify(CACHE, source)['decision'] == 'retain'


@pytest.mark.parametrize('text', [
    NODE + '</unexpected>', NODE.replace('</Component>', ''),
    NODE.replace('SYSTEM "file:///NEVER_READ_PRIVATE_DTD"', '[<!ENTITY x SYSTEM "file:///PRIVATE_ENTITY">]'),
    NODE.replace('PRIVATE_DEFAULT', '&unknown;'),
    NODE.replace('Component SYSTEM', 'Themes SYSTEM'),
    NODE.replace('<![CDATA[PRIVATE_CODE_AND_TEXT]]>', '<![CDATA[unterminated'),
    NODE.replace('</Component>', '<Server port="8561"/></Component>'),
    NODE.replace('<PropertyDescriptors>', '<Other>').replace('</PropertyDescriptors>', '</Other>'),
    NODE.replace(' icon="node.png"', ''),
    THEME.replace('<Images>', '<Images xmlns="urn:unrelated">'),
    VALIDATION.replace('ValidationType=', 'UnexpectedType='),
])
def test_unknown_shapes_or_any_late_validation_failure_are_retained(text, tmp_path):
    sidecar = tmp_path / 'endpoints.txt'
    value = classify(text, extra_env={'S94_COMPONENT_OBSERVATIONS': str(sidecar)})
    assert value['decision'] == 'retain' and value['family'] == ''
    assert not sidecar.exists()


def test_unknown_cache_namespace_and_rebinding_are_retained():
    assert classify(CACHE.replace('http://schema.pivotal.io/gemfire/cache', 'urn:unknown'), DOC)['decision'] == 'retain'
    assert classify(CACHE.replace('<region name=', '<region xmlns="urn:unknown" name='), DOC)['decision'] == 'retain'


def test_classifier_does_not_relax_normal_configuration_parser():
    rows, _ = parse(NODE, 'xml', source=WAR)
    assert len(rows) == 1 and rows[0]['value']['status'] == 'not_available'
    assert rows[0]['value']['reason'] == 'XML_DTD_entities_CDATA_not_supported'


def test_known_dated_vendor_documentation_copy_has_same_reference_purpose():
    source = DOC.replace('/Web/geode/', '/Web/Backup/geode.2026-01-02-03.04.05/')
    assert classify(CACHE, source)['decision'] == 'expected_reference'


def test_empty_ui_descriptor_sections_still_require_identifying_structure():
    node = '<Component type="control" name="node" icon="node.png" resource="node.properties"><PropertyDescriptors/><Views><View name="main"/></Views></Component>'
    theme = '<Themes><Theme name="custom"><Styles/><Images/><Templates/></Theme></Themes>'
    assert classify(node)['family'] == 'ui_node_definition'
    assert classify(theme)['family'] == 'ui_theme_definition'
    assert classify(node.replace('<Views><View name="main"/></Views>', ''))['decision'] == 'retain'
    assert classify(theme.replace('<Styles/>', ''))['decision'] == 'retain'


def test_documentation_region_constraints_are_inert_reference_content():
    xml = CACHE.replace('<cache-loader>', '<key-constraint>PRIVATE_KEY_TYPE</key-constraint><value-constraint>PRIVATE_VALUE_TYPE</value-constraint><cache-loader>')
    assert classify(xml, DOC.replace('example-cache', 'example3-cache'))['family'] == 'geode_documentation_example'

"""Known vendor reference locations require a full inert property key schema."""
import json
import os
import subprocess

import pytest

from tests.test_sas94_essential_xml import engine_command
from tests.test_sas94_shell_files import HELPER, PARSER, parse


WEB = '/synthetic/Lev8/Web/WebAppServer/Custom_4/sas_webapps/'
EM = ('/synthetic/Lev8/Web/SASEnvironmentManager/server-8.1-EE/'
      'hq-engine/hq-server/webapps/ROOT/')
SAMPLE = WEB + 'sas.storedprocess.war/input/Samples/Welcome/Welcome_fr.properties'
MESSAGES = WEB + 'sas.svcs.logon.war/WEB-INF/classes/messages_fr.properties'
PLACEHOLDER = WEB + 'sas.workflow.war/WEB-INF/local-jps_pl_XX.properties'
LOGIN = ('screen.welcome.button.login=PRIVATE_LABEL\n'
         'screen.welcome.label.netid=PRIVATE_USER_LABEL\n'
         'screen.welcome.label.password=PRIVATE_PASSWORD_LABEL\n')


def classify(contents, source=SAMPLE, *, engine='awk', extra_env=None):
    env = dict(os.environ, LC_ALL='C', S94_SOURCE=source, S94_SOURCE_SHA='b' * 64,
               S94_HOST='synthetic.example', S94_COLLECTED_AT='2026-12-10T00:00:00Z')
    env.update(extra_env or {})
    raw = contents.encode() if isinstance(contents, str) else contents
    run = subprocess.run(engine_command(engine) + ['-f', str(HELPER), '-f', str(PARSER),
                         '-v', 'mode=properties_classification'], input=raw,
                         capture_output=True, env=env, timeout=15)
    assert run.returncode == 0, run.stderr.decode()
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(rows) == 1 and rows[0]['key'] == 'collection.file_classification'
    assert rows[0]['source']['file'] == source
    assert rows[0]['source']['sha256'] == 'b' * 64
    assert rows[0]['source']['line'] == 1
    assert 'PRIVATE_' not in run.stdout.decode()
    return rows[0]['value']


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
@pytest.mark.parametrize('contents,source,family', [
    ('s1.txt=PRIVATE_TEXT\ns2.txt=PRIVATE_OTHER\n', SAMPLE, 'storedprocess_sample_ui_text'),
    (LOGIN, MESSAGES, 'ui_message_bundle'),
    ('# Translation placeholder\n! No assignments\n', PLACEHOLDER, 'empty_translation_placeholder'),
    ('logo.file=PRIVATE_IMAGE\nsas.css.file=PRIVATE_CSS\nsas.css.file.ie=PRIVATE_IE\nsas.logo.file=PRIVATE_LOGO\n',
     WEB + 'sas.svcs.logon.war/WEB-INF/classes/cas-theme-default.properties', 'ui_theme_resources'),
    ('header.ev1=PRIVATE_TITLE\n', EM + 'sas/sas_zh_CN.properties', 'ui_message_bundle'),
    ('admin.home.LicenseInfoTab=PRIVATE_LABEL\nadmin.user.changePassword.DefaultPassword=PRIVATE_LABEL\n',
     EM + 'WEB-INF/classes/EEApplicationResources.properties', 'ui_message_bundle'),
    ('errors.numeric=PRIVATE_LABEL\nadmin.settings.error.FieldRequired=PRIVATE_LABEL\n',
     EM + 'WEB-INF/classes/ValidationMessages_en.properties', 'ui_message_bundle'),
    ('.dashContent.autoDiscovery.range=PRIVATE_DEFAULT\n.dashcontent.portal.portlets.first=PRIVATE_FIRST\n'
     '.dashcontent.portal.portlets.second=PRIVATE_SECOND\n',
     EM + 'WEB-INF/classes/DefaultEERoleDashboardPreferences.properties', 'ui_preference_defaults'),
    ('.resource.common.monitor.visibility.metricRange=PRIVATE_RANGE\n'
     '.resource.common.monitor.visibility.metricThreshold=PRIVATE_THRESHOLD\n',
     EM + 'WEB-INF/classes/DefaultUserPreferences.properties', 'ui_preference_defaults'),
    ('ca-start=PRIVATE_START\nca-stop=PRIVATE_STOP\n',
     EM + 'WEB-INF/classes/controlAction.properties', 'ui_message_bundle'),
    ('applicationTitle=PRIVATE_TITLE\nhelpBaseURL=PRIVATE_HELP\nlargeLogo=PRIVATE_IMAGE\n'
     'largeLogoName=PRIVATE_NAME\nsmallLogo=PRIVATE_IMAGE\nsmallLogoName=PRIVATE_NAME\n',
     EM + 'WEB-INF/classes/hq.properties', 'ui_theme_resources'),
    ('basic.msg.empty_list=PRIVATE_EMPTY\npaging.banner.no_items_found=PRIVATE_LABEL\n',
     EM + 'WEB-INF/classes/taglib.properties', 'ui_table_display_definition'),
    ('framework.name=PRIVATE_NAME\nframework.version=PRIVATE_VERSION\nframework.classpath=PRIVATE_PATH\n'
     'framework.cmd.minver=PRIVATE_VERSION\nframework.cmd.version=PRIVATE_VERSION\n',
     EM + 'js/ext/cmd/sencha.cfg', 'bundled_ui_build_metadata'),
    ('workspace.build.dir=PRIVATE_PATH\next.dir=PRIVATE_PATH\nworkspace.cmd.version=PRIVATE_VERSION\n',
     EM + 'js/.sencha/workspace/sencha.cfg', 'bundled_ui_build_metadata'),
    ('app.name=PRIVATE_NAME\napp.framework=PRIVATE_FRAMEWORK\napp.classpath=PRIVATE_PATH\n',
     EM + 'js/management/.sencha/app/sencha.cfg', 'bundled_ui_build_metadata'),
])
def test_known_schema_projects_only_purpose(engine, contents, source, family, tmp_path):
    sidecar = tmp_path / 'endpoints.txt'
    result = classify(contents, source, engine=engine,
                      extra_env={'S94_COMPONENT_OBSERVATIONS': str(sidecar)})
    assert result == {'decision': 'expected_reference', 'family': family,
                      'reason': 'reference_schema_validated',
                      'configuration_values_exported': False, 'external_resources_loaded': False}
    assert not sidecar.exists()


@pytest.mark.parametrize('source', [
    '/synthetic/active.properties', SAMPLE.replace('/input/Samples/', '/config/'),
    SAMPLE.replace('sas.storedprocess.war', 'custom.application.war'),
    SAMPLE.replace('/Welcome/Welcome_fr.', '/Other/Welcome_fr.'),
    SAMPLE.replace('/Welcome/Welcome_fr.', '/Welcome/custom_fr.'),
    SAMPLE.replace('/Web/WebAppServer/', '/Other/WebAppServer/'),
    SAMPLE.replace('/input/', '/../input/'), 'relative' + SAMPLE,
    SAMPLE.replace('/input/', '/./input/'),
    SAMPLE.replace('sas.storedprocess.war/', 'sas.storedprocess.war.backup/'),
    MESSAGES.replace('/WEB-INF/classes/', '/conf/'),
    EM + 'WEB-INF/classes/sas.properties',
    EM + 'js/custom/sencha.cfg',
])
def test_same_text_outside_recognized_location_is_retained(source):
    assert classify('s1.txt=PRIVATE_LABEL\n', source)['decision'] == 'retain'


def test_nested_root_suffix_does_not_replace_recognized_environment_manager_location():
    for suffix in ['unrelated/hq-engine/hq-server/webapps/ROOT/',
                   'unrelated/Web/SASEnvironmentManager/server-9-EE/hq-engine/hq-server/webapps/ROOT/']:
        assert classify('header.ev1=PRIVATE_TITLE\n', EM + suffix + 'sas/sas.properties')['decision'] == 'retain'


@pytest.mark.parametrize('contents', [
    '', '# comments alone do not identify a sample schema\n',
    's1.txt=PRIVATE_LABEL\nserver.port=9999\n',
    's1.txt=PRIVATE_LABEL\ns1.txt=PRIVATE_DUPLICATE\n',
    's1.txt=PRIVATE_LABEL\nport 9999\n',
    's1.txt=PRIVATE_LABEL\\\n',
    's1.txt=PRIVATE_LABEL\\q\n',
    's1.txt=PRIVATE_LABEL\\u12zz\n',
    's1.txt=PRIVATE_LABEL\\u123\n',
    's1.txt=PRIVATE_LABEL\rserver.port=9999\n',
    's1.txt=PRIVATE_LABEL\n#comment\rserver.port=9999\n',
    b's1.txt=PRIVATE_LABEL\x00\n',
    b's1.txt=PRIVATE_LABEL\x7f\n',
    b's1.txt=PRIVATE_LABEL\xff\n',
    's1\\.txt=PRIVATE_LABEL\n',
])
def test_unknown_late_malformed_or_ambiguous_content_is_retained(contents, tmp_path):
    sidecar = tmp_path / 'endpoints.txt'
    result = classify(contents, extra_env={'S94_COMPONENT_OBSERVATIONS': str(sidecar)})
    assert result['decision'] == 'retain' and result['family'] == ''
    assert not sidecar.exists()


@pytest.mark.parametrize('contents', [
    'server.port=9999\n', '#comment\rserver.port=9999\n',
    'software_component=PRIVATE_COMPONENT\n',
])
def test_locale_placeholder_requires_truly_comments_only_content(contents):
    assert classify(contents, PLACEHOLDER)['decision'] == 'retain'


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
@pytest.mark.parametrize('slashes', [1, 2, 3, 4, 5, 6])
def test_continuation_uses_exact_odd_even_backslash_semantics(engine, slashes):
    text = ('s1.txt=PRIVATE_LABEL' + '\\' * slashes + '\n'
            ' \tserver.port=PRIVATE_TEXT_INSIDE_CONTINUED_VALUE\n'
            's2.txt=PRIVATE_OTHER\n')
    assert classify(text, engine=engine)['decision'] == ('expected_reference' if slashes % 2 else 'retain')
    # An actual subsequent property is not hidden by the earlier continuation.
    assert classify(text + 'server.port=9999\n', engine=engine)['decision'] == 'retain'


def test_continued_values_preserve_comment_markers_and_unicode_without_expansion():
    text = ('s1.txt=PRIVATE_LABEL\\\n \t#text\\\n'
            '  !more\\\n   \\u00\\\n e9\n')
    assert classify(text)['decision'] == 'expected_reference'
    # A trailing escaped space is a value character, not a continuation.
    assert classify('s1.txt=PRIVATE_LABEL\\ \ns2.txt=PRIVATE_OTHER\n')['decision'] == 'expected_reference'
    assert classify('s1.txt=PRIVATE_LABEL\\ \nserver.port=9999\n')['decision'] == 'retain'


@pytest.mark.parametrize('contents', [
    's1.txt=PRIVATE_LABEL\\',
    's1.txt=PRIVATE_LABEL\\\n',
    's1.txt=PRIVATE_LABEL\\\n PRIVATE_MORE\\\n',
    's1.txt\\\n =PRIVATE_LABEL\n',
    's1.\\\n txt=PRIVATE_LABEL\n',
    's1.txt=PRIVATE_LABEL\\\n continued\ns1.txt=PRIVATE_DUPLICATE\n',
    's1.txt=PRIVATE_LABEL\\\n #comment\rserver.port=9999\n',
    '#ordinary comment ending in slash\\\nserver.port=9999\n',
    's1.txt=PRIVATE_LABEL\\u0\\\n xyz\n',
])
def test_unterminated_key_ambiguous_control_or_malformed_continuations_retain(contents):
    assert classify(contents)['decision'] == 'retain'


def test_continuation_into_real_blank_line_is_complete():
    assert classify('s1.txt=PRIVATE_LABEL\\\n\n')['decision'] == 'expected_reference'
    assert classify('s1.txt=PRIVATE_LABEL' + '\\' * 2)['decision'] == 'expected_reference'


@pytest.mark.parametrize('contents', ['', '# English uses the default bundle\n! no assignment\n'])
def test_empty_english_fallback_requires_exact_sample_location(contents):
    source = SAMPLE.replace('Welcome_fr.properties', 'Welcome_en.properties')
    result = classify(contents, source)
    assert result['decision'] == 'expected_reference'
    assert result['family'] == 'empty_translation_placeholder'
    for retained_source in [SAMPLE, source.replace('/input/Samples/', '/config/'),
                            source.replace('/Welcome/Welcome_', '/Other/Welcome_'),
                            source.replace('Welcome_en.properties', 'custom_en.properties')]:
        assert classify(contents, retained_source)['decision'] == 'retain'
    assert classify(contents + 'server.port=9999\n', source)['decision'] == 'retain'
    assert classify(contents + 'runtime.hostname=PRIVATE_HOST\n', source)['decision'] == 'retain'
    assert classify(contents + 's1.txt=PRIVATE_LABEL\n', source)['family'] == 'storedprocess_sample_ui_text'


@pytest.mark.parametrize('contents,reason', [
    ('s1.txt=' + 'x' * 65537 + '\n', 'properties_physical_line_limit'),
    ('s1.txt=' + ('x' * 50000 + '\\\n') * 2 + 'x' * 50000 + '\n', 'properties_logical_line_limit'),
    ('#comment\n' * 10001, 'properties_classification_line_limit'),
    (('#' + 'x' * 4095 + '\n') * 513, 'properties_classification_byte_limit'),
], ids=['physical-line', 'logical-line', 'line-count', 'byte-count'])
def test_property_classification_has_physical_logical_line_and_byte_limits(contents, reason):
    result = classify(contents)
    assert result['decision'] == 'retain'
    assert result['reason'] == reason


def test_useful_descriptors_and_versions_are_not_reference_bundles():
    for source, text in [
        (WEB + 'sas.workflow.war/WEB-INF/local-jps.properties', 'software_component=PRIVATE_ID\n'),
        (EM + 'hqu/custom/plugin.properties', 'plugin.name=PRIVATE_NAME\nplugin.version=1.2\n'),
        (EM + 'WEB-INF/classes/application.properties', 'server.port=9999\n'),
        (WEB + 'sas.svcs.logon.war/META-INF/maven/vendor/app/pom.properties', 'version=1.2\n'),
    ]:
        assert classify(text, source)['decision'] == 'retain'


def test_values_remain_inert_and_supported_unicode_escape_is_not_exported(tmp_path):
    sentinel = tmp_path / 'never-created'
    contents = 's1.txt=PRIVATE_$(touch ' + str(sentinel) + ')\\u00e9\\ntext\n'
    assert classify(contents)['decision'] == 'expected_reference'
    assert not sentinel.exists()


def test_crlf_and_utf8_bom_do_not_change_valid_key_shape():
    assert classify(b'\xef\xbb\xbfs1.txt=PRIVATE_TEXT\r\ns2.txt=PRIVATE_OTHER\r\n')['decision'] == 'expected_reference'


def test_missing_identifying_message_keys_are_not_enough():
    assert classify('application.title=PRIVATE_TITLE\n', MESSAGES)['decision'] == 'retain'
    assert classify(LOGIN + 'custom.runtime.hostname=PRIVATE_HOST\n', MESSAGES)['decision'] == 'retain'


def test_normal_configuration_projection_is_unchanged():
    rows, _ = parse('port=9753\n', 'properties', source=MESSAGES)
    assert any(row['key'] == 'sas.ports' for row in rows)
    assert not any(row['key'] == 'collection.file_classification' for row in rows)

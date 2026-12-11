"""Human web interfaces include administrators; filtering never deletes evidence."""
from copy import deepcopy
import pytest
from app.platforms.sas94.url_audience import select_web_interfaces


def row(path,product=None,host='node.example'):
    source={'path':'metadata.csv','locator':'row:1','sha256':'a'*64}
    return {'product':{'value':product,'status':'confirmed' if product else 'not_found',
                       'sources':[source] if product else []},
            'url':{'value':'https://'+host+':8443'+path,'status':'confirmed','sources':[source]}}


@pytest.mark.parametrize('path',['/SASEnvironmentMgrMidTier','/SASVisualAnalyticsAdministrator',
    '/SASAdmin','/SASThemeDesigner','/SASThemeDesignerForFlex','/SASTemplateEditor',
    '/SASPermissionManager','/SASLogon','/SASPreferences/entryPoint.do','/SASStudio'])
def test_all_interactive_profiles_are_included(path):
    selected,audit=select_web_interfaces([row(path)])
    assert len(selected)==1 and audit['unclassified_rows']==0
    assert not audit['rows'][0]['user_authorization_checked']


def test_unknown_and_custom_contexts_not_silently_lost():
    inputs=[row('/CustomerPortal'),row('/CustomerStudio','SAS Studio Mid-Tier'),
            row('/SASStudioAPI'),row('/SASStudio/api/execute')]
    selected,audit=select_web_interfaces(inputs)
    assert len(selected)==4 and audit['unclassified_rows']==3
    # Audience classification remains pending; each exact configured URL is
    # independently confirmed and needs no availability/audience highlight.
    assert not any(r['url'].get('highlight') for r in selected)


def test_inferred_label_never_fakes_metadata_ownership():
    selected,audit=select_web_interfaces([row('/SASTemplateEditor')])
    name=selected[0]['product']
    assert name['value']=='SAS Notification Template Editor'
    assert name['status']=='inferred' and name['highlight'] and name['sources']
    assert audit['rows'][0]['product']['value'] is None
    assert name['interpretation_source']['sha256']


def test_technical_rows_retained_in_audit_and_original_inventory_untouched():
    inputs=[row('/SASIdentityServices'),row('/SASLASRAuthorization/register'),row('/SASStudio','SAS Studio Mid-Tier')]
    before=deepcopy(inputs);selected,audit=select_web_interfaces(inputs)
    assert len(selected)==1 and audit['excluded_rows']==2
    assert inputs==before and len(audit['rows'])==3
    assert all(r['url']['sources'] for r in audit['rows'])


def test_content_server_admin_page_not_excluded_by_parent_service():
    selected,audit=select_web_interfaces([row('/SASContentServer','SAS Content Server'),
        row('/SASContentServer/dircontents.jsp','SAS Content Server')])
    assert len(selected)==1 and selected[0]['url']['value'].endswith('dircontents.jsp')
    assert audit['excluded_rows']==1


def test_management_root_requires_product_identity_not_port():
    selected,audit=select_web_interfaces([row('/','SAS Environment Manager Configuration'),row('/',host='unknown.example')])
    assert len(selected)==2 and audit['unclassified_rows']==1


def test_identical_context_on_separate_hosts_remains_separate():
    selected,audit=select_web_interfaces([row('/SASStudio',host='a.example'),row('/SASStudio',host='b.example')])
    assert len(selected)==2 and audit['unclassified_rows']==0

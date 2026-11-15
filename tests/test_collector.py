import io
import json
import tarfile

import pytest

from app.platforms.viya4.collector import extract, resolve, PackageError
from app.platforms.viya4.fields import FIELDS


@pytest.mark.parametrize('platform',['OpenShift','AKS','GKE','EKS'])
def test_same_report_catalog_and_ingress_urls_across_platforms(package,platform):
    data=extract(package(platform=platform))
    assert data['summary']['platform']==platform
    assert 'https://viya.example.test/SASStudio' in data['facts']['urls.studio']['value']
    assert data['facts']['urls.studio']['status']=='observed'
    assert set(resolve(data,{}))=={f.key for f in FIELDS}
    assert data['facts']['cluster.availability_zone_scope']['value']=='zone-a'


def test_sensitive_route_material_never_enters_normalized_output(package):
    data=extract(package())
    assert data['summary']['contains_private_keys'] is True
    assert 'TEST-SECRET-MATERIAL' not in json.dumps(data)
    assert 'PRIVATE KEY' not in json.dumps(data)


def test_ldap_dnames_keep_equals_and_empty_replicas_are_ignored(package):
    base='kubernetes/viya-test/exec/'
    path=base+'consul-1/consul_sas-bootstrap-config_kv_read.txt'
    prefix='config/identities/sas.identities.providers.ldap.'
    result=extract(package(extra={
        base+'consul-0/consul_sas-bootstrap-config_kv_read.txt':'',
        path:prefix+'connection/userDN=CN=bind,OU=Users,DC=example,DC=test\n'+prefix+'connection/password=SECRET-NOT-ALLOWED\n'+prefix+'connection/url=ldap://ldap.example.test:3268\n'+prefix+'connection/startTLS.mode=none\n',
    }))
    assert result['facts']['identity.ldap.bind_user_dn']['value']=='CN=bind,OU=Users,DC=example,DC=test'
    assert result['facts']['identity.ldap.protocol']['value']=='LDAP'
    assert 'SECRET-NOT-ALLOWED' not in json.dumps(result)


def test_conflicting_manual_answer_preserves_both_without_selecting(package):
    data=extract(package())
    resolved=resolve(data,{'deployment.namespace':{'value':'another-environment'}})
    assert resolved['deployment.namespace']['value']==''
    assert {a['value'] for a in resolved['deployment.namespace']['alternatives']} == {'viya-test', 'another-environment'}
    assert resolved['deployment.namespace']['status']=='review'
    assert 'no value was selected' in resolved['deployment.namespace']['note']
    assert resolved['engagement.support_cases']['status']=='optional'
    assert resolved['customer.name']['status']=='missing'


def test_notes_without_replacement_values_are_preserved(package):
    data=extract(package())
    result=resolve(data,{'deployment.namespace':{'value':'','note':'This namespace was confirmed during the installation.'}})
    assert result['deployment.namespace']['value']=='viya-test'
    assert 'confirmed during' in result['deployment.namespace']['note']
    assert result['deployment.namespace']['source']!='Provided by technician'


def test_assets_namespace_conflict_and_invalid_json_remain_reviewable(package):
    data=extract(package(extra={'assets/kustomization.yaml':'namespace: another-environment\n', 'kubernetes/viya-test/json/deployments.json':'invalid','kubernetes/viya-test/json/pods.json':'invalid'}))
    assert data['kustomization']['status']=='review'
    assert 'another-environment' in data['kustomization']['note']
    assert any('JSON inválido' in w for w in data['warnings'])


@pytest.mark.parametrize('kind',['traversal','symlink','not_gzip','duplicate'])
def test_unsafe_or_incorrect_archives_are_rejected(tmp_path,kind):
    path=tmp_path/'invalid.tgz'
    if kind=='not_gzip':
        path.write_bytes(b'PK\x03\x04a Word document is not gzip')
    else:
        with tarfile.open(path,'w:gz') as tar:
            info=tarfile.TarInfo('../outside' if kind=='traversal' else 'sample')
            if kind=='symlink':
                info.type=tarfile.SYMTYPE; info.linkname='/etc/passwd'
            tar.addfile(info)
            if kind=='duplicate':
                tar.addfile(info)
    with pytest.raises(PackageError):
        extract(path)
    assert not (tmp_path.parent/'outside').exists()


def test_decompression_budget_is_enforced(package,monkeypatch):
    from app import config
    path=package()
    monkeypatch.setattr(config,'MAX_EXPANDED_BYTES',100)
    with pytest.raises(PackageError,match='descomprimido'):
        extract(path)


def test_multiple_viya_namespaces_are_not_silently_combined(package):
    with pytest.raises(PackageError,match='várias instalações'):
        extract(package(extra={'versions/other_cadence.txt':'VERSION Stable 2025.09 RELEASE sample'}))

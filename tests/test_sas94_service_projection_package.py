"""Selected runtime identities survive archive import only with exact sources."""
import pytest

from app.platforms.sas94.shell_collection import SERVICE_IDENTITIES, read_shell_collection
from tests.test_sas94_shell_package import archive, digest, jsonl, payloads, seal


def projected_package():
    raw=b'321\t98765\t2222\tservice-user\tdirectory\t/custom/Lev7/Web/WebAppServer/SASServer8_2\tjava\n'
    value=dict(pid=321,start_ticks='98765',effective_uid=2222,effective_user='service-user',
               binding_kind='directory',binding_path='/custom/Lev7/Web/WebAppServer/SASServer8_2',
               process_name='java',identity_stable=True,
               observation_basis='selected_proc_fields_and_ps_effective_identity')
    fact=dict(key='sas.service.runtime_identity',value=value,host='host-a.example',
              status='confirmed',method='automatic',evidence_class='live_process_identity',
              source=dict(file=SERVICE_IDENTITIES,sha256=digest(raw),line=1,
                          collected_utc='2026-11-02T00:00:00Z'))
    data=payloads(facts=[])
    data[SERVICE_IDENTITIES]=raw
    data['collection/services/facts.jsonl']=jsonl([fact])
    return data,fact


@pytest.mark.parametrize('compressed',[False,True])
def test_selected_runtime_projection_archive_roundtrip(tmp_path,compressed):
    data,fact=projected_package()
    path=archive(tmp_path/('runtime.tgz' if compressed else 'runtime.tar'),seal(data),compressed=compressed)
    result,source=read_shell_collection(path)
    assert source['verification']['verified']
    observed=next(f for f in result['facts'] if f['key']==fact['key'])
    assert observed['value']==fact['value']
    assert observed['source']['sha256']==digest(data[SERVICE_IDENTITIES])
    assert observed['source']['line']==1


@pytest.mark.parametrize('change',[
    'missing','wrong_hash','wrong_line','wrong_value','boolean_pid','wrong_host',
    'wrong_time','wrong_class','extra_column','unrelated_filename','source_command',
])
def test_runtime_projection_cannot_manufacture_evidence_from_resealed_archive(tmp_path,change):
    data,fact=projected_package()
    if change=='missing':del data[SERVICE_IDENTITIES]
    elif change=='wrong_hash':fact['source']['sha256']='a'*64
    elif change=='wrong_line':fact['source']['line']=2
    elif change=='wrong_value':fact['value']['effective_user']='another-account'
    elif change=='boolean_pid':fact['value']['pid']=True
    elif change=='wrong_host':fact['host']='different.example'
    elif change=='wrong_time':fact['source']['collected_utc']='2026-11-03T00:00:00Z'
    elif change=='wrong_class':fact['evidence_class']='operator_assertion'
    elif change=='extra_column':data[SERVICE_IDENTITIES]=data[SERVICE_IDENTITIES].rstrip(b'\n')+b'\textra\n'
    elif change=='unrelated_filename':data['collection/services/arbitrary.tsv']=data.pop(SERVICE_IDENTITIES)
    elif change=='source_command':fact['source']['command']=['unrelated-command']
    data['collection/services/facts.jsonl']=jsonl([fact])
    with pytest.raises(ValueError):
        read_shell_collection(archive(tmp_path/'invalid.tgz',seal(data),compressed=True))

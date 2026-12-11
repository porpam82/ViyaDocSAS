"""Buffered serialization preserves bytes, errors and the existing size gate."""
import gzip
import hashlib
import io
import json
from pathlib import Path

import pytest

from app import config, json_storage as storage


@pytest.mark.parametrize('value', [
    None, {}, [], {'unicode':'área / 中文 / 😀\n\t\\"'},
    {'scalar':[True,False,None,1,1.25,-0.0,float('inf'),float('-inf'),float('nan')]},
    {1:'one',False:'false',None:'null',1.5:'fraction'},
    {'large_string':'Ω' * 300_000,'tail':'complete'},
    {'many_tokens':[{'number':i,'value':'small'} for i in range(10_000)]},
    {'default':Path('/synthetic/location')},
])
def test_buffered_output_matches_original_token_stream_exactly(value):
    previous=io.BytesIO()
    legacy=storage._CompressedJSONWriter(previous)
    json.dump(value,legacy,ensure_ascii=False,separators=(',',':'),default=str)
    legacy.finish()
    target=io.BytesIO()
    current=storage._serialize(value,target,default=str)
    assert target.getvalue()==previous.getvalue()
    plain=gzip.decompress(target.getvalue())
    assert current.size==len(plain)==legacy.size
    assert current.digest.hexdigest()==hashlib.sha256(plain).hexdigest()==legacy.digest.hexdigest()
    assert current.plain==legacy.plain


@pytest.mark.parametrize('failure',['cycle','unsupported','default_error','surrogate'])
def test_serialization_failure_does_not_leave_an_artifact(tmp_path,failure):
    value={'prefix':'x'*140_000}
    default=None
    error=ValueError
    if failure=='cycle':
        value['cycle']=value
    elif failure=='unsupported':
        value['object']=object()
        error=TypeError
    elif failure=='default_error':
        value['object']=object()
        def default(_):
            raise RuntimeError('synthetic default error')
        error=RuntimeError
    else:
        value['unicode']='\ud800'
        error=UnicodeEncodeError
    path=tmp_path/'failed.json'
    with pytest.raises(error):
        storage.write_json_artifact(path,value,default=default)
    assert not path.exists() and not path.with_name(path.name+'.gz').exists()


def test_buffer_flush_enforces_logical_utf8_size_even_below_buffer_capacity(tmp_path,monkeypatch):
    monkeypatch.setattr(config,'MAX_EXPANDED_BYTES',100)
    with pytest.raises(ValueError,match='logical size'):
        storage.write_json_artifact(tmp_path/'too-large.json',{'value':'😀'*30})
    assert not list(tmp_path.iterdir())


def test_tiny_json_tokens_are_forwarded_in_bounded_io_blocks(monkeypatch):
    sizes=[]
    original=storage._CompressedJSONWriter.write_bytes
    def record(self,value):
        sizes.append(len(value))
        return original(self,value)
    monkeypatch.setattr(storage._CompressedJSONWriter,'write_bytes',record)
    output=io.BytesIO()
    storage._serialize([{'name':'item','number':i} for i in range(20_000)],output)
    assert len(sizes)<20
    assert max(sizes)<=128*1024
    assert json.loads(gzip.decompress(output.getvalue()))[-1]['number']==19_999

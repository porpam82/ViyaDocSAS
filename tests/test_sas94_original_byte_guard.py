"""Portable original-byte checks precede any configuration/result projection."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from tests.test_sas94_essential_xml import engine_command
from tests.test_sas94_setinit_products import HEADER, PRODUCTS
from tests.test_sas94_shell_files import HELPER, PARSER
from tests.test_sas94_shell_sas import PARSER as RESULTS, runtime_files
from tests.test_sas94_xml_reference_classification import NODE, classify


def executable(engine):
    command=engine_command(engine)
    return [shutil.which(command[0]), *command[1:]]


def configuration(tmp_path, payload, engine, delivery, *, path=None, tool_path=None):
    environment=dict(os.environ,LC_ALL='C',S94_SOURCE='/synthetic/sasv9_usermods.cfg',
                     S94_SOURCE_SHA='a'*64,S94_SOURCE_BYTES=str(len(payload)),
                     S94_HOST='synthetic.example',S94_COLLECTED_AT='2026-11-02T00:00:00Z')
    command=executable(engine)+['-f',str(HELPER),'-f',str(PARSER),'-v','mode=cfg']
    if tool_path is not None:environment['PATH']=str(tool_path)
    input_bytes=payload
    if delivery=='named':
        path=path or tmp_path/'input.cfg';path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(payload);command.append(str(path));input_bytes=None
    elif delivery=='dash':command.append('-')
    result=subprocess.run(command,input=input_bytes,env=environment,cwd=tmp_path,
                          capture_output=True,timeout=15)
    return result,[json.loads(line) for line in result.stdout.splitlines() if line]


@pytest.mark.parametrize('engine',['awk','posix','busybox'])
@pytest.mark.parametrize('delivery',['stdin','dash','named'])
@pytest.mark.parametrize('payload',[
    b'\x00-MEMSIZE 2G\n', b'-MEMSIZE 2G\x00\n',
    b'-MEMSIZE 2G\n\x00\n', b'-MEMSIZE \x002G\n',
    b'-MEMSIZE 2G\n\x01\n',
])
def test_original_bytes_reject_nul_and_control_before_configuration_projection(tmp_path,engine,delivery,payload):
    result,rows=configuration(tmp_path,payload,engine,delivery)
    assert result.returncode==0
    assert not any(row['key'] in {'sas.configuration','sas.configuration.source_text'} for row in rows)
    assessment=next(row['value'] for row in rows if row['key']=='collection.file_parse')
    assert assessment['status']=='not_available'


@pytest.mark.parametrize('engine',['awk','posix','busybox'])
@pytest.mark.parametrize('delivery',['stdin','dash','named'])
@pytest.mark.parametrize('payload',[b'# header\n-MEMSIZE 2G',b'# header\n-MEMSIZE 2G\n',b''])
def test_valid_original_stream_preserves_values_lines_and_exact_snapshot(tmp_path,engine,delivery,payload):
    result,rows=configuration(tmp_path,payload,engine,delivery)
    assert result.returncode==0
    settings=[row for row in rows if row['key']=='sas.configuration']
    snapshots=[row['value'] for row in rows if row['key']=='sas.configuration.source_text']
    if payload:
        assert len(settings)==1 and settings[0]['value']=={'key':'MEMSIZE','value':'2G'}
        assert settings[0]['source']['line']==2
        assert len(snapshots)==1 and snapshots[0]['value']==payload.decode()
        assert snapshots[0]['bytes']==len(payload) and snapshots[0]['complete'] is True
    else:assert not settings and not snapshots


@pytest.mark.parametrize('engine',['awk','posix','busybox'])
def test_original_byte_guard_treats_metacharacter_filename_as_data(tmp_path,engine):
    folder=tmp_path/"quote' $(touch GUARD_MARKER) `touch GUARD_MARKER`; newline\nfolder"
    result,rows=configuration(tmp_path,b'-MEMSIZE 2G\n',engine,'named',path=folder/'input.cfg')
    assert result.returncode==0
    assert any(row['key']=='sas.configuration' and row['value']['value']=='2G' for row in rows)
    assert not (tmp_path/'GUARD_MARKER').exists()


def fault_tools(tmp_path, failure):
    tools=tmp_path/'fault-tools';tools.mkdir()
    if failure=='partial_failure':
        utility=tools/'tr'
        utility.write_text("#!/bin/sh\nprintf '%s\\n' '-MEMSIZE 9G'\nexit 7\n")
        utility.chmod(0o700)
    return tools


@pytest.mark.parametrize('delivery',['stdin','dash','named'])
@pytest.mark.parametrize('failure',['missing','partial_failure'])
def test_missing_or_failed_byte_guard_never_publishes_a_valid_prefix(tmp_path,delivery,failure):
    result,rows=configuration(tmp_path,b'-MEMSIZE 2G\n','busybox',delivery,
                              tool_path=fault_tools(tmp_path,failure))
    assert result.returncode==0
    assert not any(row['key'] in {'sas.configuration','sas.configuration.source_text'} for row in rows)
    assert next(row['value'] for row in rows if row['key']=='collection.file_parse')['status']=='not_available'


def result_projection(tmp_path,text,engine,tool_path=None):
    files=runtime_files(tmp_path/'query')
    (tmp_path/'query/setinit.log').write_bytes(text)
    environment=dict(os.environ,LC_ALL='C',S94_HOST='synthetic.example')
    environment.pop('S94_SOURCE',None);environment.pop('S94_SOURCE_SHA',None)
    command=executable(engine)+['-f',str(HELPER),'-f',str(RESULTS),'-v','mode=runtime',
                               '-v','salvage=1',*[str(path) for path in files]]
    if tool_path is not None:environment['PATH']=str(tool_path)
    result=subprocess.run(command,env=environment,capture_output=True,timeout=15)
    return result,[json.loads(line) for line in result.stdout.splitlines() if line]


@pytest.mark.parametrize('engine',['awk','posix','busybox'])
def test_valid_results_preserve_licence_products_and_physical_source_lines(tmp_path,engine):
    result,rows=result_projection(tmp_path,(HEADER+PRODUCTS).encode(),engine)
    assert result.returncode==0
    licence=next(row['value'] for row in rows if row['key']=='sas.license')
    assert licence['runtime_product_projection']['complete'] is True
    assert licence['runtime_product_projection']['site_line']==4
    assert licence['runtime_product_projection']['header_line']==7
    assert [row['name'] for row in licence['products']]==[
        'Synthetic Runtime Product One','Synthetic Runtime Product Two']
    assert [row['lines'] for row in licence['products']]==[[8],[9]]


@pytest.mark.parametrize('engine',['awk','posix','busybox'])
@pytest.mark.parametrize('placement',['inside','leading','trailing','separate','control'])
def test_result_original_bytes_cannot_publish_corrupted_licence_products(tmp_path,engine,placement):
    text=(HEADER+PRODUCTS).encode()
    if placement=='inside':text=text.replace(b'Product One',b'Product\x00One')
    elif placement=='leading':text=text.replace(b'---Synthetic',b'\x00---Synthetic',1)
    elif placement=='trailing':text=text.replace(b'(CPU A)\n',b'(CPU A)\x00\n',1)
    elif placement=='separate':text+=b'\x00\n'
    else:text+=b'\x01\n'
    result,rows=result_projection(tmp_path,text,engine)
    assert result.returncode==0
    licenses=[row['value'] for row in rows if row['key']=='sas.license']
    assert all(not row.get('products') and not row.get('runtime_product_projection',{}).get('complete')
               for row in licenses)
    assert any(row['key']=='collection.parser' for row in rows)


@pytest.mark.parametrize('failure',['missing','partial_failure'])
def test_results_byte_guard_failure_is_closed(tmp_path,failure):
    result,rows=result_projection(tmp_path,(HEADER+PRODUCTS).encode(),'busybox',fault_tools(tmp_path,failure))
    assert result.returncode==0
    assert not any(row['key']=='sas.license' for row in rows)
    assert any(row['key']=='collection.parser' for row in rows)


@pytest.mark.parametrize('engine',['awk','posix','busybox'])
@pytest.mark.parametrize('doctype',[
    '<!DOCTYPE Component [<!ENTITY x SYSTEM "file:///NEVER_READ">]>',
    '<!DOCTYPE Component SYSTEM "file:///NEVER[READ">',
    '<!DOCTYPE Component SYSTEM "file:///NEVER]READ">',
])
def test_reference_declaration_portability_preserves_entity_and_subset_rejection(engine,doctype):
    text=doctype+'\n'+NODE.split('\n',1)[1]
    value=classify(text,engine=engine)
    assert value['decision']=='retain' and value['family']==''
    assert value['external_resources_loaded'] is False

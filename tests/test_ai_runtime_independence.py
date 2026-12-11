"""Production dependency guard and actual offline CLI/web processing.

AI-labelled historical provenance is data, not an inference implementation. The
guard targets executable imports, service endpoints, credentials and dependencies;
the namespace test proves runtime behavior independently of this source review.
"""
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest


AI_MODULES = {
    'openai', 'anthropic', 'ollama', 'litellm', 'langchain', 'langchain_openai',
    'langchain_anthropic', 'llama_index', 'transformers', 'sentence_transformers',
    'huggingface_hub', 'torch', 'tensorflow', 'vertexai', 'cohere', 'mistralai',
    'google.generativeai', 'google.genai', 'llama_cpp', 'vllm', 'tiktoken',
}
AI_ENV = re.compile(r'\b(?:OPENAI|ANTHROPIC|AZURE_OPENAI|GEMINI|OLLAMA|LLM|HF_TOKEN|HUGGINGFACE|COHERE|MISTRAL)[A-Z0-9_]*\b')
AI_ENDPOINT = re.compile(r'(?:api\.(?:openai|anthropic|cohere|mistral)\.(?:com|ai)|'
                         r'generativelanguage\.googleapis\.com|aiplatform\.googleapis\.com|'
                         r'openai\.azure\.com|https?://(?:localhost|127\.0\.0\.1):11434)', re.I)


def _ai_module(name):
    return any(name == module or name.startswith(module + '.') for module in AI_MODULES)


def runtime_references(path):
    """Finite release guard, not a claim to analyze arbitrary obfuscated code."""
    text = path.read_text(encoding='utf-8')
    violations = []
    if path.suffix == '.py':
        tree = ast.parse(text)
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or '']
                names += [(node.module + '.' if node.module else '') + alias.name for alias in node.names]
            elif isinstance(node, ast.Call) and node.args:
                function = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ''
                if function in {'__import__', 'import_module'} and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    names = [node.args[0].value]
            violations.extend(('ai_import', node.lineno, name) for name in names if _ai_module(name))
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if AI_ENDPOINT.search(node.value):
                    violations.append(('ai_service_endpoint', node.lineno, 'endpoint'))
                if AI_ENV.search(node.value):
                    violations.append(('ai_runtime_credential_or_config', node.lineno, 'configuration'))
    else:
        for number, line in enumerate(text.splitlines(), 1):
            clean = line.split('#', 1)[0].strip()
            if not clean:
                continue
            if AI_ENDPOINT.search(clean) or AI_ENV.search(clean):
                violations.append(('ai_runtime_configuration', number, 'configuration'))
            if path.parent.name == 'requirements':
                package = re.split(r'[<>=!\[\s;]', clean, maxsplit=1)[0].replace('-', '_')
                if _ai_module(package):
                    violations.append(('ai_dependency', number, package))
            if re.search(r'(?:^|[;&|]\s*|exec\s+)(?:ollama|llama-server|vllm|litellm)(?:\s|$)', clean):
                violations.append(('ai_inference_command', number, 'command'))
            if path.name in {'Dockerfile', 'compose.yaml'} and re.search(r'\b(?:nvidia|cuda|gpu|ollama|vllm)\b', clean, re.I):
                violations.append(('ai_or_gpu_container_requirement', number, 'container'))
    return violations


def test_production_runtime_has_no_ai_import_service_credential_or_dependency():
    root = Path(__file__).resolve().parents[1]
    paths = list((root/'app').rglob('*.py'))
    paths += [p for p in (root/'collectors').rglob('*') if p.suffix in {'.py','.sh','.awk','.sas','.ps1'}]
    paths += list((root/'requirements').glob('*'))
    paths += [root/'Dockerfile', root/'compose.yaml', root/'.env.example']
    issues = [(path.relative_to(root).as_posix(), issue) for path in paths for issue in runtime_references(path)]
    assert issues == []


@pytest.mark.parametrize('text', [
    'import openai', 'from anthropic import Anthropic', 'from google import genai',
    'import google.generativeai as sdk', 'import ollama', 'import transformers',
    'import sentence_transformers', 'import torch', '__import__("openai")',
    'importlib.import_module("anthropic")', 'url="https://api.openai.com/v1/chat/completions"',
    'url="http://localhost:11434/api/generate"', 'key=os.getenv("OPENAI_API_KEY")',
])
def test_guard_rejects_injected_ai_runtime_reference(tmp_path, text):
    path = tmp_path/'runtime.py'
    path.write_text(text)
    assert runtime_references(path)


@pytest.mark.parametrize(('name','text'), [
    ('requirements/runtime.txt', 'openai>=1\n'),
    ('requirements/runtime.lock', 'sentence-transformers==1.0\n'),
    ('Dockerfile', 'FROM nvidia/cuda:synthetic\n'),
    ('compose.yaml', 'environment:\n  ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}\n'),
    ('collector.sh', '#!/bin/sh\nexec ollama run model\n'),
])
def test_guard_rejects_ai_dependency_container_or_collector_command(tmp_path, name, text):
    path = tmp_path/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    assert runtime_references(path)


def test_provenance_labels_are_not_inference_dependencies(tmp_path):
    path = tmp_path/'labels.py'
    path.write_text('status = "ai_created"\n# No OpenAI inference is implemented here.\n')
    assert runtime_references(path) == []


OFFLINE_WORKFLOW = r'''
import contextlib, errno, io, json, os, secrets, socket, sys, time
from pathlib import Path
from zipfile import ZipFile
root=Path(sys.argv[1]); root.mkdir()
os.environ['DATA_DIR']=str(root/'state')
os.environ['AUTH_BOOTSTRAP_USERNAME']='synthetic-offline'
initial=secrets.token_urlsafe(24); changed=secrets.token_urlsafe(24)
os.environ['AUTH_BOOTSTRAP_PASSWORD']=initial
os.environ['COOKIE_SECURE']='false'
os.environ['REQUIRE_EXISTING_DATA']='false'
assert not any(key.startswith(('OPENAI','ANTHROPIC','GEMINI','OLLAMA','AZURE_OPENAI','HF_TOKEN')) for key in os.environ)
try:
    with socket.create_connection(('1.1.1.1',443),timeout=.5):
        raise AssertionError('External network unexpectedly available')
except OSError as exc:
    assert exc.errno in {errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EACCES,errno.EPERM}, exc
    network_error=exc.errno
from tests.test_web_platforms import sas_packages
from tests.support import package_bytes,csrf,wait_ready
inputs=root/'inputs'; inputs.mkdir()
packages=sas_packages(inputs,2)
archives=[]
for name,payload in packages:
    path=inputs/name; path.write_bytes(payload); archives.append(path)
viya=inputs/'viya.tgz'; viya.write_bytes(package_bytes())
from app.cli import main as cli
with contextlib.redirect_stdout(io.StringIO()):
    cli(['sas94','generate',str(archives[0]),str(root/'sas-cli'),
         '--additional-collection',str(archives[1])])
    cli(['generate',str(viya),str(root/'viya-cli.docx')])
cli_reports=list((root/'sas-cli').glob('*.docx'))+[root/'viya-cli.docx']
assert len(cli_reports)==2
from fastapi.testclient import TestClient
from app.main import app
from app import db
reports=list(cli_reports)
with TestClient(app,follow_redirects=False) as client:
    response=client.post('/login',data={'csrf':csrf(client.get('/login')),
        'username':'synthetic-offline','password':initial})
    assert response.status_code==303
    response=client.post('/account/password',data={'csrf':csrf(client.get('/account/password')),
        'current_password':initial,'new_password':changed,'confirm_password':changed})
    assert response.status_code==303
    response=client.post('/login',data={'csrf':csrf(client.get('/login')),
        'username':'synthetic-offline','password':changed})
    assert response.status_code==303
    for platform,uploads in [('sas94',packages),('viya4',[(viya.name,viya.read_bytes())])]:
        response=client.post('/installations',data={'csrf':csrf(client.get('/installations/new')),
            'platform':platform,'topology':'multi-tier','name':'Synthetic offline '+platform},
            files=[('archive',(name,raw,'application/octet-stream')) for name,raw in uploads])
        assert response.status_code==303
        ident=response.headers['location'].rsplit('/',1)[-1]
        wait_ready(client,ident)
        job=db.get(ident)
        assert job['answers']=={}
        download=client.get('/installations/'+ident+'/reports/1')
        assert download.status_code==200
        output=root/(platform+'-web.docx'); output.write_bytes(download.content); reports.append(output)
        if platform=='sas94':
            assert len(job['extracted']['hosts'])==2
            assert job['extracted']['_web_identity']['status']=='ready'
            assert job['versions'][0]['manifest']['identity_ready']
for report in reports:
    with ZipFile(report) as archive:
        assert archive.testzip() is None
        assert 'word/document.xml' in archive.namelist()
        assert not any(b'TEST-SECRET-MATERIAL' in archive.read(name) for name in archive.namelist())
diagrams=list(root.rglob('*.svg'))
assert diagrams
result={'network_namespace':os.readlink('/proc/self/ns/net'),'external_connection_errno':network_error,
    'ai_credentials':False,'actual_docx_count':len(reports),'sas_hosts':2,
    'platforms':['sas94','viya4'],'interfaces':['CLI','authenticated_web_background_worker'],
    'diagram_count':len(diagrams),'manual_answers':False}
(root/'offline-result.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
'''


@pytest.mark.skipif(sys.platform != 'linux', reason='Offline release proof uses a Linux network namespace')
def test_cli_and_authenticated_web_workflows_run_without_external_network(tmp_path):
    bwrap = shutil.which('bwrap')
    if not bwrap:
        pytest.skip('QA-only bubblewrap unavailable; this skip is not offline acceptance')
    root = Path(__file__).resolve().parents[1]
    script = tmp_path/'offline_workflow.py'
    script.write_text(OFFLINE_WORKFLOW)
    output = tmp_path/'result'
    command = [bwrap, '--unshare-net', '--ro-bind', '/', '/', '--proc', '/proc',
        '--dev', '/dev', '--tmpfs', '/tmp', '--bind', str(tmp_path), str(tmp_path),
        '--chdir', str(root), '--clearenv', '--setenv', 'PATH', os.defpath,
        '--setenv', 'PYTHONPATH', str(root), '--setenv', 'PYTHONDONTWRITEBYTECODE', '1',
        '--setenv', 'LANG', 'C.UTF-8', sys.executable, str(script), str(output)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-5000:]
    record = json.loads((output/'offline-result.json').read_text())
    assert record['network_namespace'] != os.readlink('/proc/self/ns/net')
    assert record['actual_docx_count'] == 4 and record['sas_hosts'] == 2
    assert record['diagram_count'] >= 1 and record['ai_credentials'] is False

"""Synthetic inputs and HTTP helpers shared by the automated tests."""
import io
import json
import re
import tarfile
import time


def package_bytes(platform='OpenShift', extra=None, namespace='viya-test'):
    host='viya.example.test'
    provider={'AKS':'azure:///example','GKE':'gce://example','EKS':'aws:///example'}.get(platform,'')
    versions='serverVersion:\n  gitVersion: v1.31.1\n' + ('openshiftVersion: 4.18.1\n' if platform=='OpenShift' else '')
    data={
        f'versions/{namespace}_cadence.txt':'VERSION Long-Term Support 2025.09 RELEASE sample',
        f'versions/{namespace}_order.txt':'ORDER1',
        'versions/kubernetes.txt':versions,
        'kubernetes/clusterwide/json/nodes.json':json.dumps({'items':[{'metadata':{'name':'worker-1','labels':{'topology.kubernetes.io/zone':'zone-a'}},'spec':{'providerID':provider},'status':{'conditions':[{'type':'Ready','status':'True'}]}}]}),
        f'kubernetes/{namespace}/json/pods.json':json.dumps({'items':[]}),
        f'kubernetes/{namespace}/json/serviceaccounts.json':json.dumps({'items':[{'metadata':{'name':'sas-test'}}]}),
        f'reports/kviya-report_{namespace}.txt':f'Namespace: {namespace}\nIngress Host: {host}\nTLS Mode: full-stack\n',
    }
    if platform=='OpenShift':
        data[f'kubernetes/{namespace}/json/routes.json']=json.dumps({'items':[
            {'metadata':{'name':'sas-studio','annotations':{'sas.com/tls-mode':'full-stack'}},'spec':{'host':host,'path':'/SASStudio','tls':{'termination':'reencrypt','key':'-----BEGIN PRIVATE KEY-----\nTEST-SECRET-MATERIAL\n-----END PRIVATE KEY-----'}},'status':{'ingress':[{'conditions':[{'type':'Admitted','status':'True'}]}]}},
            {'metadata':{'name':'sas-studio-multitenant'},'spec':{'host':'other.example.test','path':'/SASStudio','tls':{'termination':'reencrypt'}},'status':{'ingress':[{'conditions':[{'type':'Admitted','status':'False'}]}]}}
        ]})
    else:
        data[f'kubernetes/{namespace}/json/ingresses.json']=json.dumps({'items':[{'spec':{'tls':[{'hosts':[host]}],'rules':[{'host':host,'http':{'paths':[{'path':'/SASStudio','pathType':'Prefix'}]}}]}}]})
    if extra:
        data.update(extra)
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w:gz') as tar:
        for name,value in data.items():
            value=value.encode() if isinstance(value,str) else value
            info=tarfile.TarInfo('./'+name)
            info.size=len(value)
            info.mtime=1782172800
            tar.addfile(info,io.BytesIO(value))
    return buf.getvalue()


def ark_files(namespace='viya-test', version='v1.31.1'):
    html = f'''<html><head><title>Viya Deployment Report - September 17, 2026 09:13AM</title></head><body>
    <table><tr><td>Namespace</td><td>{namespace}</td></tr>
    <tr><td>Cadence Version</td><td>Long-Term Support 2025.09 2025.09</td></tr></table>
    <table><tr><th></th><th>Client</th><th>Server</th></tr><tr><td>Version</td><td>1.31</td><td>1.31</td></tr></table>
    <table><tr><td>Controller</td><td>OpenShift</td></tr><tr><td>Version</td><td>4.18.1</td></tr></table>
    <table><tr><td>Type</td><td>Internal</td></tr></table>
    <h2>Nodes (1)</h2><h3 id="nodes-worker-1">worker-1</h3><h2>Components</h2>
    <h3>SAS</h3><h4>sas-studio</h4><h2>Secrets</h2><h4>DO-NOT-COPY-SECRET</h4>
    <table><tr><td>DO-NOT-COPY-SECRET</td></tr></table>
    <script>DO-NOT-COPY-SCRIPT</script></body></html>'''.encode()
    data = {'_gathered': 'September 17, 2026 09:13AM', '_unavailableResources': [],
            'kubernetes': {'namespace': namespace, 'cadenceInfo': 'Long-Term Support 2025.09',
                           'versions': {'serverVersion': {'gitVersion': version}, 'clientVersion': {'gitVersion': version}},
                           'ingressController': 'OpenShift', 'ingressVersion': '4.18.1',
                           'dbInfo': {'postgres': {'type': 'Internal'}},
                           'secrets': {'password': 'DO-NOT-COPY-SECRET'},
                           'nodes': {'available': True, 'items': {'worker-1': {'resourceDefinition': {
                               'metadata': {'labels': {'node-role.kubernetes.io/worker': ''}},
                               'status': {'capacity': {'cpu': '8', 'memory': '32Gi'},
                                          'conditions': [{'type': 'Ready', 'status': 'True'}]},
                           }}}}},
            'sasComponents': {'sas-studio': {'env': {'password': 'DO-NOT-COPY-SECRET'}}},
            'otherComponents': {}}
    return html, json.dumps(data).encode()


def csrf(response):
    return re.search(r'name="csrf" value="([^"]+)"',response.text).group(1)


def authenticate(client):
    """Use the actual login endpoint with an isolated, randomly provisioned user."""
    import os
    from app import config
    page = client.get('/login')
    response = client.post('/login', data={'csrf': csrf(page),
        'username': config.AUTH_BOOTSTRAP_USERNAME,
        'password': os.environ['VIYADOCSAS_TEST_PASSWORD']})
    assert response.status_code in {200, 303}, response.text
    return client


def wait_ready(client,ident,*,timeout=20):
    started=time.monotonic()
    deadline=started+timeout
    status={}
    while time.monotonic()<deadline:
        response=client.get(f'/installations/{ident}/status')
        status=response.json()
        if status['state'] in {'ready','error'}:
            assert status['state']=='ready',status
            return
        time.sleep(.1)
    raise AssertionError(f"Processing did not finish after {time.monotonic()-started:.1f}s "
                         f"(last stage: {status.get('stage') or status.get('state') or 'unknown'})")

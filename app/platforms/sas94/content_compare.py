#!/usr/bin/env python3
"""Deterministic SAS content comparison audit. Does not modify Collector, project, or baseline."""
from __future__ import annotations
import argparse, csv, hashlib, io, re, tarfile
from pathlib import Path

EXCLUDED_PARTS={'misc/base/sasconf','sas_webapps','Configurable','Deployment','Static/wars','Logs/Configure','SASApp/StoredProcessServer/dtest','SASMeta/MetadataServer/Backups'}
EXCLUDED_SUFFIXES={'.jar','.gif','.js','.jsp','.html','.png','.svg','.css','.json','.policy','.appxml','.zos','.win','.jboss','.websphere','.config','.sql','.ini','.srv','.mf','.vtl','.subprop','.vfabrictcsvr','.template'}
# Values are normalized only in comparison copies. Original bytes and hashes remain in output.
FQDN=re.compile(rb'(?i)\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}\b')
EMAIL=re.compile(rb'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b')
ABS_PATH=re.compile(rb'(?i)/(?:opt|var|home|usr|data)/[A-Za-z0-9._~+@%/:-]+')
# Keep key names, normalize values after known client-specific keys.
KEY_VALUE=re.compile(rb'(?im)(\b(?:emailhost|emailport|emailid|alertemail|serveradmin|servername|hostname|host|nodeid|serverid|siteid|clusterid|instanceid|deploymentid|environmentid|uuid|guid|smtpport|metaport|omaport|httpport|httpsport|sslport|jmsport)\b\s*[=: ]\s*["\']?)([^\s"\'<>;,]+)')

def sha(b): return hashlib.sha256(b).hexdigest()
def excluded(logical):
    low=logical.lower(); parts=low.split('/')
    if low in {'sasconfig/lev1/sas.servers','sasconfig/lev1/configdata/status.xml','sashome/deploymntreg/registry.xml','sashome/sasdeploymentregistry/9.4/registry.xml'}: return True
    if any(x in low for x in ('/misc/base/sasconf/','/sas_webapps/','/configurable/','/deployment/','/static/wars/','/logs/configure/','/sasapp/storedprocessserver/dtest/','/sasmeta/metadataserver/backups/','/hq-engine/hq-server/webapps/','/scripts/','/bundles/','/examples/','/dtest/','/web/activemq/bin/','/installmisc/installlogs/','/order_data/','/licenses/','/javadoc/')): return True
    if low.endswith('.extrato.txt'): return True
    if '/webapps/' in low or '/webapps-demo/' in low: return True
    return Path(low).suffix in EXCLUDED_SUFFIXES

def logical_from_member(name):
    # Collector preserves physical paths below ficheiros/. Resolve sharefs and symlink aliases to logical roots.
    if '/ficheiros/' not in name: return None
    p=name.split('/ficheiros/',1)[1]
    for root in ('opt/sas/sharefs/sasconfig/','opt/sas/sasconfig/','opt/sas/sharefs/sashome/','opt/sas/sashome/'):
        if p.startswith(root):
            logical_root='sasconfig' if 'sasconfig' in root else 'sashome'
            return logical_root+'/'+p[len(root):]
    return None

def normalize(data):
    # Binary data is compared byte-for-byte. Text normalization is UTF-8/latin-1 safe.
    if b'\x00' in data: return data, []
    text=data.decode('utf-8','replace').replace('\r\n','\n').replace('\r','\n')
    # Comments, generated timestamps and secret assignments are not functional
    # configuration for this comparison. Remove complete lines generically.
    kept=[]
    secret_line=re.compile(r'(?i)^\s*[<\w.:-]*(?:password|passwd|pwd|metapass|secret|token|credential)[\w.:-]*\s*[=:]')
    for line in text.split('\n'):
        s=line.strip()
        if not s or s.startswith('#') or s.startswith('//') or s.startswith('<!--'):
            continue
        # Collector may omit an entire sensitive XML/property element or
        # metadata connection option rather than replace its value.
        low=s.lower()
        if secret_line.match(line) or ('password' in low or 'passwd' in low or 'metapass' in low or 'securedpassword' in low):
            continue
        if low.startswith('-objectserverparms '):
            continue
        if ('<login ' in low and 'metadata login' in low) or ('security.combo.list' in low) or ('deploywiz.' in low and 'cred.' in low) or any(k in low for k in ('store.credentials','private.key','cache_credentials','credential','token','apisecret','access-key')):
            continue
        kept.append(line)
    text='\n'.join(kept).encode('utf-8')
    changes=[]
    def kv(m):
        key=m.group(1); val=m.group(2)
        k=key.decode('utf-8','replace').lower()
        marker=b'<CLIENT_VALUE>'
        changes.append(k)
        return key+marker
    text=KEY_VALUE.sub(kv,text)
    old=text
    text=EMAIL.sub(b'<CLIENT_EMAIL>',text)
    text=FQDN.sub(b'<CLIENT_HOST>',text)
    text=ABS_PATH.sub(b'<CLIENT_PATH>',text)
    if old!=text: changes.append('host/email/path')
    return text, sorted(set(changes))

def read_bundle(path):
    out={}
    with tarfile.open(path,'r:gz') as t:
        for m in t.getmembers():
            logical=logical_from_member(m.name)
            if not logical or not m.isfile() or excluded(logical): continue
            f=t.extractfile(m)
            if not f: continue
            data=f.read()
            # Multiple physical entries with same logical name become variants.
            out.setdefault(logical,[]).append((m.name,data))
    return out

def compare(baseline_root, bundles):
    """Return deterministic comparison rows for validated collector bundles."""
    base=Path(baseline_root); baseline={}
    for p in base.rglob('*'):
        if p.is_file() and p.name != '.LOCKED':
            rel=p.relative_to(base).as_posix()
            if rel.split('/')[0] in ('sasconfig','sashome') and not excluded(rel): baseline[rel]=p.read_bytes()
    rows=[]
    for bundle in bundles:
        bpath=Path(bundle); host=bpath.parent.name; active=read_bundle(bpath)
        for logical, variants in sorted(active.items()):
            ref=baseline.get(logical)
            for i,(physical,data) in enumerate(variants,1):
                raw=sha(data); refsha=sha(ref) if ref is not None else ''
                if ref is None: status='NO_BASELINE'; changes=[]; normsha=''
                elif data==ref: status='IDENTICAL_BYTES'; changes=[]; normsha=sha(data)
                else:
                    nb,changes=normalize(data); nr,_=normalize(ref); normsha=sha(nb)
                    status='IDENTICAL_AFTER_NORMALIZATION' if nb==nr else 'DIFFERENT'
                rows.append(dict(host=host,logical_path=logical,physical_path=physical,variant=i,status=status,active_sha256=raw,baseline_sha256=refsha,active_bytes=len(data),baseline_bytes=len(ref) if ref is not None else '',normalized_active_sha256=normsha,normalization_keys='|'.join(changes)))
    return rows

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--baseline',required=True); ap.add_argument('--bundle',action='append',required=True); ap.add_argument('--out',required=True); args=ap.parse_args()
    base=Path(args.baseline); baseline={}
    for p in base.rglob('*'):
        if p.is_file() and p.name not in {'.LOCKED'}:
            rel=p.relative_to(base).as_posix()
            if rel.split('/')[0] in ('sasconfig','sashome') and not excluded(rel): baseline[rel]=p.read_bytes()
    rows=[]
    for bundle in args.bundle:
        bpath=Path(bundle); host=bpath.parent.name; active=read_bundle(bpath)
        for logical, variants in sorted(active.items()):
            ref=baseline.get(logical)
            for i,(physical,data) in enumerate(variants,1):
                raw=sha(data); refsha=sha(ref) if ref is not None else ''
                if excluded(logical): status='OUT_OF_SCOPE'; changes=[]; normsha=''
                elif ref is None: status='NO_BASELINE'; changes=[]; normsha=''
                elif data==ref: status='IDENTICAL_BYTES'; changes=[]; normsha=sha(data)
                else:
                    nb,changes=normalize(data); nr,_=normalize(ref); normsha=sha(nb)
                    status='IDENTICAL_AFTER_NORMALIZATION' if nb==nr else 'DIFFERENT'
                rows.append(dict(host=host,logical_path=logical,physical_path=physical,variant=i,status=status,active_sha256=raw,baseline_sha256=refsha,active_bytes=len(data),baseline_bytes=len(ref) if ref is not None else '',normalized_active_sha256=normsha,normalization_keys='|'.join(changes)))
    fields=list(rows[0]) if rows else ['host','logical_path']
    with open(args.out,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    from collections import Counter
    print('rows',len(rows)); print('status',dict(Counter(r['status'] for r in rows))); print('out',args.out)
if __name__=='__main__': main()

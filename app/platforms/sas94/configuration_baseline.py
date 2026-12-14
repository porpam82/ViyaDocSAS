"""Non-executing comparison of verified originals with curated references."""
from collections import Counter
import hashlib
from pathlib import PurePosixPath
import re

from .parsers import safe_value, SECRET_KEY

# Reviewed, non-customer references only. Never promote an uploaded snapshot
# into the trusted set. No original vendor sample is bundled by default.
REFERENCES = ()
NORMALISATION = 'syntax-v1'
DIMENSIONS = ('release', 'revision', 'os', 'product', 'component', 'role', 'relative_path', 'normalisation')
SENSITIVE = re.compile(r'(?i)password|passwd|passphrase|\bpwd\b|metapass|secret|token|authorization|'
                       r'credential(?!s\b)|private.key|installation.key|BEGIN .*KEY|://[^/\s]*@')
SHELL = re.compile(r'(?:export\s+)?([A-Za-z_]\w*)=(.*)')
OPTION = re.compile(r'-([\w.]+)\s*(.*)')
SELECTED = re.compile(r'(?i)SASMAKEHOMEDIR|CERT_(?:HOME|LOC|KEY)|CALIST_LOC|USERMODS(?:_OPTIONS)?|'
                      r'CMD_OPTIONS|SPWNNAME|.*(?:_HOME|_PATH|_PORT)|SSL\w+|TLS\w+')
TLS = re.compile(r'(?i)\b(?:ssl\w+|tls\w*|netencryptalgorithm|dnsmatch|sspi|cert_\w+|calist_loc)\b')


def key_material(line):
    return bool(re.search(r'(?i)\b(?:api[_-]?key|keypass|pass|auth|pin|bearer)\s*[=: ]|'
                          r'\b[a-z0-9+/]{96,}={0,2}',line))


def statements(path, text):
    """Yield physical start lines. Preserve quoted whitespace and expressions."""
    suffix = PurePosixPath(path).suffix.lower()
    shell = suffix == '.sh' or path.endswith('/sasenv_local')
    if suffix in ('.cfg', '.sas'):
        text = re.sub(r"""("[^"]*"|'[^']*')|/\*(?:[^*]|\*(?!/))*\*/""",
                      lambda m: m[1] or ' ' + '\n'*m[0].count('\n'), text)
    pending = ''
    for number, line in enumerate(text.splitlines(),1):
        if not pending:
            start = number
        line = pending + line.strip()
        pending = ''
        if not line.strip():
            continue
        if line.endswith('\\') and not line.startswith('#'):
            pending = line[:-1] if len(line)<2048 else ''
            continue
        if suffix == '.sas' and not line.endswith(';'):
            pending = line + ' ' if len(line)<2048 else ''
            continue
        disabled = line.startswith('#') or suffix == '.sas' and line.startswith('*')
        if disabled:
            line = line[1:].strip()
        if shell:
            line = re.sub(r"""("[^"]*"|'[^']*')|(?:^|\s)#.*""", lambda m:m[1] or '',line).strip()
            match = SHELL.fullmatch(line)
            if match and match[2].strip(' "\'') in ('','$'+match[1],'${'+match[1]+'}'):
                continue
        elif suffix == '.cfg':
            match = OPTION.fullmatch(line)
        elif suffix == '.sas':
            match = re.fullmatch(r'(?i)options?\s+([a-z_]\w*)\s*=\s*(.+?);',line)
        else:
            match = re.fullmatch(r'([\w.-]+)(?:\s*=\s*|\s+)(.+)', line)
        if not line or len(line)>2048 or SENSITIVE.search(line) or safe_value(line)!=line:
            continue
        if match and SECRET_KEY.search(match[1]):
            continue
        if key_material(line):
            continue
        if not match and (disabled or not re.match(r'[A-Za-z./]',line)):
            continue
        yield start, disabled, match[1] if match else 'instruction', line


def normalise(line, bindings):
    # Only independently bound installation tokens can vary. Do not mask
    # arbitrary UUIDs, addresses, ports, users or numeric option values.
    for key, value in sorted(bindings.items(),key=lambda item:-len(item[1] or '')):
        if value and key in {'host','home','config','level','user','application','generated_id'}:
            line = re.sub(r'(?<![\w.-])'+re.escape(value)+r'(?![\w.-])','<'+key+'>',line)
    return ' '.join(re.findall(r"""(?:[^\s"']+|"[^"]*"|'[^']*')+""",line))


def snapshot(path, raw, context, bindings):
    """Fingerprint active instructions. A candidate is never an original."""
    entries = list(statements(path,raw.decode('utf-8',errors='replace')))
    rows = [(no,off,key,hashlib.sha256(normalise(line,bindings).encode()).hexdigest())
            for no,off,key,line in entries]
    return dict(context,normalisation=NORMALISATION,sha256=hashlib.sha256(raw).hexdigest(),
                classification='unverified',instructions=rows)


def compare(current, references):
    if not all(current.get(k) for k in DIMENSIONS if k!='revision'):
        return None
    matches = [ref for ref in references if ref.get('classification') in {'vendor_default','installation_generated'}
               and ref.get('verified') is True and ref.get('provenance')
               and re.fullmatch('[a-f0-9]{64}',ref.get('sha256',''))
               and all(ref.get(k)==current.get(k) for k in DIMENSIONS)]
    if len(matches)!=1:
        return None
    ref = matches[0]
    active = Counter((key,digest) for _,off,key,digest in ref['instructions'] if not off)
    added, disabled = [], set()
    for no,off,key,digest in current['instructions']:
        pair = key,digest
        if off:
            disabled.add(pair)
        elif active[pair]:
            active[pair]-=1
        else:
            added.append((key,no))
    changes = []
    for pair in list(active.elements()):
        if pair in disabled:
            changes.append(('Disabled',pair[0],None))
        elif any(k==pair[0] for k,_ in added):
            replacement = next(item for item in added if item[0]==pair[0])
            added.remove(replacement)
            changes.append(('Modified',*replacement))
        else:
            changes.append(('Removed',pair[0],None))
    changes.extend(('Added',*item) for item in added)
    return ref,changes


def trusted_change(row):
    """Uploaded metadata alone cannot certify a reference."""
    return any(ref.get('verified') is True and ref.get('classification') in
               {'vendor_default','installation_generated'} and ref.get('provenance')
               and ref.get('sha256') == row.get('reference_sha256')
               and ref['classification'] == row.get('reference_class')
               and ref['provenance'] == row.get('reference_origin') for ref in REFERENCES)


def site_settings(path, raw):
    """Additional positive projections for older archives. Never export scripts."""
    name = PurePosixPath(path).name.lower()
    if not (name.endswith(('_usermods.sh','_usermods.sas','_usermods.cfg')) or name=='objectspawner.sh'):
        return
    for number,off,key,line in statements(path,raw.decode('utf-8',errors='replace')):
        if off or key=='instruction':
            continue
        if name.endswith('.sh'):
            if not SELECTED.fullmatch(key):
                continue
            if key in {'CMD_OPTIONS','USERMODS','USERMODS_OPTIONS'} and not TLS.search(line):
                continue
            if key=='CERT_KEY' and not re.search(r'=(?:["\x27])?(?:/|\$)',line):
                continue
        elif name.endswith('.sas'):
            if not re.fullmatch(r'(?i)options?\s+[a-z_]\w*\s*=\s*[\w./-]+;',line):
                continue
        elif key.lower() not in {'objectserverparms','netencryptalgorithm','sslcertloc','sslpvtkeyloc',
                                 'sslcalistloc','work','utilloc','memsize','sortsize','port'}:
            continue
        yield number,line


def context_for(path, metadata):
    """Keep distinct deployments, instances and configuration levels scoped."""
    home = metadata.get('home')
    level = re.search(r'/(Lev\d+)/',path,re.I)
    relative = path
    if level:
        relative = path[level.end():]
    elif home and path.startswith(home.rstrip('/')+'/'):
        relative = path[len(home.rstrip('/'))+1:]
    parts = PurePosixPath(relative).parts
    return dict(release=metadata.get('release'),revision=metadata.get('revision'),os=metadata.get('os'),
                role=metadata.get('role'),product=parts[0] if parts else None,
                component=parts[-2] if len(parts)>1 else parts[0] if parts else None,
                relative_path=relative,level=level[1] if level else None)


def project(payloads, originals, envelope, facts):
    """Run after native parsers, so version evidence is already available."""
    from .shell_collection import _hash, _digest_value
    host = envelope['hostname']
    keys = {'sas.paths.home':'home','sas.paths.config':'config','sas.release':'release','sas.maintenance':'release','system.os':'os','sas.home':'home',
            'sas.installer_account':'user','sas.installer_recorded':'user','sas.order':'order',
            'system.fqdn':'host','sas.config_root':'config','software_order.order_number':'order'}
    values = {}
    for fact in facts:
        key = fact.get('key')
        if (key in keys and fact.get('status')=='confirmed' and fact.get('host')==host
                and isinstance(fact.get('value'),str)):
            values.setdefault(keys[key],set()).add(fact['value'])
    metadata = {k:next(iter(v)) for k,v in values.items() if len(v)==1}
    metadata['role'] = sorted(envelope.get('selected_roles') or envelope.get('roles') or [])
    media = {f['source'].get('file') for f in facts if f.get('key')=='order.number'
             and f.get('status')=='confirmed' and f.get('value') and f['value']==metadata.get('order')}
    revisions = {f['value'] for f in facts if f.get('key')=='order.ship_event' and f.get('status')=='confirmed'
                 and f['source'].get('file') in media and f['source'].get('file') and isinstance(f.get('value'),str)}
    if len(revisions)==1:
        metadata['revision']=next(iter(revisions))
    for name,entry in originals.items():
        source=entry['source']
        path=source.get('file','')
        if not path or entry.get('host')!=host or not path.endswith(('.cfg','.sh','.sas','.conf','.properties','/sasenv_local','/sasauth')):
            continue
        raw=payloads[name]
        if not REFERENCES and not path.lower().endswith(('_usermods.sh','_usermods.sas','_usermods.cfg','/objectspawner.sh')):
            continue
        if len(raw)>262144 or b'\x00' in raw or _hash(raw)!=_digest_value(source.get('sha256')):
            continue
        selected=list(site_settings(path,raw))
        comparison = None
        # Redaction is not evidence that an installation setting was removed.
        if REFERENCES and 'sanitized_from' not in entry:
            context=context_for(path,metadata)
            comparison=compare(snapshot(path,raw,context,{**{k:v for k,v in metadata.items() if isinstance(v,str)},
                                                          'level':context['level']}),REFERENCES)
        if comparison is not None:
            ref,changes=comparison
            display = dict(selected)
            selected=[(no, action+' '+display.get(no,key)) for action,key,no in changes]
        for no,line in selected:
            value={'statement':line}
            if comparison is not None:
                value.update(reference_sha256=ref['sha256'],reference_origin=ref['provenance'],
                             reference_class=ref['classification'])
            location=dict(source,locator='Selected configuration instruction')
            if no is None:
                location.pop('line',None)
                location['locator']='Complete file comparison with verified reference'
            else:
                location['line']=no
            yield name, {'key':'inventory.configuration_instructions','host':host,'status':'confirmed',
                         'evidence_class':'file_configuration','value':value,
                         'source':location}

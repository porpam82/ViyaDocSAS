"""Section 4.1.9: selected current settings and attributable changes.

Values are source observations; defaults are reporting policy, not a measured
before/after change. No client paths or example configuration live here.
"""
from pathlib import Path, PurePosixPath
import hashlib
import os
import re

from .engagement import missing


def baseline_setting_status(path, key):
    """Return a conservative baseline status for a selected assignment.

    The baseline root is supplied by the processing environment. A missing or
    unreadable baseline never proves a difference. All available variants are
    considered so a product-specific baseline remains valid for future sites.
    """
    configured = os.environ.get('SAS94_BASELINE_ROOT')
    # Explicit test/controlled roots from older evidence fixtures remain
    # supported. Production fallback is always the versioned official tree.
    if configured and (Path(configured) / 'CONTENT_BASELINE').is_dir():
        directory = Path(configured) / 'CONTENT_BASELINE' / PurePosixPath(path).name
        variants = sorted(directory.glob('variant-*/*')) if directory.is_dir() else []
        from .configuration_baseline import statements
        for candidate in variants:
            try:
                raw = candidate.read_bytes()
            except OSError:
                continue
            if any(not disabled and observed_key == key
                   for _, disabled, observed_key, _ in statements(path, raw.decode('utf-8', errors='replace'))):
                return 'PRESENT'
        if variants:
            return 'ABSENT'
        return None
    try:
        from .baseline import resolve_root, validate
        root = resolve_root()
        validate(root)
    except (FileNotFoundError, OSError, ValueError):
        # A missing or invalid baseline cannot prove a configuration change.
        return None
    raw_path = PurePosixPath(path).as_posix()
    candidates = []
    for physical, logical in (('/opt/sas/sasconfig/', 'sasconfig/'),
                              ('/opt/sas/sashome/', 'sashome/'),
                              ('/opt/sas/sharefs/sasconfig/', 'sasconfig/'),
                              ('/opt/sas/sharefs/sashome/', 'sashome/')):
        if raw_path.startswith(physical):
            candidates.append(root / (logical + raw_path[len(physical):]))
    # Keep a basename fallback only for the existing selected configuration
    # contract. It never searches outside the validated baseline tree.
    candidates.extend(root / prefix / PurePosixPath(path).name for prefix in ('sasconfig', 'sashome'))
    variants = [candidate for candidate in candidates if candidate.is_file()]
    if not variants:
        return None
    from .configuration_baseline import statements
    found = False
    for candidate in variants:
        try:
            raw = candidate.read_bytes()
        except OSError:
            continue
        for _, disabled, observed_key, _ in statements(path, raw.decode('utf-8', errors='replace')):
            if not disabled and observed_key == key:
                found = True
                break
        if found:
            break
    return 'PRESENT' if found else 'ABSENT'


def relevant(category,path,row):
    name=PurePosixPath(path).name.lower()
    if category=='configuration_instructions':
        return isinstance(row.get('statement'),str) and bool(row['statement'])
    if category=='jvm_options':return True
    if category in {'authentication','authentication_configuration'}:return name=='sasauth' and bool(row.get('pam_type'))
    if name=='sasenv_local':return category in {'configuration','configuration_expressions'}
    if name=='sasauth.conf':
        # ``methods=pw`` is the SAS installation default.  It remains in the
        # raw inventory for auditability, but it is not a custom configuration
        # row.  Other authentication methods and service controls remain
        # reportable when they are explicitly observed.
        key = str(row.get('key') or '').lower()
        if key == 'methods':
            value = str(row.get('value') or '').strip().lower()
            return value not in {'', 'pw'}
        return key in {'pamservice','pam_service'}
    if name in {'sasv9_local.cfg','sasv9_usermods.cfg'}:
        return category=='configuration'
    if category == 'service_source_effects' and name == 'level_env.sh':
        return bool(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*_HOME', str(row.get('name') or '')))
    return name.endswith('.cfg') and row.get('key','').upper() in {'WORK','UTILLOC','MEMSIZE','SORTSIZE'}


def source_selection(paths,components,accepted):
    """Keep native retained snapshots out of current configuration by default.

    ``components`` must already be restricted to the candidate's host. A current
    process attributed to the exact snapshot boundary is an explicit exception;
    a process at the parent MetadataServer does not activate its backups.
    Preserve the existing runtime exception for native Metadata snapshots.
    """
    from .component_scope import metadata_snapshot_root, current_component_source, runtime_binding, retained_configuration
    # Environment Manager retains full configuration trees on agent upgrades.
    archived = [path for path in paths if path and re.search(
        r'/SASEnvironmentManager/(?:agent|server)-backup_\d{4}-\d{2}-\d{2}-\d{1,2}-\d{1,2}-\d{1,2}(?:/|$)', path, re.I)]
    if archived:
        return {'included_in_current_configuration':False, 'status':'archived_environment_manager',
                'reason':'Timestamped Environment Manager upgrade backup.',
                'unqualified_paths':archived, 'snapshot_roots':[], 'runtime_bindings':[]}
    retained = [path for path in paths if path and retained_configuration(path)]
    if retained:
        return {'included_in_current_configuration':False, 'status':'retained_configuration',
                'reason':'Retained configuration copy excluded from current settings.',
                'unqualified_paths':retained, 'snapshot_roots':[], 'runtime_bindings':[]}
    snapshots={path:metadata_snapshot_root(path) for path in paths if path}
    snapshots={path:root for path,root in snapshots.items() if root}
    bindings=[];unqualified=[]
    for path,root in snapshots.items():
        matches=[row for row in components if current_component_source(row,path,accepted)]
        if not matches:unqualified.append(path)
        for row in matches:
            bindings.append({'path':path,'snapshot_root':root,
                'component_root':row['paths']['root'],'component_source':row.get('source'),
                'processes':[{key:link.get(key) for key in ('status','association','matched_path','source')}
                             for link in row.get('processes',[])
                             if runtime_binding({'processes':[link]},within=root)]})
    included=not unqualified
    return {'included_in_current_configuration':included,
            'status':('source_configuration' if not snapshots else
                      'runtime_bound_snapshot' if included else 'retained_metadata_snapshot'),
            'reason':('Selected source settings; no runtime-effective or historical change claim.' if not snapshots else
                      'Current process evidence is bound to every exact retained Metadata snapshot source.' if included else
                      'Native retained Metadata snapshot without an attributable current process inside its exact boundary; retained as evidence, excluded from current configuration.'),
            'snapshot_roots':sorted(set(snapshots.values())),
            'unqualified_paths':unqualified,'runtime_bindings':bindings}


def setting_lines(observations):
    """Retain source order, repeated assignments and unexpanded expressions."""
    from .remaining_data import rec
    result=[];seen=set()
    for row in sorted(observations,key=lambda r:r.get('source',{}).get('line') or 0):
        if row.get('pam_type') and row.get('arguments_exported') is False and not row.get('arguments'):
            # A newer parser may recover arguments omitted by an older import of
            # the exact same source line/snapshot. Keep the complete projection.
            if any(other.get('arguments_exported') is True
                   and other.get('source',{}).get('line')==row.get('source',{}).get('line')
                   and all(other.get(k)==row.get(k) for k in ('pam_type','control','module','include_reference'))
                   for other in observations):continue
        path=row['source']['path'];name=PurePosixPath(path).name.lower()
        if row.get('option'):continue  # JVM display is deliberately only Xmx/Xms.
        key=row.get('key');value=row.get('value')
        if row.get('statement'):
            value=row['statement']
        elif row.get('pam_type'):
            value=' '.join(str(v) for v in (row['pam_type'],row.get('control'),
                             row.get('module') or row.get('include_reference'),row.get('arguments')) if v)
        elif value is None:continue
        elif name in {'sasenv_local','level_env.sh'}:value=str(key)+'='+str(value)
        elif name=='sasauth.conf':value=str(key)+'='+str(value)
        else:value='-'+str(key)+' '+('"'+str(value)+'"' if any(c.isspace() for c in str(value)) else str(value))
        from .configuration_baseline import SENSITIVE, key_material
        # A parsed PAM stack type is syntax. Still screen the entire payload.
        payload = value[5:] if row.get('pam_type') == 'auth' and value.startswith('auth ') else value
        if SENSITIVE.search(value) or key_material(payload):continue
        identity=(row.get('source',{}).get('line'),value)
        if identity in seen:continue
        seen.add(identity)
        item=rec(value,row,'Selected source configuration, in file order; expressions are literal and not expanded. No runtime or historical change test.')
        if row.get('arguments_exported') is False:
            item.update(highlight=True,reason='Some PAM module arguments were omitted by the collection policy.')
        result.append(item)
    return result


def policy(value,locator):
    from .remaining_data import rec
    path=Path(__file__).resolve().parents[3]/'docs/sas94/CUSTOM_CONFIGURATION.md'
    source={'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'locator':locator,'type':'user_authorized_reporting_rule'}
    record=rec(value,{'source':source,'evidence_class':'operator_assertion','method':'manual'},
               'User-authorized report default (2026-11-12); not an automatically observed change history.')
    record['method']='report_default'
    return record


def heap_text(option,value):
    # Keep the source spelling and units; no MB/GB conversion or rounding.
    return option.lstrip('-').lower()+' '+str(value)


def apply_defaults(row):
    setenv=bool(re.fullmatch(r'setenv(?:[0-9]+_[0-9]+)?\.sh',row['filename'].get('value') or '',re.I))
    if not row['type'].get('value'):row['type']=policy('Modification','defaults.type')
    if setenv:
        row['change'].update(highlight=True,review_required=True,
                             review_reason='Always highlighted for the user to confirm the JVM sizing.')
    return row


def usermods_display(source):
    """Hide the leading comment banner; retain the collected snapshot intact."""
    text=source['value'];offset=0
    # Only leading standalone blocks are presentation boilerplate. Do not
    # interpret inline comments or comment markers in quoted option values.
    while match := re.match(r'\s*/\*(?:(?!\*/).)*\*/[ \t]*(?:\r?\n|$)',text[offset:],re.S):
        offset+=match.end()
    if not offset:return {**source,'verbatim_source_text':True}
    remainder=text[offset:]
    spacing=re.match(r'(?:[ \t]*\r?\n)*',remainder).end()
    offset+=spacing
    return {**source,'value':text[offset:],'verbatim_source_text':True,
            'display_omitted_leading_lines':text[:offset].count('\n'),
            'derivation':'Leading comment banner omitted from report only, as requested; remaining source characters unchanged. Complete file retained in collection evidence.'}


def custom_row(candidate):
    from .remaining_data import rec
    name=candidate['filename']['value'];settings=candidate['current_settings']
    jvm=any(k in settings for k in ('-Xmx','-Xms'))
    lines=candidate['setting_lines']
    if jvm:
        selected=[settings.get(k) for k in ('-Xmx','-Xms')]
        evidence = [v for v in selected if v and v.get('value')]
        texts = []
        for option, setting in zip(('-Xmx','-Xms'), selected):
            if setting and setting.get('value'):
                texts.append(heap_text(option, setting['value']))
            elif option == '-Xms' and candidate.get('xms_absence'):
                evidence.extend(candidate['xms_absence'])
                texts.append('xms not explicitly set in this file')
            else:
                texts.append(option[1:].lower() + ' not established by this collection')
        change=rec('\n'.join(texts), evidence,
                   'File-level heap options, not a runtime measurement or a confirmed change.')
        change.update(highlight=True, review_required=True)
        return {'type':rec('Current setting', evidence, 'Observed JVM configuration.'),
                'directory':candidate['directory'], 'filename':candidate['filename'],
                'change':change, 'reason':rec('Change not established', evidence,
                                               'No baseline or attributed change record.')}
    elif (name.lower()=='sasv9_usermods.cfg' and not candidate.get('projected')
          and candidate.get('source_text',{}).get('value') and len(candidate['source_text']['value']) < 2048):
        from .configuration_baseline import SENSITIVE, key_material
        change=usermods_display(candidate['source_text'])
        if SENSITIVE.search(change.get('value') or '') or key_material(change.get('value') or '') or any(
                not line.strip().startswith('-') for line in change['value'].splitlines() if line.strip()):
            change=rec('\n'.join(v['value'] for v in lines),lines,'Selected active options only.')
    elif lines:
        change=rec('\n'.join(v['value'] for v in lines),lines,'Source-backed settings; user requests their display as the custom-configuration entry.')
        if any(v.get('highlight') for v in lines):change['highlight']=True
        if name.lower()=='sasv9_usermods.cfg' and not candidate.get('projected'):
            change.update(highlight=True,reason='Complete original text has not been collected; this is a selected-field reconstruction.')
    else:change=missing('No permitted source settings collected.')
    if candidate.get('selection'):change['configuration_selection']=candidate['selection']
    if candidate.get('baseline'):
        change['baseline']=candidate['baseline']
    kind = 'Modification' if candidate.get('baseline') else 'Current setting'
    reason = (candidate.get('baseline') or {}).get('reason') if candidate.get('baseline') else None
    return {'type':rec(kind,lines or [change]),'directory':candidate['directory'],
            'filename':candidate['filename'],'change':change,
            'reason':rec(reason, candidate['setting_lines']) if reason else missing('No attributed reason supplied.')}


def grid_spawner_evidence(model, host, change, text):
    """Match the named spawner and DNS option to a local Grid configuration."""
    from .capture_scope import same_capture
    from .component_scope import component_reference, identified_component
    if not model or not host:
        return []
    names = re.findall(r'(?im)^\s*(?:export\s+)?SPWNNAME\s*=\s*(.+)$', text)
    options = re.findall(r'(?im)^\s*(?:export\s+)?CMD_OPTIONS\s*=\s*(.+)$', text)
    if (len(names) != 1 or len(options) != 1
            or not re.search(r'(?i)\bgrid\b', names[0].split('#')[0])
            or not re.search(r'(?i)(?:^|\s)-dnsmatch\s+\$(?:HOSTNAME|\{HOSTNAME\})(?=\s|$)',
                             options[0].strip(' "\'').split('#')[0])):
        return []
    refs = change.get('sources', [])
    if not refs or len({ref.get('source_id') for ref in refs}) != 1:
        return []
    catalog = {s['id']: s for s in model.r.bundle.get('sources', [])}
    original = catalog.get(refs[0].get('source_id'), {})
    if not original.get('sha256') or not model.r.same_host(original.get('collection_host'), host):
        return []
    if any(ref.get('sha256') != original['sha256'] or ref.get('path') != original.get('path')
           or ref.get('hash_basis') != 'source_content' for ref in refs):
        return []
    return [component_reference(row) for row in model.r.inventory.get('discovered_components', [])
            if row.get('type') in {'lsf_cluster', 'lsf_control', 'lsf_execution', 'sas_grid_server'}
            and model.scope.belongs(row.get('scope', {}).get('host'), host)
            and identified_component(row, model.scope.accepted)
            and same_capture(row, {'source':refs[0]}, catalog)]


def technical_purpose(records, model=None, host=None):
    """Describe the active syntax after resolving saved answers, without asserting intent."""
    from .remaining_data import rec
    _, directory, filename, change, reason = records
    if (reason.get('status') not in {'not_found', 'confirmed'}
            or reason.get('value') not in (None, '', 'Change not established')
            or not change.get('value')):
        return
    name = (filename.get('value') or '').lower()
    path = (directory.get('value') or '').lower().rstrip('/')
    text = re.sub(r'/\*.*?\*/', '', change['value'], flags=re.S)
    text = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith(('#', '*')))
    purposes = []
    context = []
    if name == 'objectspawner.sh' and path.endswith('/objectspawner'):
        context = grid_spawner_evidence(model, host, change, text)
        if context:
            purposes.append('Enable SAS Object Spawner for Grid operation.')
    def add(pattern, description):
        if re.search(pattern, text, re.I | re.M):
            purposes.append(description)

    add(r'^\s*(?:export\s+)?SASMAKEHOMEDIR\s*=\s*["\x27]?1["\x27]?\s*(?:;|#|$)',
        'Enable automatic user home directory creation.')
    for component, label in [('metadataserver', 'SAS Metadata Server'), ('objectspawner', 'SAS Object Spawner'),
                             ('connectspawner', 'SAS/CONNECT')]:
        if path.endswith('/' + component):
            add(r'-netencryptalgorithm\s+["\x27]?(?:ssl|tls)\b',
                'Enable TLS encryption for ' + label + ' communications.')
    if name == 'sasauth.conf':
        add(r'^\s*methods\s*=\s*pam\b', 'Enable PAM authentication.')
    if name == 'sasauth':
        add(r'^\s*-?(?:auth|account|session|password)\s+\S+', 'Configure PAM authentication for SAS.')
    add(r'\boptions\s+[^;]*\bDATESTYLE\s*=\s*DMY\b', 'Configure day-month-year date interpretation.')
    add(r'-objectserverparms\b[^\n]*\bserver\s*=[^\n]*Logical OLAP Server', 'Configure the logical OLAP server association.')
    if name == 'sasenv_local':
        add(r'^\s*(?:export\s+)?\w+=(?=\S).*oracle|^\s*(?:export\s+)?ORACLE_HOME=\S', 'Enable Oracle client connectivity.')
        add(r'^\s*(?:export\s+)?\w*ODBC\w*=\S|^\s*(?:export\s+)?\w+=.*odbc', 'Enable ODBC connectivity.')
    for option, description in [('work', 'temporary workspace location'), ('utilloc', 'utility file location'),
                                ('memsize', 'session memory limits'), ('sortsize', 'sorting memory limits')]:
        add(r'^\s*-' + option + r'\s+\S+', 'Configure SAS ' + description + '.')
    add(r'^\s*-?Xm[sx]\s*\d+[kmgt]?\b', 'Configure JVM heap memory.')
    record = rec('\n'.join(purposes) or 'Custom configuration', [change, *context], 'Technical purpose of selected configuration only.')
    if record.get('value'):
        reason.update(record, highlight=not purposes)

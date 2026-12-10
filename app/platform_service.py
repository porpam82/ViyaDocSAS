"""Explicit web adapters over the existing platform engines.

Uploaded originals are immutable. A job receives an exact source/answer snapshot;
the web layer never invokes a workbook to complete either platform's report.
"""
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from .questionnaire import Field

PLATFORMS = {'viya4': 'SAS Viya 4', 'sas94': 'SAS 9.4 Linux'}
TOPOLOGIES = {'single': 'Single Machine', 'multi-tier': 'Multi-Tier', 'grid': 'Grid'}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def contained(root, relative):
    root = Path(root).resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root) or candidate == root:
        raise ValueError('O caminho do ficheiro não pertence à instalação.')
    return candidate


def source_records(job):
    return [deepcopy(row) for row in job.get('collections', []) if row.get('active', True)]


def _sas_identities(bundles):
    """Do not let the native short-name merger collapse distinct machines."""
    seen = {}
    for bundle in bundles:
        for host in bundle.get('hosts', []):
            short = str(host.get('hostname', '')).rstrip('.').casefold()
            fqdn = str(host.get('fqdn') or '').rstrip('.').casefold()
            if short in seen and fqdn and seen[short] and seen[short] != fqdn:
                raise ValueError('Existem máquinas com o mesmo nome curto e FQDN diferentes. '
                                 'Confirme as identidades nas recolhas antes de as consolidar.')
            if short:
                seen[short] = fqdn or seen.get(short, '')


def extract_installation(job, folder):
    platform = job.get('platform', 'viya4')
    records = source_records(job)
    paths = []
    for row in records:
        path = contained(Path(folder) / 'input', row['stored'])
        if not path.is_file() or (row.get('sha256') and digest(path) != row['sha256']):
            raise ValueError('A integridade de uma recolha não corresponde ao registo guardado.')
        paths.append(path)
    if platform == 'viya4':
        from .platforms.viya4.collector import extract
        from .workflows import prepare_deployment
        # Earlier Viya collections remain immutable in source/report history.
        archive = paths[-1] if paths else Path(folder) / 'input' / 'archive.tgz'
        extracted = extract(archive)
        attachments = job.get('attachments', {})
        for attachment in attachments.values():
            path = contained(Path(folder) / 'input', attachment['stored'])
            if not path.is_file() or (attachment.get('sha256') and digest(path) != attachment['sha256']):
                raise ValueError('A integridade de um complemento não corresponde ao registo guardado.')
        report, data = attachments.get('deployment'), attachments.get('deployment_data')
        prepare_deployment(extracted,
            report=contained(Path(folder) / 'input', report['stored']) if report else None,
            data=contained(Path(folder) / 'input', data['stored']) if data else None,
            report_name=report['name'] if report else None,
            data_name=data['name'] if data else None)
        from .platforms.viya4.web_sources import apply_web_sources
        supplements = [{'kind': kind, 'path': contained(Path(folder)/'input', row['stored']),
                        'name': row['name']} for kind, row in attachments.items()
                       if kind in {'project_zip','license','procsetinit'}]
        extracted = apply_web_sources(extracted, supplements, job.get('answers'),
            selected_project=attachments.get('project_zip', {}).get('selected_project'),
            installation_customer=job.get('customer'))
        return extracted
    if platform != 'sas94' or not paths:
        raise ValueError('Selecione uma plataforma suportada e pelo menos uma recolha.')
    from .platforms.sas94.evidence import load_collection, consolidate
    # Keep temporary 7Z expansion inside the worker's existing disk budget.
    attempt = contained(Path(folder) / 'attempts', job['job_token']) if job.get('job_token') else None
    bundles = [load_collection(path, temp_parent=attempt) for path in paths]
    _sas_identities(bundles)
    bundle = consolidate(bundles)
    # Operator labels organize the web catalogue; they must not override
    # contradictory source customer/environment identities.
    for field, source_field in [('customer', 'client'), ('environment', 'environment')]:
        expected, observed = str(job.get(field, '')).strip(), str(bundle.get(source_field) or '').strip()
        if expected and observed and expected.casefold() != observed.casefold():
            raise ValueError('A identificação de cliente/ambiente não coincide com as recolhas. '
                             'Confirme o conjunto antes de gerar documentação.')
    return bundle


def _as_text(value):
    if value is None:
        return ''
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)



def _evidence_status(record):
    """Translate native provenance classes without claiming live operation."""
    if record.get('status') in {'conflict','missing','not_found','partial','review','unresolved'}:
        return record['status']
    classes = set(record.get('evidence_classes', []))
    if record.get('evidence_state'):
        return record['evidence_state']
    if classes & {'operator_assertion','manual_user','document_control'} or record.get('method') == 'manual':
        return 'provided'
    if classes and classes <= {'live_system','supplied_linux_capture'}:
        return 'observed'
    return 'configured' if classes else 'review'


def _source_hosts(bundle):
    """Read the saved native diagram mapping, never infer FQDNs or roles."""
    from .platforms.sas94.report import Resolver, ACCEPTED
    from .redaction import sanitize_value
    resolver = Resolver(bundle, {})
    mapped = bundle.get('_web_architecture', {}).get('hosts', [])
    result = []
    for raw in bundle.get('hosts', []):
        short = raw.get('hostname')
        matches = [host for host in mapped if any(resolver.same_host(short, alias)
                   for alias in host.get('aliases', []))]
        record = {'value':None,'status':'conflict' if len(matches)>1 else 'missing','sources':[]}
        roles = []
        if len(matches)==1:
            record = sanitize_value(deepcopy(matches[0].get('hostname') or record))
            roles = [sanitize_value(deepcopy(role)) for role in matches[0].get('roles', [])
                     if role.get('sources')]
        # A short name is a scoped identifier, not evidence of a complete FQDN.
        value = record.get('value')
        fqdn = value if (record.get('status') in ACCEPTED and record.get('sources')
                         and isinstance(value,str) and '.' in value) else None
        for role in roles:
            role['display_status'] = _evidence_status(role)
        result.append({**deepcopy(raw), 'fqdn':fqdn,
            'identity':record, 'identity_status':(_evidence_status(record)
                if fqdn or record.get('status')=='conflict' else 'missing'),
            'roles':[r['value'] for r in roles if r.get('value')], 'role_records':roles})
    return result


def _summary_conflict_candidates(bundle, row):
    """Enrich old saved coverage for display; never rewrite a report or answer."""
    from .redaction import sanitize_value
    candidates = row.get('candidates', [])
    normalized = row.get('normalized_field', '')
    if (not candidates and row.get('status')=='conflict' and row.get('host')
            and normalized.startswith('servers[].summary.')):
        from .platforms.sas94.report import Resolver
        # Use the native field resolver and its exact host/class filters, not
        # a global fact-key search or an arbitrary display-label association.
        observed = Resolver(bundle, {}).resolve(row['field'], {'host':row['host']})
        if observed.get('status')=='conflict':
            candidates = observed.get('candidates', [])
    candidates = sanitize_value(deepcopy(candidates))
    for candidate in candidates:
        value = candidate.get('value')
        if (normalized=='servers[].summary.memory_ram'
                and isinstance(value,(int,float)) and not isinstance(value,bool)):
            candidate['raw_value'] = value
            candidate['value'] = f'{value/1024**3:g} GiB'
    return candidates


def fields_and_records(job):
    """A complete editable catalogue, including already populated fields."""
    if job.get('platform', 'viya4') == 'viya4':
        from .platforms.viya4.fields import FIELDS
        from .platforms.viya4.collector import resolve
        return list(FIELDS), resolve(job.get('extracted'), job.get('answers') or {})
    extracted = job.get('extracted') or {}
    coverage = extracted.get('_web_coverage', {})
    fields, records = [], {}
    from .platforms.sas94.architecture import ROLE_NAMES
    bundle = job.get('extracted') or {}
    display_hosts = _source_hosts(bundle)
    for host in display_hosts:
        hostname = host['hostname']
        display = host.get('fqdn') or hostname
        key = 'architecture.roles@' + hostname
        observations = [f for f in bundle.get('facts', []) if f.get('scope', {}).get('host') == hostname
                        and f.get('key') in {'collection.roles','identity.roles','system.roles','infrastructure.roles'}]
        labels = list(dict.fromkeys(ROLE_NAMES.get(str(role), str(role)) for row in observations
            for role in (row['value'] if isinstance(row.get('value'),list) else [row.get('value')]) if role))
        fields.append(Field(key, 'Funções — ' + display, 'Arquitetura e funções',
            'Separe por vírgula: Metadata, Compute, Grid Control, Grid Node, Midtier, Shared infrastructure. '
            'Uma alteração é uma declaração do operador; indique a justificação.', multiline=True))
        classes = {row.get('evidence_class') for row in observations}
        state = ('conflict' if any(row.get('status')=='conflict' for row in observations) else
                 'provided' if classes & {'operator_assertion','manual_user'} else
                 'configured' if classes & {'file_configuration','recorded_configuration'} else 'observed')
        records[key] = {'value': ', '.join(labels), 'status': state if observations else 'missing',
            'source': [f.get('source',{}) for f in observations], 'note': 'As observações originais permanecem preservadas.'}
        link_key = 'architecture.relationships@' + hostname
        fields.append(Field(link_key, 'Ligações declaradas — ' + display, 'Arquitetura e funções',
            'Uma ligação por linha: FQDN do destino | tipo de ligação. Apenas servidores identificados; '
            'indique a fonte ou justificação na nota. Deixe vazio se não houver evidência.', True, True))
        records[link_key] = {'value':'', 'status':'optional', 'source':[], 'note':'Não são criadas ligações automaticamente.'}
    from .web.field_labels import sas94_field_label, sas94_group_label
    ordinals = {}
    for row in coverage.get('fields', []):
        key = row.get('answer_key') or row.get('field')
        if not key or key in records:
            continue
        # Rows remain scoped to their native stable host/row identifiers.
        row_id = key.split('@row:',1)[1] if '@row:' in key else None
        if row_id and row_id not in ordinals:
            ordinals[row_id] = len(ordinals)+1
        label = sas94_field_label(row,display_hosts,row_number=ordinals.get(row_id))
        group = sas94_group_label(row.get('section'))
        fields.append(Field(key, label, group, 'Fonte e âmbito conservados na revisão.',
                            not row.get('required', True), True))
        alternatives = _summary_conflict_candidates(bundle, row)
        sources = deepcopy(row.get('sources', []))
        for candidate in alternatives:
            source = candidate.get('source')
            if source and source not in sources:
                sources.append(source)
        records[key] = {**row, 'value': _as_text(row.get('value')),
                        'source': sources,
                        'note': row.get('reason') or '',
                        'status': row.get('status', 'not_found'),
                        'alternatives': alternatives}
    # Keep historical/manual-only answers visible, even if a new source set no
    # longer instantiates their original row. They are not silently discarded.
    for key, answer in job.get('answers', {}).items():
        if key not in records:
            answer = answer if isinstance(answer, dict) else {'value': answer}
            from .platforms.sas94.web_editing import web_row_schemas
            schema = next((s for s in web_row_schemas(bundle) if s['id']==answer.get('web_table')),None)
            group = ('Linhas acrescentadas — '+schema['label']) if schema else 'Respostas preservadas — rever âmbito'
            row_id = answer.get('web_row')
            if row_id and row_id not in ordinals:
                ordinals[row_id] = len(ordinals)+1
            label = sas94_field_label({'field':key,'label':answer.get('web_label')},
                display_hosts,row_number=ordinals.get(row_id))
            fields.append(Field(key,label,group,multiline=True))
            records[key] = {'value': _as_text(answer.get('value')), 'status': 'review',
                            'source': answer.get('source', ''), 'note': ('Linha acrescentada pelo técnico; complete os campos antes de gerar.' if schema else 'Resposta histórica: confirmar o âmbito atual.')}
    return fields, records


def validate_web_answer(platform, key, value, note, bundle=None):
    import re
    if platform != 'sas94':
        return
    if key == 'document.version' and value and not re.fullmatch(r'v?[0-9]+[.][0-9]{1,2}', value):
        raise ValueError('A versão documental deve ter um formato como 1.01.')
    if key.startswith('architecture.roles@') and value:
        from .platforms.sas94.architecture import ROLE_NAMES
        allowed = {name.casefold() for name in ROLE_NAMES} | {name.casefold() for name in ROLE_NAMES.values()}
        if any(part.strip().casefold() not in allowed for part in re.split('[,;\n]', value) if part.strip()):
            raise ValueError('Uma função não é reconhecida. Utilize as funções indicadas junto do campo.')
        if not note:
            raise ValueError('Indique a fonte ou justificação das funções declaradas.')
    if key.startswith('architecture.relationships@') and value:
        names = {str(name).casefold() for host in (bundle or {}).get('hosts', [])
                 for name in (host.get('hostname'),host.get('fqdn')) if name}
        for line in value.splitlines():
            parts = [part.strip() for part in line.split('|')]
            if len(parts)!=2 or parts[0].casefold() not in names or not parts[1]:
                raise ValueError('Cada ligação precisa de um servidor de destino identificado e de um tipo, separados por |.')
        if not note:
            raise ValueError('Indique a fonte ou justificação das ligações declaradas.')


def _manual_topology(bundle, answers):
    import re
    from .platforms.sas94.architecture import ROLE_NAMES
    from .platforms.sas94.evidence import add_manual_answers
    roles = {name.casefold(): name for name in ROLE_NAMES}
    roles.update({label.casefold(): name for name,label in ROLE_NAMES.items()})
    result = bundle
    for key, answer in answers.items():
        if not isinstance(answer,dict) or answer.get('scope_review_required') or answer.get('decision') in {'observed','unresolved'}:
            continue
        value = str(answer.get('value') or '')
        if not value:
            continue
        if key.startswith('architecture.roles@'):
            validate_web_answer('sas94',key,value,answer.get('note',''),bundle)
            selected = list(dict.fromkeys(roles[p.strip().casefold()] for p in re.split('[,;\n]',value) if p.strip()))
            result = add_manual_answers(result, {'web.roles': {'value':selected,'host':key.split('@',1)[1],
                'status':'confirmed','note':answer.get('note','')}}, actor=answer.get('provided_by','operator'))
        elif key.startswith('architecture.relationships@'):
            validate_web_answer('sas94',key,value,answer.get('note',''),bundle)
            for line in value.splitlines():
                target,typ = [part.strip() for part in line.split('|')]
                result = add_manual_answers(result, {'topology.relationship': {'value':{
                    'from':key.split('@',1)[1], 'to':target, 'type':typ}, 'status':'confirmed',
                    'note':answer.get('note','')}}, actor=answer.get('provided_by','operator'))
    return result


def field_groups(job):
    fields, records = fields_and_records(job)
    groups = {}
    for field in fields:
        answer = job.get('answers', {}).get(field.key, {})
        if not isinstance(answer, dict):
            answer = {'value': answer}
        descriptor = asdict(field)
        descriptor['readonly'] = (source_controlled(job.get('platform','viya4'), field.key)
            or records[field.key].get('editable') is False
            or records[field.key].get('method') == 'template_standard')
        groups.setdefault(field.group, []).append({'field': descriptor,
            'record': records[field.key], 'answer': answer})
    return groups, records, [asdict(field) for field in fields]


def source_controlled(platform, key):
    if platform != 'sas94':
        return False
    from .platforms.sas94.template import normalize_field
    base = normalize_field(key.split('@row:',1)[0])
    return base in {'servers[].summary.machine_name','servers[].installation.hostname','servers[].fqdn',
                    'software_order.installation_key','support.entitlement_statement'}


def _identity_sources(job, extracted, source_folder, scratch):
    """Select original identity evidence by verified content hash, never host paths."""
    import stat
    import tarfile
    from zipfile import ZipFile
    from . import config
    wanted = {f.get('source', {}).get('sha256') for f in extracted.get('facts', [])
              if f.get('key') in {'system.hostname', 'system.fqdn'}} - {None, ''}
    matched = {}
    scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
    expanded = 0

    def retain(stream, size):
        nonlocal expanded
        expanded += size
        if size > config.MAX_MEMBER_BYTES or expanded > config.MAX_EXPANDED_BYTES:
            raise ValueError('O conjunto excede o limite de expansão permitido.')
        raw = stream.read(size + 1)
        if len(raw) != size:
            raise ValueError('O tamanho de uma fonte não corresponde ao pacote.')
        checksum = hashlib.sha256(raw).hexdigest()
        if checksum in wanted:
            path = scratch / checksum
            path.write_bytes(raw)
            path.chmod(0o600)
            matched[checksum] = path

    def inspect(path):
        if path.is_dir():
            for index, member in enumerate(path.rglob('*')):
                if index >= config.MAX_ENTRIES:
                    raise ValueError('O pacote contém demasiadas entradas.')
                info = member.lstat()
                if stat.S_ISDIR(info.st_mode):
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('Ligações e ficheiros especiais não são aceites nas recolhas.')
                with member.open('rb') as stream:
                    retain(stream, info.st_size)
        elif path.suffix.lower() == '.7z':
            from .platforms.sas94.sevenzip import collection_members
            with collection_members(path, temp_parent=scratch.parent) as members:
                for member, _ in members:
                    inspect(member)
        elif tarfile.is_tarfile(path):
            with tarfile.open(path, 'r:*') as archive:
                for index, member in enumerate(archive):
                    if index >= config.MAX_ENTRIES:
                        raise ValueError('O pacote contém demasiadas entradas.')
                    if member.isfile():
                        with archive.extractfile(member) as stream:
                            retain(stream, member.size)
        elif path.suffix.lower() == '.zip':
            with ZipFile(path) as archive:
                if len(archive.infolist()) > config.MAX_ENTRIES:
                    raise ValueError('O pacote contém demasiadas entradas.')
                for member in archive.infolist():
                    if not member.is_dir():
                        with archive.open(member) as stream:
                            retain(stream, member.file_size)
    for record in source_records(job):
        inspect(contained(source_folder, record['stored']))
    return matched


def render_installation(job, extracted, target, number, *, source_folder=None):
    """Render one immutable publication and return structured validation."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if job.get('platform', 'viya4') == 'viya4':
        from .workflows import render_report
        unresolved = render_report(extracted, deepcopy(job['answers']), target, number, job['versions'])
        return {'unresolved': unresolved, 'extracted': extracted, 'validation': {}, 'artifacts': {}}
    from .platforms.sas94.report import generate_report
    from .platforms.sas94.host_identity import build_identity_manifest
    identity = {'status': 'incomplete', 'manifest': None, 'gaps': ['Originais de identidade ainda não verificados.']}
    if source_folder:
        sources = _identity_sources(job, extracted, source_folder, target.parent / 'identity-inputs')
        identity = build_identity_manifest(extracted, sources, target.parent / 'identity')
    # A changed collection set never silently rebinds row-indexed old answers.
    manual = {key: deepcopy(value) for key, value in job['answers'].items()
              if not isinstance(value, dict) or not value.get('scope_review_required')}
    effective = _manual_topology(extracted, manual)
    rendered = generate_report(effective, target, manual_answers=manual,
        identity_manifest=identity['manifest'], identity_environment=extracted.get('environment'))
    extracted = deepcopy(extracted)
    extracted['_web_coverage'] = rendered['coverage']
    extracted['_web_architecture'] = rendered.get('architecture_mapping', {})
    extracted['_web_identity'] = identity
    statuses = rendered['coverage'].get('summary', {}).get('statuses', {})
    unresolved = sum(value for key, value in statuses.items()
                     if key in {'not_found', 'missing', 'conflict', 'review', 'unresolved'})
    artifacts = {key: rendered[key] for key in
        ('coverage', 'provenance', 'validation', 'architecture_mapping', 'toc_mapping', 'architecture_artifacts') if key in rendered}
    return {'unresolved': unresolved, 'extracted': extracted,
            'validation': rendered.get('validation', {}), 'artifacts': artifacts}


def installation_summary(job):
    data = job.get('extracted') or {}
    if job.get('platform', 'viya4') == 'viya4':
        return data.get('summary', {})
    return {'platform': PLATFORMS['sas94'], 'topology': TOPOLOGIES.get(job.get('topology'), 'Por confirmar'),
            'hosts': _source_hosts(data), 'client': data.get('client'),
            'environment': data.get('environment'), 'sources': len(data.get('sources', [])),
            'collected_at': min((str(s['collected_at']) for s in data.get('sources', []) if s.get('collected_at')), default='')}

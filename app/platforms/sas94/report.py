"""Evidence-driven experimental SAS 9.4 report rendering.

The controlled Word resource supplies presentation and generic guidance only.
Every populated installation value is recorded with its evidence. Repeated
server/license blocks adapt to the available, explicitly identified contexts.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import re

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases, highlight_range, shift_bound_ranges
from .template import DEFAULT_TEMPLATE, load_contract, normalize_field, section_for, requirement
from .parsers import safe_value, SECRET_KEY
from .document_history import FIELDS as HISTORY_FIELDS
from .engagement import FIELDS as ENGAGEMENT_FIELDS
from .installation import FIELDS as INSTALLATION_FIELDS

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS = {'w': W, 'r': R, 'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
TAG = re.compile(r'\{\{([^{}]+)\}\}')
MISSING = 'To be confirmed'
ACCEPTED = {'confirmed', 'observed', 'provided', 'manual', 'collected', 'validated', 'configured', 'recorded', 'ok'}


def _printable(value):
    if value is None:
        return MISSING
    if isinstance(value, (list, tuple)):
        return '\n'.join(_printable(x) for x in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _missing(reason='Não existe evidência suficiente para este campo.'):
    return {'value': None, 'status': 'not_found', 'sources': [], 'fact_ids': [], 'method': 'unresolved', 'reason': reason}


def _source_record(value, items, *, derivation=None):
    if value is None or value == '' or value == []:
        return _missing()
    items = items if isinstance(items, list) else [items]
    if any(item.get('status', 'confirmed') not in ACCEPTED | {'not_applicable'} for item in items):
        return _missing('O registo de origem está em conflito, inferido ou por validar.')
    if safe_value(value) != value:
        return _missing('Valor omitido por conter um padrão sensível ou não suportado.')
    sources, ids, classes = [], [], set()
    for item in items:
        source = item.get('source')
        if source and source not in sources:
            sources.append(source)
        for source in item.get('sources', []):
            if source not in sources:
                sources.append(source)
        ident = item.get('fact_id', item.get('id'))
        if ident and ident not in ids:
            ids.append(ident)
        if item.get('evidence_class'):
            classes.add(item['evidence_class'])
    if not sources:
        return _missing('O valor candidato não tem uma fonte identificada.')
    statuses = {item.get('status', 'confirmed') for item in items}
    manually_supplied = any(item.get('method') == 'manual' or item.get('evidence_class') == 'operator_assertion'
                            for item in items)
    state = ('not_applicable' if statuses == {'not_applicable'} else
             'provided' if statuses & {'provided', 'manual'} or manually_supplied else 'confirmed')
    return {'value': value, 'status': state, 'sources': sources, 'fact_ids': ids,
            'method': 'derived' if derivation else 'manual' if state == 'provided' else 'automatic', 'derivation': derivation,
            'evidence_classes': sorted(classes)}


def _generated(value, reason):
    return {'value': value, 'status': 'generated', 'sources': [{'type': 'report_generation', 'description': reason}],
            'fact_ids': [], 'method': 'generated', 'reason': reason}


def _host(row):
    return row.get('scope', {}).get('host') or row.get('hostname')


def _derived(record, value, reason):
    return dict(record, value=value, raw_value=record.get('value'), method='derived', derivation=reason)


def scoped_answer_key(field, identity):
    """Stable row identity independent of table order and edited answer values."""
    payload = json.dumps(identity, sort_keys=True, ensure_ascii=False, separators=(',', ':'), default=str)
    return field + '@row:' + hashlib.sha256(payload.encode()).hexdigest()[:20]


def _gib(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return None
    amount = value / 1024**3
    return '<0.01 GiB' if 0 < amount < 0.01 else f'{amount:.2f} GiB'


def _storage_text(value):
    if not isinstance(value, list) or not value:
        return None
    lines = []
    for row in value:
        if not isinstance(row, dict) or not row.get('mount_point') or not row.get('source'):
            return None
        sizes = [_gib(row.get(name)) for name in ['size_bytes', 'used_bytes', 'available_bytes']]
        if any(size is None for size in sizes):
            return None
        kind = '; ' + str(row['filesystem_type']) if row.get('filesystem_type') else ''
        lines.append(f"{row['mount_point']} ({row['source']}{kind}): total {sizes[0]}; usado {sizes[1]}; disponível {sizes[2]}")
    return '\n'.join(lines)


def _network_text(value):
    if not isinstance(value, list) or not value:
        return None
    lines = []
    for row in value:
        if not isinstance(row, dict) or not row.get('interface') or not isinstance(row.get('addresses'), list):
            return None
        addresses = []
        for address in row['addresses']:
            if not isinstance(address, dict) or not address.get('local'):
                return None
            prefix = address.get('prefixlen')
            if prefix is not None and (isinstance(prefix, bool) or not isinstance(prefix, int) or not 0 <= prefix <= 128):
                return None
            addresses.append(str(address['local']) + (f'/{prefix}' if prefix is not None else ''))
        lines.append(str(row['interface']) + ': ' + (', '.join(addresses) if addresses else 'sem endereço IP observado'))
    return '\n'.join(lines)


def _configuration_path_kind(name, value):
    """Classify pathname properties, not flags or labels about those paths."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if (not value or '\n' in value or '\r' in value
            or value.casefold() in {'yes', 'no', 'true', 'false', 'on', 'off', 'none', 'null',
                                   'enabled', 'disabled', 'default', 'auto', 'not applicable'}
            or re.fullmatch(r'[+-]?\d+(?:\.\d+)?', value)
            or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*://', value)):
        return None
    name = name.lstrip('-')
    path_property = re.search(r'(?:^|[._-])(?:dir|directory|path|file|filename|location)$|'
                              r'(?:^|[._-])file[._-](?:name|pattern)$', name, re.I)
    if not path_property and name.casefold() not in {'config', 'autoexec', 'logconfigloc', 'log', 'work', 'utilloc', 'sasroot'}:
        return None
    # Logging configuration is a configuration file, even though its name
    # contains "log". Output destinations/patterns belong only in the log table.
    if (re.search(r'log[._-]?config|log4j|logging[._-]?(?:config|configuration)', name, re.I)
            or re.search(r'(?:^|[/\\])(?:logconfig[^/\\]*\.xml|log4j[^/\\]*\.(?:xml|properties)|logging\.properties)$', value, re.I)):
        return 'configuration_files'
    if (re.search(r'(?:^|[._-])(?:log|logs|logfile|logdir)(?:$|[._-])', name, re.I)
            or re.search(r'\.log$|(?:^|[/\\])logs?[/\\]?$', value, re.I)):
        return 'logs'
    return 'configuration_files'


class Resolver:
    def __init__(self, bundle, manual, *, index_facts=False):
        self.bundle = bundle
        self.facts = bundle.get('facts', [])
        self.inventory = bundle.get('inventories', bundle.get('inventory', {}))
        self.hosts = bundle.get('hosts', [])
        self.manual = manual or {}
        self.now = datetime.now(timezone.utc).isoformat()
        self._facts_by_key = self._facts_by_id = None
        self._indexed_fact_list = None
        if index_facts:
            # One generation uses fixed evidence identities. Mutable review
            # callers retain the default scan behavior, including structural
            # edits to facts. Values/statuses and manual answers are not cached.
            self._facts_by_key, self._facts_by_id = defaultdict(list), {}
            self._indexed_fact_list = self.facts
            for position, fact in enumerate(self.facts):
                self._facts_by_key[fact.get('key')].append(position)
                ident = fact.get('id')
                previous = self._facts_by_id.get(ident)
                if previous is None:
                    self._facts_by_id[ident] = position
                elif isinstance(previous, int):
                    self._facts_by_id[ident] = [previous, position]
                else:
                    previous.append(position)
        self._machine_names = self._paired_names() if self.hosts else {}

    def _paired_names(self):
        """Index observed pairs without changing host keys used in review answers."""
        from .host_identity import canonical, dns_name
        observations = defaultdict(lambda: defaultdict(set))
        installer = defaultdict(dict)
        conflicts = set()
        keys = {'system.hostname', 'system.short_hostname', 'system.fqdn',
                'configuration.os.localhost.host.name', 'configuration.os.localhost.fqdn.host.name'}
        for fact in self.facts_by_key(keys):
            scope = canonical(_host(fact) or '')
            key, source = fact['key'], fact.get('source') or {}
            if not scope or not source.get('source_id') or not source.get('sha256') or source.get('hash_basis') == 'collection_payload':
                continue
            if key.startswith('system.'):
                if fact.get('evidence_class') not in {'live_system', 'supplied_linux_capture'}:
                    continue
                target = observations[scope]
            elif (fact.get('evidence_class') in {'file_configuration','recorded_configuration'}
                  and Path(source.get('path') or '').name.lower() == 'install.properties'):
                target = installer[scope].setdefault((source['source_id'], source['sha256']), defaultdict(set))
            else:
                continue
            if fact.get('status') == 'conflict':
                conflicts.add(scope)
            if fact.get('status') in ACCEPTED and isinstance(fact.get('value'), str) and fact['value']:
                target[key].add(canonical(fact['value']))

        owners = defaultdict(set)
        observed_short = defaultdict(set)
        for host in self.hosts:
            scope = canonical(host.get('hostname') or host.get('fqdn') or '')
            if not scope:
                continue
            configured = canonical(host.get('fqdn') or '')
            owner = (scope, configured)
            owners[scope].add(owner)
            values = observations[scope]
            if scope in conflicts or any(len(v) > 1 for v in values.values()):
                continue
            # Even an incomplete second capture can make a short name ambiguous.
            for name in values['system.hostname'] | values['system.short_hostname']:
                if '.' not in name and scope.startswith(name + '.'):
                    observed_short[name].add(owner)
            if not values['system.fqdn']:
                if configured:
                    owners[configured].add(owner)
                continue
            fqdn = next(iter(values['system.fqdn']))
            try:
                dns_name(fqdn, fqdn=True)
            except ValueError:
                continue
            # Compare the first label only to an independently recorded short name.
            short = fqdn.split('.', 1)[0]
            kernel = values['system.hostname']
            if ((configured and configured != fqdn) or scope not in {short, fqdn} or not kernel <= {short, fqdn}
                    or not values['system.short_hostname'] <= {short}):
                continue
            paired = short in kernel or short in values['system.short_hostname']
            if kernel == {fqdn} and not paired:
                paired = any(props['configuration.os.localhost.host.name'] == {short}
                             and props['configuration.os.localhost.fqdn.host.name'] == {fqdn}
                             for props in installer[scope].values())
            if paired:
                owners[short].add(owner)
                owners[fqdn].add(owner)
        return {name: next(iter(matches)) for name, matches in owners.items()
                if len(matches) == 1 and observed_short[name] <= matches}

    def _indexed_facts(self, index, values):
        positions = []
        for value in set(values):
            found = index.get(value, ())
            positions.extend((found,) if isinstance(found, int) else found)
        return [self.facts[position] for position in sorted(positions)]

    def chapter_hosts(self, headings):
        """Bind revisions to the document's own order, including older reports."""
        from .installation_distribution import DistributionData
        if not self.hosts:
            return [{'hostname': 'unidentified'}]
        if len(headings) != len(self.hosts):
            raise ValueError('Host section count mismatch.')
        if len(headings) == 1:
            return self.hosts
        identities = DistributionData(self)
        names = []
        for machine in self.hosts:
            host = machine.get('hostname') or machine.get('fqdn')
            names.append((host, machine.get('fqdn'), identities.hostname(host).get('value')))
        order = []
        for heading in headings:
            matches = [i for i, labels in enumerate(names) if any(
                label and re.search(r'(?<![\w.-])' + re.escape(label) + r'(?![\w.-])', heading)
                for label in labels)]
            if len(matches) != 1 or matches[0] in order:
                raise ValueError('Ambiguous or repeated host section identity.')
            order.append(matches[0])
        return [self.hosts[i] for i in order]

    def same_host(self, candidate, expected):
        """Match only exact names or aliases explicitly paired by the input."""
        if not candidate or not expected:
            return False
        canonical = lambda value: str(value).rstrip('.').casefold()
        candidate, expected = canonical(candidate), canonical(expected)
        if candidate == expected:
            return True
        return candidate in self._machine_names and self._machine_names[candidate] == self._machine_names.get(expected)

    def rows(self, family, host=None):
        rows = self.inventory.get(family, [])
        return [r for r in rows if host is None or self.same_host(_host(r), host)]

    def facts_by_key(self, keys):
        if self._facts_by_key is not None and self.facts is self._indexed_fact_list:
            return self._indexed_facts(self._facts_by_key, keys)
        return [f for f in self.facts if f.get('key') in keys]

    def pick(self, keys, host=None):
        keys = {keys} if isinstance(keys, str) else set(keys)
        candidates = [f for f in self.facts_by_key(keys) if host is None or self.same_host(_host(f), host)]
        valid = [f for f in candidates if f.get('status', 'confirmed') in ACCEPTED and f.get('value') not in (None, '', [])]
        values = {_printable(f['value']) for f in valid}
        if len(values) > 1:
            record = _missing('Fontes com valores diferentes; confirmar o âmbito ou resolver o conflito.')
            record.update(status='conflict', candidates=[{'value': f['value'], 'source': f.get('source')} for f in valid])
            return record
        if valid:
            return _source_record(valid[0]['value'], valid)
        if any(f.get('status') == 'not_applicable' for f in candidates):
            evidence = [f for f in candidates if f.get('status') == 'not_applicable']
            record = _source_record('Não aplicável', evidence)
            if record['status'] == 'confirmed':
                record['status'] = 'not_applicable'
            return record
        record = _missing()
        if candidates:
            record['reason'] = 'A recolha assinalou ausência, erro, inferência ou dados por validar.'
            record['candidate_statuses'] = sorted({f.get('status', 'unknown') for f in candidates})
        return record

    def _row_value(self, row, column):
        value = row.get(column)
        field_source = row.get('field_sources', {}).get(column)
        item = dict(row)
        if field_source:
            item['source'] = field_source
        return _source_record(value, item)

    def _first_row_value(self, row, columns):
        column = next((name for name in columns if row.get(name) not in (None, '', [])), columns[0])
        return self._row_value(row, column)

    def config(self, keys, host=None):
        return self.pick(['configuration.' + k for k in keys], host)

    def cpu_summary(self, host, fallback):
        rows = []
        for key, locator, label in [('system.cpu.count', 'physical id', 'Sockets'),
                                    ('system.cpu.cores', 'physical id/core id', 'cores'),
                                    ('system.cpu.logical', 'processor records', 'CPUs lógicas')]:
            record = self.pick(key, host)
            if record['status'] == 'conflict':
                return record
            value = record.get('value')
            if (record['status'] not in ACCEPTED or isinstance(value, bool)
                    or not isinstance(value, int) or value < 1):
                continue
            if not record['sources'] or any(s.get('path') != '/proc/cpuinfo' or s.get('locator') != locator
                                             for s in record['sources']):
                continue
            rows.append((record, label))
        if not rows:
            return fallback
        facts = [fact for record, _ in rows for fact in self.facts_for(record)]
        text = '; '.join(f"{label}: {record['value']}" for record, label in rows) + ' (recursos visíveis ao SO)'
        return _source_record(text, facts, derivation='Contagens distintas de sockets, cores e CPUs lógicas observadas em /proc/cpuinfo; não representam o hardware físico do hipervisor.')

    def manual_record(self, answer_key, observed, *, field=None, aliases=()):
        """Resolve an explicit edit while preserving the underlying observation.

        Table renderers call this with their actual scoped row, rather than
        asking the generic resolver to reconstruct a row from its label.
        """
        field = field or answer_key.split('@row:', 1)[0]
        selected = next((key for key in (answer_key, *aliases) if key in self.manual), None)
        if selected is None:
            return observed
        answer = self.manual[selected]
        if SECRET_KEY.search(field) or safe_value(answer) != answer:
            return _missing('Resposta omitida: contém material sensível ou não suportado no valor ou na sua proveniência.')
        record = answer if isinstance(answer, dict) else {'value': answer}
        value = record.get('value')
        decision = record.get('decision')
        audit = {'answer_key': selected, 'provided_by': record.get('provided_by', 'operator'),
                 'provided_at': record.get('provided_at', self.now),
                 'reason': record.get('decision_reason') or record.get('reason') or record.get('note') or 'Resposta explícita do técnico.'}
        if decision == 'observed':
            return dict(observed, resolution={'type': 'explicit_observed_resolution',
                'rejected_manual': deepcopy(record), **audit})
        if decision == 'unresolved' and value not in (None, ''):
            return dict(observed, status='conflict', highlight=True,
                resolution={'type':'unresolved_manual_difference','manual':deepcopy(record),'previous':deepcopy(observed),**audit})
        if value in (None, ''):
            return observed
        normalized = normalize_field(field)
        if normalized in {'servers[].summary.machine_name', 'servers[].installation.hostname', 'servers[].fqdn'}:
            # A text edit cannot establish a physical machine or replace its
            # source-backed identity, even if the user chooses "manual".
            if value != observed.get('value'):
                return dict(observed, status='conflict', highlight=True,
                    resolution={'type':'identity_evidence_required','manual':deepcopy(record),**audit})
            return observed
        source = {'type':'manual_answer', 'field':field, 'answer_key':selected,
                  'provided_by':audit['provided_by'], 'provided_at':audit['provided_at'], 'description':audit['reason']}
        # Keep uploaded metadata as evidence, never let it replace the origin of
        # the current explicit decision.
        if record.get('source'):
            source['previous_answer_source'] = deepcopy(record['source'])
            if isinstance(record['source'], dict):
                source.update({key:deepcopy(value) for key,value in record['source'].items()
                               if key not in {'type','field','answer_key','provided_by','provided_at','description'}})
        result = {'value':value, 'status':'provided', 'sources':[source], 'fact_ids':[], 'method':'manual'}
        for key in ('label','manual_row_id'):
            if key in observed:
                result[key]=observed[key]
        if value != observed.get('value') or observed.get('status') == 'conflict':
            result['resolution'] = {'type':'explicit_manual_resolution','previous':deepcopy(observed),**audit}
        return result

    def resolve(self, field, context, row_values=None):
        answer_key = field + '@row:' + context['row_id'] if context.get('row_id') else field
        # Version/date formatting, Software Order evidence rules and source-only
        # template policy remain owned by their specialized models.
        normalized = normalize_field(field)
        if normalized.startswith(('licenses[].', 'support.sites[]')) or normalized in {
                'servers[].summary.technical_support_site_numbers', 'servers[].summary.sas_operating_system'}:
            return self._resolve(field, context, row_values)
        if normalized == 'cover.products[].name':
            from .cover import CoverData
            if not hasattr(self, 'cover_data'):
                self.cover_data = CoverData(self)
            if self.cover_data.has_supplied_products:
                return self._resolve(field, context, row_values)
        if answer_key not in self.manual or normalized.startswith('software_order.') or normalized in HISTORY_FIELDS or normalized in {'document.version', 'document.date', 'deployment.topology'}:
            return self._resolve(field, context, row_values)
        supplied = self.manual.pop(answer_key)
        try:
            observed = self._resolve(field, context, row_values)
        finally:
            self.manual[answer_key] = supplied
        if observed.get('method') == 'template_standard':
            return dict(observed, editable=False, edit_reason='Original template wording; edit its source inputs rather than replacing the standard paragraph.')
        return self.manual_record(answer_key, observed, field=field)

    def _resolve(self, field, context, row_values=None):
        key = normalize_field(field)
        if context.get('cover') and hasattr(self, 'cover_data'):
            result = self.cover_data.resolve(field, context['cover_index'])
            if result is not None:
                return result
        if key.startswith('software_order.'):
            from .software_order import SoftwareOrderData, word_record
            return word_record(key, SoftwareOrderData(self).resolve(key))
        from .document_history import resolve_history
        if key in HISTORY_FIELDS:
            return row_values[key] if row_values and key in row_values else resolve_history(self, key)
        if key in ENGAGEMENT_FIELDS:
            from .engagement import EngagementData
            return row_values[key] if row_values and key in row_values else EngagementData(self).resolve(key)
        if key in INSTALLATION_FIELDS:
            from .installation import InstallationData
            return InstallationData(self).resolve(key)
        if row_values and key in row_values:
            return row_values[key]
        host = context.get('host')
        if key.startswith('servers[].summary.'):
            from .general_summary import SummaryData
            return SummaryData(self).resolve(key.removeprefix('servers[].summary.'),host)
        if key.startswith('servers[].'):
            suffix = key[len('servers[].'):]
            mapping = {
                'summary.machine_name': ['system.hostname', 'system.fqdn'],
                'fqdn': ['system.fqdn'], 'role': ['identity.roles', 'system.roles'],
                'summary.manufacturer_model': ['system.model'], 'summary.operating_system': ['system.os'],
                'summary.cpu_count': ['system.cpu.count'], 'summary.processor_speed': ['system.cpu.speed'],
                'summary.memory_ram': ['system.memory.bytes'], 'summary.disk_storage': ['system.storage'],
                'summary.ip_addresses': ['system.network'], 'summary.network_domain': ['system.domain'],
                'summary.sas_root_directory': ['sas.root', 'sas.root_directory'],
                'paths.installation_root': ['sas.home'], 'paths.product_root': ['sas.foundation_root'],
                'paths.configuration_root': ['sas.config_root'],
                'summary.sas_configuration_file': ['sas.config_file'], 'summary.sas_executable': ['sas.executable'],
                'summary.sas_hotfix_directory': ['sas.hotfix_directory'], 'summary.sas_release': ['sas.release'],
                'summary.sas_operating_system': ['sas.platform'], 'summary.sas_order_numbers': ['sas.order_number'],
                'installation.media_location': ['sas.depot'], 'installation.plan_file': ['sas.plan_file'],
                'installation.sid_file': ['sas.sid_file'],
            }
            if suffix in mapping:
                rec = self.pick(mapping[suffix], host)
                if suffix == 'summary.machine_name' and rec['status'] == 'conflict':
                    rec = self.pick('system.hostname', host)
                if suffix == 'summary.memory_ram' and isinstance(rec.get('value'), (int, float)):
                    rec = dict(rec, value=f"{rec['value'] / (1024**3):.2f} GiB", derivation='bytes / 1024^3', method='derived')
                if suffix == 'summary.cpu_count':
                    rec = self.cpu_summary(host, rec)
                if suffix == 'summary.processor_speed' and rec.get('value') is not None:
                    sources = rec.get('sources', [])
                    if sources and all(s.get('path') == '/proc/cpuinfo' and s.get('locator') == 'cpu MHz' for s in sources):
                        rec = _derived(rec, str(rec['value'])+' MHz (amostra observada)',
                                       'A unidade MHz vem do campo cpu MHz de /proc/cpuinfo; não é uma frequência fixa/nominal.')
                formatter = {'summary.disk_storage': _storage_text, 'summary.ip_addresses': _network_text}.get(suffix)
                if formatter and isinstance(rec.get('value'), (list, dict)):
                    rendered = formatter(rec['value'])
                    if rendered is not None:
                        rec = _derived(rec, rendered, 'Apresentação das observações estruturadas: bytes / 1024^3 para armazenamento; endereço e prefixo explícitos para rede. Sem inferir configuração SAS.')
                    else:
                        rec = dict(_missing('Observação estruturada sem todos os campos necessários à apresentação.'), candidates=[rec])
                    return rec
                if rec['status'] != 'not_found':
                    return rec
            confmap = {
                'paths.installation_root': ['SAS_HOME'],
                'installation.media_location': ['SAS_SOFTWARE_DEPOT', 'SOFTWARE_DEPOT'],
                'installation.plan_file': ['CUSTOMIZED_PLAN_PATH'], 'installation.sid_file': ['SAS_INSTALLATION_DATA'],
                'summary.sas_executable': ['sas.exe', 'sas.executable'],
                'summary.sas_configuration_file': ['config.lev.appservercontext.config.file'],
            }
            if suffix in confmap:
                return self.config(confmap[suffix], host)
            if suffix == 'fqdn':
                return self.config(['os.localhost.fqdn'], host)
            if suffix == 'role':
                return self.pick('identity.roles', host)
            return _missing()
        if key.startswith('licenses[].'):
            from .licensing import LicenseData
            return LicenseData(self).resolve(key[len('licenses[].'):], context.get('license') or {})
        if key == 'deployment.environment':
            return self.pick('identity.environment')
        if key in {'document.version', 'document.date', 'document.project_name'}:
            if key == 'document.version':
                return _generated('1.0', 'Versão desta geração experimental, não da instalação.')
            if key == 'document.date':
                return _generated(self.now[:10], 'Data UTC de geração do documento, não da intervenção.')
            client = self.resolve('customer.name', {})
            return dict(client, value=_printable(client['value']) + ' — SAS 9.4', method='derived',
                        derivation='Identificação do projeto a partir do cliente fornecido.') if client['value'] else _missing()
        if key == 'deployment.topology':
            from .deployment import DeploymentData
            return DeploymentData(self).resolve(key)
        if key == 'deployment.operating_systems':
            facts = [f for f in self.facts if f.get('key') in {'system.os', 'sas.platform'} and f.get('status') in ACCEPTED]
            if facts:
                return _source_record(sorted({_printable(f['value']) for f in facts}), facts, derivation='União das plataformas explicitamente declaradas nas fontes.')
        lic_columns = {'support.sites[].number': 'site_number', 'support.sites[].platform': 'platform'}
        if key in lic_columns:
            from .licensing import LicenseData
            licenses = LicenseData(self).support_groups
            values = list(dict.fromkeys(r.get(lic_columns[key]) for r in licenses if r.get(lic_columns[key])))
            if values:
                return _source_record(values, licenses, derivation='Valores dos ficheiros de licença entregues; não comprovam aplicação nas máquinas.')
        if key in {'visual_analytics.services_version', 'visual_analytics.data_builder_version'}:
            expected = 'SAS Visual Analytics Services' if key.endswith('services_version') else 'SAS Visual Data Builder'
            rows = [r for r in self.rows('products') if r.get('name') == expected]
            versions = sorted({r.get('display_version') or r.get('version') for r in rows if r.get('display_version') or r.get('version')})
            if len(versions) == 1:
                return _source_record(versions[0], rows, derivation='Versão coincidente do produto nos inventários fornecidos; origem por máquina permanece no inventário.')
        if key == 'cover.products[].name':
            from .cover import CoverData
            model = getattr(self, 'cover_data', None) or CoverData(self)
            records = model.products
            return dict(records[0], value=[r['value'] for r in records],
                        sources=[s for r in records for s in r.get('sources', [])],
                        fact_ids=[i for r in records for i in r.get('fact_ids', [])])
        if key == 'licensing.summary':
            from .licensing import LicenseData
            return LicenseData(self).summary()
        direct = self.pick(key)
        if direct['status'] != 'not_found':
            return direct
        global_config = {
            'visual_analytics.monitor_host': ['lasr.monitor.host'],
            'visual_analytics.root_host': ['lasr.host', 'lasr.server.host', 'vabackend.lasr.host'],
            'visual_analytics.data_server_type': ['bihpgrdc.lasrserver.dataserver.type'],
            'visual_analytics.path': ['bihpgrdc.lasrserver.path'],
            'backup.common_vault_location': ['svrbakupevm.shared.vault.dir'],
            'backup.retention_days': ['svrbakupevm.retention.period.days',
                                      'svrbakupevm.retention.days'],
        }
        if key in global_config:
            rec = self.config(global_config[key])
            if rec.get('value') is None:
                # Preserve typed configuration facts when the Metadata
                # property projection is unavailable.  These records carry
                # the original file, hash and line and are already screened
                # by the collector.
                candidates = [fact for fact in self.facts
                              if fact.get('key') == 'sas.configuration'
                              and isinstance(fact.get('value'), dict)
                              and fact['value'].get('key') in global_config[key]
                              and fact.get('status') in ACCEPTED
                              and fact.get('evidence_class') == 'file_configuration']
                vals = {str(f['value'].get('value')) for f in candidates}
                if len(vals) == 1:
                    from .remaining_data import rec as typed_record
                    rec = typed_record(next(iter(vals)), candidates,
                                       'Explicit typed configuration property from the owning captured configuration file.')
            if rec.get('value') is not None and key == 'visual_analytics.data_server_type':
                rec = dict(rec, value=str(rec['value'])+' (data provider selecionado no responsefile)',
                           derivation='Opção de data provider; não demonstra ausência de LASR/workers.', method='derived')
            if rec.get('value') is not None and key == 'visual_analytics.path':
                rec = dict(rec, value='Sigfiles: '+str(rec['value']),
                           derivation='Caminho explícito de signature files; não é um diretório de executáveis inferido.', method='derived')
            return rec
        return _missing()

    def facts_for(self, record):
        identities = record.get('fact_ids', [])
        if self._facts_by_id is not None and self.facts is self._indexed_fact_list:
            return self._indexed_facts(self._facts_by_id, identities)
        return [f for f in self.facts if f.get('id') in identities]

    def row_items(self, rule, context):
        number, kind, host = rule['table'], rule['kind'], context.get('host')
        prefix = 'servers[].'
        if number in {9, 10}:
            from .licensing import LicenseData
            return [{'licenses[].products[].name': p} for p in LicenseData(self).products(context.get('license') or {})]
        if number == 4:
            from .document_history import distribution_rows
            return distribution_rows(self)
        if number in {7, 8}:
            from .engagement import EngagementData
            from .web_editing import appended_rows,row_schema
            kind='customer_contacts' if number == 7 else 'sas_contacts'
            rows=EngagementData(self).contacts(kind)
            schema=row_schema(self.bundle,kind)
            return [*rows,*[{column['field']:row['cells'][column['column']] for column in schema['columns']}
                           for row in appended_rows(self,kind)]]
        if number in {3, 59}:
            return []
        if number == 55:
            return [{'libraries[].name': self._row_value(r, 'name'), 'libraries[].engine': self._row_value(r, 'engine'),
                     'libraries[].location_or_connection': self._row_value(r, 'path')} for r in self.rows('libraries')]
        if number == 56:
            result = [{'identities[].sas_usage': self._row_value(r, 'usage'), 'identities[].user_id': self._row_value(r, 'user_id')}
                      for r in self.rows('identities')]
            usages = {'oma.person.installer.login.userid': 'Conta de instalação declarada',
                      'oma.person.demo.login.userid': 'Conta de demonstração declarada',
                      'oma.person.gensrvusr.login.userid': 'Conta geral de servidores declarada'}
            seen = set()
            for r in self.rows('configuration'):
                if not str(r.get('key', '')).endswith('.userid') or (r['key'], r.get('value'), _host(r)) in seen:
                    continue
                seen.add((r['key'], r.get('value'), _host(r)))
                usage = _source_record(usages[r['key']], r, derivation='Função explicitamente codificada pela propriedade SAS.') if r['key'] in usages else _missing('Finalidade/componente da conta necessita de associação explícita.')
                result.append({'identities[].sas_usage': usage, 'identities[].user_id': self._row_value(r, 'value')})
            return result
        if number == 57:
            result = [{'groups[].name': self._row_value(r, 'name'), 'groups[].purpose': self._row_value(r, 'purpose')}
                      for r in self.rows('groups')]
            for r in self.rows('configuration'):
                if str(r.get('key', '')).endswith('.group.display.name'):
                    description = self.config([r['key'].replace('.group.display.name', '.group.description')], _host(r))
                    result.append({'groups[].name': self._row_value(r, 'value'), 'groups[].purpose': description})
            return result
        if number == 60:
            seen, result = set(), []
            for r in self.rows('endpoints'):
                if not r.get('syntactically_valid', True) or not r.get('url') or r['url'] in seen:
                    continue
                seen.add(r['url'])
                result.append({'product_urls[].product': self._row_value(r, 'product'), 'product_urls[].url': self._row_value(r, 'url')})
            return result
        if not host:
            return []
        if kind == 'installation_folders':
            from .product_folders import ProductFolderData
            return ProductFolderData(self).row_items(host)
        if kind == 'hotfixes':
            from .hotfixes import HotfixData
            return [{prefix+'hotfixes.item.'+key: value for key, value in row.items()}
                    for row in HotfixData(self).rows(host)]
        if kind.startswith('configuration_groups') or kind == 'logs':
            result, seen = [], set()
            for r in self.rows('configuration', host):
                name, value = str(r.get('key', '')), r.get('value')
                family = 'logs' if kind == 'logs' else 'configuration_files'
                if _configuration_path_kind(name, value) != family:
                    continue
                signature = (r.get('product'), value)
                if signature in seen:
                    continue
                seen.add(signature)
                column = 'location' if kind == 'logs' else 'path'
                result.append({prefix+family+'.item.product': self._row_value(r, 'product'),
                               prefix+family+'.item.'+column: self._row_value(r, 'value')})
            return result
        if kind == 'ports':
            result = []
            for r in self.rows('ports', host):
                target = r.get('target_host')
                if target and not self.same_host(target, host):
                    continue
                result.append({prefix+'ports.item.product': self._row_value(r, 'product'),
                               prefix+'ports.item.port_number': self._row_value(r, 'port')})
            return result
        if kind == 'services':
            columns = {'service_type': 'name', 'script_location': 'script_location', 'operands': 'operands',
                       'run_as': 'run_as', 'depends_on': 'depends_on'}
            return [{prefix+'services.item.'+k: self._row_value(r, v) for k, v in columns.items()} for r in self.rows('services', host)]
        return []


def _clean_clone(node, suffix, bookmark_map):
    for e in node.iter():
        for attr in list(e.attrib):
            if etree.QName(attr).localname in {'paraId', 'textId'}:
                del e.attrib[attr]
        if e.tag == f'{{{W}}}bookmarkStart':
            old = e.get(f'{{{W}}}name')
            if old:
                new = (old[:25] + '_' + suffix)[:40]
                e.set(f'{{{W}}}name', new)
                bookmark_map[new] = old


def _xml(root):
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)


def _remove_chapter_spacers(body):
    # DocBHead1 inherits pageBreakBefore. A bookmark-only paragraph after
    # a full table can occupy its own page immediately before that break.
    for title in body.findall('w:p', NS):
        if title.find('w:pPr/w:pStyle[@w:val="DocBHead1"]', NS) is None:
            continue
        spacer = title.getprevious()
        if (spacer is None or spacer.tag != f'{{{W}}}p' or spacer.getprevious() is None
                or spacer.getprevious().tag != f'{{{W}}}tbl'
                or any(child.tag not in {f'{{{W}}}pPr', f'{{{W}}}bookmarkStart'} for child in spacer)
                or any(child.tag != f'{{{W}}}pStyle' for child in spacer.findall('w:pPr/*', NS))):
            continue
        for mark in reversed(spacer.findall('w:bookmarkStart', NS)):
            title.insert(1, mark)
        body.remove(spacer)


def _linked_heading(paragraph):
    text = text_of(paragraph).strip()
    return (text in {'SAS Installation Resources:', 'SAS Installation Media:', 'Licensed Software Components'}
            or text.startswith('Information for Tech Support site - '))


def keep_heading(paragraph):
    props = paragraph.find('w:pPr', NS)
    if props is not None and _linked_heading(paragraph) and props.find('w:keepNext', NS) is None:
        props.insert(int(props.find('w:pStyle', NS) is not None), etree.Element(f'{{{W}}}keepNext'))


def _format_audit(before, after):
    """Compare every emitted formatting property against real prototypes."""
    kinds = {'tblPr', 'tblGrid', 'trPr', 'tcPr', 'pPr', 'rPr'}

    def signature(element, strip_color=False):
        architecture_heading = (etree.QName(element).localname == 'pPr'
                                and element.getparent() is not None
                                and text_of(element.getparent()) == 'Deployed Physical Architecture')
        element = deepcopy(element)
        for e in list(element.iter()):
            if e is element:
                continue
            local = etree.QName(e).localname
            if (local == 'highlight' or (strip_color and local == 'color')
                    or (architecture_heading and local == 'pageBreakBefore'
                        and e.get(f'{{{W}}}val', 'true') in {'true', '1', 'on'})):
                e.getparent().remove(e)
        return etree.tostring(element, method='c14n', exclusive=True)

    exact, missing_styles = defaultdict(set), set()
    for root in before:
        for e in root.iter():
            kind = etree.QName(e).localname
            if kind in kinds:
                exact[kind].add(signature(e))
                if kind == 'rPr':
                    missing_styles.add(signature(e, True))
    from .cover import cover_flow, COVER_END, cover_boundary, cover_layout, product_size, PRODUCT_START, PRODUCT_END
    adaptive_cover = {}
    for root in before:
        body = root.find('w:body',NS)
        if body is None:
            continue
        for index, proto in enumerate(list(body)[:COVER_END]):
            node = deepcopy(proto)
            for t in node.findall('.//w:t',NS):
                t.text = ''
            cover_flow(node,index)
            props = node.find('w:pPr',NS)
            if props is not None:
                exact['pPr'].add(signature(props))
    for original, rendered in zip(before, after):
        body = rendered.find('w:body', NS)
        source_body = original.find('w:body', NS)
        if body is None or source_body is None or len(source_body) < COVER_END:
            continue
        if not any(n.get('name') == 'customer.logo' for n in body.iter()):
            continue
        boundary = cover_boundary(list(body))
        dense, _, size = cover_layout(body, boundary)
        if size != 22:
            for index in range(PRODUCT_START, PRODUCT_END + boundary - COVER_END):
                prototype = deepcopy(source_body[index if index < PRODUCT_END else PRODUCT_START])
                product_size(prototype, size)
                for kind in ('pPr', 'rPr'):
                    props = prototype.findall('.//w:' + kind, NS)
                    for actual, expected in zip(body[index].findall('.//w:' + kind, NS), props):
                        adaptive_cover[actual] = signature(expected)
        if dense:
            for index in (2, 3, 4, 7, 8, 10, 12, 28, 29, 44, 45):
                proto = deepcopy(source_body[index])
                cover_flow(proto, index, dense=True)
                pos = index if index < 13 else index + boundary - COVER_END
                adaptive_cover[body[pos].find('w:pPr', NS)] = signature(proto.find('w:pPr', NS))
    empty = etree.Element(f'{{{W}}}rPr', nsmap={'w': W})
    missing_styles.add(signature(empty, True))
    # The owner explicitly approved wider file directories in Custom Configuration.
    # Admit only its adjusted grid/cell widths, scoped to that five-column table.
    from .remaining_sections import custom_column_widths, service_column_widths, library_column_widths, service_pagination
    custom_headers=['Type','File Directory','Filename','Change Text','Reason for Change']
    def custom_table(table):
        if table is None:return False
        rows=table.findall('w:tr',NS)
        return bool(rows) and [text_of(c) for c in rows[0].findall('w:tc',NS)]==custom_headers
    def custom_geometry(table):
        return tuple(signature(e) for e in table.xpath('./w:tblGrid | ./w:tr/w:tc/w:tcPr', namespaces=NS))

    # Several historical tables have identical headings but different cell
    # alignment. Only the catalogue prototype supplies repeated machine rows.
    from .remaining_sections import catalog
    originals = [table for root in before for table in root.iter(f'{{{W}}}tbl') if custom_table(table)]
    original_geometry = {custom_geometry(table) for table in originals}
    custom_prototype = None
    if originals:
        spec = catalog()['sections']['custom']
        for origin, xml in zip(spec['original_indices'], spec['nodes']):
            node = etree.fromstring(xml.encode())
            if node.tag == f'{{{W}}}tbl' and custom_geometry(node) in original_geometry:
                custom_prototype = node
                custom_origin = origin
                break
    service_prototype = None
    service_headers=['Service Type','Script Location','Operands','Run As','Depends On']
    def service_table(table):
        if table is None:return False
        rows=table.findall('w:tr',NS)
        return bool(rows) and [text_of(c) for c in rows[0].findall('w:tc',NS)]==service_headers
    service_styles=defaultdict(set)
    service_row_styles=defaultdict(set)
    for root in before:
        for table in root.iter(f'{{{W}}}tbl'):
            if not service_table(table):continue
            service_prototype=table
            prototype=deepcopy(table);service_column_widths(prototype);service_pagination(prototype)
            for index,row in enumerate(prototype.findall('w:tr',NS)):
                service_row_styles[index==0].add(signature(row.find('w:trPr',NS)))
            for element in prototype.iter():
                kind=etree.QName(element).localname
                if kind in {'tblGrid','tcPr'}:service_styles[kind].add(signature(element))
    def library_table(table):
        if table is None:return False
        rows=table.findall('w:tr',NS)
        labels=[text_of(c) for c in rows[0].findall('w:tc',NS)] if rows else []
        return labels in (['SASLIBRARY','SAS Engine','Location/Connection'],
                          ['SAS Library','SAS Engine','Location/Connection'])
    library_styles=defaultdict(set)
    for root in before:
        for table in root.iter(f'{{{W}}}tbl'):
            if not library_table(table):continue
            prototype=deepcopy(table);library_column_widths(prototype)
            for element in prototype.iter():
                kind=etree.QName(element).localname
                if kind in {'tblGrid','tcPr'}:library_styles[kind].add(signature(element))
    counts = Counter()
    for root in after:
        expected_custom = {}
        for table in root.iter(f'{{{W}}}tbl'):
            if custom_prototype is not None and custom_table(table) and custom_geometry(table) not in original_geometry:
                # Bind to this table's content and this column. Neither a width
                # from a different host nor another cell's alignment is valid.
                sample = deepcopy(custom_prototype)
                custom_column_widths(sample, table)
                expected_custom[table.find('w:tblGrid', NS)] = sample.find('w:tblGrid', NS)
                rows = sample.findall('w:tr', NS)
                for i, row in enumerate(table.findall('w:tr', NS)):
                    prototype = rows[min(i, 1)]
                    for cell, source in zip(row.findall('w:tc', NS), prototype.findall('w:tc', NS)):
                        expected_custom[cell.find('w:tcPr', NS)] = source.find('w:tcPr', NS)
            if service_prototype is not None and service_table(table):
                sample = deepcopy(service_prototype)
                service_column_widths(sample, table)
                for element in sample.iter():
                    kind = etree.QName(element).localname
                    if kind in {'tblGrid', 'tcPr'}:
                        service_styles[kind].add(signature(element))
        for e in root.iter():
            kind = etree.QName(e).localname
            if kind not in kinds:
                continue
            marked = kind == 'rPr' and e.find('w:highlight[@w:val="yellow"]', NS) is not None
            valid = signature(e, True) in missing_styles if marked else signature(e) in exact[kind]
            if not valid and e in adaptive_cover:
                valid = signature(e) == adaptive_cover[e]
            if not valid and kind == 'pPr':
                # The controlled Normal style has an exact line height. Inline
                # architecture figures need automatic height to remain visible;
                # this exception is scoped to our two exact local properties.
                paragraph = e.getparent()
                drawing = paragraph.find('.//wp:inline/wp:docPr', NS) if paragraph is not None else None
                expected = {'spacing': {'before': '120', 'after': '120', 'line': '240', 'lineRule': 'auto'},
                            'jc': {'val': 'center'}}
                actual = {etree.QName(child).localname: {etree.QName(k).localname: v for k, v in child.attrib.items()} for child in e}
                valid = (drawing is not None and drawing.get('name', '').startswith('SAS94 Architecture panel ')
                         and len(e) == 2 and actual == expected)
            if not valid and kind=='pPr' and _linked_heading(e.getparent()):
                cleaned=deepcopy(e)
                flag=cleaned.find('w:keepNext',NS)
                if flag is not None and not flag.attrib and not len(flag):
                    cleaned.remove(flag)
                    valid=signature(cleaned) in exact[kind]
            expected = expected_custom.get(e)
            if expected is not None:
                valid = signature(e) == signature(expected)
            if not valid and kind in service_styles:
                table=next(e.iterancestors(f'{{{W}}}tbl'),None)
                valid=service_table(table) and signature(e) in service_styles[kind]
            if not valid and kind=='trPr':
                table=next(e.iterancestors(f'{{{W}}}tbl'),None)
                if service_table(table):
                    valid=signature(e) in service_row_styles[e.getparent() is table.find('w:tr',NS)]
                if not valid and table is not None and table.getparent() is not None and table.getparent().tag==f'{{{W}}}body' and table.find(
                        './/w:tr[1]//w:pStyle[@w:val="TableHeadingWhite"]', NS) is not None:
                    header=e.getparent() is table.find('w:tr',NS)
                    cleaned=deepcopy(e)
                    for tag in (('cantSplit','tblHeader') if header else ('cantSplit',)):
                        flag=cleaned.find('w:'+tag,NS)
                        if flag is not None and not flag.attrib:
                            cleaned.remove(flag)
                    valid=(signature(cleaned) in exact[kind] or not len(cleaned) and not cleaned.attrib)
            if not valid and kind in library_styles:
                table=next(e.iterancestors(f'{{{W}}}tbl'),None)
                valid=library_table(table) and signature(e) in library_styles[kind]
            if not valid:
                from ...job_diagnostics import FormattingAuditError
                table = next(e.iterancestors(f'{{{W}}}tbl'), None)
                if expected is not None:
                    rule = 'custom_column_widths'
                    prototype = f'custom.body[{custom_origin}]'
                elif service_table(table):
                    rule, prototype = 'service_layout', 'service_table'
                elif library_table(table):
                    rule, prototype = 'library_column_widths', 'library_table'
                elif kind == 'pPr' and drawing is not None and drawing.get('name', '').startswith('SAS94 Architecture panel '):
                    rule, prototype = 'inline_panel', 'architecture_paragraph'
                else:
                    rule, prototype = ('missing_highlight' if marked else 'source_signature'), 'source_prototypes'
                raise FormattingAuditError(e, rule, prototype, expected)
            counts[kind] += 1
    return {'status': 'passed', 'checked_property_counts': dict(counts),
            'allowed_changes': ['Cover spacing and readable product sizes adapt to preserve a single page.',
                                'Missing-only yellow highlighting and black text; dynamic row/block repetition.',
                                'Custom Configuration widths follow Change Text length using the catalogue table and original alignment.',
                                'Service column widths adapt to account length with unchanged total table width.',
                                'Service Created repeats its header and keeps each compact row together; no fixed height.',
                                'User-approved SAS Library widths: 32/14/54 percent; same total table width.',
                                'Inline architecture panels use centred paragraphs with automatic line height.']}


def _prepare_page_field_updates(tree, parts, *stories):
    """Keep Word fields manually editable without requesting updates on open."""
    settings = etree.fromstring(parts['word/settings.xml'])
    from ...documents.integrity import set_update_fields
    set_update_fields(settings, False)
    for story in (tree, *stories):
        for field in story.iter(f'{{{W}}}fldChar'):
            field.attrib.pop(f'{{{W}}}dirty', None)
    parts['word/settings.xml'] = _xml(settings)
    return {'automatic_update_on_open': False, 'page_fields_marked_dirty': 0,
            'cached_page_numbers_verified': False,
            'scope': 'Clickable heading index; page caches require a pagination measurement.'}


def generate_report(bundle, output_docx, *, manual_answers=None, template_path=None, logo=None,
                    identity_manifest=None, identity_environment=None, require_pagination=False, checkpoint=None, private_soi=None):
    """Write an exclusive new DOCX and return traceability/coverage/validation."""
    if checkpoint:
        checkpoint('docx_rendering')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    template = Path(template_path or DEFAULT_TEMPLATE)
    contract = load_contract()
    if hashlib.sha256(template.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('The Word resource does not match the supported SAS 9.4 template contract.')
    resolver = Resolver(bundle, manual_answers, index_facts=True)
    baseline_record = bundle.get('_baseline_comparison')
    document_key = None
    if private_soi is not None:
        from .private_order import resolve_private_soi
        document_key, resolver.private_order_record = resolve_private_soi(resolver, private_soi)
    section_models = {}
    def section_model(model_type):
        # Reuse extraction within this operation, across host rendering and
        # exported mappings. Rows/manual decisions are still evaluated afresh.
        if model_type not in section_models:
            section_models[model_type] = model_type(resolver)
        return section_models[model_type]
    with ZipFile(template) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    original_parts = dict(parts)
    tree = etree.fromstring(parts['word/document.xml'])
    body = tree.find('w:body', NS)
    original_nodes = list(body)
    metadata = {node: row for node, row in zip(original_nodes, contract['body_map'])}
    by_origin = {row['original_index']: node for node, row in metadata.items() if row['original_index'] is not None}
    from .cover import prepare_cover, cover_context
    cover_model = prepare_cover(original_nodes, resolver, logo=logo)
    for node, origin in cover_model.node_origins.items():
        if node not in metadata:
            metadata[node] = metadata[by_origin[origin]]
    table_rules = {r['table']: r for r in contract['table_rules']}
    original_tables = body.findall('w:tbl', NS)
    from .document_history import prepare_document_name
    prepare_document_name(original_tables[1])
    from .software_order import SoftwareOrderData, _order_table, prepare_order_table
    size = SoftwareOrderData(resolver).resolve('software_order.depot_space_required')
    prepare_order_table(_order_table(tree), size=size)
    # Union the real original summary labels into the complete reusable family.
    base_summary = original_tables[10]
    existing = {normalize_field(k) for k in TAG.findall(text_of(base_summary))}
    for table in [original_tables[i] for i in [20, 27, 41]]:
        for row in table.findall('w:tr', NS):
            fields = TAG.findall(text_of(row))
            if not fields or all(normalize_field(k) in existing for k in fields):
                continue
            clone = deepcopy(row)
            for p in clone.findall('.//w:p', NS):
                text = text_of(p)
                for m in reversed(list(TAG.finditer(text))):
                    key = re.sub(r'^server_\d+', 'server_01', m.group(1))
                    replace_range(p, m.start(), m.end(), '{{'+key+'}}')
            base_summary.append(clone)
            existing.update(normalize_field(k) for k in fields)
    from .architecture import ArchitectureData, apply_architecture
    architecture_mapping = ArchitectureData(resolver).mapping()
    def chapter_order(machine):
        host = machine.get('hostname') or machine.get('fqdn')
        return next((i for i, item in enumerate(architecture_mapping['hosts'])
                     if host in item['aliases']), len(architecture_mapping['hosts']))
    hosts = sorted(resolver.hosts, key=chapter_order) or [{'hostname': 'unidentified', 'fqdn': None}]
    from .licensing import LicenseData
    licence_model = LicenseData(resolver)
    licenses = licence_model.report_groups or [{}]
    output_nodes, contexts, origin_rules, bookmarks = [], {}, {}, {}
    emitted, expansions, instances, emitted_paragraphs = [], [], [], []
    empty_inventory_sections = set()
    from .remaining_data import RemainingData
    from .remaining_sections import catalog as remaining_catalog, render as render_remaining
    remaining_model=RemainingData(resolver)
    remaining_specs=remaining_catalog()['sections']
    remaining_origins={i:key for key,spec in remaining_specs.items() for i in spec['original_indices']}
    remaining_mappings=[]
    remaining_nodes=set()
    paragraph_baselines = {}
    prototypes = {
        'installation': [node for node in original_nodes if 179 <= (metadata[node].get('original_index') or -1) < 215],
        'server': [node for node in original_nodes if 333 <= (metadata[node].get('original_index') or -1) < 379],
        'license': [node for node in original_nodes if metadata[node].get('original_index') in {165, 166}],
    }
    # Keep this original table-based server block intact. The no-registry
    # example at origins 387–391 is a separate block, not additional prose.

    def append_remaining(key,context):
        nodes,mapping=render_remaining(key,remaining_model,context.get('host'))
        remaining_mappings.append(mapping)
        if not nodes:
            return
        for node,origin in zip(nodes,remaining_specs[key]['original_indices']):
            output_nodes.append(node);contexts[node]=context
            origin_rules[node]={'original_index':origin,'table':None}
            remaining_nodes.add(node)
        if mapping['status']=='not_applicable':
            if key=='va':
                heading=output_nodes.pop()
                if origin_rules[heading].get('original_index')!=549:
                    raise ValueError('Solution chapter boundary changed.')
            return
        if key == 'backup':
            narrative = mapping['vault_narrative']
            entry = dict(narrative, source_field=narrative['field'], normalized_field=narrative['field'],
                         section=key, location='remaining:backup.narrative', required=True, editable=False)
            emitted.append(entry)
            emitted_paragraphs.append((entry, nodes[narrative['paragraph_index']]))
        if key == 'support':
            bindings = []
            for record in mapping['cells']:
                marker = ('{{support.sites}}' if record['field'] == 'support.sites[].number'
                          else 'Technical support is included with this SAS software license.')
                candidates = []
                for raw, node in zip(remaining_specs[key]['nodes'], nodes):
                    original_paragraphs = list(etree.fromstring(raw.encode()).iter('{'+W+'}p'))
                    rendered_paragraphs = list(node.iter('{'+W+'}p'))
                    candidates.extend(rendered_paragraphs[index] for index, original in enumerate(original_paragraphs)
                                      if marker in text_of(original))
                if len(candidates) != 1:
                    raise ValueError('Support field does not have a unique document location.')
                bindings.append(candidates[0])
        else:
            table = next(node for node in nodes if node.tag == '{'+W+'}tbl')
            data_rows = table.findall('w:tr', NS)[1:]
            cells = ([row.findall('w:tc', NS)[1] for row in data_rows]
                     if remaining_specs[key]['columns'] is None else
                     [cell for row in data_rows for cell in row.findall('w:tc', NS)])
            bindings = [cell.find('w:p', NS) for cell in cells]
            if len(bindings) != len(mapping['cells']):
                raise ValueError('Technical section cells differ from their field mapping.')
        for record, paragraph in zip(mapping['cells'], bindings):
            default = '' if key == 'services' or (key == 'balancing' and record.get('status') == 'not_applicable') else MISSING
            rendered = str(record.get('display_value', record.get('value')) or default)
            entry = {**record,'source_field':record['field'],'normalized_field':normalize_field(record['field']),
                     'section':key,'location':'remaining:'+record.get('answer_key',record['field']),
                     'host':context.get('host'),'required':True,'rendered':rendered,
                     'whole_cell': key != 'support',
                     'expected_highlight': bool(record.get('highlight') or
                         (key != 'support' and (not record.get('value') or record.get('status') in {'inferred','conflict'})))}
            if key != 'support':
                entry['rendered_character_ranges'] = [[0, len(rendered.replace('\n', ''))]]
            emitted.append(entry)
            emitted_paragraphs.append((entry, paragraph))

        if key == 'services':
            record = mapping['inventory_coverage']
            paragraph = table.getprevious() if table.getparent() is not None else nodes[nodes.index(table)-1]
            entry = {**record, 'source_field':record['field'],
                     'normalized_field':normalize_field(record['field']), 'section':key,
                     'location':'remaining:service-coverage', 'host':context.get('host'),
                     'required':True, 'rendered':record['value'], 'whole_paragraph':True,
                     'expected_highlight':record['highlight'],
                     'rendered_character_ranges':[[0,len(record['value'])]]}
            emitted.append(entry)
            emitted_paragraphs.append((entry,paragraph))

    def append_product_record(row,path_field,context,section):
        record=row.get('product_record')
        if record:
            field=path_field.removesuffix('.path')+'.product'
            emitted.append({**record,'field':field,'answer_key':record['answer_key'],'source_field':field,
                'normalized_field':normalize_field(field),'section':section,'host':context['host'],
                'location':'manual-table-product:'+record['answer_key'],'required':True,
                'rendered':record.get('value') or 'To be confirmed'})


    def instantiate(kind, contexts_to_use):
        for index, context in enumerate(contexts_to_use):
            suffix = ('s' if kind != 'license' else 'l') + str(index + 1) + ('i' if kind == 'installation' else '')
            if kind == 'installation':
                from .installation_distribution import DistributionData, render_host
                heading = deepcopy(prototypes[kind][0])
                _clean_clone(heading, suffix, bookmarks)
                for clone, original_index, entries in render_host(DistributionData(resolver), context['host'], heading):
                    contexts[clone] = context
                    origin_rules[clone] = metadata[by_origin[original_index]]
                    output_nodes.append(clone)
                    for key, value, record in entries:
                        local_field = 'installed_products.item.name' if key == 'product' else 'installation.' + key
                        field = 'servers[' + context['host'] + '].' + local_field
                        entry = {'field': field, 'source_field': 'server_01.' + local_field,
                                 'normalized_field': 'servers[].' + local_field, 'section': '3.5 Software Installation Distribution and Details',
                                 'location': 'body-origin-' + str(original_index), 'host': context['host'],
                                 'rendered': value, 'required': True, **record}
                        emitted.append(entry)
                        emitted_paragraphs.append((entry, clone))
                instances.append({'kind':kind, 'context':context['host'], 'prototype':kind})
                continue
            for proto in prototypes[kind]:
                origin=metadata[proto].get('original_index')
                if kind=='server' and origin in remaining_origins:
                    key=remaining_origins[origin]
                    if origin==remaining_specs[key]['original_indices'][0]:append_remaining(key,context)
                    continue
                if kind == 'server' and metadata[proto].get('original_index') in {358,359,360}:
                    if metadata[proto].get('original_index') == 358:
                        from .log_locations import LogData, render as render_logs
                        log_nodes, log_origins, log_rows = render_logs(section_model(LogData), context['host'])
                        if not log_rows:
                            empty_inventory_sections.add('4 Location of SAS log files')
                        for log_node, log_origin in zip(log_nodes, log_origins):
                            output_nodes.append(log_node)
                            contexts[log_node] = context
                            origin_rules[log_node] = metadata[by_origin[log_origin]]
                        for number, row in enumerate(log_rows):
                            field = 'servers[' + context['host'] + '].logs.item.path'
                            append_product_record(row,field,context,'4 Location of SAS log files')
                            record = row['path']
                            emitted.append({'field': field, 'answer_key': row.get('answer_key', field), 'label': row['product'],
                                            'source_field': 'server_01.logs.item.path',
                                            'normalized_field': normalize_field(field), 'section': '4 Location of SAS log files',
                                            'location': 'log-locations:' + str(number), 'host': context['host'],
                                            'required': True, 'product_label': row['product'],
                                            'rendered': record.get('display_value', record.get('value')) or 'To be confirmed', **record})
                    continue
                if kind == 'server' and metadata[proto].get('original_index') in {354,355,356}:
                    if metadata[proto].get('original_index') == 354:
                        from .product_repositories import RepositoryData, render as render_repositories
                        repo_nodes, repo_origins, repo_rows = render_repositories(section_model(RepositoryData), context['host'])
                        if not repo_rows:
                            empty_inventory_sections.add('4 SAS Product Repositories')
                        for repo_node, repo_origin in zip(repo_nodes, repo_origins):
                            output_nodes.append(repo_node)
                            contexts[repo_node] = context
                            origin_rules[repo_node] = metadata[by_origin[repo_origin]]
                        for number, row in enumerate(repo_rows):
                            field = 'servers[' + context['host'] + '].repositories.item.path'
                            append_product_record(row,field,context,'4 SAS Product Repositories')
                            record = row['path']
                            emitted.append({'field':field, 'answer_key': row.get('answer_key', field), 'label': row['product'],
                                            'source_field':'server_01.repositories.item.path',
                                            'normalized_field':normalize_field(field), 'section':'4 SAS Product Repositories',
                                            'location':'product-repositories:'+str(number), 'host':context['host'],
                                            'required':True, 'product_label': row['product'],
                                            'required_location': row.get('required', False),
                                            'rendered':record.get('value') or 'To be confirmed', **record})
                    continue
                if kind == 'server' and metadata[proto].get('original_index') in {350,351,352}:
                    if metadata[proto].get('original_index') == 350:
                        from .key_configuration import ConfigurationData, render
                        configured_nodes, configured_origins, configured_rows = render(section_model(ConfigurationData), context['host'])
                        for configured_node, configured_origin in zip(configured_nodes, configured_origins):
                            output_nodes.append(configured_node)
                            contexts[configured_node] = context
                            origin_rules[configured_node] = metadata[by_origin[configured_origin]]
                        for row in configured_rows:
                            field = 'servers[' + context['host'] + '].configuration_files.item.path'
                            append_product_record(row,field,context,'4 Key Configuration Files')
                            record = row['path']
                            entry = {'field':field, 'source_field':'server_01.configuration_groups.group_01.files.item.path',
                                     'normalized_field':normalize_field(field), 'section':'4 Key Configuration Files',
                                     'location':'key-configuration:'+row['group']+':'+str(row['row']),
                                     'answer_key':row['answer_key'],'label':row['product']+' · '+str(row.get('required_file') or ''),
                                     'host':context['host'],'required':True,'product_label':row['product'],
                                     'rendered':record.get('value') or 'To be confirmed', **record}
                            emitted.append(entry)
                    continue
                clone = deepcopy(proto)
                if kind=='license':
                    licence_model.describe_block(clone, context['license'])
                if kind=='server' and origin==373:
                    text=text_of(clone)
                    replace_range(clone,0,len(text),'Service Created '+text[text.index('('):])
                _clean_clone(clone, suffix, bookmarks)
                contexts[clone] = context
                origin_rules[clone] = metadata[proto]
                output_nodes.append(clone)
            instances.append({'kind': kind, 'context': context.get('host', context.get('license_index')), 'prototype': kind})

    host_contexts = [{'host': h.get('hostname') or h.get('fqdn') or 'unidentified', 'host_info': h} for h in hosts]
    for node in original_nodes:
        origin = metadata[node].get('original_index')
        if origin in remaining_origins and origin>=530:
            key=remaining_origins[origin]
            if origin==remaining_specs[key]['original_indices'][0]:append_remaining(key,{})
            continue
        if origin == 165:
            instantiate('license', [{'license': row, 'license_index': i + 1} for i, row in enumerate(licenses)])
        if origin is not None and 165 <= origin < 169:
            continue
        if origin == 179:
            instantiate('installation', host_contexts)
        if origin is not None and 179 <= origin < 330:
            continue
        if origin == 333:
            instantiate('server', host_contexts)
        if origin is not None and 333 <= origin < 529:
            continue
        output_nodes.append(node)
        contexts[node] = cover_context(cover_model, node)
        origin_rules[node] = metadata[node]
    for node in list(body):
        body.remove(node)
    for node in output_nodes:
        body.append(node)

    def actual_field(field, context):
        if field.startswith('server_'):
            return re.sub(r'^server_\d+', 'servers['+context.get('host', 'unidentified')+']', field)
        if field.startswith('license_site_'):
            return re.sub(r'^license_site_\d+', 'licenses['+str(context.get('license_index', 1))+']', field)
        return field

    bound_replacements = defaultdict(list)

    def replace_bound(paragraph, start, end, value):
        # Replacements run right-to-left. Moving an earlier token must move the
        # already bound later fields, rather than finding every equal substring.
        shift_bound_ranges(bound_replacements[paragraph], start, end, value)
        replace_range(paragraph, start, end, value)

    def fill(node, context, location, row_values=None):
        for p in node.iter(f'{{{W}}}p'):
            style = p.find('w:pPr/w:pStyle', NS)
            if style is not None and style.get(f'{{{W}}}val', '').startswith('TOC'):
                continue
            text = text_of(p)
            paragraph_baselines.setdefault(p, text)
            for m in reversed(list(TAG.finditer(text))):
                field = actual_field(m.group(1), context)
                rec = resolver.resolve(field, context, row_values)
                if context.get('cover'):
                    from .cover import cover_printable
                    value = cover_printable(rec.get('value'))
                elif normalize_field(field).startswith(('software_order.', 'licenses[].')) or normalize_field(field) in HISTORY_FIELDS or normalize_field(field) in ENGAGEMENT_FIELDS or normalize_field(field) in INSTALLATION_FIELDS or field in {'engagement.knowledge_transfer', 'licensing.summary'}:
                    value = str(rec['value']) if rec['value'] is not None else 'To be confirmed'
                elif normalize_field(field).startswith('servers[].summary.'):
                    from .general_summary import summary_value
                    value = summary_value(rec)
                elif normalize_field(field).startswith(('servers[].hotfixes.', 'servers[].installation_folders.')):
                    value = str(rec['value']) if rec['value'] is not None else 'To be confirmed'
                else:
                    value = _printable(rec.get('value'))
                # Input values cannot inject a template expression into the result.
                value = value.replace('{{', '{ {').replace('}}', '} }')
                replace_bound(p, m.start(), m.end(), value)
                if normalize_field(field) in INSTALLATION_FIELDS:
                    from .installation import fill_standard_paragraph
                    fill_standard_paragraph(p, normalize_field(field), rec)
                entry = {'field': field, 'source_field': m.group(1), 'normalized_field': normalize_field(field),
                                'section': section_for(field), 'location': location,
                                'answer_key': field+'@row:'+context['row_id'] if context.get('row_id') else field,
                                'row_context': context.get('row_context'),
                                'host': context.get('host'), 'rendered': value, 'required': requirement(field)['required'], **rec}
                emitted.append(entry)
                emitted_paragraphs.append((entry, p))
                entry['rendered_character_ranges'] = [[m.start(), m.start() + len(value.replace('\n', ''))]]
                bound_replacements[p].append(entry)
                if normalize_field(field).startswith(('software_order.', 'licenses[].', 'servers[].summary.', 'servers[].hotfixes.', 'servers[].installation_folders.')) or normalize_field(field) in HISTORY_FIELDS or normalize_field(field) in ENGAGEMENT_FIELDS or normalize_field(field) in INSTALLATION_FIELDS or field in {'engagement.knowledge_transfer', 'licensing.summary'}:
                    highlight_phrases(p, 'To be confirmed', preserve_existing=True)
                if rec.get('highlight'):
                    highlight_range(p, *entry['rendered_character_ranges'][0])
            text = text_of(p)
            for m in reversed(list(re.finditer(r'SERVER_0[1-4]', text))):
                field = 'servers['+context.get('host', 'unidentified')+'].summary.machine_name'
                rec = resolver.resolve(field, context)
                value = _printable(rec.get('value'))
                replace_bound(p, m.start(), m.end(), value)
                entry = {'field': field, 'source_field': 'server_01.summary.machine_name',
                                'normalized_field': normalize_field(field), 'section': section_for(field),
                                'location': location+':server-heading', 'host': context.get('host'),
                                'rendered': value, 'required': True, **rec}
                emitted.append(entry)
                emitted_paragraphs.append((entry, p))
                entry['rendered_character_ranges'] = [[m.start(), m.start() + len(value.replace('\n', ''))]]
                bound_replacements[p].append(entry)

    for node in output_nodes:
        if node in remaining_nodes:continue
        context, origin_rule = contexts[node], origin_rules[node]
        if node.tag == f'{{{W}}}tbl':
            rule = table_rules[origin_rule['table']]
            if rule['repeatable']:
                candidates = [r for r in node.findall('w:tr', NS) if any('.item.' in key or '[].' in key for key in TAG.findall(text_of(r)))]
                if candidates:
                    proto = candidates[0]
                    items = resolver.row_items(rule, context)
                    if items:
                        start = node.index(proto)
                        pristine_row = deepcopy(proto)
                        for i, values in enumerate(items):
                            row = proto if i == 0 else deepcopy(pristine_row)
                            if i:
                                # Data rows carry no TOC bookmarks; ensure no duplicate IDs.
                                for mark in list(row.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS)):
                                    mark.getparent().remove(mark)
                                node.insert(start + i, row)
                            known = {k: v['value'] for k, v in values.items() if v.get('value') is not None}
                            row_sources = [s for v in values.values() for s in v.get('sources', [])]
                            coordinates = sorted({(s.get('relative_path') or s.get('path') or '',
                                                   s.get('locator') or '', _printable(s.get('command') or '')) for s in row_sources})
                            identity = {'template_family': rule['kind'], 'template_table': rule['table'],
                                        'host': context.get('host'), 'license_site': context.get('license', {}).get('site_number'),
                                        'known_values': known, 'source_coordinates': coordinates}
                            row_id = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20]
                            manual_ids={value['manual_row_id'] for value in values.values() if value.get('manual_row_id')}
                            if manual_ids:
                                if len(manual_ids)!=1:
                                    raise ValueError('One table row cannot combine different explicit manual row identities.')
                                row_id=next(iter(manual_ids))
                            row_context = {**identity, 'sources': row_sources}
                            row_scope = dict(context, row_id=row_id, row_context=row_context)
                            fill(row, row_scope, f'template-table-{rule["table"]}:row-{i+1}', values)
                        expansions.append({'template_table': rule['table'], 'host': context.get('host'), 'rows': len(items)})
                    elif rule['kind'] == 'installation_folders':
                        from .product_folders import EMPTY_FOLDERS
                        from ...documents.text_ranges import replace_paragraph
                        notice = deepcopy(candidates[0].find('w:tc/w:p',NS))
                        replace_paragraph(notice,EMPTY_FOLDERS)
                        body.replace(node,notice)
                        empty_inventory_sections.add('4 SAS Product Bundle Installation Folders')
                        expansions.append({'template_table': rule['table'], 'host': context.get('host'), 'rows': 0})
                        continue
            if rule.get('kind') == 'summary':
                # The three Foundation path rows are evidence-driven. Remove
                # the complete row when the active collection did not prove it
                # instead of leaving a template placeholder in the report.
                summary_fields = {
                    'SAS Root directory': 'sas_root_directory',
                    'SAS Executable': 'sas_executable',
                    'SAS Configuration file': 'sas_configuration_file',
                }
                for row in list(node.findall('w:tr', NS)):
                    cells = row.findall('w:tc', NS)
                    label = text_of(cells[0]).strip() if cells else ''
                    field_name = summary_fields.get(label)
                    if not field_name:
                        continue
                    qualified = actual_field('servers[' + str(context.get('host', 'unidentified')) + '].summary.' + field_name, context)
                    record = resolver.resolve(qualified, context)
                    if record.get('status') in {'missing', 'not_found', 'unresolved', 'conflict'} or not record.get('value'):
                        node.remove(row)
            fill(node, context, f'template-table-{rule["table"]}')
        else:
            if origin_rule.get('original_index') == 341:
                from .product_folders import restore_intro
                restore_intro(node)
            if origin_rule.get('original_index') in {345, 346}:
                from .hotfixes import restore_paragraph
                restore_paragraph(node, origin_rule['original_index'])
            if origin_rule.get('original_index') in {334,335,336,337}:
                from .general_summary import SummaryData, fill_paragraph
                fill_paragraph(node,origin_rule['original_index'],SummaryData(resolver),context.get('host'))
            fill(node, context, f'body-origin-{origin_rule.get("original_index")}')
            if context.get('cover'):
                from .cover import restore_cover_typography
                restore_cover_typography(node, context['cover_origin'])
                highlight_phrases(node, 'To be confirmed', preserve_existing=True)
    # Header fields and independent images use the same evidence policy.
    roots = {'word/document.xml': tree}
    for name in parts:
        if re.fullmatch(r'word/(?:header|footer)\d+\.xml', name):
            roots[name] = etree.fromstring(parts[name])
            fill(roots[name], {}, name)
    for key, rid in [('customer.logo', 'rId11'), ('deployment.architecture_diagram', 'rId13')]:
        # Image replacement requires an independently supplied approved binary;
        # manual textual answers cannot substitute an image.
        rec = cover_model.resolve('customer.logo', None) if key == 'customer.logo' else {
            'value': 'Evidence-backed architecture; partial', 'status': 'partial', 'method': 'derived',
            'reason': architecture_mapping['limits'],
            'sources': [s for f in architecture_mapping['fields'] for s in f['record'].get('sources', [])],
            'fact_ids': list(dict.fromkeys(i for f in architecture_mapping['fields'] for i in f['record'].get('fact_ids', [])))}
        image_missing = rec.get('value') or ('To be confirmed' if key == 'customer.logo' else MISSING)
        for prop in tree.findall('.//wp:docPr', NS):
            if key == prop.get('name'):
                prop.set('descr', image_missing+' — '+rec.get('reason', 'Official website image; provenance retained.'))
        for prop in tree.iter():
            if prop.get('name') == key and prop.get('descr'):
                prop.set('descr', image_missing+' — '+rec.get('reason', 'Official website image; provenance retained.'))
        emitted.append({'field': key, 'source_field': key, 'normalized_field': key, 'section': section_for(key),
                        'location': 'drawing:'+rid, 'required': True, 'rendered': image_missing, **rec})
    from .cover import translate_missing_logo
    translate_missing_logo(parts, tree, logo)
    from .toc import rebuild_generated_index, trim_chapter_spacing
    trim_chapter_spacing(body)
    rebuild_generated_index(body, bookmarks)
    # Assign unique paired bookmark IDs in document order after cloning.
    open_ids, next_id = defaultdict(list), 0
    for e in tree.iter():
        if e.tag == f'{{{W}}}bookmarkStart':
            old = e.get(f'{{{W}}}id')
            open_ids[old].append(str(next_id))
            e.set(f'{{{W}}}id', str(next_id)); next_id += 1
        elif e.tag == f'{{{W}}}bookmarkEnd':
            old = e.get(f'{{{W}}}id')
            if open_ids[old]:
                e.set(f'{{{W}}}id', open_ids[old].pop())
            else:
                e.getparent().remove(e)
    # A boundary bookmark may have ended in a removed example block; remove its
    # unmatched start instead of inventing a cross-section navigation target.
    end_ids = {e.get(f'{{{W}}}id') for e in tree.findall('.//w:bookmarkEnd', NS)}
    for e in list(tree.findall('.//w:bookmarkStart', NS)):
        if e.get(f'{{{W}}}id') not in end_ids:
            e.getparent().remove(e)
    for name, root in roots.items():
        highlight_phrases(root, MISSING, preserve_existing=True)
        parts[name] = _xml(root)
    if checkpoint:
        checkpoint('internal_document_validation')
    for entry, paragraph in emitted_paragraphs:
        entry['document_part'] = next(name for name, root in roots.items() if paragraph.getroottree().getroot() is root)
        entry['paragraph_xpath'] = paragraph.getroottree().getpath(paragraph)
        value = entry['rendered'].replace('\n', '')
        spans = entry.get('rendered_character_ranges')
        if spans is None:
            offsets = [match.start() for match in re.finditer(re.escape(value), text_of(paragraph))] if value else []
            if len(offsets) > 1:
                raise ValueError('A field needs an explicit source-bound occurrence: ' + entry['field'])
            spans = entry['rendered_character_ranges'] = [[offset, offset + len(value)] for offset in offsets]
        if spans is not None and any(text_of(paragraph)[start:end] != value for start, end in spans):
            raise ValueError('Source-bound field no longer matches its rendered occurrence: ' + entry['field'])
        entry['matching_character_offsets'] = ([start for start, _ in spans] if spans is not None else
            [m.start() for m in re.finditer(re.escape(value), text_of(paragraph))] if value else [])
        if value and not entry['matching_character_offsets']:
            raise ValueError('A provenance value is absent from its emitted paragraph: '+entry['field'])
    generic_count = 0
    for paragraph, before_text in paragraph_baselines.items():
        fragments = re.split(r'\{\{[^{}]+\}\}|SERVER_0[1-4]', before_text)
        pattern = '^' + '.*'.join(re.escape(fragment) for fragment in fragments) + '$'
        if not re.fullmatch(pattern, text_of(paragraph), re.DOTALL):
            raise ValueError('Generic template text changed around a variable field.')
        if any(fragment.strip() for fragment in fragments):
            generic_count += 1
    _remove_chapter_spacers(body)
    for paragraph in body.findall('w:p',NS):
        keep_heading(paragraph)
    apply_architecture(parts, tree, architecture_mapping)
    from .toc import refresh_labels
    toc_mapping = refresh_labels(tree)
    page_fields = _prepare_page_field_updates(tree, parts, *(root for root in roots.values() if root is not tree))
    from .remaining_sections import service_pagination
    for table in body.findall('w:tbl', NS):
        if table.find('.//w:tr[1]//w:pStyle[@w:val="TableHeadingWhite"]', NS) is not None:
            service_pagination(table)
    parts['word/document.xml'] = _xml(tree)
    format_audit = _format_audit([etree.fromstring(original_parts[name]) for name in roots], list(roots.values()))
    format_audit['allowed_changes'].append('Section 3.4 uses source-backed overview and inline host panels; controlled styles and template binary unchanged.')
    # OOXML property ordering is structural, not a typography change. Preserve
    # each property/value and all technical text while removing a dependency on
    # an operator running the separate Word review utility after generation.
    from .word_review import canonical_properties
    property_order_repairs = {name: canonical_properties(root) for name, root in roots.items()}
    for name, root in roots.items():
        parts[name] = _xml(root)
    source_map = {s['id']: s for s in bundle.get('sources', [])}
    source_checks = 0
    for entry in emitted:
        if entry['status'] == 'confirmed':
            if not entry['sources']:
                raise ValueError('Populated installation value has no source.')
            for source in entry['sources']:
                source_id = source.get('source_id', source.get('id'))
                if source_id not in source_map or source.get('sha256') != source_map[source_id].get('sha256'):
                    raise ValueError('Populated source is absent from the input manifest.')
                if not (source.get('locator') or source.get('command') or source.get('line')):
                    raise ValueError('Populated source has no field/command locator.')
                source_checks += 1
    from .word_integrity import DCTERMS, core_timestamp
    core = etree.fromstring(parts['docProps/core.xml'])
    timestamp = core_timestamp(resolver.now)
    for e in core:
        local = etree.QName(e).localname
        if local == 'title':
            e.text = 'SAS 9.4 — experimental installation report'
        elif e.tag in {DCTERMS + 'created', DCTERMS + 'modified'}:
            e.text = timestamp
    parts['docProps/core.xml'] = _xml(core)
    for name, data in parts.items():
        if name.endswith('.xml') and TAG.search(data.decode('utf-8', errors='ignore')):
            raise ValueError('Unresolved template expressions remain in '+name)
    for name, expected in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != expected:
            raise ValueError('Immutable Word formatting resource changed: '+name)
    starts = tree.findall('.//w:bookmarkStart', NS)
    ends = tree.findall('.//w:bookmarkEnd', NS)
    if Counter(x.get(f'{{{W}}}id') for x in starts) != Counter(x.get(f'{{{W}}}id') for x in ends):
        raise ValueError('Unbalanced report bookmarks.')
    names = [x.get(f'{{{W}}}name') for x in starts]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate report bookmarks.')
    from .word_integrity import repair_paragraph_ids
    paragraph_ids = repair_paragraph_ids(parts)
    from ...documents.confidentiality import sanitize_docx, validate_docx_confidentiality
    confidentiality = sanitize_docx(parts, source_records=bundle.get('sources', []))
    from .architecture import validate_architecture, write_diagram_artifacts
    architecture_check = validate_architecture(parts, architecture_mapping)
    # Diagrams change body positions. Refresh source locations against the final
    # XML, and refuse a stale provenance claim if sanitization changed its text.
    final_roots = {name: etree.fromstring(parts[name]) for name in roots}
    for entry, paragraph in emitted_paragraphs:
        name = entry['document_part']
        path = paragraph.getroottree().getpath(paragraph)
        actual = final_roots[name].xpath(path, namespaces=NS)
        value = entry['rendered'].replace('\n', '')
        if len(actual) != 1 or (value and value not in text_of(actual[0])):
            raise ValueError('Final document no longer matches its content provenance: ' + entry['field'])
        entry['paragraph_xpath'] = path
        spans = entry.get('rendered_character_ranges')
        if spans is not None and any(text_of(actual[0])[start:end] != value for start, end in spans):
            raise ValueError('Final source-bound field no longer matches its rendered occurrence: ' + entry['field'])
        entry['matching_character_offsets'] = ([start for start, _ in spans] if spans is not None else
            [m.start() for m in re.finditer(re.escape(value), text_of(actual[0]))] if value else [])
    for name, expected in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != expected:
            raise ValueError('Final confidentiality projection changed an immutable template resource: ' + name)
    output.parent.mkdir(parents=True, exist_ok=True)
    from ...documents.integrity import staged_docx
    from .toc import measure_generated_pages
    if checkpoint:
        checkpoint('pagination')
    validation_fields = emitted
    if document_key:
        from .private_order import populate_private_field, validate_key_scope
        validation_fields = populate_private_field(parts, emitted, document_key)
        validate_docx_confidentiality(parts)
    page_fields.update(measure_generated_pages(parts, required=require_pagination, private=bool(document_key)))
    if document_key:
        validate_key_scope(parts, document_key)
    if checkpoint:
        checkpoint('internal_document_validation')
    with staged_docx(parts, output, require_core_timestamps=True) as staged:
        confidentiality['validation'] = validate_docx_confidentiality(staged)
        artifacts = write_diagram_artifacts(architecture_mapping, output)
        identity_check = {'status': 'not_reviewed', 'delivery_ready': False,
                          'reason': 'An original-evidence host identity manifest is required for final delivery.'}
        if identity_manifest:
            from .host_identity import review
            identity_check = review(identity_manifest, identity_environment or bundle.get('environment'), staged, artifacts['svg'])
            identity_check['delivery_ready'] = identity_check['status'] == 'passed'
            if not identity_check['delivery_ready']:
                raise ValueError('Final report machine identity validation failed.')
        for record in emitted:
            key=normalize_field(record['field'])
            immutable_identity=key in {'servers[].summary.machine_name','servers[].installation.hostname','servers[].fqdn'}
            generated_history=key in HISTORY_FIELDS and key not in {'document.author','document.status'}
            source_only=key in {'software_order.installation_key','servers[].installed_products.item.name','servers[].installation.role'}
            if record.get('method')=='template_standard' or record.get('status') in {'standard','template_static'} or immutable_identity or generated_history or source_only:
                record['editable']=False
                record['edit_reason']=('Requires original physical-host identity evidence; a text declaration cannot replace it.' if immutable_identity else
                    'Installation key requires a verified private source and cannot be entered as an answer.' if key=='software_order.installation_key' else
                    'Source-controlled or template-standard information; update its source inputs instead of replacing generated wording.')
        sections = []
        grouped = defaultdict(list)
        for item in emitted:
            grouped[item['section']].append(item)
        for section, items in sorted(grouped.items()):
            required = [x for x in items if x['required']]
            known = [x for x in required if x['status'] in ACCEPTED | {'generated', 'not_applicable'} and not x.get('highlight')
                     and x.get('location_scope') != 'relative_or_variable']
            state = 'complete' if required and len(known) == len(required) else 'partial' if known else 'missing'
            sections.append({'section': section, 'status': state, 'populated': len(known), 'required': len(required),
                             'missing': len(required)-len(known)})
        status_counts = dict(Counter(x['status'] for x in emitted))
        # Optional row omission is a presentation choice, not proof that every
        # location was recovered. Keep an empty section represented in coverage;
        # its detailed evidence and exclusion reasons remain in the section mapping.
        for section in sorted(empty_inventory_sections):
            existing = next((row for row in sections if row['section'] == section), None)
            if existing:
                existing['optional_rows_omitted_on_some_hosts'] = True
                if existing['status'] == 'complete':
                    existing['status'] = 'partial'
            else:
                sections.append({'section': section, 'status': 'partial', 'populated': 0,
                                 'required': 0, 'missing': 0, 'optional_rows_omitted': True})
        sections.sort(key=lambda row: row['section'])
        from .document_validation import validate_document
        document_validation = validate_document(staged, fields=validation_fields, expected_hosts=len(hosts),
            identity=identity_check, architecture_mapping=architecture_mapping, sections=sections, source_bundle=bundle)
        validation = {'status': 'passed', 'template_sha256': contract['neutral_template_sha256'],
                      'document_sha256': document_validation['document_sha256'], 'body_tables': len(body.findall('w:tbl', NS)),
                      'original_template_tables': 63, 'server_instances': len(hosts), 'license_instances': len(licenses),
                      'bookmarks_balanced': True, 'unresolved_tokens': 0, 'immutable_styles_numbering_theme': True,
                      'paragraph_identifier_repair': paragraph_ids,
                      'property_order_repairs': property_order_repairs, 'page_fields': page_fields,
                      'document_validation': document_validation,
                      'publication_status': document_validation['publication_status'],
                      'architecture': architecture_check, 'confidentiality': confidentiality,
                      'machine_identity': identity_check,
                      'final_content_provenance_checked': len(emitted_paragraphs),
                      'formatting': format_audit, 'populated_source_references_checked': source_checks,
                      'generic_paragraphs_or_mixed_fragments_preserved': generic_count,
                      'baseline_comparison': ({key: baseline_record.get(key) for key in
                          ('status', 'root', 'manifest', 'manifest_sha256', 'files_checked', 'baseline_sha256')}
                          if baseline_record else {'status': 'NOT_AVAILABLE'}),
                      'private_example_fallbacks': 0, 'master_saved_by_libreoffice': False,
                      'limits': ['Exact desktop pagination depends on the Word layout engine and installed fonts.',
                                 'Verify the single-page cover in native Word after local pagination.',
                                 'Server and license repetitions follow actual contexts; the example table count is not a fixed output count.',
                                 'Installed products without an explicit source-host binding remain in the evidence inventory, not assigned to a guessed server.',
                                 'Successful rendering does not certify live Windows/Linux/SAS operation.']}
        from .software_order import SoftwareOrderData
        from .document_history import history_mapping
        from .engagement import EngagementData
        from .installation import InstallationData
        from .installation_distribution import DistributionData
        from .key_configuration import ConfigurationData
        from .log_locations import LogData
        from .product_repositories import RepositoryData
        if checkpoint:
            checkpoint('publication_preparation')
        return {'document': str(output), 'architecture_artifacts': artifacts, 'toc_mapping': toc_mapping, 'coverage': {'fields': emitted, 'sections': sections,
                'summary': {'field_occurrences': len(emitted), 'statuses': status_counts},
                'template_sections': contract['chapters'], 'template_tables': contract['table_rules'],
                'generic_regions': contract['generic_regions']},
                'provenance': {'schema': 'sas94-report-provenance-v1', 'created_at': resolver.now,
                               'template_sha256': contract['neutral_template_sha256'], 'substitutions': emitted,
                               'block_instances': instances, 'table_expansions': expansions,
                               'baseline_comparison': ({key: baseline_record.get(key) for key in
                                   ('status', 'root', 'manifest', 'manifest_sha256', 'files_checked', 'baseline_sha256')}
                                   if baseline_record else {'status': 'NOT_AVAILABLE'}),
                               'policy': 'Only explicit evidence/manual responses populate installation facts; generic template guidance is not observed configuration.'},
                'validation': validation, 'remaining_sections_mapping':{'sections':remaining_mappings,'issues':remaining_model.issues},
                'baseline_comparison': baseline_record or {'status': 'NOT_AVAILABLE'},
                'cover_diagnostics': cover_model.diagnostics(),
                'page_mapping': cover_model.page_mapping(),
                'software_order_mapping': SoftwareOrderData(resolver).page_mapping(),
                'document_history_mapping': history_mapping(resolver),
                'engagement_mapping': EngagementData(resolver).mapping(),
                'licensing_mapping': LicenseData(resolver).mapping(),
                'architecture_mapping': architecture_mapping,
                'installation_introductions_mapping': InstallationData(resolver).mapping(),
                'installation_distribution_mapping': DistributionData(resolver).mapping(),
                'product_folders_mapping': __import__('app.platforms.sas94.product_folders', fromlist=['mapping']).mapping(resolver),
                'key_configuration_mapping': section_model(ConfigurationData).mapping(),
                'log_locations_mapping': section_model(LogData).mapping(),
                'product_repositories_mapping': section_model(RepositoryData).mapping(),
                'hotfixes_mapping': __import__('app.platforms.sas94.hotfixes', fromlist=['HotfixData']).HotfixData(resolver).mapping(),
                'general_summary_mapping': __import__('app.platforms.sas94.general_summary',fromlist=['SummaryData']).SummaryData(resolver).mapping()}

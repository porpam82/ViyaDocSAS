"""Bounded, non-executing SAS 9.4 source parsers.

Only recognized fields leave a parser. In particular a SID is never treated as
ordinary text: authorization statements, CPU licence limits and opaque blobs
are not exported. File configuration is not proof of live operation.
"""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import datetime

from lxml import etree


SECRET_KEY = re.compile(
    r'password|passwd|(?:^|[._-])pwd(?:$|[._-])|metapass|secret|token|credential|'
    r'private.?key|installation.?key|access.?key|authorization.?code|setinit|'
    r'(?:^|[._-])pass(?:$|[._-])', re.I)
SECRET_VALUE = re.compile(
    r'-----BEGIN .*PRIVATE KEY-----|\{sas00[1-9]\}|'
    r'(?:password|passwd|pwd|metapass|secret|token|credential)\s*[:=]|'
    r'^\s*(?:jdbc|odbc):|'
    r'applylasrlic\s|\b(?:setinit|password)\s*\(', re.I)
SECRET_URL_VALUE = re.compile(r'[a-z][a-z0-9+.-]*://[^/\s]*@', re.I)
PATH_KEY = re.compile(r'(?:^|[._-])(?:dir|directory|path|location|file|filename)(?:$|[._-])', re.I)
RESPONSE_EXACT = {
    'SAS_HOME', 'CUSTOMIZED_PLAN_PATH', 'CONFIGURATION_DIRECTORY',
    'CONFIGURATION_LEVEL', 'MACHINE_SELECTION', 'SELECTED_PRODUCTS',
    'SAS_INSTALLATION_DATA', 'DEPLOYMENT_TYPE', 'DEPLOYMENT_ACTION',
}
RESPONSE_WORD = re.compile(
    r'(?:^|[._-])(?:host|hostname|localhost|fqdn|port|name|description|desc|type|'
    r'protocol|libref|engine|userid|username|user|group|domain|dependencies|'
    r'enabled|enable|server|service|vault|url|context|authentication|retention|'
    r'account|schedule|version|ssl|tls|https|http|sslport|unrestricted|mode)(?:$|[._-])', re.I)
XML_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False,
                             huge_tree=False, recover=False)
SAFE_VALUE_CACHE_ENTRIES = 4096
SAFE_VALUE_CACHE_STRING_CHARS = 1024


def safe_value(value, *, _string_cache=None):
    """Select safe values; an optional internal cache belongs to one validation."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, dict):
        return {str(k): safe_value(v, _string_cache=_string_cache) for k, v in value.items()
                if not SECRET_KEY.search(str(k))}
    if isinstance(value, (list, tuple)):
        return [safe_value(v, _string_cache=_string_cache) for v in value]
    value = str(value)
    if len(value) > 8192 or '\x00' in value:
        return None
    cacheable = _string_cache is not None and len(value) <= SAFE_VALUE_CACHE_STRING_CHARS
    if cacheable and value in _string_cache:
        return _string_cache[value]
    selected = value
    if SECRET_VALUE.search(value):
        selected = None
    # The unanchored scheme expression retries every suffix of a long hash or
    # identifier. Its match requires this literal delimiter; avoid that work
    # for ordinary evidence without changing which URL values are rejected.
    elif '://' in value and SECRET_URL_VALUE.search(value):
        selected = None
    elif re.match(r'^[a-z][a-z0-9+.-]*://', value, re.I) and ('?' in value or '#' in value):
        selected = None
    if cacheable and len(_string_cache) < SAFE_VALUE_CACHE_ENTRIES:
        _string_cache[value] = selected
    return selected


def setting_allowed(key):
    return not SECRET_KEY.search(key) and bool(
        key in RESPONSE_EXACT or PATH_KEY.search(key) or RESPONSE_WORD.search(key)
        or re.fullmatch(r'webapp\.[A-Za-z0-9_.-]+\.contextroot',key))


def decode_text(raw):
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16'), 'utf-16'
    try:
        return raw.decode('utf-8-sig'), 'utf-8'
    except UnicodeDecodeError:
        # Java properties and older SAS output may use this byte-preserving
        # encoding. It is reported, never silently presented as UTF-8.
        return raw.decode('latin-1'), 'latin-1'


def _unescape_property(value):
    # SDW Windows paths use literal backslashes in files already supported by
    # this project. Generic Java decoding would corrupt \r and \t in them.
    if re.match(r'^[A-Za-z]:\\|^\\\\', value):
        return value
    def repl(match):
        token = match.group(1)
        if token.startswith('u') and len(token) == 5:
            return chr(int(token[1:], 16))
        return {'t': '\t', 'n': '\n', 'r': '\r', 'f': '\f'}.get(token, token)
    return re.sub(r'\\(u[0-9a-fA-F]{4}|.)', repl, value)


def properties(raw, *, allowed_key=None):
    """Parse SDW/Java property syntax with line provenance and no last-wins."""
    text, encoding = decode_text(raw)
    allowed_key = allowed_key or setting_allowed
    lines = text.splitlines()
    result, warnings = [], []
    i = 0
    while i < len(lines):
        line = lines[i].lstrip()
        start = i + 1
        i += 1
        if not line or line.startswith(('#', '!')):
            continue
        # Locate the first unescaped separator; whitespace is legal in Java.
        escaped, pos = False, None
        for j, char in enumerate(line):
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char in '=:' or char.isspace():
                pos = j
                break
        if pos is None:
            warnings.append({'line': start, 'kind': 'non_property_line_ignored'})
            continue
        key = _unescape_property(line[:pos])
        if line[pos].isspace() and not allowed_key(key):
            warnings.append({'line': start, 'kind': 'unrecognized_whitespace_property_or_prose'})
            continue
        value = line[pos:].lstrip()
        if value.startswith(('=', ':')):
            value = value[1:].lstrip()
        if not re.match(r'^[A-Za-z]:\\|^\\\\', value):
            while (len(value) - len(value.rstrip('\\'))) % 2:
                if i >= len(lines):
                    warnings.append({'line': start, 'kind': 'unterminated_continuation'})
                    break
                value = value[:-1] + lines[i].lstrip()
                i += 1
        value = _unescape_property(value)
        allowed = not SECRET_KEY.search(key) and allowed_key(key)
        clean = safe_value(value) if allowed else None
        result.append({'key': key, 'value': clean, 'line': start, 'end_line': i,
                       'status': ('omitted' if clean is None else 'empty' if clean == '' else 'provided'),
                       'reason': 'sensitive_or_unrecognized' if clean is None else None})
    duplicates = defaultdict(list)
    for entry in result:
        duplicates[entry['key']].append(entry['line'])
    warnings.extend({'kind': 'duplicate_property', 'key': k, 'lines': v}
                    for k, v in duplicates.items() if len(v) > 1)
    return result, warnings, encoding


def parse_response(raw, out):
    entries, warnings, encoding = properties(raw)
    out.source['encoding'] = encoding
    for warning in warnings:
        out.event(**warning)
    selected = defaultdict(list)
    for entry in entries:
        if entry['status'] == 'provided':
            selected[entry['key']].append(entry)
    def one(key):
        values = selected.get(key, [])
        distinct = {e['value'] for e in values}
        return values[0] if len(distinct) == 1 else None
    short, fqdn = one('os.localhost.host.name'), one('os.localhost.fqdn.host.name')
    if short or fqdn:
        out.set_host(short['value'] if short else fqdn['value'],
                     fqdn['value'] if fqdn else None, 'response_localhost')
    out.source['property_count'] = len(entries)
    out.source['omitted_property_count'] = sum(e['status'] == 'omitted' for e in entries)
    for entry in entries:
        key, value = entry['key'], entry['value']
        if entry['status'] == 'omitted':
            continue
        ref = {'locator': 'property:' + key, 'line': entry['line'], 'end_line': entry['end_line']}
        out.fact('configuration.' + key, value, evidence_class='recorded_configuration', **ref)
        out.record('configuration', {'key': key, 'value': value, 'product': None},
                   evidence_class='recorded_configuration', field_sources={'value': ref}, **ref)
        mapped = {'SAS_HOME': 'sas.home', 'CUSTOMIZED_PLAN_PATH': 'sas.plan_file',
                  'SAS_INSTALLATION_DATA': 'sas.sid_file', 'MACHINE_SELECTION': 'sas.plan_step',
                  'os.localhost.host.name': 'system.hostname',
                  'os.localhost.fqdn.host.name': 'system.fqdn'}.get(key)
        if mapped:
            out.fact(mapped, value, evidence_class='recorded_configuration', **ref)
        if re.search(r'(?:^|\.)port$', key, re.I) and value:
            prefix = key.rsplit('.', 1)[0]
            target = one(prefix + '.host') or one(prefix + '.hostname')
            out.record('ports', {'port': value, 'property': key, 'product': None,
                                'target_host': target['value'] if target else None,
                                'source_host': out.scope['host'], 'protocol': None},
                       host=target['value'] if target else None,
                       evidence_class='recorded_configuration', **ref)
        if key.endswith('.libref') and value:
            out.record('libraries', {'name': None, 'libref': value, 'engine': None,
                                    'path': None, 'property': key},
                       evidence_class='recorded_configuration', **ref)
        if re.search(r'\.service\.name$', key) and value:
            out.record('services', {'name': value, 'run_as': None, 'depends_on': None,
                                   'script_location': None, 'state': None},
                       evidence_class='recorded_configuration', **ref)
    directory, level = one('CONFIGURATION_DIRECTORY'), one('CONFIGURATION_LEVEL')
    if directory:
        separator = '\\' if re.match(r'^[A-Za-z]:\\', directory['value']) else '/'
        value = directory['value'].rstrip('/\\')
        if level:
            value += separator + level['value'].strip('/\\')
        out.fact('sas.config_root', value, locator='properties:CONFIGURATION_DIRECTORY+CONFIGURATION_LEVEL',
                 line=directory['line'], evidence_class='recorded_configuration',
                 transformation='Join explicitly supplied configuration directory and level.')


def xml_tree(raw):
    tree = etree.fromstring(raw, XML_PARSER)
    if tree.getroottree().docinfo.doctype:
        raise ValueError('DTD declarations are not supported')
    return tree


def xml_ref(node, attribute=None):
    locator = node.getroottree().getpath(node)
    if attribute:
        locator += '/@' + attribute
    return {'locator': locator, 'line': node.sourceline}


def configured_orders(root):
    """Select only order identifiers, once per ConfigData status source."""
    seen = set()
    if root.tag == 'ConfigStatus':
        for node in root.iter('ConfiguredObject'):
            order = (node.get('order') or '').strip()
            if order not in seen and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', order):
                seen.add(order)
                yield order, xml_ref(node, 'order')


def parse_order(root, out):
    """Selected depot order attributes, never keys or raw authorization data.

    /order/@time is retained literally as order.media_timestamp. The server
    applies the approved calendar fallback only for a matching installed order.
    """
    selectors = [(root, {
        'number': 'order.number', 'maint_level': 'order.maintenance', 'order_date': 'order.date',
        'time': 'order.media_timestamp', 'mediatype': 'order.media_type',
        'ship_event': 'order.ship_event', 'depot_version': 'order.depot_version',
    })]
    selectors += [(node, {'v': 'order.description.v'}) for node in root.findall('description')]
    selectors += [(node, {k: 'order.sid.' + k for k in ('setnumid', 'ver', 'rev', 'fmtype')})
                  for node in root.findall('sids/sid')]
    for node, fields in selectors:
        for attribute, key in fields.items():
            value = node.get(attribute)
            if value and safe_value(value) == value:
                out.fact(key, value, host=None, evidence_class='software_order', **xml_ref(node, attribute))


def parse_registry(root, out):
    for node in root.xpath('./Key[@name="Machine"]/Key[@name="COMMON"]/Value'):
        key = node.get('name')
        mapped = {'sashome': 'sas.home', 'last_order': 'software_order.order_number',
                  'install_user': 'sas.installer_account'}.get(key)
        if mapped:
            out.fact(mapped, node.get('data'), evidence_class='installation_registry', **xml_ref(node, 'data'))
    for node in root.xpath('./Key[@name="Machine"]/Key[@name="CONFIG"]/Key/Value[@name="location"]'):
        out.fact('sas.config_root', node.get('data'), evidence_class='installation_registry', **xml_ref(node, 'data'))
    count = 0
    for node in root.xpath('./Key[@name="Machine"]/Key[@name="INSTALL"]/Key/Key/Key'):
        count += 1
        values = {v.get('name'): v for v in node.findall('Value')}
        def val(key):
            return values[key].get('data') if key in values else None
        record = {'product_id': node.getparent().get('name'), 'version': node.get('name'),
                  'platform': node.getparent().getparent().get('name'), 'name': val('displayname'),
                  'installation_path': val('location'), 'registry_status': val('status'),
                  'order_number': val('order'), 'last_order': val('last_order') or node.get('last_order'), 'registry_timestamp': val('timestamp'),
                  'installation_log': val('logfile')}
        sources = {'product_id': xml_ref(node.getparent(), 'name'),
                   'version': xml_ref(node, 'name'),
                   'platform': xml_ref(node.getparent().getparent(), 'name')}
        for target, key in [('name', 'displayname'), ('installation_path', 'location'),
                            ('registry_status', 'status'), ('order_number', 'order'),
                            ('registry_timestamp', 'timestamp'), ('installation_log', 'logfile')]:
            if key in values:
                sources[target] = xml_ref(values[key], 'data')
        out.record('products', record, evidence_class='installation_registry',
                   field_sources=sources, **xml_ref(node))
        for entry in node.xpath('./Key[@name="maintenance"]/Key'):
            mv = {v.get('name'): v for v in entry.findall('Value')}
            ident = mv.get('id')
            label = mv.get('displayname')
            name = label.get('data') if label is not None else None
            row = {'product_id': record['product_id'], 'product': record['name'],
                   'version': record['version'], 'platform': record['platform'],
                   'sequence': entry.get('name'), 'id': ident.get('data') if ident is not None else None,
                   'name': name}
            category = 'hotfixes' if (name or '').lower().startswith('hotfix ') else 'maintenance'
            maintenance_sources = {('name' if k == 'displayname' else k): xml_ref(v, 'data')
                                   for k, v in mv.items() if k in {'id', 'displayname'}}
            maintenance_sources.update({k: sources[k] for k in ('product_id', 'version', 'platform')})
            if 'name' in sources:
                maintenance_sources['product'] = sources['name']
            out.record(category, row, evidence_class='installation_registry',
                       field_sources=maintenance_sources, **xml_ref(entry))
            if record['product_id'].lower() == 'base' and re.search(r'9\.4[_ ]?M\d+', name or '', re.I):
                out.fact('sas.release', name, evidence_class='installation_registry', **xml_ref(label, 'data'))
    out.source['product_records'] = count


def parse_registry_text(raw, out):
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding
    block, hotfixes, lines = {}, [], {}
    def flush():
        if not block.get('Product'):
            return
        row = {'product_id': block.get('Product'), 'name': block.get('Display Name'),
               'version': block.get('Version'), 'display_version': block.get('Display Version'),
               'platform': block.get('Host'), 'installation_path': None, 'registry_status': None}
        start = min(lines.values())
        out.record('products', row, locator='product-block:' + str(start), line=start,
                   evidence_class='formatted_registry',
                   field_sources={key: {'line': lines[label], 'locator': 'line:' + str(lines[label])}
                                  for key, label in [('product_id', 'Product'), ('name', 'Display Name'),
                                                     ('version', 'Version'), ('platform', 'Host'),
                                                     ('display_version', 'Display Version')] if label in lines})
        for number, label in hotfixes:
            match = re.search(r'(?i)hotfix\s+(\S+)', label)
            out.record('hotfixes', {'product_id': row['product_id'], 'product': row['name'],
                                   'version': row['version'], 'platform': row['platform'],
                                   'id': match[1] if match else None, 'name': label},
                       locator='line:' + str(number), line=number, evidence_class='formatted_registry')
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r'^\s*(SASHOME|MAINTENANCE|Host|Product|Version|Display Name|Display Version|Hot Fix Entry):\s*(.*)$', line)
        if not match:
            if re.fullmatch(r'-{8,}', line.strip()):
                flush(); block, hotfixes, lines = {}, [], {}
            continue
        key, value = match.groups()
        if key in {'SASHOME', 'MAINTENANCE'}:
            out.fact('sas.home' if key == 'SASHOME' else 'sas.release', value,
                     locator='line:' + str(number), line=number, evidence_class='formatted_registry')
        elif key == 'Hot Fix Entry':
            hotfixes.append((number, value))
        else:
            block[key], lines[key] = value, number
    flush()


PLAN_PROPERTIES = {'CustomerName', 'OrderNumber', 'TSSiteNumber', 'SiteID', 'SasVersion',
                   'MaintLevel', 'ShipEvent', 'Purpose', 'DerivedPurpose', 'Platform',
                   'PlatformName', 'PhysicalMachineName', 'PhysicalMachineOS',
                   'PhysicalMachineOSVersion', 'CPUCount', 'RAM', 'DiskSpace', 'HostName'}


def parse_plan(root, out):
    group = root.find('Group')
    if group is None:
        raise ValueError('No plan Group element')
    out.fact('sas.plan_name', group.get('Name'), evidence_class='planned', **xml_ref(group, 'Name'))
    for node in group.xpath('./Properties/Property'):
        key = node.get('Name')
        if key not in PLAN_PROPERTIES:
            continue
        value = node.get('DefaultValue')
        out.fact('plan.' + key, value, evidence_class='planned', **xml_ref(node, 'DefaultValue'))
        mapped = {'CustomerName': 'identity.customer_name', 'OrderNumber': 'software_order.order_number',
                  'SiteID': 'software_order.site_number', 'TSSiteNumber': 'software_order.technical_support_site',
                  'SasVersion': 'sas.version', 'MaintLevel': 'sas.release'}.get(key)
        if mapped:
            out.fact(mapped, value, evidence_class='planned', **xml_ref(node, 'DefaultValue'))
    for node in group.xpath('./Members/Machine[@Id]'):
        props = defaultdict(list)
        for prop in node.xpath('./Properties/Property'):
            if prop.get('Name') in PLAN_PROPERTIES and prop.get('DefaultValue'):
                props[prop.get('Name')].append(prop.get('DefaultValue'))
        row = {'id': node.get('Id'), 'name': node.get('Name'), 'properties': dict(props),
               'purposes': props.get('Purpose', []), 'platform': props.get('Platform', [])}
        out.record('planned_machines', row, evidence_class='planned', **xml_ref(node))
        for deployed in node.xpath('./DeployedComponents/DeployedComponent'):
            if deployed.get('Id'):
                out.record('planned_deployments', {'machine_id': node.get('Id'),
                           'machine_name': node.get('Name'), 'id': deployed.get('Id'),
                           'name': deployed.get('Name'), 'class_identifier': deployed.get('ClassIdentifier')},
                           evidence_class='planned', **xml_ref(deployed))
    for node in group.xpath('./Members/SoftwareComponent[@Id]'):
        names = {'id': 'Id', 'name': 'Name', 'product_name': 'ProductName',
                 'product_id': 'ProductIdentifier', 'version': 'SoftwareVersion'}
        out.record('planned_components', {key: node.get(attr) for key, attr in names.items()},
                   field_sources={key: xml_ref(node, attr) for key, attr in names.items()},
                   evidence_class='planned', **xml_ref(node))


def _sas_date(value):
    try:
        return datetime.strptime(value.upper(), '%d%b%Y').date().isoformat()
    except ValueError:
        return value


def parse_license(raw, out):
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding
    row, refs = {}, {}
    selected = {
        'site_name': r"\bSITEINFO\s+NAME\s*=\s*'([^']*)'",
        'site_number': r'\bSITEINFO\b[^;]{0,8192}?\bSITE\s*=\s*(\d+)',
        'platform': r"\bOSNAME\s*=\s*'([^']*)'",
        'birthday': r"\bBIRTHDAY\s*=\s*'([0-9A-Za-z]+)'D",
        'expiry_date': r"\bEXPIRE\s*=\s*'([0-9A-Za-z]+)'D",
        'order_number': r'^[ \t]*Order\s*=\s*([A-Za-z0-9_-]+)\s*$',
        'sas_version': r'^[ \t]*Release\s*=\s*([0-9.A-Za-z_-]+)\s*$',
        'license_family': r'^[ \t]*License_prod[ \t]*=[ \t]*(SAS|LSF)[ \t\r]*$',
    }
    header = re.split(r'^[ \t]*\$_Filename[ \t]*=[ \t]*tletter\.txt[ \t\r]*$', text, maxsplit=1, flags=re.M | re.I)[0]
    for key, pattern in selected.items():
        match = re.search(pattern, header, re.M | re.I)
        if match:
            row[key] = _sas_date(match[1]) if key in {'birthday', 'expiry_date'} else match[1]
            refs[key] = {'line': text.count('\n', 0, match.start()) + 1, 'locator': 'license-field:' + key}
    products, stream, in_body = [], False, False
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.fullmatch(r'\s*\$_(Filename|Stream)\s*=\s*(.*?)\s*', line, re.I)
        if marker and marker[1].casefold() == 'filename':
            stream = marker[2].casefold() == 'tletter.txt'
            in_body = False
        elif marker:
            in_body = stream and marker[2].strip('- \t').upper() == 'BEGIN'
        elif in_body:
            match = re.fullmatch(r'(.+?)[ \t]+(\d{1,2}[A-Za-z]{3}\d{4})\s*', line)
            if match:
                name = ' '.join(match[1].split())
                expiry = _sas_date(match[2])
                if (not name or len(name) > 512 or safe_value(name) != name or expiry == match[2]
                        or expiry < '1900-01-01' or name.casefold() in {'unused olap slot', 'available for conditional setinit'}
                        or re.match(r'(?i)^(CPU|MODEL|SERIAL|PASSWORD|SETINIT|AUTHORIZATION|FEATURE|INCREMENT|ACTIVATION|INSTALLATION KEY)([\s=:]|$)', name)):
                    continue
                product = {'name': name, 'expiry_date': expiry,
                           'site_number': row.get('site_number'), 'platform': row.get('platform')}
                products.append(product)
                out.record('licensed_products', product, line=number, locator='tletter:line:' + str(number),
                           evidence_class='supplied_license')
    row['products'] = products
    row['applied_to_host'] = None
    row['interpretation'] = 'Supplied licence file, not proof of application, installation or support entitlement.'
    if not row.get('site_number'):
        raise ValueError('No recognized SID site identity')
    out.record('licenses', row, field_sources=refs, locator='selected-license-fields',
               evidence_class='supplied_license')
    if row.get('site_name'):
        out.fact('identity.customer_name', row['site_name'], evidence_class='supplied_license', **refs['site_name'])
    if row.get('order_number'):
        out.fact('software_order.order_number', row['order_number'], evidence_class='supplied_license', **refs['order_number'])
    out.source['licensed_product_summary_count'] = len(products)
    out.source['authorization_material_exported'] = False


def parse_tcp_log(raw, out):
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding
    for number, line in enumerate(text.splitlines(), 1):
        match = re.fullmatch(r'(Internal URI|External URI)\s+(https?)://([^:/\s]+):(\d+)(.*)', line.strip())
        if not match:
            continue
        name, protocol, host, port, service = match.groups()
        valid = not service or service.startswith('/')
        url = protocol + '://' + host + ':' + port + service
        out.record('endpoints', {'name': name, 'product': None, 'protocol': protocol,
                   'host': host, 'port': int(port), 'service': service, 'url': url,
                   'syntactically_valid': valid, 'operationally_tested': False},
                   host=None, line=number, locator='line:' + str(number),
                   evidence_class='metadata_query_output', status='confirmed' if valid else 'error')
        if not valid:
            out.event(kind='malformed_endpoint', line=number,
                      detail='Service path is not separated from the port; no silent correction.')
    for number, line in enumerate(text.splitlines(), 1):
        match = re.search(r'\bmetaserver\s*=\s*"([^"\s]+)"', line, re.I)
        if match:
            out.fact('sas.metadata_query_target', match[1], host=None,
                     line=number, locator='log-source:metaserver', evidence_class='metadata_query_output')


METADATA_ATTRIBUTES = {'Id', 'Name', 'PublicType', 'ProductName', 'SoftwareVersion', 'HostName',
                       'DNSName', 'OSName', 'MachineArchitecture', 'Port', 'RemoteAddress',
                       'ApplicationProtocol', 'CommunicationProtocol', 'Service', 'Libref',
                       'Engine', 'IsPreassigned', 'DirectoryName', 'IsRelative', 'SchemaName',
                       'MetadataCreated', 'MetadataUpdated', 'PropertyName', 'SQLType'}
METADATA_TYPES = {'Machine', 'ServerContext', 'LogicalServer', 'ServerComponent', 'SASClientConnection',
                  'TCPIPConnection', 'SASLibrary', 'Directory', 'DatabaseSchema', 'DatabaseCatalog',
                  'Property', 'IdentityGroup', 'RepositoryBase', 'ServiceType', 'Tree', 'SoftwareComponent'}


def parse_metadata(root, out):
    objects = root.find('Objects')
    if objects is None:
        raise ValueError('Metadata response has no Objects element')
    definitions = {}
    for node in objects.iter():
        if node.tag in METADATA_TYPES and node.get('Id') and len(node.attrib) > 1:
            values = {key: node.get(key) for key in METADATA_ATTRIBUTES if node.get(key) is not None}
            identity = (node.tag, node.get('Id'))
            if identity in definitions and definitions[identity] == values:
                continue
            definitions[identity] = values
            out.record('metadata_objects', {'type': node.tag, **values},
                       evidence_class='configured_metadata', **xml_ref(node))
            if node.tag == 'TCPIPConnection' and node.get('HostName'):
                row = {'name': node.get('Name'), 'product': None, 'host': node.get('HostName'),
                       'port': node.get('Port'), 'protocol': node.get('CommunicationProtocol'),
                       'service': node.get('Service'), 'object_id': node.get('Id'),
                       'operationally_tested': False}
                if row['protocol'] and row['port'] and row['service'] is not None:
                    row['url'] = f"{row['protocol']}://{row['host']}:{row['port']}{row['service']}"
                    row['syntactically_valid'] = not row['service'] or row['service'].startswith('/')
                out.record('endpoints', row, host=None, evidence_class='configured_metadata', **xml_ref(node))
            if node.tag == 'SASLibrary':
                directories = node.xpath('./UsingPackages/Directory[@DirectoryName]')
                out.record('libraries', {'name': node.get('Name'), 'libref': node.get('Libref'),
                           'engine': node.get('Engine'), 'path': directories[0].get('DirectoryName') if len(directories) == 1 else None,
                           'object_id': node.get('Id')}, evidence_class='configured_metadata', **xml_ref(node))
    parse_metadata_configuration(objects, out)
    from .product_repositories import parse_metadata_repositories
    parse_metadata_repositories(objects, out)
    from .log_locations import parse_metadata_logs
    parse_metadata_logs(objects, out)
    from .report_metadata import project
    project(objects, out)


def metadata_component_kind(public_type=None, class_identifier=None):
    """Recognize supported Metadata component classes, never display names."""
    kinds = {'0217e202-b560-11db-ad91-001083ff6836': 'metadata_server',
             'iom spawner': 'object_spawner',
             '620963ee-32bf-4128-bf5f-4b0df8ff90eb': 'pooled_workspace_server',
             '15931e31-667f-11d5-8804-00c04f35ac8c': 'stored_process_server',
             '440196d4-90f0-11d0-9f41-00a024bb830c': 'workspace_server',
             'e20e54b3-e5f4-47ed-b21d-03109bf9a4b8': 'batch_server',
             'sasinfrastructuredata': 'web_database'}
    public = {'Server.Metadata': 'metadata_server', 'Spawner.IOM': 'object_spawner',
              'WorkspaceServer': 'workspace_server', 'PooledWorkspaceServer': 'pooled_workspace_server',
              'StoredProcessServer': 'stored_process_server', 'Server.SASInfrastructureData': 'web_database',
              'Server.DataStepBatch': 'batch_server',
              'ConnectServer': 'connect_server', 'SASConnectServer': 'connect_server'}
    selected = {kind for kind in (public.get(public_type), kinds.get(str(class_identifier or '').lower())) if kind}
    return next(iter(selected)) if len(selected) == 1 else None


def parse_metadata_configuration(objects, out):
    """Selected component/host/path associations; never export arbitrary properties."""
    import shlex
    from pathlib import PurePosixPath
    definitions = defaultdict(list)
    for node in objects.iter():
        if node.tag in {'Machine','TCPIPConnection','ServerComponent'} and node.get('Id'):
            definitions[(node.tag,node.get('Id'))].append(node)
    for (tag, ident), nodes in definitions.items():
        if tag != 'ServerComponent':
            continue
        typed = [(n, metadata_component_kind(n.get('PublicType'), n.get('ClassIdentifier'))) for n in nodes]
        types = {kind for _,kind in typed if kind}
        if len(types) != 1:
            continue
        owner = next(n for n,kind in typed if kind)
        machine_refs = [m for n in nodes for m in n.findall('./AssociatedMachine/Machine')]
        machine_defs = [m for ref in machine_refs for m in definitions.get(('Machine',ref.get('Id')),[]) ]
        endpoints = {c.get('HostName') for n in nodes for ref in n.findall('./SourceConnections/TCPIPConnection')
                     for c in definitions.get(('TCPIPConnection',ref.get('Id')),[]) if c.get('HostName')}
        host_refs = [(m,attr) for m in machine_defs for attr in ['DNSName','HostName'] if m.get(attr)]
        basis = 'AssociatedMachine explicit DNSName/HostName'
        if not host_refs:
            # Names alone are display labels. Corroborate them with this
            # component's connection host before recording the association.
            host_refs = [(m,'Name') for m in machine_defs if m.get('Name') in endpoints]
            basis = 'AssociatedMachine Name corroborated by the same component SourceConnection HostName; recorded Metadata association, not observed locality'
        names = {m.get(attr) for m,attr in host_refs}
        target = next(iter(names)) if len(names)==1 else None
        roots = []; refs = {}
        if target:
            m,attr = next((m,a) for m,a in host_refs if m.get(a)==target)
            refs['registered_host'] = xml_ref(m,attr)
        for n in nodes:
            for prop in n.findall('./Properties/Property'):
                if prop.get('PropertyName') not in {'Command','CmdLine'}:
                    continue
                try: words=shlex.split(prop.get('DefaultValue') or '')
                except ValueError: continue
                if words and words[0].startswith('/') and words[0].endswith('.sh') and safe_value(words[0]) and '$' not in words[0]:
                    roots.append((str(PurePosixPath(words[0]).parent),prop))
        directories={value for value,_ in roots}; directory=next(iter(directories)) if len(directories)==1 else None
        if directory:
            refs['configuration_root']=xml_ref(next(p for value,p in roots if value==directory),'DefaultValue')
        out.record('metadata_configuration_components',
                   {'component_id':ident,'component_name':owner.get('Name'),'kind':next(iter(types)),
                    'registered_host':target,'configuration_root':directory,'host_association_basis':basis,
                    'configuration_root_basis':'Parent of the recorded absolute SAS launch script; file existence not tested',
                    'operationally_tested':False}, host=target, evidence_class='configured_metadata',
                   field_sources=refs, **xml_ref(owner))


def sas_query_timestamp(value):
    """Preserve an explicit SAS CSV time without assigning an absent timezone."""
    if not isinstance(value, str) or not re.fullmatch(
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?', value):
        return None
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return value


def parse_sas_csv(raw, out, filename):
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding
    reader = csv.DictReader(io.StringIO(text))
    allowed = {'timestamp', 'host', 'source', 'key', 'value', 'status', 'libref', 'engine', 'path',
               'query_type', 'uri', 'attribute', 'return_code', 'association', 'target_uri',
               'phase', 'probe', 'detail'}
    if not reader.fieldnames or not set(reader.fieldnames).issubset(allowed):
        raise ValueError('Unexpected SAS collector CSV columns')
    rows = []
    for number, row in enumerate(reader, 2):
        if number > 30002:
            out.event(kind='row_limit', detail='SAS CSV limited to 30000 data rows.')
            break
        rows.append((number, row))
    hosts = {row.get('host') for _, row in rows if row.get('host')}
    if len(hosts) == 1:
        out.set_host(next(iter(hosts)), None, 'recorded_sas_session_csv')
    elif len(hosts) > 1:
        out.event(kind='multiple_session_hosts_in_csv', detail='Rows retain their host; no single source-host assertion was made.')
    for number, row in rows:
        if any(SECRET_KEY.search(str(row.get(key, ''))) for key in ('key', 'attribute')):
            out.event(kind='sensitive_field_omitted', line=number)
            continue
        clean = {k: safe_value(v) for k, v in row.items() if k in allowed}
        host = clean.get('host') or None
        recorded_at = sas_query_timestamp(clean.get('timestamp'))
        category = 'runtime_rows' if filename.startswith('runtime-') else 'metadata_rows'
        out.record(category, clean, host=host, line=number, locator='csv-row:' + str(number),
                   evidence_class='sas_runtime' if category == 'runtime_rows' else 'metadata_query_output',
                   recorded_at=recorded_at)
        if filename in {'runtime-context.csv', 'runtime-options.csv'}:
            key, value = clean.get('key'), clean.get('value')
            if not key or clean.get('status') not in {'ok', 'information'}:
                continue
            if key in {'SYSVLONG4', 'SYSVER'}:
                normalized = 'sas.release' if key == 'SYSVLONG4' else 'sas.version'
            else:
                normalized = 'configuration.' + key
            out.fact(normalized, value, host=host, line=number, locator='csv-row:' + str(number),
                     evidence_class='sas_runtime', recorded_at=recorded_at)
        elif filename == 'runtime-libraries.csv':
            out.record('libraries', {'name': None, 'libref': clean.get('libref'),
                       'engine': clean.get('engine'), 'path': clean.get('path')},
                       host=host, line=number, locator='csv-row:' + str(number), evidence_class='sas_runtime',
                       recorded_at=recorded_at)


def parse_sas_query_log(raw, out, filename):
    """Interpret only the selected labels of our two SAS reporting procedures."""
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding
    host = (out.source.get('session_host_binding') or {}).get('host')
    has_error = bool(re.search(r'^\s*ERROR\b', text, re.M))
    if has_error:
        out.event(kind='sas_query_error_present', detail='Selected values are partial; review the original log locally.')
    state = 'inferred' if has_error else 'confirmed'
    if filename == 'setinit.log':
        aliases = {'site name': 'site_name', 'site number': 'site_number', 'expiration': 'expiry_date',
                   'expiration date': 'expiry_date', 'operating system': 'platform', 'current version': 'current_version'}
        seen = defaultdict(list)
        for number, line in enumerate(text.splitlines(), 1):
            match = re.match(r'^\s*(Site name|Site number|Expiration(?: date)?|Operating System|Current version)\s*:\s*(.*?)\s*$', line, re.I)
            if not match:
                continue
            key = aliases[match[1].lower()]
            value = safe_value(match[2].rstrip('.; ').strip('"\''))
            if not value:
                continue
            if key == 'site_number' and not value.isdigit():
                continue
            if key == 'expiry_date':
                if not re.fullmatch(r'\d{1,2}[A-Za-z]{3}\d{4}|\d{4}-\d{2}-\d{2}', value):
                    continue
                value = _sas_date(value)
            seen[key].append((number, value))
        values, refs = {}, {}
        for key, observations in seen.items():
            if len({value for _, value in observations}) > 1:
                state = 'inferred'
                out.event(kind='conflicting_sas_log_labels', field=key, lines=[n for n, _ in observations])
                continue
            values[key] = observations[0][1]
            refs[key] = {'line': observations[0][0], 'locator': 'SETINIT-label:' + key}
        if values:
            values.update({'products': [], 'applied_to_host': None, 'reported_session_host': host,
                           'interpretation': 'Selected SETINIT query labels, not a supplied authorization stream or hardware inventory.'})
            out.record('licenses', values, host=host, field_sources=refs, locator='selected-SETINIT-labels',
                       evidence_class='sas_runtime', status=state)
        else:
            out.event(kind='unsupported_sas_log_labels', detail='No recognized SETINIT labels; no raw log exported.')
        return
    product, observations, lines = None, defaultdict(list), []
    def emit():
        if not product:
            return
        row = {'name': product, 'custom_version': None, 'image_version': None}
        refs, status = {}, state
        for key, values in observations.items():
            if len({value for _, value in values}) > 1:
                status = 'inferred'
                out.event(kind='conflicting_sas_log_labels', field=key, lines=[n for n, _ in values])
                continue
            row[key] = values[0][1]
            refs[key] = {'line': values[0][0], 'locator': 'PRODUCT_STATUS-label:' + key}
        if row['custom_version'] or row['image_version']:
            row['version'] = '; '.join(label + ': ' + row[key] for key, label in
                                       [('custom_version', 'Custom'), ('image_version', 'Image')] if row[key])
            out.record('products', row, host=host, locator='PRODUCT_STATUS-block', line=lines[0],
                       field_sources=refs, evidence_class='sas_runtime', status=status)
    for number, line in enumerate(text.splitlines(), 1):
        heading = re.match(r'^\s*For\s+(.+?)\s*\.{1,3}\s*$', line)
        if heading:
            emit()
            product = safe_value(heading[1])
            observations, lines = defaultdict(list), [number]
            continue
        version = re.match(r'^\s*(Custom|Image) version information\s*:\s*(.*?)\s*$', line, re.I)
        if version and product:
            value = safe_value(version[2].rstrip('.; '))
            if value:
                observations[version[1].lower() + '_version'].append((number, value))
    emit()


def parse_linux_capture(raw, out, filename):
    """Parse supplied lscpu/df captures; host attribution must be supplied separately."""
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding
    if filename in {'cpu.txt', 'lscpu.txt'}:
        fields = {}
        for line, content in enumerate(text.splitlines(), 1):
            if ':' in content:
                key, value = content.split(':', 1)
                fields[key.strip()] = (value.strip(), line)
        for field, key in [('Model name', 'system.cpu.model'), ('Hypervisor vendor', 'system.hypervisor'),
                           ('Virtualization type', 'system.virtualization_type')]:
            if field in fields:
                value, line = fields[field]
                out.fact(key, value, locator='lscpu '+field, line=line, evidence_class='supplied_linux_capture')
        sockets, cores = fields.get('Socket(s)', ('', 0)), fields.get('Core(s) per socket', ('', 0))
        if sockets[0].isdigit() and cores[0].isdigit() and int(sockets[0])*int(cores[0]) > 0:
            out.fact('system.cpu.cores', int(sockets[0])*int(cores[0]),
                     locator='lscpu Socket(s) * Core(s) per socket; OS-visible cores', line=cores[1],
                     evidence_class='supplied_linux_capture')
        return
    lines = text.splitlines()
    if not lines or lines[0].split() != ['Filesystem', 'Size', 'Used', 'Avail', 'Use%', 'Mounted', 'on']:
        out.event('unsupported_disk_capture', detail='Expected df -h header; no mount is inferred.')
        return
    rows = []
    rejected = []
    for line, content in enumerate(lines[1:], 2):
        if not content.strip():
            continue
        columns = content.split(None, 5)
        if (len(columns) != 6 or not columns[5].startswith('/')
                or not re.fullmatch(r'\d+%', columns[4])
                or any(not re.fullmatch(r'\d+(?:\.\d+)?[KMGTPEZY]?', v) for v in columns[1:4])):
            rejected.append(line)
            continue
        rows.append(dict(zip(('source', 'size_display', 'used_display', 'available_display',
                              'capacity_percent', 'mount_point'), columns), line=line))
    out.fact('system.filesystems.complete', rows, locator='df -h: all rows and all six columns', line=1,
             evidence_class='supplied_linux_capture', status='partial' if rejected else 'confirmed' if rows else 'not_found')
    if rejected:
        out.event('disk_capture_rows_unparsed', lines=rejected)


def parse_configuration_references(raw, out, filename):
    """Read a narrow configuration subset; never execute or source supplied code."""
    import shlex
    from pathlib import PurePosixPath
    text, encoding = decode_text(raw)
    out.source['encoding'] = encoding

    def path(value):
        return (isinstance(value, str) and value.startswith('/') and safe_value(value) == value
                and not re.search(r'[$`\x00\r\n;|<>]', value)
                and '..' not in PurePosixPath(value).parts)

    def reference(value, line, locator, directory=False):
        if path(value):
            out.record('configuration_file_references', {'path': value, 'directory': directory,
                       'existence_verified': False}, line=line, locator=locator,
                       evidence_class='recorded_configuration')

    if filename.lower().endswith('.cfg'):
        # Keep coordinates when removing block comments.
        text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)
        if '/*' in text:
            out.event(kind='unclosed_configuration_comment', detail='Configuration references not interpreted.')
            return
        for line, raw_line in enumerate(text.splitlines(), 1):
            try:
                words = shlex.split(raw_line, comments=True)
            except ValueError:
                continue
            if len(words) != 2:
                continue
            option, value = words
            if option.lower() in {'-config', '-autoexec', '-logconfigloc'}:
                reference(value, line, 'SAS option:' + option)
            if option.lower() != '-objectserverparms':
                continue
            try:
                fields = [token.split('=', 1) for token in shlex.split(value) if '=' in token]
            except ValueError:
                continue
            selected = defaultdict(set)
            for key, val in fields:
                if key.lower() in {'classfactory', 'trustsaspeer', 'hostknownby'}:
                    selected[key.lower()].add(val)
            if any(len(v) != 1 for v in selected.values()):
                continue
            values = {k: next(iter(v)) for k, v in selected.items()}
            if values.get('classfactory', '').lower() != '0217e202-b560-11db-ad91-001083ff6836':
                continue
            peer = values.get('trustsaspeer'); alias = values.get('hostknownby')
            if not path(peer) or PurePosixPath(peer).name != 'trustedPeers.xml':
                continue
            if not alias or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', alias):
                continue
            root = str(PurePosixPath(peer).parent)
            level = str(PurePosixPath(root).parent.parent) if root.endswith('/SASMeta/MetadataServer') else None
            out.record('local_metadata_configuration', {'host_known_by': alias,
                       'metadata_root': root, 'level_root': level, 'dns_verified': False},
                       line=line, locator='SAS option:-objectserverparms;classfactory+hostknownby+trustsaspeer',
                       evidence_class='recorded_configuration')
            reference(peer, line, 'SAS option:-objectserverparms/trustsaspeer')
        return

    # Restrict static Shell interpretation to selected assignments. Reject
    # substitutions, statements, multiline syntax and here-documents entirely.
    if '<<' in text:
        return
    values = defaultdict(list)
    for line, raw_line in enumerate(text.splitlines(), 1):
        match = re.fullmatch(r'\s*(?:export\s+)?(CATALINA_BASE|CLASSPATH)=(.*)', raw_line)
        if not match or re.search(r'[`;|<>]|\$\(', match[2]):
            continue
        try:
            words = shlex.split(match[2], comments=True)
        except ValueError:
            continue
        if len(words) == 1:
            if match[1] == 'CLASSPATH' and '$' in words[0] and (
                    match[2].lstrip().startswith("'") or '\\$' in match[2]):
                continue  # Shell would retain the variable text literally.
            values[match[1]].append((words[0], line))
    bases = {value for value, _ in values['CATALINA_BASE'] if path(value)}
    if len(bases) != 1 or len({value for value, _ in values['CATALINA_BASE']}) != 1:
        return
    base = next(iter(bases)); base_line = values['CATALINA_BASE'][0][1]
    out.record('configuration', {'key': 'CATALINA_BASE', 'value': base, 'product': None},
               line=base_line, locator='Shell assignment:CATALINA_BASE',
               evidence_class='literal_source_not_executed')
    # Application logs can live outside CATALINA_BASE. Read just the literal
    # JVM property, retaining this same file's base as the instance association.
    for line, raw_line in enumerate(text.splitlines(), 1):
        match = re.fullmatch(r'\s*(?:export\s+)?(JAVA_OPTS|JAVA_OPTIONS|JVM_OPTS|JVM_OPTIONS|CATALINA_OPTS|SAS_JAVA_OPTIONS|JAVA_TOOL_OPTIONS|_JAVA_OPTIONS)=(.*)', raw_line)
        if not match or re.search(r'`|\$\(', match[2]):
            continue
        try:
            assignment = shlex.split(match[2], comments=True)
            if len(assignment) != 1:
                continue
            options = shlex.split(assignment[0])
        except ValueError:
            continue
        for option in options:
            key = 'config.lev.web.appserver.logs.dir'
            if not option.startswith('-D' + key + '='):
                continue
            value = option.split('=', 1)[1]
            if path(value) and not re.search(r'[@&\x00-\x1f]', value):
                out.record('configuration', {'key': key, 'value': value, 'product': None},
                           line=line, locator='Shell assignment:' + match[1] + ';selected JVM option:-D' + key,
                           evidence_class='literal_source_not_executed')
            else:
                out.event('unresolved_web_application_log_path', line=line)
    for value, line in values['CLASSPATH']:
        # Substitute only an exact known token; no environment expansion.
        if any(token in {'$CATALINA_BASE/conf', '${CATALINA_BASE}/conf', base + '/conf'}
               for token in value.split(':')):
            reference(base + '/conf', line, 'Shell assignment:CLASSPATH; exact CATALINA_BASE/conf token; base at line ' + str(base_line), True)


def parse_source(raw, out, filename):
    """Select a recognized parser without executing source content."""
    lower = filename.lower()
    if lower.endswith('.cfg') or re.fullmatch(r'setenv(?:[0-9_]+)?\.sh', lower):
        out.source['parser'] = 'static_configuration_references'
        return parse_configuration_references(raw, out, filename)
    if lower in {'cpu.txt', 'lscpu.txt', 'disk.txt', 'df.txt'}:
        out.source['parser'] = 'supplied_linux_capture'
        return parse_linux_capture(raw, out, lower)
    if lower.endswith(('.msg', '.eml')):
        from .order_email import parse_order_email
        out.source['parser'] = 'sas_order_email'
        return parse_order_email(raw, out, filename)
    if lower in {'soi.html', 'ordersummary.html', 'order.xml', 'order_ext.xml'}:
        from .commercial_sites import media_fields
        for key, field, line in media_fields(out.source['path'], raw):
            out.fact(key, field, host=None, line=line,
                     locator='Technical site ' + field['field'] if isinstance(field, dict) else key, evidence_class='software_order')
        if lower.endswith('.html'):
            out.source['parser'] = 'commercial_site_table'
            return
    if lower.endswith('.response'):
        out.source['parser'] = 'sdw_properties'
        return parse_response(raw, out)
    if lower.endswith('.xml'):
        root = xml_tree(raw)
        if root.tag == 'ConfigStatus' and out.source.get('path', '').endswith('/ConfigData/status.xml'):
            out.source['parser'] = 'sas_config_status'
            for order, ref in configured_orders(root):
                out.fact('inventory.configured_order', order, evidence_class='file_configuration', **ref)
            return
        if root.tag == 'Registry':
            out.source['parser'] = 'deployment_registry_xml'
            return parse_registry(root, out)
        if root.tag == 'Metadata':
            out.source['parser'] = 'sas_plan_xml'
            return parse_plan(root, out)
        if root.tag in {'order', 'order_ext'}:
            out.source['parser'] = 'depot_order_selected_attributes'
            return parse_order(root, out)
        if root.tag == 'GetMetadataObjects':
            out.source['parser'] = 'sas_metadata_xml'
            return parse_metadata(root, out)
        out.event(kind='unsupported_xml_root', detail='XML root has no supported SAS evidence parser.')
    elif lower == 'deploymentregistry.txt' or raw[:100].startswith(b'SAS Installed Software And Components'):
        out.source['parser'] = 'deployment_registry_text'
        return parse_registry_text(raw, out)
    elif lower.endswith('.txt') and re.search(br'\bSITEINFO\s+NAME\s*=', raw[:16384], re.I):
        out.source['parser'] = 'sas_license_selected_fields'
        return parse_license(raw, out)
    elif lower.endswith('.log') and re.search(br'(?m)^(Internal URI|External URI)\s+https?://', raw):
        out.source['parser'] = 'metadata_endpoint_log'
        return parse_tcp_log(raw, out)
    elif lower in {'setinit.log', 'product-status.log'}:
        out.source['parser'] = 'sas_reporting_procedure_log'
        return parse_sas_query_log(raw, out, lower)
    elif lower.startswith(('runtime-', 'metadata-')) and lower.endswith('.csv'):
        out.source['parser'] = 'sas_collector_csv'
        return parse_sas_csv(raw, out, lower)
    else:
        out.source['parser'] = 'inventory_only'
        out.event(kind='not_interpreted', detail='No supported parser; executable and raw secret-bearing content is never exported.')

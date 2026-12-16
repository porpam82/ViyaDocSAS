"""Configured product identities; neither a login test nor a Person inventory."""
import re

from .account_rules import LABELS, ALIASES, PERSON, PERSON_USAGE, generic_suffix
from .engagement import missing


# Deployment Wizard component snapshots contain many unrelated defaults.
# Bind a login property to its owning component, never to a username pattern.
WIZARD_USAGE = {
    **LABELS,
    ('dmdsvrc', 'dmdsvrc.admin.userid'): 'SAS Data Management Data Server Administrator',
    ('dmmondsvrc', 'dmmondsvrc.admin.userid'): 'SAS Monitor and Dashboard Data Server Administrator',
    ('dmrmdtdsvrc', 'dmrmdtdsvrc.webinfdsvrc.admin.userid'): 'SAS Data Remediation Data Server Administrator',
    ('dmrmdtmid', 'dmrmdtmid.webinfdsvrc.admin.userid'): 'SAS Data Remediation Data Server Administrator',
    ('jobmntrdsvrc', 'jobmntrdsvrc.webinfdsvrc.admin.userid'): 'Job Monitor Data Server Administrator',
    ('grdcsasgsub', 'client.grdcsasgsub.metadata.user'): 'SAS Grid Manager Client Utility Metadata User',
    ('dcmcommid', 'dbms.dcmcommid.userid'): 'SAS Decision Manager Common Database User',
    ('mmapi', 'dbms.mmapi.userid'): 'SAS Model Manager Database User',
    ('dmrdmmid', 'dmrdmmid.database.access.userid'): 'SAS Reference Data Manager Database Read-Only User',
    ('dmrdmmid', 'dmrdmmid.database.admin.userid'): 'SAS Reference Data Manager Database Administrator User',
    ('dmrdmmid', 'dmrdmmid.mondash.database.access.userid'): 'SAS Monitor and Dashboard Viewer Database Read-Only User',
    ('dmrdmmid', 'dmrdmmid.mondash.database.admin.userid'): 'SAS Monitor and Dashboard Viewer Database Administrator User',
    ('dmrmdtmid', 'dmrmdtmid.dbuser.userid'): 'SAS Data Remediation Database User',
    ('dmrmdtmid', 'dmrmdtmid.user.userid'): 'SAS Data Remediation Services User',
    ('jobmntrsvc', 'jobmntrsvc.dbuser.userid'): 'Job Monitor Database User',
    ('citationweb', 'wrs.lsf.login.userid'): 'SAS Web Report Studio LSF Login',
}


def wizard_accounts(component, entries):
    by_usage = {}
    for entry in entries:
        usage = WIZARD_USAGE.get((component, entry['key']))
        if usage:
            by_usage.setdefault(usage, []).append(entry)
    for usage, items in by_usage.items():
        user = items[0]['value']
        if (not user or not re.fullmatch(r'(?:[\w.-]+\\)?[\w.-]+(?:@[\w.-]+)?', user)
                or user.casefold() in {'null', 'undefined', 'none', 'redacted', 'withheld'}
                or any(item['value'] != user for item in items)):
            continue
        for item in items:
            yield 'inventory.wizard_account', dict(usage=usage, user_id=user), item['line'], item['key']


def cluster_admins(content):
    """Only direct, unambiguous ClusterAdmins assignments in current LSF config."""
    active = False
    rows = []
    for line, raw in enumerate(content.decode('utf-8', 'replace').splitlines(), 1):
        text = raw.split('#', 1)[0].strip()
        if re.match(r'^#(?:if|elif|else|endif|include)\b', raw.strip(), re.I):
            return
        if not text:
            continue
        if re.fullmatch(r'Begin\s+ClusterAdmins', text, re.I):
            if active or rows:
                return
            active = True
        elif active and re.fullmatch(r'End\s+ClusterAdmins', text, re.I):
            active = False
        elif active:
            match = re.fullmatch(r'Administrators\s*=\s*(.+)', text, re.I)
            if not match:
                return
            if not re.fullmatch(r'[\w.@,\\ -]+', match[1]):
                return
            rows.append((match[1], line))
    if not active and len(rows) == 1:
        yield rows[0]


def grid_accounts(model, catalog):
    """Configured identities only. No account lookup or group membership inference."""
    from .component_scope import retained_configuration
    from .remaining_data import rec
    groups = {}
    for fact in model.r.facts_by_key({'configuration.JS_ADMINS', 'configuration.LSF_CLUSTER_ADMINS'}):
        source = fact.get('source') or {}
        path = source.get('path', '')
        original = catalog.get(source.get('source_id'), {})
        host = fact.get('scope', {}).get('host')
        if (fact.get('status') != 'confirmed' or fact.get('evidence_class') != 'file_configuration'
                or not host or not model.r.same_host(original.get('collection_host'), host)
                or source.get('hash_basis') != 'source_content' or not source.get('line')
                or not source.get('sha256') or original.get('sha256') != source['sha256']
                or original.get('path') != path or retained_configuration(path)):
            continue
        if fact['key'] == 'configuration.JS_ADMINS' and path.endswith('/js.conf'):
            label = 'Process Manager Administrator'
        elif fact['key'] == 'configuration.LSF_CLUSTER_ADMINS' and re.search(r'/lsf\.cluster\.[\w.-]+$', path):
            label = 'LSF Cluster Administrator'
        else:
            continue
        groups.setdefault((host, path, label), []).append(fact)
    for (_, _, label), facts in groups.items():
        values = {row['value'] for row in facts if isinstance(row.get('value'), str)}
        if len(values) != 1:
            continue
        users = re.split(r'[,\s]+', values.pop().strip())
        if all(re.fullmatch(r'(?:[\w.-]+\\)?[\w.-]+(?:@[\w.-]+)?', user)
               and user.casefold() not in {'none','null','undefined','redacted','withheld','all','default'}
               for user in users):
            for user in users:
                yield {'usage': rec(label, facts), 'user': rec(user, facts)}


def identities(model):
    from .remaining_data import rec, unique
    rows=[]
    for (oid,key),observations in model.m.properties.items():
        cls=(model.m.attr(oid,'ClassIdentifier').get('value') or '').casefold()
        person=PERSON.fullmatch(key)
        label=PERSON_USAGE.get(person[1]) if person else LABELS.get((cls,key))
        generic=generic_suffix(key,cls)
        alias=ALIASES.get((cls,key))
        if not person and not label and not generic and not alias:continue
        value=model.m.prop(oid,key)
        if not value.get('value'):
            model.issues.append({'section':'identities','object_id':oid,'property':key,
                                 'reason':'Configured account value is missing or conflicting.'})
            rows.append({'usage':rec(label,observations) if label else missing('Account purpose requires review.'),'user':value})
            continue
        if alias:
            full=model.m.prop(oid,alias)
            if full.get('value') and (full['value']==value['value'] or full['value'].startswith(value['value']+'@')):
                # Short forms remain source evidence on the canonical account.
                continue
            label=LABELS.get((cls,alias),'SAS Account')+' (short name)'
        usage=rec(label,observations,'Account purpose identified by this component-specific configuration property.') if label else None
        if not usage and generic:
            product=model.product(oid)
            if product.get('value'):usage=rec(product['value']+' '+generic,[product,*observations],
                'Technical account property belongs to this configured component class.')
        if not usage:usage=missing('Purpose of this configured account requires confirmation.')
        for (alias_cls,alias_key),full_key in ALIASES.items():
            if cls!=alias_cls or key!=full_key:continue
            short=model.m.prop(oid,alias_key)
            if short.get('value') and (value['value']==short['value'] or value['value'].startswith(short['value']+'@')):
                value.setdefault('account_aliases',[]).append({'value':short['value'],'sources':short['sources']})
        rows.append({'usage':usage,'user':value})
    for row in model.r.inventory.get('identities',[]):
        rows.append({'usage':rec(row.get('usage'),row),'user':rec(row.get('user_id'),row)})
    # The installer can be absent from the queried Metadata identities.
    from .installation_distribution import DistributionData
    distribution=DistributionData(model.r)
    installers = {row['user'].get('value') for row in rows if row['usage'].get('value') == PERSON_USAGE['installer']}
    for machine in model.r.hosts:
        host=machine.get('hostname') or machine.get('fqdn')
        if not host:continue
        installer=distribution.pick('sas.installer_account',host,{'installation_registry'})
        if not installer.get('value'):continue
        if installer['value'] in installers:
            continue
        rows.append({'usage':rec(PERSON_USAGE['installer'],installer),'user':installer})

    rows = unique(rows)
    existing = {(row['usage']['value'], row['user']['value']): row for row in rows}
    catalog = {s['id']: s for s in model.r.bundle.get('sources', [])}
    for fact in model.r.facts_by_key({'inventory.wizard_account'}):
        account = fact.get('value')
        ref = fact.get('source') or {}
        source = catalog.get(ref.get('source_id'), {})
        component = re.search(r'/Utilities/([^/]+)\.configuration\.properties$', ref.get('path', ''))
        if (fact.get('status') != 'confirmed' or fact.get('evidence_class') != 'file_configuration'
                or not component or not isinstance(account, dict) or not account.get('user_id')
                or WIZARD_USAGE.get((component[1], ref.get('locator'))) != account.get('usage')
                or not account.get('usage') or not ref.get('line') or not ref.get('sha256')
                or source.get('sha256') != ref['sha256'] or source.get('path') != ref['path']
                or ref.get('hash_basis') != 'source_content'
                or not model.r.same_host(source.get('collection_host'), fact.get('scope', {}).get('host'))):
            continue
        prior = existing.get((account['usage'], account['user_id']))
        if prior:
            # Keep original scoped answer keys stable for unchanged assignments.
            for record in prior.values():
                record.setdefault('corroborating_sources', []).append(ref)
            continue
        rows.append({'usage': rec(account['usage'], fact), 'user': rec(account['user_id'], fact)})
    rows.extend(grid_accounts(model, catalog))
    # Repeated use with the same purpose merges, retaining all source records.
    # A shared username with different product purposes keeps separate rows.
    return unique(rows)

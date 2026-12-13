"""Configured product identities; neither a login test nor a Person inventory."""
from .account_rules import LABELS, ALIASES, PERSON, PERSON_USAGE, generic_suffix
from .engagement import missing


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
    for machine in model.r.hosts:
        host=machine.get('hostname') or machine.get('fqdn')
        if not host:continue
        installer=distribution.pick('sas.installer_account',host,{'installation_registry'})
        if not installer.get('value'):continue
        matches=[row for row in rows if row['user'].get('value')==installer['value']
                 and row['usage'].get('value')==PERSON_USAGE['installer']]
        if matches:continue
        usage=PERSON_USAGE['installer']
        if len(model.r.hosts)>1:
            usage+=' ('+(distribution.hostname(host).get('value') or host)+')'
        rows.append({'usage':rec(usage,installer),'user':installer})
    # Repeated use with the same purpose merges, retaining all source records.
    # A shared username with different product purposes keeps separate rows.
    return unique(rows)

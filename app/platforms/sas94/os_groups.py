"""Section 6.2: OS groups of the selected SAS Unix accounts, not Metadata groups."""
from collections import defaultdict

DEFAULT_ACCOUNTS = ('sas', 'sasdemo', 'sassrv')


def groups(model):
    from .remaining_data import rec
    from .engagement import missing
    facts=[f for f in model.r.facts if f.get('status') in model.scope.accepted]
    hosts={f.get('scope',{}).get('host') for f in facts
           if f.get('key') in {'system.accounts','system.groups','system.account_groups'} or f.get('key','').startswith('system.account_groups.')}-{None}
    result=model.declared_rows('report.group_purposes',['name','purpose'])
    from .installation_distribution import DistributionData
    distribution=DistributionData(model.r)
    owners={}
    for observed in sorted(hosts):
        matches={h['hostname'] for h in model.r.hosts if h.get('hostname')
                 and model.r.same_host(observed,h['hostname'])}
        owner=next(iter(matches)) if len(matches)==1 else observed
        owners[owner]=distribution.hostname(owner).get('value') or owner
    for host,display in owners.items():
        local=[f for f in facts if model.r.same_host(f.get('scope',{}).get('host'),host)]
        selected=[f for f in local if f.get('key')=='report.os_accounts' and isinstance(f.get('value'),str)]
        targets=set(DEFAULT_ACCOUNTS)
        if selected:
            values={f['value'] for f in selected}
            if len(values)!=1:
                model.issues.append({'section':'groups','host':host,'reason':'Conflicting OS account selection; no group rows inferred.'})
                continue
            targets={x.strip() for x in next(iter(values)).split(',') if x.strip()}
        names=defaultdict(list);accounts=defaultdict(list);memberships=defaultdict(list)
        for fact in local:
            value=fact.get('value');key=fact.get('key')
            if key=='system.groups' and isinstance(value,list):
                for row in value:
                    if row.get('gid') is not None:names[str(row['gid'])].append((row,fact))
            if key=='system.accounts' and isinstance(value,list):
                for row in value:
                    if row.get('name') in targets:accounts[row['name']].append((row,fact))
            if (key=='system.account_groups' or key.startswith('system.account_groups.')) and isinstance(value,dict) and value.get('account') in targets:
                memberships[value['account']].append((value,fact))
        uses=defaultdict(lambda:{'primary':set(),'supplementary':set(),'sources':[]})
        for account in sorted(targets):
            primary={str(row['gid']) for row,f in accounts[account] if row.get('gid') is not None}
            primary.update(str(row['primary_gid']) for row,f in memberships[account] if row.get('primary_gid') is not None)
            if len(primary)>1:
                model.issues.append({'section':'groups','host':host,'account':account,'reason':'Conflicting primary GIDs; account membership unresolved.'})
                continue
            if primary:
                gid=next(iter(primary));uses[gid]['primary'].add(account)
                uses[gid]['sources'].extend(f for row,f in [*accounts[account],*memberships[account]])
            else:gid=None
            for row,f in memberships[account]:
                for group_id in row.get('group_ids',[]):
                    if str(group_id)==gid:continue
                    uses[str(group_id)]['supplementary'].add(account);uses[str(group_id)]['sources'].append(f)
            # Legacy group entries explicitly list supplementary members, but
            # are not a complete NSS/initgroups enumeration.
            for group_id,entries in names.items():
                for row,f in entries:
                    if account in (row.get('members_recorded') or '').split(',') and group_id!=gid:
                        uses[group_id]['supplementary'].add(account);uses[group_id]['sources'].append(f)
            if not memberships[account] or not all(row.get('groups_complete') is True for row,f in memberships[account]):
                model.issues.append({'section':'groups','host':host,'account':account,'reason':'Complete OS group membership was not collected; run id for this account.'})
        for gid,usage in sorted(uses.items(),key=lambda item:(next((r.get('name','') for r,f in names[item[0]]),''),item[0])):
            entries=names[gid]
            name=model.m.record([f for r,f in entries],[r.get('name') for r,f in entries],
                'Linux group name resolved from NSS for GID '+gid+' on '+host)
            if not name.get('value'):name['reason']='OS group name for GID '+gid+' on '+host+' requires getent group resolution.'
            name.update(os_gid=gid,os_host=display)
            purpose=[]
            if usage['primary']:purpose.append('Primary group for '+', '.join(sorted(usage['primary'])))
            if usage['supplementary']:purpose.append('Supplementary group for '+', '.join(sorted(usage['supplementary'])))
            if len(owners)>1:purpose.append('Host: '+display)
            result.append({'name':name,'purpose':rec('\n'.join(purpose),usage['sources'],
                'Observed OS account-to-group association; not authorization rights or proof of creation during the engagement.')})
    if not hosts and not result:
        model.issues.append({'section':'groups','reason':'No host-scoped OS account/group evidence for sas, sasdemo or sassrv. Metadata groups cannot populate section 6.2.'})
    return result

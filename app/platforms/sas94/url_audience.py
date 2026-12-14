"""Presentation-only URL selection; retain the complete collected inventory."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

RULES=Path(__file__).with_name('assets')/'url-audience.json'


def select_web_interfaces(rows):
    rules=json.loads(RULES.read_text())
    rule_source={'path':str(RULES.resolve()),'sha256':hashlib.sha256(RULES.read_bytes()).hexdigest()}
    selected=[];audit=[]
    # Only the catalogue's entry aliases of a proven internal/external pair.
    pairs = {}
    for item in rows:
        endpoint = item['url']
        if endpoint.get('external_connections'):
            try:
                parsed = urlsplit(endpoint.get('value') or '')
            except ValueError:
                continue
            if (not parsed.hostname or parsed.query or parsed.fragment or endpoint.get('ambiguous_owner')
                    or endpoint.get('management_console')):
                continue
            key = (item['product'].get('value'), parsed.scheme, parsed.netloc.lower(), parsed.path.strip('/'))
            pairs.setdefault(key,set()).update(endpoint['external_connections'])
    for original in rows:
        row=deepcopy(original)
        value=row['url'].get('value') or ''
        try:path=urlsplit(value).path.strip('/')
        except ValueError:path=''
        context,_,tail=path.partition('/')
        product=row['product'].get('value')
        label=rules['interactive'].get(context)
        reason='Custom or insufficiently classified endpoint; retain for review.'
        category='unclassified'
        if tail in rules['interactive_paths'].get(context,[]) and product == label:
            parsed=urlsplit(value)
            alternatives=pairs.get((product,parsed.scheme,parsed.netloc.lower(),context),set())
            if (len(alternatives)==1 and not parsed.query and not parsed.fragment
                    and not any(row['url'].get(k) for k in ('connection_name','management_console','ambiguous_owner'))):
                row['url']['external_connections']=sorted(alternatives)
        if row['url'].get('external_connections'):
            category='internal_connection'
            reason='External Connection configured for the same Metadata application and service.'
        elif row['url'].get('root_endpoint_confirmed') is False:
            category='origin_without_product_endpoint'
            reason='Configured server origin without evidence that its root is this product\'s entry endpoint.'
        elif tail and tail in rules['interactive_paths'].get(context,[]):
            category='web_interface';reason='Known recorded interactive entry path.'
            label=label or product
        elif label and not tail:
            category='web_interface';reason='Known interactive application context; profile does not restrict report inclusion.'
        elif context in rules['technical']:
            category='technical_endpoint';reason=rules['technical'][context]
        elif value and not tail and product in rules['interactive_products']:
            category='web_interface';reason='Explicitly mapped administration product endpoint.'
        elif value and context and not tail and product in rules['interactive'].values():
            category='web_interface';reason='Custom context with an explicitly mapped interactive product.'
        entry={'url':row['url'],'product':row['product'],'category':category,
               'included':category not in {'technical_endpoint','origin_without_product_endpoint','internal_connection'},'classification_status':'functional_catalogue_assessment',
               'reason':reason,'rule_source':{**rule_source,'context':context,'entry_path':tail},
               'user_authorization_checked':False,'http_test_performed':False}
        if category=='web_interface' and not product and label:
            row['product']={**row['product'],'value':label,'status':'inferred','highlight':True,
                'method':'derived','sources':deepcopy(row['url'].get('sources',[])),
                'reason':'Functional label from a recognized URL context; formal Metadata product ownership is not confirmed.',
                'interpretation_source':entry['rule_source']}
            entry['display_product']=row['product']
        elif category=='unclassified':
            # Audience/availability uncertainty does not invalidate a sourced
            # configuration value. Preserve this field's own evidence state.
            row['url']['audience_review_reason']=reason
        if entry['included']:selected.append(row)
        audit.append(entry)
    selected.sort(key=lambda r:(r['product'].get('value') or '',r['url'].get('value') or ''))
    return selected,{'policy':rules['policy'],'basis':rules['basis'],
        'inventory_rows':len(rows),'included_rows':len(selected),
        'excluded_rows':sum(not r['included'] for r in audit),
        'unclassified_rows':sum(r['category']=='unclassified' for r in audit),'rows':audit}

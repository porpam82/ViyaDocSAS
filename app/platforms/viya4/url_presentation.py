"""Present source application resources as readable groups without changing URLs."""
import re
from urllib.parse import urlsplit

from ...provenance import GENERATED, origin


def url_exclusion_reason(candidate):
    try:
        host = urlsplit(candidate['url']).hostname or ''
    except ValueError:
        return ''  # Preserve supplied malformed text for the existing review flow.
    if candidate.get('wildcard_policy') == 'Subdomain' or host.startswith(('wildcard.', '*.')):
        return 'Wildcard subdomain route; not a concrete application access URL.'
    if candidate.get('admission_status') == 'rejected':
        return 'Route explicitly rejected by the ingress controller.'
    return ''


def application_name(component):
    # The user requested resource-name formatting, e.g. sas-code-debugger-app
    # becomes SAS Code Debugger. Deployment suffixes do not name another app.
    base = re.sub(r'(-app)?-multitenant$', '', component)
    base = re.sub(r'-app$', '', base)
    words = {'sas': 'SAS', 'api': 'API', 'addin': 'Add-In', 'oidc': 'OIDC'}
    return ' '.join(words.get(word.lower(), word.title()) for word in base.split('-'))


def group_application_urls(candidates):
    groups = {}
    for candidate in candidates:
        name = application_name(candidate['component'])
        # Normal/multitenant resource names identify the same application.
        # Preserve every distinct source URL, including different paths.
        group = groups.setdefault(name, {'name': name, 'urls': {}, 'candidates': [], 'excluded': []})
        group['candidates'].append(candidate)
        reason = url_exclusion_reason(candidate)
        if reason:
            group['excluded'].append({**candidate, 'exclusion_reason': reason})
            continue
        previous = group['urls'].get(candidate['url'])
        if previous is None or (origin(previous.get('content_origin')) in GENERATED
                                and origin(candidate.get('content_origin')) not in GENERATED):
            group['urls'][candidate['url']] = candidate
    return [{**g, 'urls': list(g['urls'].values())} for g in groups.values()]

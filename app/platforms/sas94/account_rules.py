"""Product account fields shared by DOCB mapping and portable SAS/AWK queries.

No usernames, client paths or credentials are defaults in this catalogue.
"""
import re


RULES = [
    ('sasinfrastructuredata', 'iomsrv.webinfdsvrc.userid', 'SAS Web Infrastructure Platform Database Administrator'),
    ('sasinfrastructuredata', 'aacmndbsvrc.dbms.admin.userid', 'SAS Advanced Analytics Common Data Server Administrator'),
    ('sasinfrastructuredata', 'dcmcomdsvrc.admin.userid', 'SAS Decision Manager Common Data Server Administrator'),
    ('webappsrv', 'webappsrv.dbms.admin.userid', 'SAS Web Infrastructure Platform Database Administrator'),
    ('webinfpltfm', 'dbms.biservmid.admin.userid', 'SAS Web Infrastructure Platform Database Administrator'),
    ('webappsrv', 'webappsrv.dbms.userid', 'SAS Web Infrastructure Platform Database User'),
    ('webinfpltfm', 'dbms.biservmid.userid', 'SAS Web Infrastructure Platform Database User'),
    ('flexthemes', 'webapp.flexthemes.db.userid', 'SAS Flex Application Themes Database User'),
    ('searchsas', 'searchsas.login.userid', 'SAS Search Service User'),
    ('bisrvmid', 'webapp.bisrvmid.dbms.userid', 'SAS Visual Analytics Services Database User'),
    ('bidbldmid', 'bidbldmid.dbms.userid', 'SAS Visual Data Builder Database User'),
    ('vfabrchyperc', 'vfabrchyperc.server.admin.userid', 'SAS Environment Manager Administrator'),
    ('hyperagntc', 'hyperagntc.admin.userid', 'SAS Environment Manager Administrator'),
    ('vfabrchyperc', 'vfabrchyperc.server.database.user', 'SAS Environment Manager Database User'),
    ('vfabrchyperc', 'vfabrchyperc.server.database.userid', 'SAS Environment Manager Database User'),
    ('vfabrchyperc', 'vfabrchyperc.dbms.admin.userid', 'SAS Environment Manager Database Administrator'),
    ('evmkitevp', 'evmkitevp.db.userid', 'SAS Environment Manager Enablement Kit Database User'),
    ('vfabrcersvrc', 'vfabrcersvrc.response.user', 'SAS Web Server Configuration User'),
    *[(cls, 'iomsrv.'+kind+'.gensrvusr.login.userid', 'SAS General Servers') for cls,kind in (
        ('620963ee-32bf-4128-bf5f-4b0df8ff90eb','workspacpool'),
        ('15931e31-667f-11d5-8804-00c04f35ac8c','storprocsrv'),
        ('440196d4-90f0-11d0-9f41-00a024bb830c','workspacesrv'))],
]
ALIASES = {
    ('vfabrchyperc','vfabrchyperc.server.short.admin.userid'): 'vfabrchyperc.server.admin.userid',
    ('hyperagntc','hyperagntc.short.admin.userid'): 'hyperagntc.admin.userid',
}
LABELS = {(cls,key): label for cls,key,label in RULES}
PERSON = re.compile(r'oma\.person\.([A-Za-z0-9_-]+)\.login\.userid')
PERSON_USAGE = {'installer':'Installation UserID','admin':'SAS Administrator','demo':'SAS Demo User',
                'gensrvusr':'SAS General Servers','webanon':'SAS Anonymous Web User',
                'trusteduser':'SAS Trusted User','trustusr':'SAS Trusted User'}


def generic_suffix(key, cls):
    if not cls:
        return None
    suffixes = {'dbms.userid':'Database User','db.userid':'Database User',
                'dbms.admin.userid':'Database Administrator','login.userid':'Service User'}
    for prefix in (cls+'.', 'webapp.'+cls+'.'):
        if key.startswith(prefix) and key[len(prefix):] in suffixes:
            return suffixes[key[len(prefix):]]
    return None


def account_note_allowed(key, cls):
    return (cls,key) in LABELS or (cls,key) in ALIASES or bool(generic_suffix(key,cls))


def projection():
    result={}
    for cls,key in [*LABELS,*ALIASES]:result.setdefault(cls,set()).add(key)
    return result


def sas_projection():
    clauses=["(repository_class='"+cls+"' and repository_key in ("+','.join("'"+k+"'" for k in sorted(keys))+'))'
             for cls,keys in sorted(projection().items())]
    clauses.append("(not missing(repository_class) and ("+' or '.join(
        "repository_key=cats("+prefix+",'."+suffix+"')" for prefix in ("repository_class","'webapp.',repository_class")
        for suffix in ('dbms.userid','db.userid','dbms.admin.userid','login.userid'))+'))')
    return "          allowed_report=allowed_report or (query_type in ('SoftwareComponent','ServerComponent','LogicalServer','ServiceComponent') and (\n            "+' or\n            '.join(clauses)+'));'


def awk_projection():
    lines=['    if (cls=="'+cls+'" && index(" '+' '.join(sorted(keys))+' "," " key " ")) return 1'
           for cls,keys in sorted(projection().items())]
    checks=['key=='+prefix+'".'+suffix+'"' for prefix in ('cls ', '"webapp." cls ')
            for suffix in ('dbms.userid','db.userid','dbms.admin.userid','login.userid')]
    return '\n'.join(lines+['    if (cls!="" && ('+' || '.join(checks)+')) return 1'])

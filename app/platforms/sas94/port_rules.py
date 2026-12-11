"""Selected configured port properties, never default port numbers.

These rules also generate the portable SAS/AWK projection allowlists through
scripts/sync_sas94_port_rules.py. No Python is required on the collected host.
"""
import re


def rule(cls, key, product, host='', purpose='service', protocol='', enabled='', kind='endpoint'):
    return dict(cls=cls, key=key, product=product, host=host, purpose=purpose,
                protocol=protocol, enabled=enabled, kind=kind)


RULES = [
    rule('globalroot', 'server.mailsrv.port', 'E-Mail Server', 'server.mailsrv.host',
         'External SMTP dependency', 'SMTP', 'server.mailsrv.email.is_enabled', 'dependency'),
    rule('globalroot', 'midtier.multicast.port', 'Multi-Cast port', purpose='Multicast', kind='dependency'),
    rule('globalroot', 'vfabrcersvrc.server.http.port', 'SAS Web Server', 'vfabrcersvrc.host', 'Front-end HTTP', 'HTTP', 'vfabrcersvrc.is_enabled'),
    rule('globalroot', 'vfabrcersvrc.server.https.port', 'SAS Web Server', 'vfabrcersvrc.host', 'Front-end HTTPS', 'HTTPS', 'vfabrcersvrc.is_enabled'),
    rule('globalroot', 'webappsrv.jms.server.port', 'SAS Web Application Server', 'webappsrv.jms.server.host', 'JMS broker'),
    rule('globalroot', 'webappsrv.jms.server.jmxport', 'SAS Web Application Server', 'webappsrv.jms.server.host', 'JMS broker JMX'),
    rule('jps', 'services.rmi.port', 'SAS Foundation Services', 'services.rmi.host', 'Remote Services RMI'),
    rule('wipschedsvcs', 'wipschedsvcs.cache.locator.port', 'SAS Web Infrastructure Platform Scheduling Services', 'wipschedsvcs.cache.locator.host', 'Cache locator'),
    rule('vfabrchyperc', 'vfabrchyperc.server.multicast.port', 'SAS Environment Manager Configuration', purpose='Multicast', kind='dependency'),
    rule('vfabrchyperc', 'vfabrchyperc.server.database.server.port', 'SAS Environment Manager Configuration', 'vfabrchyperc.dbms.host', 'Database dependency', kind='dependency'),
    rule('vfabrchyperc', 'vfabrchyperc.server.webapp.port', 'SAS Environment Manager Configuration', purpose='Management console HTTP', protocol='HTTP'),
    rule('vfabrchyperc', 'vfabrchyperc.server.webapp.secure.port', 'SAS Environment Manager Configuration', purpose='Management console HTTPS', protocol='HTTPS'),
    rule('hyperagntc', 'hyperagntc.agent.setup.agentPort', 'SAS Environment Manager Agent', purpose='Agent endpoint'),
    rule('sasinfrastructuredata', 'iomsrv.webinfdsvrc.port', 'SAS Web Infrastructure Platform Data Server', 'iomsrv.webinfdsvrc.host', 'Database endpoint'),
    rule('sasinfrastructuredata', 'server.aacmndbsvrc.port', 'SAS Advanced Analytics Common Data Server', 'server.aacmndbsvrc.host', 'Database endpoint'),
    rule('sasinfrastructuredata', 'dcmcomdsvrc.port', 'SAS Decision Manager Common Data Server', 'dcmcomdsvrc.host', 'Database endpoint'),
    rule('', 'server.dproserver.port', 'SAS Deployment Tester - Server', 'server.dproserver.host', 'Deployment Tester'),
    *[rule('iom spawner', 'spawner.objectspawnr.portbank.port'+str(i), 'SAS Object Spawner', 'spawner.objectspawnr.host', 'Port bank '+str(i)) for i in (1, 2, 3)],
    rule('bihpgrdc', 'bihpgrdc.lasrserver.port', 'SAS Visual Analytics High-Performance Configuration', 'bihpgrdc.lasrserver.host', 'LASR'),
    rule('bihpgrdc', 'bihpgrdc.autoload.server.port', 'SAS Visual Analytics High-Performance Configuration', purpose='AutoLoad LASR'),
    *[rule('txainfretsrv', 'txainfretsrv.'+suffix, 'SAS Information Retrieval Studio for SAS', 'txainfretsrv.server.host', suffix,
           'UDP' if suffix.endswith('.udp.port') else '') for suffix in (
        'pipeline.server.port', 'query.server.port', 'proxy.server.web.admin.port', 'index.builder.port',
        'query.web.server.port', 'proxy.server.port', 'server.port', 'pipeline.server.admin.port',
        'qs.server.port', 'pipeline.server.web.admin.port', 'proxy.server.admin.port', 'qs.server.udp.port', 'crawler.admin.port')],
]

# Web application IDs may differ from the installed component class. Only these
# known aliases or the class itself establish ownership; arbitrary Note keys do not.
WEB_ALIASES = {'themes': {'theme'}, 'sagemid': {'vae'}, 'webinfpltfm': {'preferences'}}
WEB_PATTERN = r'webapp\.[A-Za-z0-9_.-]+\.(port|host|protocol|is_enabled)'


def projection():
    fields = {}
    for r in RULES:
        fields.setdefault(r['cls'], set()).update(v for v in (r['key'], r['host'], r['enabled']) if v)
    return fields


def port_note_allowed(key, cls):
    return key in projection().get(cls, ()) or bool(re.fullmatch(WEB_PATTERN, key))


def sas_projection():
    parts = ["(repository_class='"+cls+"' and repository_key in ("+
             ','.join("'"+k+"'" for k in sorted(keys))+'))' for cls,keys in sorted(projection().items())]
    parts.append("prxmatch('/^"+WEB_PATTERN+"$/',strip(repository_key))>0")
    return '          allowed_report=allowed_report or (query_type in (\'SoftwareComponent\',\'ServerComponent\',\'ServiceComponent\') and (\n            '+ ' or\n            '.join(parts)+'));'


def awk_projection():
    lines = ['    if (cls=="'+cls+'" && index(" '+' '.join(sorted(keys))+' "," " key " ")) return 1'
             for cls,keys in sorted(projection().items())]
    return '\n'.join(lines+['    if (key ~ /^'+WEB_PATTERN+'$/) return 1'])

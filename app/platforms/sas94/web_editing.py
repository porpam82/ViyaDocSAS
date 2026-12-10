"""Native, attributed additional table rows for the web editor and JSON CLI.

Rows are ordinary manual answers with a stable explicit row identifier; they
never alter collected observations or create a new physical machine.
"""
import re


_TABLES = {
    'customer_contacts': ('Participantes do cliente', False, {'name':('engagement.customer_contacts[].name','Nome'), 'role':('engagement.customer_contacts[].role','Função')}),
    'sas_contacts': ('Participantes SAS', False, {'name':('engagement.sas_contacts[].name','Nome'), 'role':('engagement.sas_contacts[].role','Função')}),
    'ports': ('Portas dos produtos SAS', True, {'product':('ports.item.product','Produto'), 'port':('ports.item.port_number','Porta')}),
    'webapps': ('Aplicações web', True, {'server':('web_applications.item.web_application_server','Servidor de aplicações'), 'product':('web_applications.item.product','Produto')}),
    'custom': ('Configuração personalizada', True, {
        'type':('custom_configuration.item.type','Tipo'), 'directory':('custom_configuration.item.directory','Diretório'),
        'filename':('custom_configuration.item.filename','Ficheiro'), 'change':('custom_configuration.item.change_text','Alteração'),
        'reason':('custom_configuration.item.reason','Justificação')}),
    'services': ('Serviços', True, {
        'type':('services.item.service_type','Serviço'), 'script':('services.item.script_location','Script'),
        'operands':('services.item.operands','Argumentos'), 'run_as':('services.item.run_as','Conta de execução'),
        'depends_on':('services.item.depends_on','Dependências')}),
    'libraries': ('Bibliotecas SAS', False, {'name':('libraries[].name','Nome'), 'engine':('libraries[].engine','Motor'), 'location':('libraries[].location_or_connection','Localização ou ligação')}),
    'identities': ('Contas utilizadas pelos produtos', False, {'usage':('identities[].sas_usage','Utilização'), 'user':('identities[].user_id','Utilizador')}),
    'groups': ('Grupos', False, {'name':('groups[].name','Nome'), 'purpose':('groups[].purpose','Finalidade')}),
    'balancing': ('Distribuição de carga', False, {
        'host':('load_balancing[].host','Servidor'), 'spawner':('load_balancing[].spawner','Spawner'),
        'server':('load_balancing[].server_type','Tipo de servidor'), 'name':('load_balancing[].server_name','Nome'),
        'machine':('load_balancing[].machine','Máquina associada')}),
    'urls': ('URLs dos produtos', False, {'product':('product_urls[].product','Produto'), 'url':('product_urls[].url','URL')}),
    'configuration': ('Ficheiros de configuração adicionais', True, {'product':('configuration_files.item.product','Produto ou componente'), 'path':('configuration_files.item.path','Caminho')}),
    'repositories': ('Repositórios dos produtos', True, {'product':('repositories.item.product','Produto'), 'path':('repositories.item.path','Caminho')}),
    'logs': ('Localização de logs', True, {'product':('logs.item.product','Produto ou serviço'), 'path':('logs.item.path','Caminho ou padrão')}),
}
MANUAL_ID = re.compile(r'manual-[A-Za-z0-9_-]{8,64}\Z')


def web_row_schemas(bundle):
    hosts = list(dict.fromkeys(h.get('hostname') or h.get('fqdn') for h in bundle.get('hosts', []) if h.get('hostname') or h.get('fqdn')))
    return [{'id':key,'label':label,'scope':'host' if scoped else 'global', 'hosts':hosts if scoped else [],
             'columns':[{'column':column,'field':field,'label':title} for column,(field,title) in fields.items()]}
            for key,(label,scoped,fields) in _TABLES.items()]


def row_schema(bundle, table_id, host=None):
    schema = next((row for row in web_row_schemas(bundle) if row['id']==table_id), None)
    if schema is None:
        raise ValueError('Unknown editable SAS94 table.')
    if schema['scope']=='host':
        if host not in schema['hosts']:
            raise ValueError('Choose an existing source-identified machine for this row.')
        schema['columns'] = [{**column,'field':'servers['+host+'].'+column['field']} for column in schema['columns']]
    elif host:
        raise ValueError('This table has environment scope, not an individual machine.')
    return {**schema,'host':host}


def appended_rows(resolver, table_id, host=None):
    """Materialize explicitly added rows, including still-empty required cells."""
    definition = _TABLES[table_id]
    prefix = 'servers['+host+'].' if definition[1] and host else ''
    fields = {column:prefix+value[0] for column,value in definition[2].items()}
    ids = set()
    for key in resolver.manual:
        base, separator, suffix = key.partition('@row:')
        if separator and base in fields.values() and suffix.startswith('manual-'):
            if not MANUAL_ID.fullmatch(suffix):
                raise ValueError('Invalid explicit manual row identifier.')
            ids.add(suffix)
    if not ids:
        return []
    schema = row_schema(resolver.bundle,table_id,host)
    result = []
    for ident in sorted(ids):
        cells = {}
        for column in schema['columns']:
            field = column['field']; key = field+'@row:'+ident
            observed = {'value':None,'status':'not_found','sources':[],'fact_ids':[],'method':'unresolved',
                        'reason':'New operator-added row; this cell has not been supplied or observed.'}
            cells[column['column']] = {**resolver.manual_record(key,observed,field=field),
                                       'manual_row_id':ident,'answer_key':key,'label':column['label']}
        result.append({'id':ident,'cells':cells})
    return result

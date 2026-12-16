"""Complete requirements catalogue for the controlled SAS 9.4 Word template."""
from functools import lru_cache
from pathlib import Path
import json
import re

ASSETS = Path(__file__).with_name('assets')
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TEMPLATE = PROJECT_ROOT / 'report-templates/sas94/SAS94_Installation_Report_Template.docx'


@lru_cache(maxsize=1)
def load_contract():
    return json.loads((ASSETS / 'template-contract.json').read_text(encoding='utf-8'))


def normalize_field(field):
    field = re.sub(r'^server_\d+\.', 'servers[].', field)
    field = re.sub(r'^servers\[[^\]]+\]\.', 'servers[].', field)
    field = re.sub(r'^license_site_\d+\.', 'licenses[].', field)
    field = re.sub(r'^licenses\[[^\]]+\]\.', 'licenses[].', field)
    field = re.sub(r'configuration_groups\.group_\d+\.files', 'configuration_files', field)
    field = re.sub(r'configuration_groups\.group_\d+\.name$', 'configuration_files.item.product', field)
    for family, suffix in {'installation_folders': 'installation_folder', 'hotfixes': 'hotfix_numbers',
                           'repositories': 'location', 'web_applications': 'product'}.items():
        field = field.replace('.'+family+'.status', '.'+family+'.item.'+suffix)
    return field


def section_for(field):
    normalized = normalize_field(field)
    if normalized.startswith('servers[].installation.') or '.installed_products.' in normalized:
        return '3.5 Software Installation Distribution and Details'
    if normalized.startswith('servers[].'):
        family = normalized.split('.')[1]
        names = {'summary': '1 General Summary', 'installation_folders': '2 SAS Product Bundle installation folders',
                 'paths': '2 SAS Product Bundle installation folders',
                 'hotfixes': '3 SAS Product Hot Fixes installed', 'configuration_files': '4 Key Configuration Files',
                 'configuration_groups': '4 Key Configuration Files', 'repositories': '5 SAS Product Repositories',
                 'logs': '6 Location of SAS log files', 'ports': '7 SAS Product port assignments',
                 'web_applications': '8 SAS Applications by Web Application Server',
                 'custom_configuration': '9 Custom Configuration', 'services': '10 Services Created'}
        slot = re.match(r'server_(\d+)\.', field)
        context = str(int(slot.group(1))) if slot else '<servidor>'
        return '4.'+context+'.'+names[family] if family in names else '3.5.1 / 4.'+context+' Server identity and role'
    if field.startswith('document.'):
        return '1 Document History / cover and running headers'
    if field.startswith('software_order.'):
        return '2 Software Order Information'
    if normalized.startswith('licenses[].') or field.startswith('licensing.'):
        return '3.3.1 Licensed Software Components'
    if field.startswith('deployment.'):
        return '3.4 Deployed Physical Architecture / 3.5 Installation Distribution'
    if field.startswith(('engagement.', 'customer.', 'cover.')):
        return '3 Engagement Summary / cover'
    return next((title for prefix, title in [('libraries[].', '5.1 SAS Libraries'),
                    ('identities[].', '6.1 User IDs assigned to SAS Products'), ('groups[].', '6.2 Groups Created'),
                    ('visual_analytics.', '7.1 SAS Visual Analytics'), ('load_balancing[].', '8 Load Balancing'),
                    ('product_urls[].', '9 SAS Product URLs'), ('backup.', '10 Backing up SAS 9.4 content'),
                    ('support.', '11 Additional Support')] if field.startswith(prefix)), 'Document content')


def requirement(field):
    """A collection/validation rule exists for every actual template field."""
    key = normalize_field(field)
    if key.startswith('servers[].summary.'):
        from .general_summary import GUIDANCE
        guide=GUIDANCE.get(key.removeprefix('servers[].summary.'),'Explicit host-specific evidence required.')
        return {'origin':guide,'component':'Individual report host','collection_method':guide,
                'manual_question':'Supply the missing observation on the affected host; do not borrow template or other-environment values.',
                'validation':'Retain source host/hash/locator and original table labels. Match order information to installed registry orders. Missing values alone are yellow.',
                'state':'General Summary evidence mapping','class':'installation_field','required':True}
    if key=='servers[].installation.plan_file':
        return {'origin':'Prefer the host-bound collector Deployment Plan answer (sas.paths.plan); when absent, use recorded responsefile CUSTOMIZED_PLAN_PATH.',
                'component':'Individual report host','collection_method':'Prompt for the Plan file, validate access, record the selected path and collect its sanitized technical content before general scanning.',
                'manual_question':'Provide the Plan file through the existing collector Deployment Plan question.',
                'validation':'Distinguish a collector selection from recorded installation evidence. Never replace failed/conflicting selections with a historical path. Retain source host, hash/locator and collection status; neither pathname source proves successful content collection.',
                'state':'Collector or recorded installation source; missing/conflicting values remain yellow','class':'installation_field','required':True}
    if key.startswith('servers[].installation.') or key == 'servers[].installed_products.item.name':
        return {'origin':'Host-bound collector observations, responsefiles and registry.xml. Recorded Depot fallback joins sas.startup.location and hostname from the same install.properties using exact identity or scoped operator-confirmed aliases; never example Word values or a SID parent-path inference.',
                'component':'Individual report host','collection_method':'Existing hostname/FQDN, Depot-path answer, registry and responsefile projections',
                'manual_question':'Confirm the actual Depot directory and host when no scoped collection is supplied.',
                'validation':'Keep the original heading pattern, static sentence and labels. Bind each product to its source host; retain all distinct registry names. Missing values alone remain yellow.',
                'state':'Source-backed per-host installation block','class':'installation_field','required':True}
    if key in {'engagement.installation_execution_summary', 'deployment.distribution_summary'}:
        return {'origin':'Original template prose; substitute only registry install_user, environment, installed SAS release and matching order.xml ship_event.',
                'component':'Installation report / source hosts', 'collection_method':'Existing registry.xml, environment answer and order.xml projections',
                'manual_question':'Supply an attributed installation-account answer only if registry evidence is missing or conflicting.',
                'validation':'Keep every static word and space unchanged. Missing dynamic fields alone remain yellow. Diagnostics cannot replace standard text.',
                'state':'Template standard with evidenced substitutions','class':'installation_field','required':True}
    if key == 'deployment.architecture_diagram':
        from .architecture import RULE, COLLECTION
        return {'origin':RULE, 'component':'Observed SAS hosts and host-bound installation/configuration',
                'collection_method':COLLECTION, 'manual_question':'Confirm complete environment deployment scope only when automatic evidence is insufficient.',
                'validation':'Retain per-element provenance; never use licences, planned machines or endpoints as proof of physical topology. Missing service placement stays yellow.',
                'state':'Automatic diagram with explicit evidence gaps', 'class':'installation_field','required':True}
    if key == 'document.reviewers[].name':
        return {'origin': 'document.author, supplied by the collector operator or report owner',
                'component': 'Report metadata', 'collection_method': 'Reuse Document Author and its provenance',
                'manual_question': 'Supply or resolve Document Author; Reviewed By uses the same name.',
                'validation': 'Preserve missing/conflicting author status. This requested name mapping does not certify review completion.',
                'state': 'Derived from Document Author', 'class': 'installation_field', 'required': True}
    if key in {'software_order.order_description', 'software_order.customer_representative', 'software_order.depot_space_required'}:
        from .software_order import catalog
        rule = next(r for r in catalog()['fields'] if r['field'] == key)
        return {'origin': rule['collection'], 'component': 'Collector operator / Depot host',
                'collection_method': rule['collection'], 'manual_question': rule['missing_action'],
                'validation': rule['rule'], 'state': 'Evidence or attributed answer required',
                'class': 'installation_field', 'required': True}
    if key.startswith('licenses[].') or key == 'licensing.summary':
        from .licensing import FIELDS
        suffix = key.removeprefix('licenses[].')
        rule = FIELDS.get(suffix, 'Original standard introduction; customer/environment from collector, licensed platform from SID.')
        return {'origin':rule, 'component':'Order / technical-support site / licensed platform',
                'collection_method':'Existing SID/tletter, registry.xml and order.xml projections',
                'manual_question':'Provide the explicit contract-site identifier for this order/site.' if suffix == 'contracts_site_number' else None,
                'validation':rule, 'state':'Evidence required; missing/conflicting fields remain yellow',
                'class':'installation_field', 'required':True}
    if key.startswith('engagement.'):
        from .engagement import FIELDS, standard_catalog
        if key in FIELDS:
            standard = key in standard_catalog()['paragraphs']
            date = key == 'engagement.dates'
            return {'origin': 'Original standard template plus customer/environment/installed SAS version' if standard else
                    'Current-version Document History month/year' if date else 'Confirmed participant names and roles from the project team',
                    'component': 'Report / project team', 'collection_method': 'Automatic standard substitution' if standard else
                    'Reuse Document History; yellow visual verification' if date else 'Optional collector participant questions',
                    'manual_question': None if standard or date else FIELDS[key][1],
                    'validation': FIELDS[key][1], 'state': 'Standard text with evidenced substitutions' if standard else
                    'Document History default' if date else 'Participant confirmation required',
                    'class': 'installation_field', 'required': True}
    component, method, question = 'Instalação / responsável técnico', 'Automático e confirmação quando necessário', None
    validation = 'Guardar valor, fonte, hash, localizador, data e contexto; não substituir conflitos por um valor arbitrário.'
    state = 'Por recolher ou validar'
    origin = 'Fontes de instalação identificadas; nunca os valores do Word de exemplo.'
    if field == 'software_order.installation_key':
        return {'origin': 'SOI privado verificado para a encomenda instalada', 'component': 'Não aplicável à recolha',
                'collection_method': 'Não recolher', 'manual_question': None, 'validation': 'Apenas no campo autorizado de T05 do Word privado. Excluir de diagnósticos.',
                'state': 'Reservado ao documento privado autorizado', 'class': 'withheld', 'required': False}
    if key.startswith(('document.author', 'document.reviewers', 'document.distribution', 'engagement.', 'customer.logo')) or key in {
            'deployment.architecture_diagram', 'deployment.distribution_summary', 'support.entitlement_statement'} or '.custom_configuration.' in key or key.endswith('.purpose'):
        origin = 'Resposta identificada do responsável; registo da intervenção, alteração ou contrato; imagem autorizada.'
        method, state = 'Entrada manual documentada', 'Necessita de confirmação do utilizador'
        question = 'Fornecer ' + key.replace('servers[].', 'por servidor: ').replace('_', ' ') + ' e a evidência correspondente.'
        validation = 'Não usar datas de ficheiros/licença como datas da intervenção; confirmar âmbito e autor da resposta.'
    elif key.startswith('document.'):
        origin, method = 'Parâmetros da geração e relógio UTC; identidade da entrega.', 'Gerado / fornecido pelo operador'
        validation = 'Distinguir data/versão do relatório de instalação, recolha e revisão humana.'
    elif key in {'customer.name', 'deployment.environment', 'deployment.topology', 'deployment.operating_systems'}:
        origin = 'Identificação fornecida pelo operador; plan.xml/ficheiro de licença; hosts explicitamente identificados nos pacotes.'
        validation = 'Concordância de cliente/ambiente; contar apenas hosts identificados, não pastas ou nós de exemplo.'
    elif key.startswith('software_order.') or key.startswith('licenses[].') or key.startswith(('licensing.', 'support.sites')) or 'technical_support_site' in key:
        origin = 'Software Order E-mail, plan.xml, ficheiro SID/SETINIT e PROC SETINIT NOALIAS.'
        component = 'Responsável da encomenda e cada instalação/contexto SAS licenciado'
        method = 'Parsing de fontes comerciais sem segredos; consulta SAS e confirmação contratual'
        validation = 'Distinguir SiteID, site técnico e contrato; licença entregue não comprova aplicação/instalação nem direitos contratuais.'
        if 'contract' in key or 'order_date' in key or 'representative' in key or 'internal_reference' in key:
            method, question = 'Documento comercial / confirmação manual', 'Confirmar o identificador ou data no documento comercial aplicável.'
        if 'depot_space' in key:
            origin, method = 'Software Order E-mail ou requisito explícito de dimensionamento do fabricante.', 'Documento comercial/técnico ou confirmação identificada'
            question = 'Fornecer o espaço mínimo requerido para este depot; o tamanho atualmente ocupado é uma medida diferente.'
            validation = 'Distinguir tamanho presente no disco de espaço mínimo requerido para instalação; registar limites de varrimento.'
    elif key.startswith('servers[].summary.') and key.rsplit('.', 1)[-1] in {
            'machine_name', 'manufacturer_model', 'operating_system', 'cpu_count', 'processor_speed',
            'memory_ram', 'disk_storage', 'ip_addresses', 'network_domain'}:
        origin = 'hostname; /etc/os-release; uname; /proc/cpuinfo; /proc/meminfo; /sys/class/dmi/id; df/findmnt; ip.'
        component, method = 'Cada máquina Linux', 'Automático: consultas locais de leitura'
        validation = 'Associar ao hostname/data; distinguir sockets/cores/threads, VM/hipervisor e IP do host/endpoint remoto.'
    elif key.startswith(('servers[].installation', 'servers[].paths')) or '.sas_' in key or '.hotfixes.' in key or '.installed_products.' in key or key.startswith('cover.'):
        origin = 'SASHome/deploymntreg/registry.xml, DeploymentRegistry.txt, SDW*.response, sasv9.cfg, PROC PRODUCT_STATUS.'
        component, method = 'Cada instalação SAS; servidor do depot quando aplicável', 'Deteção de caminhos, parsing e consulta SAS'
        validation = 'Separar planeado/configurado/registado/em execução; verificar origem de ficheiros, versões e manutenção sem adivinhar hostname.'
    elif '.services.' in key:
        origin = 'systemctl show/list-units; scripts de arranque; configuração e serviço/processo com PID.'
        component, method = 'Cada host com serviços SAS aplicáveis', 'Automático: propriedades permitidas, sem executar scripts encontrados'
        validation = 'Conta/argumentos configurados não provam execução; omitir argumentos secretos; manter falhas/permissões.'
    elif '.ports.' in key:
        origin = 'Configuração SAS/Java, responsefiles, metadados TCPIPConnection e ss com PID.'
        component, method = 'Host/produto destinatário da porta', 'Automático: configuração e estado local de escuta'
        validation = 'Porta configurada não comprova escuta; não atribuir endpoint remoto à máquina que leu o ficheiro.'
    elif '.configuration_' in key or '.logs.' in key or '.repositories.' in key or '.web_applications.' in key or 'authentication' in key:
        origin = 'sasv9.cfg/usermods/autoexec, logconfig.xml, server.xml, propriedades SAS, responsefiles e metadados selecionados.'
        component, method = 'Componente e host explicitamente associados', 'Parsing de valores permitidos e referências, sem executar includes'
        validation = 'Não inferir produto pelo nome da pasta; preservar caminho conhecido com produto por confirmar; autenticação por componente.'
    elif key.startswith(('libraries[].', 'identities[].', 'groups[].', 'load_balancing[].', 'visual_analytics.')):
        origin = 'SAS Metadata APIs/export, sessão SAS (bibliotecas/opções), configuração de spawner/LASR e responsefiles.'
        component, method = 'Metadata Server e respetivos Compute/Grid/Middle Tier/VA', 'Consultas SAS de leitura e parsing de configuração'
        validation = 'Respeitar visibilidade do repositório e associações de objetos; configuração não prova disponibilidade nem workers ativos.'
    elif key.startswith('product_urls[].'):
        origin = 'TCPIPConnection nos metadados; GetTCPConnections.log; configuração web explícita.'
        component, method = 'Metadata Server e Middle Tier', 'Parsing de URLs/objetos; verificação sintática'
        validation = 'Validar protocolo, host, porta e caminho; guardar duplicados/conflitos; URL configurado não é teste HTTP/TLS.'
    elif key.startswith('backup.'):
        origin = 'Configuração efetiva de Deployment Backup and Recovery; metadados e resposta do administrador.'
        component, method = 'Metadata, Compute e Middle Tier abrangidos pelo backup', 'Parsing e confirmação; teste de restauro separado'
        validation = 'Não transformar defaults da prosa genérica em configuração verificada; confirmar vault, retenção e versão.'
    else:
        question = 'Confirmar o valor e o contexto técnico quando nenhuma fonte explícita o fornecer.'
    return {'origin': origin, 'component': component, 'collection_method': method,
            'manual_question': question, 'validation': validation, 'state': state,
            'class': 'installation_field', 'required': True}


def coverage_catalog():
    rows = []
    for field, locations in sorted(load_contract()['fields'].items()):
        key = normalize_field(field)
        rows.append({'field': field, 'normalized_field': key, 'section': section_for(field),
                     'information': key.replace('servers[].', 'Por servidor: ').replace('licenses[].', 'Por licença: ').replace('_', ' '),
                     'locations': locations, **requirement(field)})
    return rows

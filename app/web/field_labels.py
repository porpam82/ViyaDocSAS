"""Presentation-only SAS94 labels; never transform native answer/provenance keys."""
import re


_GROUPS = {
    'Document History / cover and running headers': 'Documento e histórico',
    'Software Order Information': 'Ordem de software',
    'Engagement Summary / cover': 'Intervenção e cliente',
    'Licensed Software Components': 'Licenciamento',
    'Deployed Physical Architecture / 3.5 Installation Distribution': 'Arquitetura e distribuição',
    'Software Installation Distribution and Details': 'Instalação por servidor',
    'Server identity and role': 'Identidade e funções dos servidores',
    'General Summary': 'Características dos servidores',
    'SAS Product Bundle installation folders': 'Diretórios dos produtos SAS',
    'SAS Product Hot Fixes installed': 'Hot fixes instalados',
    'Key Configuration Files': 'Ficheiros de configuração',
    'SAS Product Repositories': 'Repositórios dos produtos SAS',
    'Location of SAS log files': 'Localização dos logs',
    'SAS Product port assignments': 'Portas dos produtos SAS',
    'SAS Applications by Web Application Server': 'Aplicações web',
    'Custom Configuration': 'Configuração personalizada',
    'Services Created': 'Serviços',
    'SAS Libraries': 'Bibliotecas SAS',
    'User IDs assigned to SAS Products': 'Contas utilizadas pelos produtos',
    'Groups Created': 'Grupos',
    'SAS Visual Analytics': 'SAS Visual Analytics',
    'Load Balancing': 'Distribuição de carga',
    'SAS Product URLs': 'URLs dos produtos',
    'Backing up SAS 9.4 content': 'Cópias de segurança',
    'Additional Support': 'Suporte',
    'Document content': 'Informação da instalação',
    'ports': 'Portas dos produtos SAS', 'webapps': 'Aplicações web',
    'custom': 'Configuração personalizada', 'services': 'Serviços',
    'libraries': 'Bibliotecas SAS', 'identities': 'Contas utilizadas pelos produtos',
    'groups': 'Grupos', 'balancing': 'Distribuição de carga', 'urls': 'URLs dos produtos',
}

_NAMES = {
    'name': 'Nome', 'role': 'Função', 'date': 'Data', 'version': 'Versão',
    'author': 'Autor', 'status': 'Estado', 'recipient': 'Destinatário',
    'project_name': 'Nome do projeto', 'logo': 'Logótipo do cliente',
    'environment': 'Ambiente', 'topology': 'Topologia', 'operating_systems': 'Sistemas operativos',
    'architecture_diagram': 'Diagrama da arquitetura', 'distribution_summary': 'Resumo da distribuição',
    'order_number': 'Número da ordem', 'order_date': 'Data da ordem',
    'installation_key': 'Chave de instalação', 'expiration_date': 'Data de validade',
    'site_number': 'Número do site', 'site_name': 'Nome do site',
    'contracts_site_number': 'Site de contratos', 'technical_support_site_number': 'Site de suporte técnico',
    'technical_support_site_numbers': 'Sites de suporte técnico',
    'depot_space_required': 'Espaço necessário para o depot',
    'customer_representative': 'Representante do cliente', 'internal_reference': 'Referência interna',
    'dates': 'Datas da intervenção', 'deployment_summary': 'Resumo da implementação',
    'preparation_summary': 'Preparação', 'collaboration_and_migration': 'Colaboração e migração',
    'scope': 'Âmbito da intervenção', 'knowledge_transfer': 'Transferência de conhecimento',
    'installation_execution_summary': 'Resumo da instalação', 'summary': 'Resumo',
    'media_location': 'Localização do depot', 'plan_file': 'Ficheiro do plano de instalação',
    'sid_file': 'Ficheiro SID', 'hostname': 'Nome da máquina', 'fqdn': 'FQDN da máquina',
    'machine_name': 'Nome da máquina', 'manufacturer_model': 'Fabricante e modelo',
    'cpu_count': 'Número de processadores', 'disk_storage': 'Armazenamento',
    'ip_addresses': 'Endereços IP', 'memory_ram': 'Memória RAM', 'network_domain': 'Domínio de rede',
    'operating_system': 'Sistema operativo', 'processor_speed': 'Velocidade do processador',
    'sas_configuration_file': 'Ficheiro de configuração SAS', 'sas_executable': 'Executável SAS',
    'sas_hotfix_directory': 'Diretório de hot fixes SAS', 'sas_operating_system': 'Sistema operativo SAS',
    'sas_order_description': 'Descrição da ordem SAS', 'sas_order_numbers': 'Ordens SAS',
    'sas_release': 'Versão SAS', 'sas_root_directory': 'Diretório raiz SAS',
    'web_authentication_provider': 'Fornecedor de autenticação web',
    'product_root': 'Diretório dos produtos', 'installation_root': 'Diretório de instalação',
    'configuration_root': 'Diretório de configuração', 'installation_folder': 'Diretório de instalação',
    'product_bundle': 'Conjunto de produtos', 'product': 'Produto', 'hotfix_numbers': 'Hot fixes',
    'path': 'Caminho', 'location': 'Localização', 'port_number': 'Porta',
    'web_application_server': 'Servidor de aplicações web', 'change_text': 'Alteração',
    'directory': 'Diretório', 'filename': 'Ficheiro', 'reason': 'Justificação', 'type': 'Tipo',
    'service_type': 'Serviço', 'script_location': 'Localização do script', 'operands': 'Argumentos',
    'run_as': 'Conta de execução', 'depends_on': 'Dependências', 'engine': 'Motor',
    'location_or_connection': 'Localização ou ligação', 'sas_usage': 'Utilização SAS',
    'user_id': 'Utilizador', 'purpose': 'Finalidade', 'host': 'Servidor', 'machine': 'Máquina associada',
    'server_name': 'Nome do servidor SAS', 'server_type': 'Tipo de servidor', 'spawner': 'Spawner',
    'url': 'URL', 'data_builder_version': 'Versão do Data Builder', 'data_server_type': 'Tipo de servidor de dados',
    'monitor_host': 'Servidor de monitorização', 'product_repository': 'Repositório do produto',
    'protocol': 'Protocolo', 'root_host': 'Servidor principal', 'services_version': 'Versão dos serviços',
    'common_vault_location': 'Localização do cofre de backups', 'retention_days': 'Retenção em dias',
    'tool_version': 'Versão da ferramenta', 'entitlement_statement': 'Informação de suporte',
    'number': 'Número', 'platform': 'Plataforma', 'display': 'Identificação',
}
_CONTEXT = {
    'reviewers': 'Revisão', 'distribution': 'Distribuição', 'customer_contacts': 'Participante do cliente',
    'sas_contacts': 'Participante SAS', 'products': 'Produto', 'installed_products': 'Produto instalado',
    'technical_support_sites': 'Site de suporte técnico', 'worker_hosts': 'Servidor worker',
    'customer': 'Cliente', 'libraries': 'Biblioteca', 'groups': 'Grupo', 'sites': 'Site de suporte',
}


def sas94_group_label(section):
    """Keep familiar titles; remove native chapter/server placeholders."""
    section = str(section or 'Document content')
    for native, translated in _GROUPS.items():
        if section == native or section.endswith(' ' + native):
            return translated
    return re.sub(r'[_\[\]<>]+', ' ', section).strip().capitalize()


def sas94_field_label(row, hosts=(), *, row_number=None):
    """Describe a native field and its evidenced host without exposing its key.

    ``row_number`` is a presentation ordinal supplied by the caller for repeated
    cells. Source IDs, hashes and native row identifiers stay in provenance.
    """
    key = str(row.get('answer_key') or row.get('field') or '')
    field = str(row.get('normalized_field') or row.get('field') or key).split('@row:', 1)[0]
    explicit = str(row.get('label') or '')
    if field.endswith('.configuration_files.item.path') and row.get('product_label'):
        # Filenames and server instances legitimately contain dots and underscores.
        product = str(row['product_label'])
        label = explicit if explicit.startswith(product + ' · ') else product
        label = label.removesuffix(' · ')
        if row.get('expected_file') and row['expected_file'] not in label:
            label += ' · ' + row['expected_file']
    elif explicit and not re.search(r'[.\[\]_@]', explicit):
        label = _NAMES.get(explicit, explicit)
    else:
        parts = [p for p in re.sub(r'\[[^\]]*\]', '', field).split('.') if p and p != 'item']
        leaf = parts[-1] if parts else ''
        label = _NAMES.get(leaf, re.sub(r'[_@]+', ' ', leaf).strip().capitalize() or 'Informação complementar')
        context = next((_CONTEXT[p] for p in reversed(parts[:-1]) if p in _CONTEXT), '')
        if context:
            label = context + ' — ' + label
    host = row.get('host')
    if not host:
        match = re.search(r'^servers\[([^\]]+)\]', key)
        host = match.group(1) if match else None
    if host:
        host_record = next((h for h in hosts if host in (h.get('hostname'), h.get('fqdn'))), {})
        label += ' · ' + str(host_record.get('fqdn') or host)
    license_match = re.search(r'^licenses\[([^\]]+)\]', key)
    if license_match:
        label += ' · Site ' + license_match.group(1)
    if row_number is not None:
        label += ' · Linha ' + str(row_number)
    return label

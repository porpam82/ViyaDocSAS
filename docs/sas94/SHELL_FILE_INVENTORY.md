# SAS 9.4 Shell — inventário de ficheiros por função

Na versão 5.2, estas regras definem os ficheiros conhecidos. A descoberta inicial também inventaria componentes e ficheiros fora deste catálogo, sem filtro por Tier; ver [DISCOVERY_COMPONENTS.md](DISCOVERY_COMPONENTS.md).

Este documento descreve o catálogo consumido por `collect_sas94.sh`: [file_catalog.tsv](../../collectors/sas94/file_catalog.tsv). Contém **202 regras**, com identificador estável, funções, raiz, padrão relativo, parser, necessidade, sensibilidade e finalidade. Não é uma lista de caminhos assumidos como existentes. A execução regista os caminhos absolutos que encontrou e as regras a que correspondem.

As raízes são confirmadas pelo operador: `[ConfigRoot]` é o nível SAS, por exemplo `/opt/sas/config/Lev1`; `[SASHome]` é a instalação, `[Depot]` o depot e `[GridRoot]` a configuração LSF. `SASApp` e `SASMeta` são exemplos; os padrões com `*` permitem outros nomes de contextos. O `*` é aplicado aos nomes relativos obtidos numa pesquisa limitada, podendo abranger separadores dentro da raiz. Não autoriza percorrer outros filesystems através de links. O plano pode ser um ficheiro escolhido diretamente. Logs e diretórios adicionais são raízes explícitas independentes.

`all` significa que a regra partilhada é aplicável a qualquer função selecionada. `component` significa esperado **quando esse componente existe**, e não que todos os caminhos alternativos sejam obrigatórios. `topology` indica variantes dependentes da instalação. A ausência de uma alternativa não comprova uma instalação incompleta.

## Validação e comportamento comum a cada regra

Para **cada entrada da matriz**: verificar caminho absoluto, ausência de links simbólicos no caminho e nos seus pais, existência de ficheiro regular e permissões. O conteúdo só é lido se a política permitir e os limites forem respeitados. Se não existir ou não for legível, registar `not_available` com a razão e continuar. Se exceder limites, conservar inventário e registar `partial`. Nenhum parser executa texto do ficheiro nem resolve includes como comandos.

O inventário inclui caminho, regra/função, tamanho quando acessível, política e estado. Quando há leitura e ferramenta SHA-256 disponível, regista-se o hash do conteúdo lido. Ficheiros de chaves, keystores, stashes, repositórios e programas sem parser ficam apenas inventariados; não se lê o conteúdo para calcular um hash. O SHA-256 não autentica a origem do servidor.

Não se copia nenhum dos ficheiros de instalação abaixo integralmente para o pacote. Conservam-se projeções estruturadas permitidas, localizador/campo/linha, servidor e data da observação. Credenciais, chaves privadas, códigos de autorização SID, valores opacos e campos não reconhecidos são omitidos. Uma configuração legível não prova que esteja ativa.

## Bibliotecas e diretórios de arranque

Quatro regras estreitas acrescentadas em dezembro de 2026 projetam somente
atribuições, relações de source e mudanças de diretório de
`*/appservercontext_env.sh`, `*/appservercontext_env_usermods.sh`,
`level_env_usermods.sh` e `hadoop_env.sh` para resolver as bibliotecas da secção
5.1. O parser `shell_env` conserva uma avaliação de completude e uma cadeia
tipada. `library_locations.py` consome-a exclusivamente com contexto Metadata,
host e captura compatíveis. Observações de existência resolvem ramos
condicionais sem executar scripts, tanto no modo extracts como original.

Não se recolhem dados de bibliotecas, credenciais ou logs para este fim. Os
limites de leitura e hashes existentes aplicam-se; fontes desconhecidas, ausentes
ou parciais impedem apenas a resolução da base. Ver [LIBRARIES](LIBRARIES.md).

## Ciclo de vida e prioridade

As regras interpretam apenas configurações candidatas a atuais. Sampleplans, templates distribuídos, variantes históricas reconhecidas e recursos web adiados conservam inventário/estado parcial sem fornecer configuração ativa ou assinaturas de componentes. A política não prova a idade/atividade de um ficheiro. As fronteiras de payload são específicas do Web Application Server; não excluem genericamente qualquer pasta chamada `work`, `resources` ou `lib`. Ver [revisão All-in-One](ALLINONE_INVENTORY_VALIDATION.md).

## Limites de pesquisa e logs

Por omissão: 5 000 entradas globais, profundidade 8, até 8 MiB por ficheiro interpretado e 64 MiB de conteúdo total. A fila comum alterna raízes/diretórios a cada 128 entradas por diretoria; o limite de tempo conta a pesquisa ativa por raiz. Um caminho ou ficheiro excluído por limite não é apresentado como inspecionado integralmente.

Para logs: **últimos 7 dias segundo o mtime do filesystem**, até **2 MiB por ficheiro** e **16 MiB no conjunto dos logs**. O mtime não é a data de instalação nem a data necessariamente declarada nas mensagens. Logs antigos ou demasiado grandes ficam apenas no inventário, com motivo explícito; não se lê uma cauda sem contexto como se fosse o ficheiro completo. Os padrões concretos estão nas tabelas por função e na tabela dos logs adicionais.

O parser reconhece ERROR, WARNING, WARN e FATAL no início da linha, eventualmente depois de timestamp numérico ISO/convencional ou entre colchetes. `WARN` é normalizado para WARNING. Guarda contagens e até **1 000 posições `{severity,line}` por ficheiro**, sem mensagens, utilizadores, SQL, payloads, stack traces ou outras linhas brutas. Se houver mais posições, as contagens permanecem referentes ao ficheiro aceite e a lista fica marcada como limitada. Formatos diferentes podem não ser reconhecidos; a política é declarada no registo. Nem a presença nem a ausência destes tokens comprovam funcionamento ou sucesso da instalação. Logs comprimidos não são descomprimidos automaticamente.

## Interpretação suportada e limites

- CFG/CONF/properties/response: chaves permitidas para caminhos, portas, opções SAS, TLS/autenticação e escolhas SDW. Propriedades com continuação e escapes Unicode são tratadas sem executar conteúdo; caminhos Windows literais não são convertidos em escapes. Campos desconhecidos/secretos são contabilizados como omitidos. Não existe resolução dinâmica de macros, variáveis ou includes.
- Shell (`shell_env`): os ficheiros de ambiente reconhecidos são lidos para extrair atribuições literais permitidas de SAS/Java, diretórios, bibliotecas e opções JVM selecionadas, com a linha de origem. Não se executam comandos, funções, `source`, `eval`, substituições ou expansões. Expressões dinâmicas, variáveis desconhecidas e parâmetros sensíveis ficam omitidos e assinalados; os valores são configuração escrita, não prova do ambiente efetivo de um processo.
- Java wrapper (`java_wrapper`): propriedades literais permitidas de `wrapper.conf`, incluindo caminho Java, memória e argumentos JVM selecionados. Não se executam comandos do wrapper nem se expandem variáveis; parâmetros desconhecidos ou com credenciais são omitidos e assinalados.
- `install.properties`: propriedades técnicas permitidas, incluindo SASHome, diretório/nível de configuração e propriedades reconhecidas de hosts/portas. A regra não pressupõe um schema de produtos/versões não demonstrado. Campos desconhecidos ou inseguros tornam o resultado parcial; não há exportação cega de pares chave/valor.
- XML: projeção de atributos com validação léxica, aspas, entidades XML básicas/numericamente representadas, comentários e estrutura de fecho. Registry, plano, Connector, appender, atributos OMA e os atributos `path`/`docBase` do `Context` raiz reconhecidos são mapeados. `Resource`/`Valve` não fornecem credenciais nem novos endpoints. Configurações técnicas não interpretadas, mesmo num componente conhecido, ficam parciais (`unparsed_configuration`). **Não é um parser XML geral**: DTD, entidades externas/personalizadas, CDATA, namespaces e instruções de processamento não suportadas produzem estado indisponível; nenhum facto parcial de XML malformado é publicado. Limites internos: 100 000 elementos/profundidade 64, além dos limites de ficheiro.
- Certificados: até 20 blocos PEM públicos e fallback DER quando OpenSSL existir. Referências literais absolutas em `SSLCALISTLOC`, `SSLCERTLOC`, `SSLCertificateFile`, `SSLCACertificateFile` e `Connector/@certificateFile` podem acrescentar alvos fora das raízes iniciais; aplicam-se as mesmas validações/limites. Macros, caminhos relativos, chaves/keystores e links não são seguidos. Não se valida handshake ou confiança da cadeia.
- Texto: UTF-8/ASCII. UTF-16, bytes inválidos e controlos não suportados ficam indisponíveis, sem conversão silenciosa. Uma conversão autorizada e identificada pode ser feita depois no ambiente de análise; não exige software no servidor.
- Autoexec: só referências `%include` e `LIBNAME` com caminhos literais reconhecidos. Includes são referências, não são carregados. Expressões/macros e engines com credenciais não são avaliados. Configurações por macro continuam por determinar.
- LSF: parâmetros selecionados e tabelas simples conhecidas de hosts/grupos/tipos/modelos/recursos/cluster. Linhas com cardinalidade não reconhecida ficam assinaladas; hooks `PRE_EXEC`, `POST_EXEC`, `JOB_STARTER` e afins são omitidos. Comandos LSF de consulta pertencem à etapa operacional, separada desta leitura de configuração.
- SID: site, plataforma, datas, ordem/release e produtos legíveis do tletter, com linhas de origem. Não exporta autorização/CPU/MODEL e não identifica a licença fornecida como aplicada a uma máquina. Datas contraditórias não são resolvidas por escolher a última.
- PAM: tipo, controlo simples, módulo e referências `include`/`substack`, sem abrir os alvos. Argumentos nunca são exportados; sintaxe avançada de controlo fica parcial.
- Apache: diretivas e endpoints permitidos em CONF/TXT. URLs com credenciais, query ou fragmentos não são exportados. Includes são referências, não são resolvidos nem comprovam atividade.
- PostgreSQL: parâmetros permitidos; `primary_conninfo`, comandos de arquivo e chaves privadas são omitidos. `pg_hba` preserva regras tipadas e quoting, mas omite todas as opções de autenticação; `pg_ident` interpreta mapeamentos literais, deixando regex como parcial.
- Linux limits/nsswitch: limites e ordem de serviços configurados; não são medidas dos limites efetivos da sessão nem testes de resolução de identidades.

## Configuração partilhada e ficheiros sensíveis

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `level_cfg` / `sasv9.cfg` | `[ConfigRoot]/sasv9.cfg` | all | Level configuration and parent references | Se componente existir | Sim | Chaves permitidas; original não copiado |
| `level_usermods` / `sasv9_usermods.cfg` | `[ConfigRoot]/sasv9_usermods.cfg` | all | Level options selected by administrator | Opcional | Sim | Chaves permitidas; original não copiado |
| `level_servers` / `sas.servers` | `[ConfigRoot]/sas.servers` | all | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `level_env` / `level_env.sh` | `[ConfigRoot]/level_env.sh` | all | Literal permitted SAS environment assignments; never sourced or executed | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `config_crt` / `*.crt` | `[ConfigRoot]/*.crt` | all | Public certificate metadata within confirmed configuration root | Opcional | Certificado público; metadados operacionais | Metadados públicos via OpenSSL; chaves não exportadas |
| `config_cer` / `*.cer` | `[ConfigRoot]/*.cer` | all | Public DER or PEM certificate metadata | Opcional | Certificado público; metadados operacionais | Metadados públicos via OpenSSL; chaves não exportadas |
| `config_pem` / `*.pem` | `[ConfigRoot]/*.pem` | all | Public certificate blocks only; no private-key material | Opcional | Sim | Metadados públicos via OpenSSL; chaves não exportadas |
| `config_private_key` / `*.key` | `[ConfigRoot]/*.key` | all | Private key path metadata only; contents never opened or copied | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `config_keystore` / `*.jks` | `[ConfigRoot]/*.jks` | all | Truststore or keystore file metadata only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `config_pkcs12` / `*.p12` | `[ConfigRoot]/*.p12` | all | PKCS12 file metadata only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `config_pfx` / `*.pfx` | `[ConfigRoot]/*.pfx` | all | PFX file metadata only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `config_kdb` / `*.kdb` | `[ConfigRoot]/*.kdb` | all | Key database metadata only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `config_stash` / `*.stash` | `[ConfigRoot]/*.stash` | all | Credential stash metadata only; contents never opened | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `utility_configuration` / `Utilities/*.configuration.properties` | `[ConfigRoot]/Utilities/*.configuration.properties` | all | Recorded Deployment Wizard settings; allowed properties only | Opcional | Sim | Chaves permitidas; original não copiado |
| `utility_configuration_shared` / `Utilities/configuration.properties` | `[ConfigRoot]/Utilities/configuration.properties` | all | Recorded shared configuration properties; not operational validation | Opcional | Sim | Chaves permitidas; original não copiado |
| `utility_metadata_connection` / `Utilities/metadata.connection.properties` | `[ConfigRoot]/Utilities/metadata.connection.properties` | all | Permitted Metadata host port repository references; credentials omitted | Opcional | Sim | Chaves permitidas; original não copiado |
| `utility_plan_variants` / `Utilities/plan*.xml` | `[ConfigRoot]/Utilities/plan*.xml` | all | Dated configuration plan copies; planned facts only | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `utility_config_bundle` / `Utilities/configBundle.xml` | `[ConfigRoot]/Utilities/configBundle.xml` | all | Strict selected XML fields; unsupported schemas remain partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `config_metadata_connection` / `metadataConfig.xml` | `[ConfigRoot]/metadataConfig.xml` | metadata | Level Metadata connection fields; authentication secrets omitted | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `deployment_component_xml` / `AppData/DeploymentMetadata/*/*_SoftwareComponent.xml` | `[ConfigRoot]/AppData/DeploymentMetadata/*/*_SoftwareComponent.xml` | all | Recorded deployment metadata XML; unsupported fields do not become installed product facts | Opcional | Sim | Atributos dos formatos suportados; original não copiado |

## Compute, Workspace, Pooled Workspace, Stored Process e Batch

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `context_cfg` / `*/sasv9.cfg` | `[ConfigRoot]/*/sasv9.cfg` | compute, workspace, stored-process | Configured application context SAS options | Se componente existir | Sim | Chaves permitidas; original não copiado |
| `context_usermods` / `*/sasv9_usermods.cfg` | `[ConfigRoot]/*/sasv9_usermods.cfg` | compute, workspace, stored-process | Configured application context overrides | Opcional | Sim | Chaves permitidas; original não copiado |
| `workspace_cfg` / `*/WorkspaceServer/sasv9.cfg` | `[ConfigRoot]/*/WorkspaceServer/sasv9.cfg` | compute, workspace | Workspace SAS options and paths | Se componente existir | Sim | Chaves permitidas; original não copiado |
| `workspace_usermods` / `*/WorkspaceServer/sasv9_usermods.cfg` | `[ConfigRoot]/*/WorkspaceServer/sasv9_usermods.cfg` | compute, workspace | Workspace SAS option overrides | Opcional | Sim | Chaves permitidas; original não copiado |
| `workspace_autoexec` / `*/WorkspaceServer/autoexec*.sas` | `[ConfigRoot]/*/WorkspaceServer/autoexec*.sas` | compute, workspace | Only safe literal LIBNAME and include references; never execute | Opcional | Sim | Só LIBNAME/include literais; programa não executado/copiado |
| `workspace_start` / `*/WorkspaceServer/WorkspaceServer*.sh` | `[ConfigRoot]/*/WorkspaceServer/WorkspaceServer*.sh` | compute, workspace | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Se componente existir | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `workspace_log_config` / `*/WorkspaceServer/logconfig*.xml` | `[ConfigRoot]/*/WorkspaceServer/logconfig*.xml` | compute, workspace | Workspace logging destinations | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `workspace_logs` / `*/WorkspaceServer/Logs/*.log` | `[ConfigRoot]/*/WorkspaceServer/Logs/*.log` | compute, workspace | Recent bounded Workspace log observations | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `pooled_cfg` / `*/PooledWorkspaceServer/sasv9*.cfg` | `[ConfigRoot]/*/PooledWorkspaceServer/sasv9*.cfg` | compute, workspace | Pooled Workspace options and paths | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `pooled_autoexec` / `*/PooledWorkspaceServer/autoexec*.sas` | `[ConfigRoot]/*/PooledWorkspaceServer/autoexec*.sas` | compute, workspace | Pooled Workspace literal library and include references | Depende da topologia/versão | Sim | Só LIBNAME/include literais; programa não executado/copiado |
| `pooled_start` / `*/PooledWorkspaceServer/PooledWorkspaceServer*.sh` | `[ConfigRoot]/*/PooledWorkspaceServer/PooledWorkspaceServer*.sh` | compute, workspace | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Depende da topologia/versão | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `pooled_log_config` / `*/PooledWorkspaceServer/logconfig*.xml` | `[ConfigRoot]/*/PooledWorkspaceServer/logconfig*.xml` | compute, workspace | Pooled Workspace logging destinations | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `pooled_logs` / `*/PooledWorkspaceServer/Logs/*.log` | `[ConfigRoot]/*/PooledWorkspaceServer/Logs/*.log` | compute, workspace | Recent bounded Pooled Workspace logs | Depende da topologia/versão | Sim | Contagens/posições por linha; mensagens não exportadas |
| `stored_cfg` / `*/StoredProcessServer/sasv9*.cfg` | `[ConfigRoot]/*/StoredProcessServer/sasv9*.cfg` | compute, stored-process | Stored Process Server options and paths | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `stored_autoexec` / `*/StoredProcessServer/autoexec*.sas` | `[ConfigRoot]/*/StoredProcessServer/autoexec*.sas` | compute, stored-process | Stored Process literal library and include references | Depende da topologia/versão | Sim | Só LIBNAME/include literais; programa não executado/copiado |
| `stored_start` / `*/StoredProcessServer/StoredProcessServer*.sh` | `[ConfigRoot]/*/StoredProcessServer/StoredProcessServer*.sh` | compute, stored-process | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Depende da topologia/versão | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `stored_log_config` / `*/StoredProcessServer/logconfig*.xml` | `[ConfigRoot]/*/StoredProcessServer/logconfig*.xml` | compute, stored-process | Stored Process logging destinations | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `stored_logs` / `*/StoredProcessServer/Logs/*.log` | `[ConfigRoot]/*/StoredProcessServer/Logs/*.log` | compute, stored-process | Recent bounded Stored Process logs | Depende da topologia/versão | Sim | Contagens/posições por linha; mensagens não exportadas |
| `batch_cfg` / `*/BatchServer/sasv9*.cfg` | `[ConfigRoot]/*/BatchServer/sasv9*.cfg` | compute | Batch Server SAS options and paths | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `batch_autoexec` / `*/BatchServer/autoexec*.sas` | `[ConfigRoot]/*/BatchServer/autoexec*.sas` | compute | Batch literal library and include references | Depende da topologia/versão | Sim | Só LIBNAME/include literais; programa não executado/copiado |
| `batch_start` / `*/BatchServer/*BatchServer*.sh` | `[ConfigRoot]/*/BatchServer/*BatchServer*.sh` | compute | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Depende da topologia/versão | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `batch_log_config` / `*/BatchServer/logconfig*.xml` | `[ConfigRoot]/*/BatchServer/logconfig*.xml` | compute | Batch logging destinations | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `batch_logs` / `*/BatchServer/Logs/*.log` | `[ConfigRoot]/*/BatchServer/Logs/*.log` | compute | Recent bounded Batch logs | Depende da topologia/versão | Sim | Contagens/posições por linha; mensagens não exportadas |
| `context_autoexec` / `*/appserver_autoexec*.sas` | `[ConfigRoot]/*/appserver_autoexec*.sas` | all | Literal application-context library and include references; never execute | Opcional | Sim | Só LIBNAME/include literais; programa não executado/copiado |
| `batch_sasbatch_start` / `*/BatchServer/sasbatch*.sh` | `[ConfigRoot]/*/BatchServer/sasbatch*.sh` | compute | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Depende da topologia/versão | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |

## Metadata Server

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `metadata_oma` / `SASMeta/MetadataServer/omaconfig.xml` | `[ConfigRoot]/SASMeta/MetadataServer/omaconfig.xml` | metadata | OMA properties and permitted port repository references | Se componente existir | Sim | Atributos dos formatos suportados; original não copiado |
| `metadata_oma_variant` / `*/MetadataServer/omaconfig.xml` | `[ConfigRoot]/*/MetadataServer/omaconfig.xml` | metadata | Metadata context with a nonstandard context name | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `metadata_cfg` / `SASMeta/MetadataServer/sasv9.cfg` | `[ConfigRoot]/SASMeta/MetadataServer/sasv9.cfg` | metadata | Metadata SAS startup configuration | Se componente existir | Sim | Chaves permitidas; original não copiado |
| `metadata_usermods` / `SASMeta/MetadataServer/sasv9_usermods.cfg` | `[ConfigRoot]/SASMeta/MetadataServer/sasv9_usermods.cfg` | metadata | Metadata configured overrides | Opcional | Sim | Chaves permitidas; original não copiado |
| `metadata_start` / `*/MetadataServer/MetadataServer.sh` | `[ConfigRoot]/*/MetadataServer/MetadataServer.sh` | metadata | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Se componente existir | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `metadata_start_usermods` / `*/MetadataServer/MetadataServer_usermods.sh` | `[ConfigRoot]/*/MetadataServer/MetadataServer_usermods.sh` | metadata | Literal permitted Metadata launcher environment overrides; no script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `metadata_log_config` / `*/MetadataServer/logconfig*.xml` | `[ConfigRoot]/*/MetadataServer/logconfig*.xml` | metadata | Configured appenders and log destinations | Se componente existir | Sim | Atributos dos formatos suportados; original não copiado |
| `metadata_repositories` / `*/MetadataServer/MetadataRepositories/*` | `[ConfigRoot]/*/MetadataServer/MetadataRepositories/*` | metadata | Repository file inventory only; no repository data copied | Depende da topologia/versão | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `metadata_rposmgr` / `*/MetadataServer/rposmgr/*` | `[ConfigRoot]/*/MetadataServer/rposmgr/*` | metadata | Repository manager file inventory only | Depende da topologia/versão | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `metadata_logs` / `*/MetadataServer/Logs/*.log` | `[ConfigRoot]/*/MetadataServer/Logs/*.log` | metadata | Recent bounded Metadata severity counts and line references | Se componente existir | Sim | Contagens/posições por linha; mensagens não exportadas |
| `metadata_backup_configuration` / `*/MetadataServer/Backups/MetadataServerBackupConfiguration.xml` | `[ConfigRoot]/*/MetadataServer/Backups/MetadataServerBackupConfiguration.xml` | metadata | Backup policy XML; selected attributes only and no backup payloads | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `metadata_backup_manifest` / `*/MetadataServer/MetadataServerBackupManifest.xml` | `[ConfigRoot]/*/MetadataServer/MetadataServerBackupManifest.xml` | metadata | Backup manifest selected fields; does not prove a restore test | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `metadata_trust_peers` / `*/MetadataServer/trustedPeers.xml` | `[ConfigRoot]/*/MetadataServer/trustedPeers.xml` | metadata | Selected trust configuration XML; unsupported structures partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `metadata_admin_users` / `*/MetadataServer/adminUsers.txt` | `[ConfigRoot]/*/MetadataServer/adminUsers.txt` | metadata | Administrative identity file inventory only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `metadata_trusted_users` / `*/MetadataServer/trustedUsers.txt` | `[ConfigRoot]/*/MetadataServer/trustedUsers.txt` | metadata | Trusted identity file inventory only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `metadata_cluster_xml` / `*/MetadataServer/LBConfigNoCluster.xml` | `[ConfigRoot]/*/MetadataServer/LBConfigNoCluster.xml` | metadata | Strict Metadata cluster configuration projection; unsupported fields remain partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |

## Object Spawner

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `spawner_start` / `ObjectSpawner/ObjectSpawner*.sh` | `[ConfigRoot]/ObjectSpawner/ObjectSpawner*.sh` | compute, object-spawner | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Se componente existir | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `spawner_cfg` / `ObjectSpawner/*.cfg` | `[ConfigRoot]/ObjectSpawner/*.cfg` | compute, object-spawner | Recognized Object Spawner option files | Opcional | Sim | Chaves permitidas; original não copiado |
| `spawner_metadata` / `ObjectSpawner/metadataConfig.xml` | `[ConfigRoot]/ObjectSpawner/metadataConfig.xml` | compute, object-spawner | Metadata connection properties; authentication secrets excluded | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `spawner_omr` / `ObjectSpawner/omrconfig.xml` | `[ConfigRoot]/ObjectSpawner/omrconfig.xml` | compute, object-spawner | Alternative Metadata connection configuration | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `spawner_log_config` / `ObjectSpawner/logconfig*.xml` | `[ConfigRoot]/ObjectSpawner/logconfig*.xml` | compute, object-spawner | Object Spawner logging destinations | Se componente existir | Sim | Atributos dos formatos suportados; original não copiado |
| `spawner_logs` / `ObjectSpawner/Logs/*.log` | `[ConfigRoot]/ObjectSpawner/Logs/*.log` | compute, object-spawner | Recent bounded Spawner logs | Se componente existir | Sim | Contagens/posições por linha; mensagens não exportadas |

## Middle Tier e SAS Web Server

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `web_server_xml` / `Web/WebAppServer/SASServer*/conf/server.xml` | `[ConfigRoot]/Web/WebAppServer/SASServer*/conf/server.xml` | middle-tier | SAS Web Application Server connectors ports TLS references | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `web_context_xml` / `Web/WebAppServer/SASServer*/conf/context.xml` | `[ConfigRoot]/Web/WebAppServer/SASServer*/conf/context.xml` | middle-tier | Recognized context properties only; resource passwords excluded | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `web_catalina` / `Web/WebAppServer/SASServer*/conf/catalina.properties` | `[ConfigRoot]/Web/WebAppServer/SASServer*/conf/catalina.properties` | middle-tier | Permitted paths and network properties | Opcional | Sim | Chaves permitidas; original não copiado |
| `web_jvm` / `Web/WebAppServer/SASServer*/bin/setenv.sh` | `[ConfigRoot]/Web/WebAppServer/SASServer*/bin/setenv.sh` | middle-tier | Literal permitted Java paths and selected JVM settings; no variable expansion or execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `web_app_start` / `Web/WebAppServer/SASServer*/bin/*.sh` | `[ConfigRoot]/Web/WebAppServer/SASServer*/bin/*.sh` | middle-tier | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Depende da topologia/versão | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `web_app_logs` / `Web/WebAppServer/SASServer*/logs/*.log` | `[ConfigRoot]/Web/WebAppServer/SASServer*/logs/*.log` | middle-tier | Recent bounded Web Application Server logs | Depende da topologia/versão | Sim | Contagens/posições por linha; mensagens não exportadas |
| `web_app_out` / `Web/WebAppServer/SASServer*/logs/*.out` | `[ConfigRoot]/Web/WebAppServer/SASServer*/logs/*.out` | middle-tier | Recent bounded application standard-output logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `web_application_logs` / `Web/Logs/SASServer*/*.log` | `[ConfigRoot]/Web/Logs/SASServer*/*.log` | middle-tier | Recent SAS web application logs in alternate layout | Depende da topologia/versão | Sim | Contagens/posições por linha; mensagens não exportadas |
| `web_sas_properties` / `Web/Common/*.properties` | `[ConfigRoot]/Web/Common/*.properties` | middle-tier | Recognized shared web configuration properties | Opcional | Sim | Chaves permitidas; original não copiado |
| `web_app_properties` / `Web/WebAppServer/SASServer*/conf/*.properties` | `[ConfigRoot]/Web/WebAppServer/SASServer*/conf/*.properties` | middle-tier | Recognized web server property files | Opcional | Sim | Chaves permitidas; original não copiado |
| `httpd_main` / `Web/WebServer/conf/httpd.conf` | `[ConfigRoot]/Web/WebServer/conf/httpd.conf` | middle-tier, web | HTTP Listen ServerName and TLS directives | Depende da topologia/versão | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `httpd_extra` / `Web/WebServer/conf/extra/*.conf` | `[ConfigRoot]/Web/WebServer/conf/extra/*.conf` | middle-tier, web | Recognized included HTTP configuration directives | Opcional | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `httpd_sas` / `Web/WebServer/conf/sas.conf` | `[ConfigRoot]/Web/WebServer/conf/sas.conf` | middle-tier, web | Recognized SAS Web Server configuration | Opcional | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `httpd_start` / `Web/WebServer/bin/*.sh` | `[ConfigRoot]/Web/WebServer/bin/*.sh` | middle-tier, web | Literal permitted technical assignments in known SAS control source; commands and dynamic expressions omitted; never execute | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `httpd_logs` / `Web/WebServer/logs/*.log` | `[ConfigRoot]/Web/WebServer/logs/*.log` | middle-tier, web | Recent bounded HTTP error access or SSL log observations | Depende da topologia/versão | Sim | Contagens/posições por linha; mensagens não exportadas |
| `httpd_named_logs` / `Web/WebServer/logs/*_log` | `[ConfigRoot]/Web/WebServer/logs/*_log` | middle-tier, web | Apache error_log access_log naming variant | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `web_certificates` / `Web/*.crt` | `[ConfigRoot]/Web/*.crt` | middle-tier, web | Public certificate metadata only | Opcional | Certificado público; metadados operacionais | Metadados públicos via OpenSSL; chaves não exportadas |
| `web_certificates_pem` / `Web/*.pem` | `[ConfigRoot]/Web/*.pem` | middle-tier, web | Public CERTIFICATE blocks only; private key blocks never copied | Opcional | Sim | Metadados públicos via OpenSSL; chaves não exportadas |
| `web_keystores` / `Web/*.jks` | `[ConfigRoot]/Web/*.jks` | middle-tier, web | Truststore or keystore reference inventory only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `web_pkcs12` / `Web/*.p12` | `[ConfigRoot]/Web/*.p12` | middle-tier, web | PKCS12 file metadata only; never open or copy contents | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `web_environment` / `Web/Common/sas-environment.xml` | `[ConfigRoot]/Web/Common/sas-environment.xml` | middle-tier | Strict environment XML projection; unsupported namespaces partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `web_environment_published` / `Web/WebServer/htdocs/sas/sas-environment.xml` | `[ConfigRoot]/Web/WebServer/htdocs/sas/sas-environment.xml` | middle-tier, web | Published environment XML; no endpoint availability assertion | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `httpd_sas_fragments` / `Web/WebServer/conf/sas/*.txt` | `[ConfigRoot]/Web/WebServer/conf/sas/*.txt` | middle-tier, web | Literal proxy and balancer directives; credentials query strings and options omitted | Depende da topologia/versão | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `httpd_sas_includes` / `Web/WebServer/conf/sas/*.conf` | `[ConfigRoot]/Web/WebServer/conf/sas/*.conf` | middle-tier, web | Nested SAS Web Server directives and include references; never follow automatically | Opcional | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `httpd_common_fragments` / `Web/Common/WebServer/*.txt` | `[ConfigRoot]/Web/Common/WebServer/*.txt` | middle-tier, web | Generated common proxy fragments; recorded configuration not active include proof | Opcional | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `httpd_common_sas` / `Web/Common/WebServer/sas.conf` | `[ConfigRoot]/Web/Common/WebServer/sas.conf` | middle-tier, web | Common SAS Web Server include configuration | Opcional | Sim | Diretivas/endpoints permitidos; includes não resolvidos nem executados |
| `activemq_configuration` / `Web/activemq/conf/activemq.xml` | `[ConfigRoot]/Web/activemq/conf/activemq.xml` | middle-tier | Strict XML projection; namespaces or unsupported broker fields remain partial | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `activemq_credentials` / `Web/activemq/conf/credentials*.properties` | `[ConfigRoot]/Web/activemq/conf/credentials*.properties` | middle-tier | Credential store inventory only; contents never read | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `activemq_users` / `Web/activemq/conf/users.properties` | `[ConfigRoot]/Web/activemq/conf/users.properties` | middle-tier | Authentication user store inventory only; contents never read | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `activemq_groups` / `Web/activemq/conf/groups.properties` | `[ConfigRoot]/Web/activemq/conf/groups.properties` | middle-tier | Broker group store inventory only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `geode_cache_xml` / `Web/geode/config/cache.xml` | `[ConfigRoot]/Web/geode/config/cache.xml` | middle-tier | Strict cache XML projection; unsupported namespaces and fields partial | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `geode_properties` / `Web/geode/config/gemfire.properties` | `[ConfigRoot]/Web/geode/config/gemfire.properties` | middle-tier | Selected literal locator multicast and logging settings; no cluster changes | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `web_log4j_xml` / `Web/Common/LogConfig/*log4j*.xml` | `[ConfigRoot]/Web/Common/LogConfig/*log4j*.xml` | middle-tier | Selected XML logging destination fields; unsupported schemas partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `web_log4j2_xml` / `Web/*/log4j2.xml` | `[ConfigRoot]/Web/*/log4j2.xml` | middle-tier | Strict XML logging configuration projection within confirmed roots | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `remote_services_properties` / `Web/Applications/RemoteServices/*.properties` | `[ConfigRoot]/Web/Applications/RemoteServices/*.properties` | middle-tier | Permitted service properties; arbitrary JVM arguments not collected | Opcional | Sim | Chaves permitidas; original não copiado |
| `remote_services_xml` / `Web/Applications/RemoteServices/*.xml` | `[ConfigRoot]/Web/Applications/RemoteServices/*.xml` | middle-tier | Strict permitted service XML fields; unsupported namespaces partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `web_wrapper_config` / `Web/*/wrapper.conf` | `[ConfigRoot]/Web/*/wrapper.conf` | middle-tier | Literal permitted Java wrapper paths memory and selected JVM arguments; credentials and unknown parameters omitted | Opcional | Sim | Propriedades/argumentos JVM permitidos; credenciais e opções desconhecidas omitidas |
| `environment_manager_agent_properties` / `Web/SASEnvironmentManager/*/agent.properties` | `[ConfigRoot]/Web/SASEnvironmentManager/*/agent.properties` | middle-tier | Permitted agent host port and path properties only | Opcional | Sim | Chaves permitidas; original não copiado |
| `environment_manager_properties` / `Web/SASEnvironmentManager/*/sasev.properties` | `[ConfigRoot]/Web/SASEnvironmentManager/*/sasev.properties` | middle-tier | Permitted Environment Manager framework settings | Opcional | Sim | Chaves permitidas; original não copiado |
| `postgresql_config` / `WebInfrastructurePlatformDataServer/data/postgresql*.conf` | `[ConfigRoot]/WebInfrastructurePlatformDataServer/data/postgresql*.conf` | middle-tier | Selected PostgreSQL configuration and include references; never execute or resolve includes | Depende da topologia/versão | Sim | Parâmetros permitidos; sem comandos/conninfo/chaves ou resolução de includes |
| `postgresql_hba` / `WebInfrastructurePlatformDataServer/data/pg_hba.conf` | `[ConfigRoot]/WebInfrastructurePlatformDataServer/data/pg_hba.conf` | middle-tier | Authentication policy records with line source; options and embedded credentials omitted | Depende da topologia/versão | Sim | Regras tipadas; todas as opções de autenticação omitidas |
| `postgresql_ident` / `WebInfrastructurePlatformDataServer/data/pg_ident.conf` | `[ConfigRoot]/WebInfrastructurePlatformDataServer/data/pg_ident.conf` | middle-tier | Literal identity map entries; regex mappings remain partial | Opcional | Sim | Mapeamentos literais; expressões não suportadas ficam parciais |
| `web_external_context_xml` / `Web/WebAppServer/*/conf/Catalina/localhost/*.xml` | `[ConfigRoot]/Web/WebAppServer/*/conf/Catalina/localhost/*.xml` | middle-tier | External application Context path and docBase attributes; credentials and resource definitions omitted | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `content_repository_xml` / `AppData/SASContentServer/Repository/repository.xml` | `[ConfigRoot]/AppData/SASContentServer/Repository/repository.xml` | middle-tier | Content repository configuration only; no repository data or credentials copied | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `content_workspace_xml` / `AppData/SASContentServer/Repository/workspaces/*/workspace.xml` | `[ConfigRoot]/AppData/SASContentServer/Repository/workspaces/*/workspace.xml` | middle-tier | Content workspace configuration only; unknown namespaces or structures partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |

## Grid / LSF

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `grid_conf` / `lsf.conf` | `[GridRoot]/lsf.conf` | grid | LSF paths ports and selected cluster parameters | Se componente existir | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_shared` / `lsf.shared` | `[GridRoot]/lsf.shared` | grid | Selected LSF shared resource model type tables | Se componente existir | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_cluster` / `lsf.cluster.*` | `[GridRoot]/lsf.cluster.*` | grid | Selected configured cluster host group tables | Se componente existir | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_queues` / `lsb.queues` | `[GridRoot]/lsb.queues` | grid | Queue names and allowed non-executing settings | Depende da topologia/versão | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_queues_nested` / `*/lsb.queues` | `[GridRoot]/*/lsb.queues` | grid | Queue configuration under lsbatch cluster configdir | Depende da topologia/versão | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_hosts` / `lsb.hosts` | `[GridRoot]/lsb.hosts` | grid | Configured LSF batch host limits | Depende da topologia/versão | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_hosts_nested` / `*/lsb.hosts` | `[GridRoot]/*/lsb.hosts` | grid | Batch host configuration under cluster configdir | Depende da topologia/versão | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_params` / `lsb.params` | `[GridRoot]/lsb.params` | grid | Selected LSF batch configuration parameters | Depende da topologia/versão | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_params_nested` / `*/lsb.params` | `[GridRoot]/*/lsb.params` | grid | Batch parameters under cluster configdir | Depende da topologia/versão | Sim | Parâmetros/tabelas permitidos; hooks não executados |
| `grid_logs` / `*.log` | `[GridRoot]/*.log` | grid | Recent bounded Grid logs within the selected Grid root | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `grid_logs_nested` / `*/*.log` | `[GridRoot]/*/*.log` | grid | Recent bounded Grid logs in nested directories | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `sas_grid_cfg` / `*/GridServer/*.cfg` | `[ConfigRoot]/*/GridServer/*.cfg` | grid, compute | SAS Grid Server options and paths | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `sas_grid_usermods` / `*/GridServer/*usermods*.sh` | `[ConfigRoot]/*/GridServer/*usermods*.sh` | grid, compute | Literal permitted SAS Grid environment overrides; no hooks or script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `sas_grid_autoexec` / `*/GridServer/autoexec*.sas` | `[ConfigRoot]/*/GridServer/autoexec*.sas` | grid, compute | SAS Grid literal library and include references | Opcional | Sim | Só LIBNAME/include literais; programa não executado/copiado |

## SASHome, instalação, plano, responsefiles, depot e licenciamento

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `foundation_cfg` / `SASFoundation/9.4/sasv9.cfg` | `[SASHome]/SASFoundation/9.4/sasv9.cfg` | all | Foundation installation configuration | Se componente existir | Sim | Chaves permitidas; original não copiado |
| `foundation_nls` / `SASFoundation/9.4/nls/*/sasv9.cfg` | `[SASHome]/SASFoundation/9.4/nls/*/sasv9.cfg` | all | Locale-specific Foundation configuration | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `foundation_sas` / `SASFoundation/9.4/sas` | `[SASHome]/SASFoundation/9.4/sas` | all | SAS executable inventory; batch invocation separately authorized | Se componente existir | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `foundation_start` / `SASFoundation/9.4/bin/sasenv*` | `[SASHome]/SASFoundation/9.4/bin/sasenv*` | all | Literal permitted SAS Foundation environment settings; never sourced or executed | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `registry_xml` / `deploymntreg/registry.xml` | `[SASHome]/deploymntreg/registry.xml` | all | Recorded installed products versions maintenance and paths | Se componente existir | Sim | Atributos dos formatos suportados; original não copiado |
| `registry_xml_variant` / `SASDeploymentRegistry/9.4/registry.xml` | `[SASHome]/SASDeploymentRegistry/9.4/registry.xml` | all | Alternative SAS Deployment Registry location | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `registry_txt` / `deploymntreg/DeploymentRegistry.txt` | `[SASHome]/deploymntreg/DeploymentRegistry.txt` | all | Recorded text product versions and hotfix entries | Opcional | Sim | Produtos, versões e hotfixes reconhecidos |
| `registry_txt_variant` / `SASDeploymentRegistry/9.4/DeploymentRegistry.txt` | `[SASHome]/SASDeploymentRegistry/9.4/DeploymentRegistry.txt` | all | Alternative text deployment inventory | Opcional | Sim | Produtos, versões e hotfixes reconhecidos |
| `installation_logs` / `InstallMisc/InstallLogs/*.log` | `[SASHome]/InstallMisc/InstallLogs/*.log` | all | Recent bounded installation logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `deployment_logs` / `SASDeploymentManager/9.4/Logs/*.log` | `[SASHome]/SASDeploymentManager/9.4/Logs/*.log` | all | Recent bounded Deployment Manager logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `plan_selected` / `*` | `[Plano selecionado]` | all | Explicitly selected deployment plan; planned facts only | Depende da topologia/versão | Sim | Atributos dos formatos suportados; original não copiado |
| `config_plan` / `Utilities/DeploymentRegistry/plan.xml` | `[ConfigRoot]/Utilities/DeploymentRegistry/plan.xml` | all | Recognized configuration copy of a plan | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `config_responses` / `*.response` | `[ConfigRoot]/*.response` | all | Deployment Wizard selections; secrets excluded | Opcional | Sim | Chaves permitidas; original não copiado |
| `config_nested_responses` / `*/*.response` | `[ConfigRoot]/*/*.response` | all | Nested Deployment Wizard response files | Opcional | Sim | Chaves permitidas; original não copiado |
| `home_responses` / `*.response` | `[SASHome]/*.response` | all | Installation response files in SASHome root | Opcional | Sim | Chaves permitidas; original não copiado |
| `home_nested_responses` / `*/*.response` | `[SASHome]/*/*.response` | all | Nested installation response files | Opcional | Sim | Chaves permitidas; original não copiado |
| `depot_plan` / `plan.xml` | `[Depot]/plan.xml` | all | Depot deployment plan when present | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `depot_planfile` / `plan_files/*.xml` | `[Depot]/plan_files/*.xml` | all | Recognized depot plan variants | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `depot_sid` / `sid_files/*.txt` | `[Depot]/sid_files/*.txt` | all | Selected SID site validity and licensed product summaries | Depende da topologia/versão | Sim | Campos legíveis permitidos; códigos de autorização omitidos |
| `depot_sid_extension` / `sid_files/*.sid` | `[Depot]/sid_files/*.sid` | all | SID extension variant; selected labels only | Opcional | Sim | Campos legíveis permitidos; códigos de autorização omitidos |
| `depot_root_sid` / `SAS94_*.txt` | `[Depot]/SAS94_*.txt` | all | SAS94 SID distribution file at depot root | Opcional | Sim | Campos legíveis permitidos; códigos de autorização omitidos |
| `foundation_sasauth` / `SASFoundation/9.4/utilities/bin/sasauth.conf` | `[SASHome]/SASFoundation/9.4/utilities/bin/sasauth.conf` | all | Selected authentication methods and PAM service; no executable read or invocation | Opcional | Sim | Chaves permitidas; original não copiado |
| `foundation_sasauth_dbcs` / `SASFoundation/9.4/dbcs/utilities/bin/sasauth.conf` | `[SASHome]/SASFoundation/9.4/dbcs/utilities/bin/sasauth.conf` | all | DBCS selected authentication methods and PAM service | Opcional | Sim | Chaves permitidas; original não copiado |
| `foundation_auth_library` / `SASFoundation/9.4/*/authpam.so` | `[SASHome]/SASFoundation/9.4/*/authpam.so` | all | Authentication library file metadata only | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `foundation_auth_executable` / `SASFoundation/9.4/*/sasauth` | `[SASHome]/SASFoundation/9.4/*/sasauth` | all | SAS authentication executable metadata only; never invoked | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |

## Logs indicados pelo operador

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `extra_logs` / `*.log` | `[Logs selecionados]/*.log` | all | Operator-selected recent logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `extra_logs_nested` / `*/*.log` | `[Logs selecionados]/*/*.log` | all | Operator-selected nested recent logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `extra_out` / `*.out` | `[Logs selecionados]/*.out` | all | Operator-selected recent output logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |
| `extra_out_nested` / `*/*.out` | `[Logs selecionados]/*/*.out` | all | Operator-selected nested output logs | Opcional | Sim | Contagens/posições por linha; mensagens não exportadas |

## Diretórios adicionais indicados pelo operador

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `additional_registry` / `*registry.xml` | `[Adicional selecionado]/*registry.xml` | all | Operator-selected XML inventory copy; no inferred source-host ownership | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `additional_registry_text` / `*DeploymentRegistry.txt` | `[Adicional selecionado]/*DeploymentRegistry.txt` | all | Operator-selected text deployment inventory copy | Opcional | Sim | Produtos, versões e hotfixes reconhecidos |
| `additional_response` / `*.response` | `[Adicional selecionado]/*.response` | all | Operator-selected response files | Opcional | Sim | Chaves permitidas; original não copiado |
| `additional_plan` / `*plan*.xml` | `[Adicional selecionado]/*plan*.xml` | all | Operator-selected deployment plan copy | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `additional_server_xml` / `*server.xml` | `[Adicional selecionado]/*server.xml` | all | Operator-selected Web server connector configuration | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `additional_oma` / `*omaconfig.xml` | `[Adicional selecionado]/*omaconfig.xml` | all | Operator-selected Metadata OMA configuration | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `additional_logconfig` / `*logconfig*.xml` | `[Adicional selecionado]/*logconfig*.xml` | all | Operator-selected logging destinations | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `additional_cfg` / `*.cfg` | `[Adicional selecionado]/*.cfg` | all | Operator-selected SAS configuration files | Opcional | Sim | Chaves permitidas; original não copiado |
| `additional_conf` / `*.conf` | `[Adicional selecionado]/*.conf` | all | Operator-selected configuration files | Opcional | Sim | Chaves permitidas; original não copiado |
| `additional_properties` / `*.properties` | `[Adicional selecionado]/*.properties` | all | Operator-selected recognized properties | Opcional | Sim | Chaves permitidas; original não copiado |
| `additional_sid` / `*SAS94_*.txt` | `[Adicional selecionado]/*SAS94_*.txt` | all | Operator-selected SID file; not active licence proof | Opcional | Sim | Campos legíveis permitidos; códigos de autorização omitidos |
| `additional_sid_extension` / `*.sid` | `[Adicional selecionado]/*.sid` | all | Operator-selected SID extension variant | Opcional | Sim | Campos legíveis permitidos; códigos de autorização omitidos |
| `additional_cert` / `*.crt` | `[Adicional selecionado]/*.crt` | all | Operator-selected public certificate metadata | Opcional | Certificado público; metadados operacionais | Metadados públicos via OpenSSL; chaves não exportadas |
| `additional_cer` / `*.cer` | `[Adicional selecionado]/*.cer` | all | Operator-selected public DER or PEM certificate | Opcional | Certificado público; metadados operacionais | Metadados públicos via OpenSSL; chaves não exportadas |
| `additional_pem` / `*.pem` | `[Adicional selecionado]/*.pem` | all | Public certificate blocks only; no private-key material | Opcional | Sim | Metadados públicos via OpenSSL; chaves não exportadas |
| `additional_autoexec` / `*autoexec*.sas` | `[Adicional selecionado]/*autoexec*.sas` | all | Explicit literal autoexec projection; never executed | Opcional | Sim | Só LIBNAME/include literais; programa não executado/copiado |

## Autenticação Linux — alvos exatos

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `system_krb5` / `etc/krb5.conf` | `/etc/krb5.conf` | all | Selected Kerberos realm and KDC settings | Opcional | Sim | Chaves permitidas; original não copiado |
| `system_pam` / `etc/pam.d/sas` | `/etc/pam.d/sas` | all | PAM type control module only; no module arguments | Opcional | Sim | Tipo/controlo/módulo e referências include/substack; argumentos omitidos |
| `system_sssd` / `etc/sssd/sssd.conf` | `/etc/sssd/sssd.conf` | all | Selected identity provider and domain settings; passwords excluded | Opcional | Sim | Chaves permitidas; original não copiado |
| `system_pam_sasauth` / `etc/pam.d/sasauth` | `/etc/pam.d/sasauth` | all | SAS PAM modules and include references; arguments omitted | Opcional | Sim | Tipo/controlo/módulo e referências include/substack; argumentos omitidos |
| `system_pam_system_auth` / `etc/pam.d/system-auth` | `/etc/pam.d/system-auth` | all | Shared PAM module and include references; selected file is not proof of SAS usage | Opcional | Sim | Tipo/controlo/módulo e referências include/substack; argumentos omitidos |
| `system_pam_password_auth` / `etc/pam.d/password-auth` | `/etc/pam.d/password-auth` | all | Shared PAM module and include references; authentication secrets omitted | Opcional | Sim | Tipo/controlo/módulo e referências include/substack; argumentos omitidos |
| `system_limits` / `etc/security/limits.conf` | `/etc/security/limits.conf` | all | Selected configured account resource limits; not live effective limits | Opcional | Sim | Limites configurados; não comprova valores efetivos |
| `system_limits_fragments` / `etc/security/limits.d/*.conf` | `/etc/security/limits.d/*.conf` | all | One-level configured resource-limit fragments; no recursive system scan | Opcional | Sim | Limites configurados; não comprova valores efetivos |
| `system_nsswitch` / `etc/nsswitch.conf` | `/etc/nsswitch.conf` | all | Selected identity name-service order; no directory credentials | Opcional | Sim | Ordem de serviços configurada; não testa a resolução |
| `system_ldap` / `etc/openldap/ldap.conf` | `/etc/openldap/ldap.conf` | all | Selected LDAP URI base and CA references; bind credentials excluded | Opcional | Sim | Chaves permitidas; original não copiado |

## Scripts de arranque SysV — inventário de um nível

Estas duas regras olham apenas para entradas imediatas de `/etc/init.d`, sem percorrer `/` e sem ler/executar o script. São a alternativa de inventário para instalações que não usam unidades systemd. O estado do serviço permanece `not_queried`; a existência do script não prova que o serviço esteja ativo.

| Regra / padrão | Caminho procurado | Funções | Informação | Necessidade | Sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `system_sysv_sas` / `etc/init.d/*[sS][aA][sS]*` | `/etc/init.d/*[sS][aA][sS]*` | all | One-level SAS SysV launcher inventory; no content read or execution | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |
| `system_sysv_lsf` / `etc/init.d/*[lL][sS][fF]*` | `/etc/init.d/*[lL][sS][fF]*` | all | One-level LSF SysV launcher inventory; no content read or execution | Opcional | Sim | Só inventário; conteúdo não lido/copiado/executado |

## Visual Analytics AutoLoad

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `va_autoload_cfg` / `*/VisualAnalyticsAdministrator/AutoLoad*.cfg` | `[ConfigRoot]/*/VisualAnalyticsAdministrator/AutoLoad*.cfg` | visual-analytics, vaar | Selected AutoLoad SAS options; no scheduling or execution | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |
| `va_autoload_context_cfg` / `*/VisualAnalyticsAdministrator/*/AutoLoad*.cfg` | `[ConfigRoot]/*/VisualAnalyticsAdministrator/*/AutoLoad*.cfg` | visual-analytics, vaar | Selected SAS options for multiple AutoLoad contexts | Depende da topologia/versão | Sim | Chaves permitidas; original não copiado |

## Configuração de backup e políticas

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `backup_policy_xml` / `Backup/*.xml` | `[ConfigRoot]/Backup/*.xml` | all | Backup policy or status XML outside payload boundaries; unknown schema partial | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `backup_dropzone_xml` / `*/dropzone/*.xml` | `[ConfigRoot]/*/dropzone/*.xml` | all | Dropzone policy or manifest XML; no generic content exclusion | Opcional | Sim | Atributos dos formatos suportados; original não copiado |
| `deployment_tester_config_xml` / `DeploymentTesterServer/Config/Default*.xml` | `[ConfigRoot]/DeploymentTesterServer/Config/Default*.xml` | custom | Strict deployment-test configuration XML; definitions do not prove successful tests | Opcional | Sim | Atributos dos formatos suportados; original não copiado |

## Verificação BIC e âmbito de execução

Os 14 ficheiros originais BIC incluem um programa recebido do cliente com credencial literal. Esse programa nunca é executado nem incluído em derivados. Os **13 ficheiros não executáveis** são reconhecidos pelos parsers: cinco responsefiles, dois Registry XML, dois DeploymentRegistry TXT, dois SID, um plano e um log.

Os testes comparam o XML com uma leitura independente: **373 produtos e 158 hotfixes**; o plano tem **3 máquinas planeadas, 73 componentes de topo e 156 deployments**. Os inventários TXT contêm 375 produtos e 158 hotfixes; a diferença face ao XML é preservada, sem uma fonte substituir a outra. A origem física de cópias existentes não é deduzida pelo nome da pasta.

Estes testes comprovam parsing de ficheiros, não execução de SAS/Metadata/LSF. O inventário antecipado indica candidatos típicos; os caminhos e os estados de cada instalação só ficam estabelecidos quando o coletor corre nessa máquina.

## Complementos de cobertura v5.2

O nome `sasv9_local.cfg` já era reconhecido pelo fallback `sasv9*.cfg`; a regra explícita abaixo torna esse alvo visível na matriz. Os ficheiros `install.properties`, `sasenv_local`, `setenv.sh`, `level_env`, `wrapper.conf`, os scripts de controlo SAS conhecidos e os `*_usermods.sh` reconhecidos deixam de depender de uma classificação genérica de inventário. São lidos por parsers próprios/permitidos. Nomes de contextos ou níveis personalizados não impedem esta seleção.

| Regra / nome ou padrão | Caminho procurado | Funções | Objetivo / informação selecionada | Necessidade | Potencialmente sensível? | Política |
| --- | --- | --- | --- | --- | --- | --- |
| `level_env_nested` / `*/level_env*.sh` | `[ConfigRoot]/*/level_env*.sh` | all | Literal permitted level environment settings in nested or custom levels; never execute | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `workspace_environment_usermods` / `*/WorkspaceServer/WorkspaceServer_usermods.sh` | `[ConfigRoot]/*/WorkspaceServer/WorkspaceServer_usermods.sh` | compute,workspace | Literal permitted Workspace environment overrides; no script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `pooled_environment_usermods` / `*/PooledWorkspaceServer/PooledWorkspaceServer_usermods.sh` | `[ConfigRoot]/*/PooledWorkspaceServer/PooledWorkspaceServer_usermods.sh` | compute,workspace | Literal permitted pooled Workspace environment overrides; no script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `stored_environment_usermods` / `*/StoredProcessServer/StoredProcessServer_usermods.sh` | `[ConfigRoot]/*/StoredProcessServer/StoredProcessServer_usermods.sh` | compute,stored-process | Literal permitted Stored Process environment overrides; no script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `batch_environment_usermods` / `*/BatchServer/*usermods*.sh` | `[ConfigRoot]/*/BatchServer/*usermods*.sh` | compute | Literal permitted batch environment overrides; no script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `spawner_environment_usermods` / `*/ObjectSpawner/ObjectSpawner_usermods.sh` | `[ConfigRoot]/*/ObjectSpawner/ObjectSpawner_usermods.sh` | compute,object-spawner | Literal permitted Object Spawner environment overrides in nested roots; no script execution | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `foundation_local_cfg` / `SASFoundation/9.4/sasv9_local.cfg` | `[SASHome]/SASFoundation/9.4/sasv9_local.cfg` | all | Foundation local SAS options and literal path references | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |
| `foundation_root_environment` / `SASFoundation/9.4/sasenv*` | `[SASHome]/SASFoundation/9.4/sasenv*` | all | Literal permitted Foundation environment settings at installation root; never execute | Opcional | Sim | Atribuições literais permitidas; comandos omitidos e nunca executados |
| `home_install_properties` / `install.properties` | `[SASHome]/install.properties` | all | Recorded installation properties: permitted paths host ports and configuration level; not effective-runtime proof | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |
| `home_nested_install_properties` / `*/install.properties` | `[SASHome]/*/install.properties` | all | Nested recorded installation properties: permitted technical keys only; unknown properties explicitly partial | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |
| `config_install_properties` / `install.properties` | `[ConfigRoot]/install.properties` | all | Recorded installation properties: permitted paths host ports and configuration level; not effective-runtime proof | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |
| `config_nested_install_properties` / `*/install.properties` | `[ConfigRoot]/*/install.properties` | all | Nested recorded installation properties: permitted technical keys only; unknown properties explicitly partial | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |
| `depot_install_properties` / `install.properties` | `[Depot]/install.properties` | all | Recorded installation properties: permitted paths host ports and configuration level; not effective-runtime proof | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |
| `depot_nested_install_properties` / `*/install.properties` | `[Depot]/*/install.properties` | all | Nested recorded installation properties: permitted technical keys only; unknown properties explicitly partial | Opcional | Sim | Chaves permitidas; desconhecidas/segredos omitidos e estado parcial |

Além das regras, os nomes reconhecidos `sasenv`, `sasenv_local`, `sasenv_usermods` (com `.sh` opcional), `setenv.sh`, `level_env.sh`, `level_env_usermods.sh` e os overrides `MetadataServer`, `WorkspaceServer`, `PooledWorkspaceServer`, `StoredProcessServer`, `BatchServer`, `ObjectSpawner`, `GridServer` e `sasbatch` com sufixo `_usermods.sh` têm fallback para `shell_env` dentro das raízes pesquisadas. `install.properties` tem fallback para `properties`. Os nomes conhecidos de lançadores SAS (por exemplo `WorkspaceServer.sh`, `MetadataServer.sh`, `sasbatch.sh` e `sas.servers`) também recebem a leitura estática de atribuições permitidas. Um nome `.sh` arbitrário fora das regras de diretórios de controlo conhecidos não recebe esse parser automaticamente. `wrapper.conf` tem um parser dedicado `java_wrapper`. Chaves, credenciais, dados de repositório e históricos não são promovidos a configuração atual.

## O que permanece apenas inventariado e porquê

| Família / regras | Política atual | Limitação explícita |
| --- | --- | --- |
| Chaves, stashes, keystores, PKCS12 e KDB | Nome/tamanho, sem conteúdo nem hash de conteúdo | Conteúdo secreto não integra o pacote; certificados públicos têm tratamento separado |
| `metadata_repositories`, `metadata_rposmgr` | Inventário sem dados dos repositórios | Os objetos técnicos são consultados através da API Metadata autorizada |
| `metadata_admin_users`, `metadata_trusted_users`, ActiveMQ `credentials`, `users`, `groups` | Inventário sem conteúdo | Não exportar listas/armazenamentos de autenticação indiscriminadamente; não afirmar que foram interpretados |
| Executável `sas`, `sasauth`, bibliotecas binárias | Inventário; SAS batch é uma etapa autorizada separada | O conteúdo binário não é fonte de parâmetros textuais; `sasauth` nunca é invocado |
| Programas não reconhecidos e scripts SysV | Inventário; scripts de controlo SAS conhecidos usam `shell_env` | Lógica arbitrária de controlo não é interpretada nem executada; nomes de scripts não provam estado do serviço |
| Ficheiros/configurações desconhecidos | Inventário e limitação | Um componente conhecido com `.xml`, `.conf`, `.cfg` ou `.properties` sem parser permanece parcial; componentes desconhecidos não são declarados completos |
| Templates, sampleplans, cópias históricas e payloads adiados | Inventário/estado parcial segundo ciclo de vida | Não fornecem valores de configuração ativa e não constituem recolha exaustiva |

Esta distinção faz parte da validação de cobertura: encontrar um ficheiro e registar o seu tamanho não equivale a recolher os seus parâmetros. A recolha conserva o estado por ficheiro para separar conteúdo técnico extraído, omissões, erros e inventário apenas.

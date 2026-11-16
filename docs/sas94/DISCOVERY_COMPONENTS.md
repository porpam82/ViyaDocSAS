# Descoberta de componentes SAS 9.4

O coletor descobre componentes individuais dentro das raízes confirmadas pelo operador e dos caminhos locais obtidos por consultas de leitura. As funções escolhidas no menu orientam a confirmação do âmbito; não filtram antecipadamente o inventário. Não existe uma lista de combinações de topologias: Metadata, Compute, Web, Grid e restantes componentes podem coexistir em qualquer combinação.

O módulo [classify_sas94_components.awk](../../collectors/sas94/classify_sas94_components.awk) recebe observações estruturadas do [discovery_sas94.sh](../../collectors/sas94/discovery_sas94.sh). O AWK não percorre o filesystem, não abre os caminhos descobertos e não executa scripts da instalação. Os parsers limitados existentes continuam responsáveis pela interpretação dos ficheiros. O catálogo de regras mantém essa função; não define uma topologia obrigatória.

## Evidências e identificação

`identified` significa que foi observado um marcador técnico reconhecido. Os launchers reconhecidos podem fornecer campos literais selecionados; nunca são executados. A presença desse ficheiro não comprova o funcionamento do serviço. `candidate` significa que o nome ou a estrutura sugere um componente e exige confirmação. `unknown` preserva o que foi encontrado sem atribuir um produto por adivinhação.

| Tipo emitido | Marcadores reconhecidos em qualquer raiz confirmada | Interpretação |
| --- | --- | --- |
| `configuration_level` | `sas.servers`, `level_env.sh`; diretoria `LevN` | Os ficheiros identificam uma configuração; o nome `LevN` sozinho é candidato. Não exige `Lev1`. |
| `application_context` | Pai de uma instância Workspace, Pooled Workspace, Stored Process, Batch, OLAP ou Grid dentro da raiz descoberta | Agrupamento candidato; não substitui a identidade consultada no Metadata. |
| `metadata_server` | `omaconfig.xml`, `MetadataServer.sh`, `MetadataServer_usermods.sh` | Identificação por ficheiro; diretoria `MetadataServer` sozinha é candidata. |
| `workspace_server` | `WorkspaceServer.sh`, `WorkspaceServer_usermods.sh` | Funciona com nome arbitrário de contexto e de diretoria da instância. |
| `pooled_workspace_server` | `PooledWorkspaceServer.sh`, variante `_usermods.sh` | Instância independente do Workspace não pooled. |
| `stored_process_server` | `StoredProcessServer.sh`, variante `_usermods.sh` | Instância própria, sem executar o launcher. |
| `batch_server` | `BatchServer.sh`, `SASBatchServer.sh`, variantes `_usermods.sh` | Presença da configuração Batch; não valida jobs. |
| `object_spawner` | `ObjectSpawner.sh`, variante `_usermods.sh` | Não exige que a diretoria se chame `ObjectSpawner`. |
| `connect_server`, `connect_spawner`, `olap_server` | Launchers correspondentes `ConnectServer`, `ConnectSpawner`, `OLAPServer` | Os nomes correspondentes de diretoria, isolados, ficam candidatos. |
| `web_app_server` | `conf/server.xml` sob uma instância arbitrária; `bin/catalina.sh`; instância sob `WebAppServer` | `server.xml` ou estrutura sozinhos são candidatos. O launcher reconhecido reforça a identificação. Não exige `SASServer1_1`. |
| `web_server` | `httpd.conf`, normalmente em `conf/` | Configuração HTTP identificada; não comprova conectividade. |
| `web_database`, `cache_locator`, `jms_broker`, `deployment_agent` | Diretorias `WebInfrastructurePlatformDataServer`, `CacheLocator`, `JMSBroker`, `SASDeploymentAgent` | Apenas candidatos por nome até existir evidência adicional. |
| `postgresql_data_server` | `postgresql.conf`, variantes `.auto`/`.usermods`, `aacmndbsvrc.sh`, `dcmcomdsvrc.sh`; `pg_hba.conf`/`pg_ident.conf` como indícios candidatos | Reconhece instâncias com nomes personalizados em raízes/níveis distintos. Os nomes AAC/Decision Manager isolados são candidatos. WIP conserva `web_database`. Não conta bases internas nem confirma funcionamento. |
| `sas_grid_server` | `GridServer.sh`, variante `_usermods.sh`; diretoria `GridServer` | Configuração SAS Grid, distinta do estado observado no LSF. |
| `lsf_cluster` | `lsf.conf`, `lsf.shared`, `lsf.cluster.*` | Configuração partilhada. Não permite deduzir que a máquina é controlador ou nó de execução. |
| `lsf_control`, `lsf_execution` | Sinais de consultas/processos locais fornecidos pelo Shell, com origem explícita | Controlador e execução exigem evidência de comando. Um hint de ficheiro para estas funções é rejeitado. A força do sinal mantém-se `identified` ou `candidate`, conforme fornecida. |
| `visual_analytics`, `vaar`, `lasr_server` | Nomes reconhecidos de diretorias SAS Visual Analytics, VAAR e LASR; sinais locais adicionais | Diretorias sozinhas ficam candidatas. Produtos instalados ou planeados permanecem evidências distintas de um serviço local. |
| `sas_foundation` | `SASFoundation/9.4/sas`; diretoria `SASFoundation/9.4` | Ficheiro reconhecido ou diretoria candidata. A presença de Foundation não prova que exista um servidor Compute configurado. |
| Componentes adicionais v5.1 | `activemq`, `geode`, `SASEnvironmentManager`, `SASEnvironmentManagerAgent`, `SchedulingServer`, `DeploymentTesterServer`, `RemoteServices`, `SASInformationRetrievalStudioforSAS` e `VisualAnalyticsAdministrator` | Aliases observados no inventário; nomes isolados continuam candidatos. Launchers reconhecidos, incluindo `sasbatch.sh` e `IRStudio.sh`, não são executados. |
| `unknown` | Ramos e ficheiros sem assinatura suficiente | Preservados no inventário; sem execução ou atribuição especulativa de função. |

Os reconhecimentos de nome são comparados sem distinção de maiúsculas/minúsculas. Um contexto `Finance/blue` e outro `Warehouse/blue` recebem identidades diferentes. Instâncias em dois níveis ou duas raízes também ficam separadas. Nomes iguais não justificam fusões.

A descoberta de servidores PostgreSQL usa marcadores de configuração, não uma
lista fechada de nomes de ambientes. O tipo adicional usa a função `custom`, sem
atribuir automaticamente um tier; é incluído pelo âmbito adicional por omissão.
Instâncias encontradas, candidatos e bases internas são conceitos diferentes:
não há consultas SQL para enumerar bases, nem inspeção dos dados das tabelas.
Conexões a outros motores dependem da evidência SAS/Metadata recolhida.

Os diretórios internos de dados/WAL PostgreSQL são excluídos quando o marcador
`PG_VERSION` existe no diretório pai. O conteúdo de `PG_VERSION` não é lido.
Uma pasta genérica `data/base` sem esse marcador mantém a descoberta normal.

## Ficheiros, autorização e endpoints

O plano de recolha conserva o parser seguro escolhido pelo catálogo. Quando necessário, reconhece basenames concretos, como `sasv9*.cfg`, `omaconfig.xml`, `server.xml`, `httpd.conf`, `logconfig*.xml`, `DeploymentRegistry.txt`, ficheiros de configuração LSF e `autoexec*.sas`. O último utiliza apenas parsing literal; não é executado. Um nome genérico como `plugin.conf` ou `custom.xml`, sem regra previamente aplicável, fica apenas inventariado.

O papel usado para autorizar a recolha vem do **componente proprietário**, não da regra genérica do ficheiro. Por exemplo, `MetadataServer/sasv9.cfg` pertence a Metadata mesmo que também corresponda a uma regra antiga de configuração Compute. `configuration_level` e `sas_foundation` usam o papel partilhado `all`; `unknown` usa `custom`. A exclusão de componentes adicionais é registada e produz um estado parcial.

Processos, serviços e endpoints são associados pelo maior prefixo de caminho que termina numa fronteira de diretoria. Um caminho `/Finance/session-other` não corresponde a `/Finance/session`. Não se associa por semelhança de nome nem por um hostname mencionado no ficheiro. Quando dois tipos partilham o mesmo caminho, os links mantêm a ambiguidade explicitamente.

Os endpoints locais incluem apenas parâmetros permitidos, como `metaserver`, `metaport`, `Listen`, hostname/porta/protocolo configurados e atributos `port`, `protocol`, `address` de um Connector XML. O valor indica `configured_parameter` ou `configured_Connector`; não se constrói um URL nem se afirma que a porta está acessível. Cada observação conserva ficheiro, locator/campo XML, linha e SHA-256 quando calculado. O XML é validado antes de produzir estes links; XML malformado não publica endpoints parciais.

Os componentes consultados no Metadata usam a mesma chave `sas.components`, mas IDs e evidências separados. Caminhos Metadata não se tornam raízes locais para pesquisa. A identidade, localidade e visibilidade destas consultas estão descritas em [METADATA_DISCOVERY.md](METADATA_DISCOVERY.md).

## Estrutura e estados

Cada facto `sas.components` contém `id`, `name`, `type`, `role`, `host`, `evidence_kind`, `locality`, `scan_root_eligible`, `paths`, arrays `files`, `logs`, `processes`, `services`, `endpoints`, `sources`, estados de identificação/recolha, contagens e limitações. O namespace de identificação local é `filesystem:<comprimento-host>:<host>:<comprimento-raiz>:<raiz>:<tipo>`. É uma identidade descritiva, não um hash nem uma assinatura de autenticidade.

`paths.root` identifica o componente nas evidências; `scan_root` conserva a fronteira efetivamente percorrida. `installation` e `configuration` só são preenchidos no modo live a partir de raízes tipadas `sas_home` e `config`. Cópias em raízes `additional`, e todos os casos offline, mantêm esses dois campos nulos. `level` e `context` indicam a estrutura observada, sem substituir uma consulta Metadata.

Sem resultados de recolha, `collection_status` fica `not_available`. Os outcomes efetivos podem produzir `completed`, `partial`, `failed` ou `not_available`. Componentes candidatos ou desconhecidos não ficam completos apenas porque o inventário dos ficheiros terminou. O estado não é uma avaliação de saúde da instalação.

| Limite do classificador | Valor por omissão | Comportamento |
| --- | ---: | --- |
| Entradas de filesystem | 10 000 | Omissões contadas no resumo. O Shell aplica também os seus limites de pesquisa. |
| Componentes | 512 | Omissões explícitas; paths restantes do plano mantêm identificação `unclassified`. |
| Elementos por array de componente | 64 | `counts` conserva o total; `omitted_counts` indica o que não coube. |
| Bytes por array | 6 000 | Sem truncar JSON; observações excedentes ficam contadas. |
| Bytes do valor de um componente | 65 536 | Mantém identidade e contagens, omite os arrays e marca parcial. |
| Links de endpoints do parser por recolha | 2 000 e 2 MiB | Orçamento privado persistente entre ficheiros; omissões explícitas em `collection.file_parse`. |

O inventário completo de ficheiros recolhidos continua separado em `evidence/files.jsonl`; os arrays limitados dos componentes não o substituem. Nenhum hash é inventado quando a ferramenta ou leitura não está disponível.

## Ciclo de vida e pesquisa v5.1

As entradas podem transportar `lifecycle`: `runtime`, `reference`, `historical_candidate` ou `payload`. `runtime` é o valor compatível por omissão e significa elegível para análise; não prova configuração ativa. Os outros valores impedem usar o ficheiro como assinatura de componente ou aplicar um parser de fallback, mesmo quando o basename é conhecido. Conservam inventário e motivo de estado parcial.

O Shell identifica estas fronteiras antes da classificação. Sampleplans/templates, variantes históricas reconhecidas e recursos web adiados não fornecem dados da instalação ativa. A pesquisa alterna raízes/diretórios sob o mesmo orçamento global; a omissão de uma árvore é declarada sem inventar o número de ficheiros omitidos. Configurações e descritores mantêm elegibilidade fora das fronteiras específicas. A [revisão All-in-One](ALLINONE_INVENTORY_VALIDATION.md) documenta os padrões e o limite da evidência recebida.

## Contrato entre Shell e AWK

As observações são TSV sem cabeçalho. Os campos não podem conter TAB, CR, LF ou outros controlos. Caminhos devem ser absolutos e permanecer dentro da raiz declarada. O Shell verifica permissões, links simbólicos e limites antes de entregar as entradas.

```text
entry   root_kind scan_root file|directory|symlink path status bytes sha256 parser rule roles [lifecycle]
outcome path status reason [sha256 bytes]
hint    component_root type identified|candidate file|command source locator [sha256]
link    root_or_contained_path process|service|endpoint value file|command source locator status [sha256]
```

Os espaços acima representam separadores TAB. Os campos opcionais podem estar vazios. O classificador aceita aliases `grid-control`, `grid-execution`, `grid`, `lasr`, `object-spawner` e estados de link `confirmed`, `inferred`, `not_found`, `error`, normalizando-os para o esquema de saída.

O modo `plan` emite sete campos não vazios: caminho, parser, regra, papéis autorizadores, ID, tipo e raiz do componente. O modo `preview` emite ID, tipo, papel, raiz, identificação e contagem de ficheiros. O modo `export` lê também os outcomes e emite JSONL. As variáveis `S94_HOST`, `S94_COLLECTED_AT` e `S94_OFFLINE` identificam a execução; offline mantém `host: null`.

O destino `S94_COMPONENT_OBSERVATIONS` e o respetivo contador `.budget` pertencem à diretoria temporária privada criada pelo coletor. Nunca vêm de um ficheiro da instalação e não integram o pacote final.

## Validação

Os testes diretos estão em [test_sas94_component_classifier.py](../../tests/test_sas94_component_classifier.py), incluindo contextos/níveis personalizados, owner de autorização, identificação Grid, VAAR candidato, links por caminho, hashes/outcomes, limites, exclusões, segredos, XML inválido e compatibilidade com `gawk --posix`/`mawk`. A integração por `/bin/sh` utiliza fixtures e processos simulados. Esses testes não demonstram funcionamento num servidor SAS, Metadata ou LSF de produção.

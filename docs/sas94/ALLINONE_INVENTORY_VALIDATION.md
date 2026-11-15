# SAS 9.4 v5.1 — revisão através de um inventário All-in-One

Esta revisão usa uma listagem fornecida pelo operador para melhorar o coletor existente. O comando continua a ser `sh collect_sas94.sh`, sem Python no servidor de recolha. O ambiente foi descrito pelo operador como All-in-One; não foi associado ao caso BIC.

## O que o inventário demonstra

O ficheiro contém **112 988 caminhos únicos**, em UTF-8, ocupando 20 202 362 bytes. Não contém o conteúdo dos ficheiros, tipos/permissões, timestamps de recolha ou o comando que produziu a listagem. Permite identificar alvos de pesquisa e limites do coletor; não confirma portas, valores de configuração, hardware, serviços ativos ou sucesso da instalação.

A análise encontrou um nível Lev2, SASHome, configurações Linux e uma grande árvore de aplicações web. **110 417 caminhos** pertencem a `WebAppServer/.../sas_webapps`. Isso mostrou que uma pesquisa que esgota as 5 000 entradas numa raiz pode não chegar às outras raízes, incluindo o registry e SAS Foundation.

Existem **84 caminhos com basename exato `plan.xml`**, todos sob árvores `sampleplans__*`: são recursos de exemplo, não evidência do plano usado nesta instalação. Existe também uma variante datada `Utilities/plan.<data>.xml`, fora dos exemplos, que é candidata a plano real e deve ser lida; o nome não comprova o seu conteúdo nem a data da instalação. Não foram encontrados response files ou SID na listagem. Foram identificados 34 diretórios com nomes de logs, mas nenhum caminho terminado em `.log`. Isto não prova que logs/licenças/response files não existam no servidor; podem estar fora do âmbito ou ter sido omitidos na listagem recebida.

## Famílias de ficheiros relevantes

O catálogo completo executável mantém-se em [file_catalog.tsv](../../collectors/sas94/file_catalog.tsv); o [inventário por função](SHELL_FILE_INVENTORY.md) documenta as regras e políticas. A análise privada inclui uma matriz por famílias, com os números de linha de cada exemplo na listagem. Os caminhos seguintes são relativos e representativos, sem pressupor os nomes de contextos/instâncias do cliente.

| Componente/família | Alvos reconhecidos ou acrescentados | Informação pretendida e limite |
| --- | --- | --- |
| Nível SAS e Metadata | `metadataConfig.xml`, `sasv9_meta.cfg`, `MetadataServer/omaconfig.xml`, `sasv9*.cfg`, `logconfig*.xml` | Ligação, opções e destinos de logging permitidos; não exportar credenciais |
| Utilities e configuração partilhada | `Utilities/plan*.xml`, `*.configuration.properties`, `metadata.connection`, `configBundle.xml`, fragmentos `Common/WebServer` | Plano candidato e escolhas de configuração; uma variante datada não é descartada automaticamente |
| Contextos Compute | `appserver_autoexec*.sas`, `WorkspaceServer`, `PooledWorkspaceServer`, `StoredProcessServer`, `BatchServer`, `sasbatch*.sh` | Opções e referências literais; launchers e autoexecs nunca são executados |
| Object Spawner | `ObjectSpawner/metadataConfig.xml`, `logconfig*.xml`, launchers | Ligações e logging reconhecidos; script apenas inventariado |
| Web Application Server | `conf/server.xml`, `conf/context.xml`, `conf/Catalina/localhost/*.xml`, propriedades de logging | `Context.path`/`docBase` são referências não resolvidas; Resource/Valve não fornecem credenciais/endpoints; XML não suportado permanece parcial |
| Apache SAS Web Server | `httpd.conf`, `sas.conf`, `conf/extra/*.conf`, `conf/sas/{ProxyPass,Member,Balancer}_*.txt` | Diretivas e endpoints permitidos; sem executar includes ou exportar linhas arbitrárias |
| ActiveMQ/JMS | `activemq/conf/activemq.xml`, propriedades de logging e wrapper | Referências técnicas reconhecidas; segredos e formatos não suportados são omitidos |
| Geode/GemFire | `geode/config/cache.xml`, `gemfire.properties`, `log4j2.xml`, launchers de locator | Configuração literal e inventário; não confundir ficheiro presente com cluster operacional |
| WIP Data Server/PostgreSQL | `postgresql.conf`, `postgresql.auto.conf`, `postgresql.usermods.conf`, `pg_hba.conf`, `pg_ident.conf` | Parâmetros selecionados, regras de autenticação e mapeamentos; opções potencialmente secretas não são exportadas |
| Environment Manager | `agent-*/conf/agent.properties`, `server-*/conf/hq-server.conf`, wrappers e configurações do motor web | Propriedades permitidas nos formatos suportados; `hq-server.conf` sem parser reconhecido fica inventariado/parcial; versões de diretório não provam serviço ativo |
| Visual Analytics | `VisualAnalyticsAdministrator/.../AutoLoad*.cfg`, scripts de carga/agendamento | Configuração literal; programas e agendamento não são executados |
| Information Retrieval Studio | `IRStudio.sh`, ficheiros reconhecidos sob `work/` | Inventário e parâmetros suportados; esta pasta de trabalho não é descartada por uma regra genérica de temporários |
| Deployment Tester e Backup | `DeploymentTesterServer/Config/*.xml`, `BackupServer.ini`, `BackupConfiguration.xml` | Configuração e inventário; históricos/resultados não comprovam validação ou restauro efetuados |
| Remote Services e Scheduling | `RemoteServices` properties/XML e launcher `SchedulingServer` | Propriedades permitidas e identidade candidata; scripts não são executados |
| SASHome e Foundation | `deploymntreg/registry.xml`, `DeploymentRegistry.txt`, configurações `SASFoundation/9.4/nls/*/sasv9.cfg` | Inventário instalado/hotfixes e opções; não confundir sampleplans com o plano aplicado |
| Linux | `/etc/security/limits.conf`, `limits.d/*.conf`, `nsswitch.conf`, PAM SAS, Kerberos/LDAP/SSSD selecionados | Limites, resolução de identidades e configuração suportada; não ler shadow ou instalar dependências |
| Certificados e credenciais | Certificados públicos e nomes de containers/ficheiros sensíveis | Metadados públicos quando suportados; chaves, keystores, stashes e credenciais não são copiados |

## Pesquisa e ciclo de vida

A v5.1 percorre as raízes numa fila comum por níveis, alternando diretórios após 128 entradas. Mantém o limite global de 5 000 entradas. O limite de tempo por raiz conta o tempo ativo nessa raiz, sem cobrar o tempo usado nas outras raízes. São acrescentadas sugestões para SASHome com nome em minúsculas; quando é encontrado um nível de configuração, é sugerido o caminho encontrado, sem impor Lev1.

São adiadas árvores reconhecidas de grande volume: `resources`, `html`, `scripts`, `images` e `WEB-INF/lib` dentro de aplicações `.war` sob `WebAppServer/.../sas_webapps`, além de `temp`/`work` do Web Application Server, `Web/Temp` e `SASStudioSessions`. `conf`, `META-INF`, `WEB-INF/classes` e descritores `WEB-INF/web.xml` continuam elegíveis. Não existe uma regra global que descarte todos os diretórios chamados `work`, `resources` ou `lib`.

Cada árvore adiada produz um evento parcial. O coletor não inventa quantos descendentes foram omitidos nem declara uma pesquisa completa. Caminhos desconhecidos fora dessas fronteiras continuam inventariados e sujeitos aos limites normais.

O inventário distingue `reference`, `historical_candidate` e `payload` da configuração candidata a ativa. Planos de exemplo, templates distribuídos, ficheiros `.bak`/`.old`/`.orig`/`.backup`/`~`, variantes datadas reconhecidas e snapshots em `Backup/Results/<data>T...` conservam inventário, mas não fornecem configuração ativa nem assinaturas de componentes. Um nome antigo/datado é apenas um indício; não se declara que o ficheiro nunca foi usado. Um plano selecionado com data no nome não é descartado apenas por ter uma data.

O mesmo cuidado aplica-se a `WebServer/conf/original` (referência), `WebServer/conf/Backup` e `WebServer/ssl/Old` (histórico candidato). Configurações técnicas sem parser, incluindo formatos personalizados IRStudio/hq-server não reconhecidos, ficam `unparsed_configuration` e parciais mesmo dentro de componentes conhecidos. Os 188 padrões do catálogo não constituem uma promessa de interpretar qualquer conteúdo encontrado nesses caminhos.

O modelo sobre a listagem recebida demonstra que estas fronteiras reduzem a pressão dos recursos web e permitem chegar ao registry/Foundation. Trata-se de uma simulação de percurso sobre caminhos, não de execução no servidor original ou de comprovação do conteúdo dos ficheiros.

A matriz final da análise tem 40 famílias. Foi também reconstruída uma árvore temporária a partir dos caminhos, usando conteúdo vazio/sintético identificado. O Shell real encontrou os 62 alvos prioritários nessa árvore, incluindo os 33 descritores Catalina, e produziu um pacote importável com hashes e permissões válidos. Com o limite por omissão de 60 segundos, a pesquisa da raiz de configuração terminou parcial por tempo; não atingiu as 5 000 entradas. Este ensaio não demonstra recolha exaustiva nem leitura das configurações reais do cliente.

Para árvores extensas pode ser escolhido `sh collect_sas94.sh --scan-seconds 180`, conservando o diálogo e os outros limites. O orçamento controla pesquisa ativa por raiz, não a duração total de parsing/exportação. O ensaio adicional terminou sem limite de tempo ou de 5 000 entradas, conservando os 62 alvos prioritários e inventariando 2 054 ficheiros. Continuou **parcial**, incluindo 45 eventos de limite de profundidade, formatos/conteúdos não determinados e ausência de execução no servidor real. Ambos os ensaios verificaram importação, hashes, permissões e ausência de seis marcadores secretos sintéticos. As durações ocorreram sob cargas diferentes e não constituem benchmark.

O [relatório comparativo dos dois ensaios](../../diagnostics/operations/sas94-allinone-inventory-20261104T130051Z/Full_Inventory_Shell_Validation.md) fica no diagnóstico privado deste ambiente, com os hashes, limitações e âmbito da reconstrução.

## Validação desta fase

A baseline integral teve **443 testes aprovados, 18 omitidos e dois avisos**, incluindo navegador. As 18 omissões são testes PowerShell: o executável temporário da fase anterior deixou de existir. Não foi instalado software para esta revisão. Os 90 hashes de fontes da v5 anterior coincidiam antes de começar.

Os testes de parsing usam conteúdo sintético identificado; o ficheiro recebido contém apenas caminhos. Nenhum teste local é apresentado como execução SAS/Metadata/LSF real. A suite final teve **490 testes aprovados, 18 omitidos e dois avisos em 230,98 segundos**, incluindo navegador. Os 92 hashes de fontes/testes permaneceram iguais durante a execução. Uma execução intermédia foi preservada separadamente porque houve correções de histórico/descritores durante o seu decurso; não é a validação final.

A regressão final sobre as fontes reais BIC preservou **2 097/2 097 factos** com valores, estados, scope e ficheiro/hash/linha/locator idênticos, isolando apenas IDs/timestamps da nova recolha. Mantêm-se 13 parsers, 137 observações de configuração e 63 portas. O Word mantém **10 110 elementos/atributos/estrutura** e 176 campos (50 confirmados, 122 em falta, três gerados e um ocultado); só mudaram a data gerada e timestamps de criação/modificação. A proveniência estável e política/blocos do template coincidem. Estes resultados não atribuem hardware da máquina de análise ao BIC.

A regressão Viya mantém 49/50 membros DOCX iguais com o relógio atual, diferindo apenas nas três datas geradas. Com o relógio de referência alterado apenas em memória, **50/50 membros são iguais**. Não se afirma igualdade do ZIP comprimido nem aceitação visual/paginação no Microsoft Word. Os dois harness finais verificaram hashes de fontes e inputs antes/depois.

## Entrega e limites

A distribuição v5.1 é genérica, fora do subdiretório BIC, em `cases/sas94/coletor-sas94-v5.1/`, com TAR, TAR.GZ, guia e checksums. Contém dez ficheiros runtime, cinco documentos portáteis e um `SHA256SUMS`, sem Python/PowerShell, testes ou dados privados do inventário/cliente. Os ficheiros extraídos devem permanecer juntos; o operador escolhe a diretoria de resultados.

O pacote final foi extraído e executado em dois ambientes com PATH sem Python/jq/xmlstarlet e sem ferramentas opcionais de rede/serviços/LSF: com e sem SHA-256/gzip. Ambos os outputs foram importados e validados pela aplicação. O ensaio verificou descoberta além da seleção Metadata, valores sintéticos Apache/PostgreSQL, omissão do payload adiado, credenciais sintéticas e modos 0700/0600. Sem hash, o pacote declara a ausência de verificação criptográfica. Os dez recursos runtime são idênticos às fontes da suite final; TAR/TAR.GZ, checksums, links internos e a pesquisa em memória de 23 candidatos BIC passaram.

SHA-256 TAR: `43904b5950c227faca7a4cf80967e3e55b798fa9d4fa671914359fedbec5d43d`.

SHA-256 TAR.GZ: `951e1a88b2dc0ecae87ec1bba2e16402905f0b3fcda3d35af63595e06d91d6d1`.

A listagem permite melhorar o que procurar. Para preencher novos valores do relatório é necessário executar o coletor no servidor e analisar os resultados autorizados. Hardware, conteúdo das configurações, permissões, endpoints acessíveis, bibliotecas de sessões reais, autenticação e funcionamento continuam a exigir evidência real. Formatos XML não suportados, referências não resolvidas, limites e falhas permanecem parciais.

Backup desta fase: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-allinone-inventory-20261104T130051Z/` — 5 708 ficheiros verificados.

Evidência privada: `/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-allinone-inventory-20261104T130051Z/`, incluindo `BASELINE.md`, `Inventory_Analysis.md`, `inventory-file-matrix.json`, `inventory-summary.json`, modelos de percurso, `tests-after-final.txt`, `tests-after-command.json`, `bic-v5-regression-final/`, `viya-v5-regression-final/`, `full-inventory-shell-smoke-final/`, `full-inventory-shell-smoke-180s/` e `distribution-validation.json`. O input original permanece em `cases/sas94/inventario_sas.txt`, sem alteração ou atribuição ao cliente BIC.

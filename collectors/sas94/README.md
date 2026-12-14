# SAS 9.4 Collector — v5.2.62

Copie `SAS94_Collector_v5.2.62.tar.gz` para o servidor SAS. Na pasta do arquivo:

```sh
tar -xzf SAS94_Collector_v5.2.62.tar.gz &&
cd SAS94_Collector_v5.2.62 &&
sh collect_sas94.sh
```

Responda às perguntas. Enter em `Iniciar a recolha? [S/n]:` inicia; `n` cancela.
Os resultados ficam, por omissão, em `SAS94-RESULTADOS_<tiers>` dentro da pasta do
Collector. Por exemplo, `SAS94-RESULTADOS_Metadata` ou `SAS94-RESULTADOS_Compute_GridNode`. Pode indicar outra pasta no diálogo. O ficheiro `.sha256` é opcional;
só execute a verificação se também o tiver copiado.

Em ambientes com várias máquinas, execute em cada servidor, usando o mesmo
nome de ambiente. Cliente, website e autor são pedidos apenas em Metadata ou Single Machine. Selecione todos os tiers desse servidor. A opção
Single Machine aplica-se apenas quando todo o ambiente está nessa máquina.
Não exige Python, jq, dialog ou instalação de dependências no servidor SAS.

## Recolha técnica filtrada e interpretação na aplicação

O modo normal (`--file-content extracts`) guarda projeções técnicas filtradas das
fontes selecionadas: configurações, comandos e consultas SAS. Os parsers usam
regras explícitas e conservam caminho original, hash, coordenadas e limitações;
não usam IA. Caminhos observados continuam comprovados mesmo quando o conteúdo
está vazio, excluído ou parcialmente interpretado. O pacote gerado pode ser
carregado diretamente na aplicação, sem extração manual nem Excel.

`--file-content original` continua disponível como opção explícita de
compatibilidade. Nesse modo, os ficheiros de configuração selecionados são
copiados integralmente e podem conter credenciais. Esta opção não é necessária
no fluxo normal; exige que o operador trate o arquivo como material confidencial.
Os exemplos de originais abaixo descrevem apenas essa opção.

`BackupServer.ini` é sempre recolhido como projeção filtrada dos quatro campos
de backup necessários, incluindo no modo `original`; esse ficheiro não é
copiado integralmente.

```text
ficheiros/opt/sasinside/SASHome/SASFoundation/9.4/sasv9_local.cfg
ficheiros/opt/sasinside/SASConfig/Lev1/SASApp/WorkspaceServer/sasv9.cfg
gerados/comandos/000001-discovery_fqdn/stdout.txt
gerados/comandos/000001-discovery_fqdn/stderr.txt
gerados/sas-runtime/resultado-0001/runtime-options.csv
gerados/sas-runtime/resultado-0001/product-status.log
gerados/sas-metadata/resultado-0001/metadata-objects.csv
```

O Collector verifica tamanho e SHA-256 quando disponível. Não modifica as fontes.
O índice `evidence/original-files.jsonl` regista caminho, hash, tamanho, origem e
parser. Para comandos, inclui a invocação, diretoria de execução, estado e código
de saída; para resultados SAS, inclui também o caminho original do output. `evidence/files.jsonl` e `reports/collected-files.txt` mostram os ficheiros
copiados, indisponíveis ou limitados. Inventariar um nome não significa copiá-lo.

**A aplicação faz o parse ao importar o pacote**, depois de validar a integridade.
Usa o parser técnico existente na estação de análise; os ficheiros recolhidos
nunca são executados como código. O original continua disponível para análises
futuras, sem repetir a recolha. O parse dos comandos Linux, ficheiros e resultados
SAS, incluindo a validação do conteúdo das consultas, corre na aplicação.
O Collector apenas interpreta o necessário para encontrar fontes e estabelecer a
ligação. Guarda também as observações usadas nessa descoberta em
`gerados/descoberta/`; as fontes dos comandos ficam em `gerados/comandos/`.

Os originais desse modo explícito podem conter credenciais. O pacote e os
ficheiros ficam com acesso restrito à conta que executa a recolha (0700/0600).
O relatório legível não mostra esses conteúdos. O driver com a password Metadata,
`metaparms.sas`, chaves/keystores e outros ficheiros dedicados de credenciais
continuam excluídos. Não são copiados dados das tabelas, logs operacionais nem
bibliotecas/JARs genéricos.

A pasta `Web/WebAppServer/<instância>/sas_webapps/Backup` fica inventariada como
fronteira histórica, sem percorrer as cópias de WAR. Os bundles de tradução
reconhecidos do Environment Manager ficam no inventário de conteúdo da aplicação;
os seus rótulos não são interpretados como configurações, autenticação, logs ou
portas. As configurações correntes vizinhas continuam elegíveis.

Descritores XML de interfaces e exemplos Geode reconhecidos por localização e
estrutura completas ficam inventariados com caminho, tamanho, SHA-256 e motivo
da classificação. O conteúdo não é exportado como configuração, em ambos os
modos. XML desconhecido ou malformado continua no percurso normal de recolha;
seleções explícitas e referências de execução observadas têm precedência. O
classificador não carrega DTDs, entidades, esquemas ou outros recursos externos.

As mesmas garantias aplicam-se aos bundles de texto, preferências visuais e
metadados de construção de interfaces reconhecidos por localização e conjunto
completo de chaves. Uma chave desconhecida impede a exclusão.

Os inventários dinâmicos de logs guardam nomes, tamanho e datas, sem ler ou
descomprimir o conteúdo nem calcular o seu hash. As configurações de logging
continuam elegíveis. Quando um controlador fundamenta a classificação de uma
cópia retida, fica registado o hash da leitura delimitada usada na decisão;
o script não é exportado nem executado.

As projeções XML incluem o destino configurado de `metadataConfig.xml`,
`RPOSMGR/@PATH` de `omaconfig.xml` e padrões de ficheiro em `rollingPolicy`
do logging SAS. O destino Metadata pode ser remoto ou um alias; não cria uma
identidade de máquina nem uma relação no diagrama. Caminhos relativos e padrões
de rotação ficam literais, sem consultar os diretórios referidos. O caminho
RPOSMGR não é apresentado como diretório de backup.

O modo padrão produz campos selecionados e ficheiros `.extrato.txt`; não inclui
cópias integrais de configuração. Retém as saídas originais validadas de
`uname -n`, `hostname -s` e `hostname -f` com hash e coordenadas para a verificação de identidade;
apenas uma linha de hostname, sem stderr nem outras saídas integrais. Pacotes anteriores de ambos os modos continuam
importáveis. O Collector Linux produz `.tar.gz` quando gzip está disponível e
`.tar` como alternativa; a aplicação aceita ambos diretamente.

Para o backup Metadata, a projeção inclui apenas os atributos diretos
`MetadataServer/@GUID` da política e `GUID`, `Pathname`, `BackupLocation` do
manifesto corrente. A aplicação só resolve destinos relativos quando coincidem
host, captura, instância, raiz e valor da política. Entradas históricas `Backups`,
elementos `File` e dados dos repositórios não são exportados por esta regra.

## Execução SAS

Por omissão, a invocação segue esta forma:

```sh
/caminho/SASHome/SASFoundation/9.4/sas /pasta/temporaria/driver.sas -log /pasta/temporaria/batch.log
```

Usa o ambiente de execução herdado e os defaults da instalação SAS, incluindo a
configuração de arranque normal. Não acrescenta `env -i`, `-sysin`, `-autoexec`,
`-logconfigloc`, `-encoding`, `-work` ou `-sasuser`. Uma configuração batch ou CA
explicitamente fornecida continua a ser respeitada; a configuração encontrada
automaticamente não é forçada no comando.

O driver define o destino dos resultados e chama o programa distribuído:

- `Collect-SAS94-Metadata.sas`: uma vez no tier Metadata, quando há ligação.
- `Collect-SAS94-Runtime.sas`: uma vez nos tiers que necessitam de Runtime e tenham executável SAS utilizável.
  Middle Tier/Web e Grid Control sem Compute não pedem nem executam Foundation.

Em ambos os modos, as consultas SAS correm após a confirmação da recolha.
As credenciais da ligação são lidas de `metaparms.sas` quando disponível no tier
Metadata, ou pedidas no diálogo; não entram nos argumentos do comando.
O Collector não executa diretamente os scripts encontrados durante o inventário.

As saídas completas ficam guardadas tanto no sucesso como na falha: CSV, logs
de procedimentos e `batch.log` em `gerados/sas-metadata/` ou
`gerados/sas-runtime/`, stdout/stderr em `gerados/comandos/`. O driver privado
não é exportado. Uma execução com código zero ainda precisa de validação dos
resultados na aplicação.

A v5.2.58 corrige a expressão PRX incompatível com SAS M9 e a leitura das
opções booleanas com GETOPTION. Um `ERROR:` no log da mesma execução gera uma
falha `FAILED` e mantém a recolha parcial, mesmo com código de saída zero.
O log original fica preservado.

A consulta Metadata percorre todos os candidatos reportados por tipo, dentro dos
limites globais de 20 000 objetos, 30 000 relações e 300 segundos entre chamadas.
Deixa de cortar cada tipo aos 1500 candidatos. A aplicação suporta agora saídas
Metadata até 128 MiB por parser e componentes até 1 MiB, incluindo a proveniência;
um limite atingido continua a ser explicitamente assinalado.

## Grid, LSF e Process Manager

A descoberta dá prioridade aos processos SAS, LSF e `jfd`, mesmo quando aparecem
após os primeiros 512 processos do sistema. As consultas `systemctl` excluem
modelos sem instância (`@.service`) e isolam falhas de unidades individuais.

O Process Manager é procurado através de `JS_ENVDIR`, `JS_TOP`, da instalação
vizinha de LSF e do executável `jfd` observado. Recolhe `js.conf` e identifica o
componente; se necessário, o diálogo pede a pasta de configuração. A opção
`--pm-config /caminho/pm/conf` permite indicá-la numa execução não interativa.

Quando encontra `jadmin`, recolhe a versão (`-V`) e a ajuda (`-h`). Consulta
`showstatus` apenas se a ajuda instalada anunciar esse comando. Ausência do
executável ou de suporte para a consulta fica registada. Não inicia nem pára
serviços; em modo offline recolhe apenas os ficheiros.

## Deployment Registry atualizado

Após a confirmação, o Collector usa o Java da própria instalação:

```sh
cd "$SAS_HOME/deploymntreg"
"$SAS_HOME/SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java"   -jar sas.tools.viewregistry.jar -out "$PASTA_TEMPORARIA"
```

Executa uma vez por SASHome sem `-all` e outra com `-all`. A segunda inclui o
histórico de versões; esse histórico não é apresentado como inventário atual.
A opção oficial `-out` evita substituir relatórios existentes na instalação.
Os temporários, a home Java e o eventual log fatal da JVM ficam na mesma área
privada; a criação de perfdata da JVM é desativada. A home da conta não é alterada.
O JAR correto é `sas.tools.viewregistry.jar`, não `sas.tools.deploymntreg.jar`.

Os TXT/HTML completos gerados ficam em `gerados/registry-0001-current/` e
`gerados/registry-0001-all/` (numeração distinta para outros SASHome).
A aplicação interpreta o TXT; o HTML é preservado sem execução/interpretação.
Os ficheiros antigos e os registos de produtos do XML ficam identificados como
histórico na recolha live. Outros valores do XML, como caminhos, são preservados.
No modo offline, a interpretação histórica dos ficheiros fornecidos é mantida.

Falta de Java/JAR, falhas, timeout ou resultados vazios ficam registados.
TXT/HTML produzidos numa execução falhada também são preservados quando disponíveis;
a aplicação mantém essa limitação ao interpretar os seus valores.
Nunca se apresenta um TXT antigo como uma geração nova. A geração tem 60 segundos
por execução por omissão; `--command-timeout` explícito altera esse limite.
`-all` requer SAS 9.4M3 ou posterior. A indisponibilidade dessa opção não elimina
o resultado separado sem `-all`.

Opções documentadas na [SAS Usage Note 35968](https://support.sas.com/kb/35/968.html).

## Ler e entregar os resultados

Abra `reports/RELATORIO_RECOLHA.txt` para o resumo e eventuais limitações.
`reports/COMANDOS.txt` mostra os comandos, diretoria de execução, códigos de saída
e caminhos de stdout/stderr. `reports/collected-files.txt` lista ficheiros e
artefactos. Estes relatórios são índices; o conteúdo completo está nas pastas
`ficheiros/` e `gerados/`.

Em ambos os modos, `reports/command-audit.json` regista os comandos executados
por `run_bounded`: invocação sanitizada, diretoria, início/fim UTC, duração em
segundos de relógio, limite, estado, código de saída e volumes de stdout/stderr.
Não inclui o conteúdo dessas saídas nem representa todas as leituras e operações
internas do shell. Argumentos sensíveis são omitidos. O manifesto protege também
este registo. No modo `extracts`, um FQDN obtido com sucesso na descoberta é
reutilizado; se a descoberta falhar, a consulta é repetida na recolha do sistema.
Entregue o `.tar.gz` completo criado pelo Collector. Não junte ficheiros de
ambientes diferentes nem altere o manifesto.

As instâncias PostgreSQL são descobertas pelos ficheiros de configuração e
lançadores reconhecidos, mesmo com nomes diferentes. Os contextos SASApp são
identificados pelos vários tipos de servidor suportados, não apenas Workspace.
A descoberta não comprova que os serviços estejam ativos e não conta bases
internas de cada instância PostgreSQL.

Limites por omissão: 16 MiB por fonte, 256 MiB de conteúdo original, 20 000 entradas
de pesquisa, profundidade 12 e 180 segundos de pesquisa por raiz. Os comandos
gerais têm 30 segundos; a sessão SAS mantém 900 segundos. Limites atingidos ficam visíveis;
não são apresentados como recolha completa. Uma fonte acima do limite é assinalada
como não copiada; não é substituída silenciosamente por um extrato. Um comando
interrompido pode ter saída parcial, identificada no índice. `--help` lista as opções.

Na aplicação, a interpretação dos originais requer POSIX sh e AWK. A imagem Docker
inclui o AWK e os parsers confiáveis de ficheiros, sistema e resultados SAS. O parser tem limites de tempo e saída;
nenhum script proveniente do pacote é executado.

## Fluxo e estados da v5.2.62

O servidor é identificado antes dos menus de tiers e ambiente. A seleção de
Metadata (isolada ou combinada) e Single Machine ativa uma única identificação
do relatório. A localização do Depot e o Deployment Plan são opcionais e
detetados sem perguntas em todos os tiers. Grid/LSF tem condição independente: tier Grid selecionado
ou instalação indicada pelas variáveis/caminhos/comandos disponíveis.

A instalação e a configuração identificam as encomendas através de
`deploymntreg/registry.xml` e `ConfigData/status.xml`. Procuram-se primeiro
os dados comerciais locais de SASDeploymentManager. O Depot é complementar.
Apenas os campos permitidos das encomendas são exportados, mesmo no modo
`original`. Não se copiam chaves, páginas HTML nem logs do assistente.
O tamanho ocupado só é medido para um Depot identificado e acessível.

A localização histórica vem de `sas.startup.location` em `install.properties`.
As preferências e os logs do assistente podem indicar uma alternativa.
`plan.file` e `plan.dir` em `Utilities/configuration.properties` têm prioridade.
Uma cópia retida precisa de evidência de correspondência. Cópias ambíguas não
são escolhidas pela data. Os argumentos opcionais `--depot` e `--plan`
continuam disponíveis. Em modo offline não se seguem caminhos incorporados.

Os nomes de pastas e pacotes usam a ordem Metadata, Compute, MiddleTier,
GridControl, GridNode, VAAR. Single Machine usa SingleMachine. A descoberta de
componentes adicionais não muda o nome escolhido. Os aliases CLI antigos
continuam aceites; Grid genérico, Auto, All e Custom têm identificadores próprios.
O pacote mantém hostname observado, timestamp UTC, PID e sequência de unicidade.
A pasta pode ser substituída pelo operador ou por `--output-root`.

`validation/report.json` e o relatório legível distinguem SUCCESS,
NOT_APPLICABLE, SKIPPED, WARNING e FAILED. Os contadores somam uma vez cada
evento e cada entrada do inventário de ficheiros. Estados repetidos dentro de
projeções não multiplicam o contador. `effective_failures` conta FAILED; avisos e
falhas continuam a tornar a recolha parcial. As limitações dos factos ficam
separadas em `evidence_findings`. O campo técnico `status` e os códigos de saída
dos comandos continuam preservados. Uma operação pode gerar mais de um registo
(por exemplo, comando e validação do seu log); a contagem não é de causas únicas.

As exclusões delimitadas de conteúdo de referência, payloads e cópias históricas
mantêm o inventário e o estado técnico original, mas têm
`diagnostic_class=expected_exclusion`. Padrões explicitamente opcionais ausentes
têm `diagnostic_class=optional_omission`. Ambos contribuem para SKIPPED e para os
contadores informativos separados; não são confundidos com omissões escolhidas
pelo operador. Timeouts, limites de profundidade efetivos, erros de interpretação
e fontes condicionais necessárias em falta continuam a exigir revisão.

Os logs operacionais encontrados nas raízes de configuração, Grid ou pastas
adicionais/de logs têm apenas inventário: caminho, tamanho e, quando `stat` está
disponível, data de modificação em segundos Unix. O Collector não lê, calcula
hash do conteúdo, descomprime ou copia esses logs, em nenhum modo de conteúdo.
Logs antigos, grandes e rodados seguem o mesmo contrato. A configuração do
logging continua a fornecer destinos e políticas; existir um ficheiro não prova
que o serviço esteja ativo nem que esse ficheiro seja o destino atual. As opções
históricas de idade/bytes de logs não autorizam leitura de conteúdo operacional.

Raízes sobrepostas partilham apenas enumerações de diretórios concluídas. Cada
ficheiro continua a ser confrontado com os catálogos de todas as raízes que o
abrangem, preservando a precedência da raiz mais específica e a ordem declarada
em caso de empate. `reports/discovery-directory-scans.txt` e
`reports/discovery-catalog-views.txt` registam esta proveniência. A reutilização
não dispensa verificações de links, permissões nem limites; um diretório cuja
enumeração foi interrompida não entra na cache de enumerações concluídas.

Os pacotes sem Metadata declaram `report_identity_applicable=false` e podem ter
`client=null`. A aplicação atualizada deste projeto aceita estes pacotes,
consolida-os em qualquer ordem e usa a identificação fornecida em Metadata.
Conflitos entre clientes ou ambientes continuam a bloquear a consolidação.
Website e autor ausentes não criam valores substitutos. Pacotes antigos com
identificação continuam compatíveis. Um gerador antigo que exija cliente em todos
os pacotes deve ser atualizado; a correção do importador já acompanha o código
fonte deste projeto. Nenhum gerador é necessário no servidor SAS.

Ver [CHANGELOG.md](CHANGELOG.md), [CAUSAS.md](CAUSAS.md),
[MATRIZ_PERGUNTAS.md](MATRIZ_PERGUNTAS.md) e [VALIDACAO.md](VALIDACAO.md).

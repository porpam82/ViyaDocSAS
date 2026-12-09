# SAS 9.4 Collector — v5.2.58

Copie `SAS94_Collector_v5.2.58.tar.gz` para o servidor SAS. Na pasta do arquivo:

```sh
tar -xzf SAS94_Collector_v5.2.58.tar.gz &&
cd SAS94_Collector_v5.2.58 &&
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

## Recolha completa e interpretação na aplicação

O modo normal guarda o conteúdo completo das fontes técnicas selecionadas:
ficheiros de configuração, saídas dos comandos e resultados das consultas SAS.
Não os substitui por valores escolhidos para o relatório. Inclui `SASFoundation/9.4/sasv9_local.cfg`,
mesmo que nenhum campo seja reconhecido pelo parser.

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

Os originais podem conter credenciais dentro das configurações. O pacote e os
ficheiros ficam com acesso restrito à conta que executa a recolha (0700/0600).
O relatório legível não mostra esses conteúdos. O driver com a password Metadata,
`metaparms.sas`, chaves/keystores e outros ficheiros dedicados de credenciais
continuam excluídos. Não são copiados dados das tabelas, logs operacionais nem
bibliotecas/JARs genéricos.

`--file-content extracts` mantém o modo anterior, com campos selecionados no
servidor e ficheiros `.extrato.txt`. Pacotes anteriores continuam importáveis.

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

## Fluxo e estados da v5.2.58

O servidor é identificado antes dos menus de tiers e ambiente. A seleção de
Metadata (isolada ou combinada) e Single Machine ativa uma única identificação
do relatório e as perguntas de Depot/Deployment Plan. Nos restantes tiers estas
perguntas não aparecem. Grid/LSF tem condição independente: tier Grid selecionado
ou instalação indicada pelas variáveis/caminhos/comandos disponíveis.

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

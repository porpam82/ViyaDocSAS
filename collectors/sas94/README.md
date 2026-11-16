# SAS 9.4 Collector — v5.2.54

Copie `SAS94_Collector_v5.2.54.tar.gz` para o servidor SAS. Na pasta do arquivo:

```sh
tar -xzf SAS94_Collector_v5.2.54.tar.gz &&
cd SAS94_Collector_v5.2.54 &&
sh collect_sas94.sh
```

Responda às perguntas. Enter em `Iniciar a recolha? [S/n]:` inicia; `n` cancela.
Os resultados ficam, por omissão, em `SAS94-RESULTADOS` dentro da pasta do
Collector. Pode indicar outra pasta no diálogo. O ficheiro `.sha256` é opcional;
só execute a verificação se também o tiver copiado.

Em ambientes com várias máquinas, execute em cada servidor, usando os mesmos
nomes de cliente e ambiente. Selecione todos os tiers desse servidor. A opção
Single Machine aplica-se apenas quando todo o ambiente está nessa máquina.
Não exige Python, jq, dialog ou instalação de dependências no servidor SAS.

## Ficheiros originais e interpretação

O modo normal copia o conteúdo completo dos ficheiros de configuração relevantes,
com os nomes e caminhos originais. Inclui `SASFoundation/9.4/sasv9_local.cfg`,
mesmo que nenhum campo seja reconhecido pelo parser.

```text
ficheiros/opt/sasinside/SASHome/SASFoundation/9.4/sasv9_local.cfg
ficheiros/opt/sasinside/SASConfig/Lev1/SASApp/WorkspaceServer/sasv9.cfg
```

O Collector verifica tamanho e SHA-256 quando disponível. Não modifica as fontes.
O índice `evidence/original-files.jsonl` regista caminho, hash, tamanho, origem e
parser. `evidence/files.jsonl` e `reports/collected-files.txt` mostram os ficheiros
copiados, indisponíveis ou limitados. Inventariar um nome não significa copiá-lo.

**A aplicação faz o parse ao importar o pacote**, depois de validar a integridade.
Usa o parser técnico existente na estação de análise; os ficheiros recolhidos
nunca são executados como código. O original continua disponível para análises
futuras, sem repetir a recolha. As descobertas de componentes, a leitura da ligação
Metadata e a validação das consultas continuam no Collector.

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
- `Collect-SAS94-Runtime.sas`: uma vez no servidor que tenha executável SAS utilizável.

Uma consulta Metadata já feita durante a descoberta não é repetida no fim.
As credenciais da ligação são lidas de `metaparms.sas` quando disponível no tier
Metadata, ou pedidas no diálogo; não entram nos argumentos do comando.
O Collector não executa diretamente os scripts encontrados durante o inventário.

Quando a execução ou a validação dos resultados falha, o modo original conserva
as mensagens disponíveis em `gerados/sas-metadata/` ou `gerados/sas-runtime/`:
`stdout.txt`, `stderr.txt` e `batch.log`. O driver privado não é exportado.
O código 17 da recolha anterior continua sem causa identificada: é necessário
validar a nova execução no servidor SAS; os testes locais usam um executável simulado.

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
Nunca se apresenta um TXT antigo como uma geração nova. A geração tem 60 segundos
por execução por omissão; `--command-timeout` explícito altera esse limite.
`-all` requer SAS 9.4M3 ou posterior. A indisponibilidade dessa opção não elimina
o resultado separado sem `-all`.

Opções documentadas na [SAS Usage Note 35968](https://support.sas.com/kb/35/968.html).

## Ler e entregar os resultados

Abra `reports/RELATORIO_RECOLHA.txt`: resumo, consultas executadas, falhas,
componentes de dados/SASApp, ficheiros originais e artefactos gerados.
Entregue o `.tar.gz` completo criado pelo Collector. Não junte ficheiros de
ambientes diferentes nem altere o manifesto.

As instâncias PostgreSQL são descobertas pelos ficheiros de configuração e
lançadores reconhecidos, mesmo com nomes diferentes. Os contextos SASApp são
identificados pelos vários tipos de servidor suportados, não apenas Workspace.
A descoberta não comprova que os serviços estejam ativos e não conta bases
internas de cada instância PostgreSQL.

Limites por omissão: 8 MiB por fonte, 64 MiB de conteúdo, 5000 entradas de pesquisa,
profundidade 8 e 60 segundos de pesquisa por raiz. Limites atingidos ficam visíveis;
não são apresentados como recolha completa. `--help` lista as opções.

Na aplicação, a interpretação dos originais requer POSIX sh e AWK. A imagem Docker
inclui o AWK e os dois parsers confiáveis. O parser tem limites de tempo e saída;
nenhum script proveniente do pacote é executado.

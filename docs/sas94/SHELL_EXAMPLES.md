# SAS 9.4 Shell — exemplos reais de pacotes sintéticos

Foram produzidos três pacotes com **o próprio `sh collect_sas94.sh`**, sem SAS ou Python no processo remoto de recolha. Os ficheiros de origem são sintéticos e a execução usa `--offline`: não foram recolhidos dados Linux/hardware da máquina de desenvolvimento, não foi iniciado SAS nem efetuada ligação a Metadata ou LSF. O Python da aplicação foi usado apenas depois, no ambiente de desenvolvimento, para verificar que os pacotes são importáveis e conservam a proveniência.

Todos os exemplos usam cliente `SYNTHETIC_EXAMPLE`, ambiente `TEST` e rótulos `synthetic-metadata`, `synthetic-compute` e `synthetic-grid`. O hostname do invólucro e do nome do pacote identifica a máquina que empacotou os ficheiros; **não identifica um servidor SAS demonstrado**. Todos os factos recolhidos têm host de origem nulo. São exemplos de parsing, organização e importação, sem constituir aceitação operacional.

O catálogo usado contém **132 regras**. As regras SysV limitam-se a entradas imediatas de `/etc/init.d`; os três alvos de autenticação Linux são exatos. No modo offline nenhuma destas consultas locais é executada. Os documentos de âmbito são [SHELL_FILE_INVENTORY.md](SHELL_FILE_INVENTORY.md) e [SHELL_FEATURE_MATRIX.md](SHELL_FEATURE_MATRIX.md).

## Resultados efetivamente produzidos

| Exemplo | Funções declaradas | Factos no pacote | Referências com hash/campo/linha verificadas | Entradas do manifesto verificadas | Estado |
| --- | --- | ---: | ---: | ---: | --- |
| metadata | metadata | 30 | 24 | 16 | `partial` |
| compute | compute, workspace, object-spawner | 27 | 21 | 16 | `partial` |
| grid | grid | 28 | 22 | 16 | `partial` |

O estado parcial é esperado: os exemplos fornecem um subconjunto dos ficheiros possíveis, omitem caminhos que não fazem parte do cenário e não executam sondas Linux/SAS/Metadata/LSF. O manifesto verifica integridade do pacote; não transforma ficheiros sintéticos ou configuração registada em prova de funcionamento.

Os 21 ficheiros de origem da execução positiva permaneceram byte a byte iguais durante a recolha. Todos os JSON/JSONL foram lidos, os tamanhos e SHA-256 do manifesto foram comparados e cada pacote foi aceite por `app.platforms.sas94.evidence.load_collection`, com validação do bundle normalizado. Os programas, logs e ficheiros confidenciais sintéticos contêm marcadores de teste que não aparecem em nenhum ficheiro de saída. Não restaram diretórios temporários privados.

A execução final usou um `PATH` restrito sem `python`, `python3`, `jq` ou `xmlstarlet`. Foram verificados modos `0700` em todas as diretorias do resultado e `0600` em todos os ficheiros e no arquivo, incluindo os modos dos membros TAR. Os hashes dos oito ficheiros do coletor permaneceram iguais entre o início e o fim destas execuções.

## Estrutura comum do resultado

Os três pacotes têm a mesma organização; os ficheiros de áreas não recolhidas podem estar vazios. A ausência de linhas de runtime/Metadata neste modo é acompanhada por eventos explícitos em `validation/events.jsonl`.

```text
sas94-<maquina-empacotadora>-<UTC>-<id>/
  collection.json
  collection/
    system/facts.jsonl
    hardware/facts.jsonl
    network/facts.jsonl
    services/facts.jsonl
    sas_installation/facts.jsonl
    sas_configuration/facts.jsonl
    sas_session/facts.jsonl
    metadata/facts.jsonl
    grid/facts.jsonl
    logs/facts.jsonl
    security/facts.jsonl
  evidence/files.jsonl
  manifest/files.jsonl
  manifest/SHA256SUMS
  validation/events.jsonl
  validation/report.json
  reports/collection-report.txt
```

Em recolhas que consultam Metadata com êxito, o coletor pode acrescentar `collection/metadata/endpoints.jsonl`. Esse ficheiro não foi inventado nestes exemplos offline: não foram obtidos endpoints através de uma consulta Metadata. As referências de host/porta nos CFG/XML continuam configuração registada.

## Exemplo Metadata

Entradas sintéticas relevantes:

```text
fixtures/metadata/
  SASHome/deploymntreg/registry.xml
  plan.xml
  config/Lev1/
    metadata-private.key
    SASMeta/MetadataServer/
      omaconfig.xml
      sasv9.cfg
      logconfig.xml
      MetadataServer.sh
      Logs/MetadataServer_fixture.log
```

A saída contém um produto e um hotfix registados no registry sintético, uma máquina/componente/deployment planeados, opções de ligação configuradas, referências de logging e contagem/linha de um erro sintético. `MetadataServer.sh` e o ficheiro `.key` são apenas inventariados. O conteúdo da chave, o corpo do script e a mensagem bruta do log não são copiados.

## Exemplo Compute, Workspace e Object Spawner

```text
fixtures/compute/
  SASHome/deploymntreg/registry.xml
  config/Lev1/
    SASApp/WorkspaceServer/
      sasv9.cfg
      autoexec.sas
      WorkspaceServer.sh
      Logs/WorkspaceServer_fixture.log
    ObjectSpawner/
      metadataConfig.xml
      logconfig.xml
```

A saída conserva um produto e um hotfix registados, MEMSIZE/SORTSIZE como valores do ficheiro, uma biblioteca `LIBNAME` literal, a referência de um `%include`, a configuração de ligação ao Metadata e observações de logging. O autoexec não é executado. A password sintética existente no XML e a macro sensível do autoexec são omitidas. Estes valores não são apresentados como opções observadas numa sessão SAS ativa.

## Exemplo Grid / LSF

```text
fixtures/grid/lsf/conf/
  lsf.conf
  lsf.shared
  lsf.cluster.example_grid
  lsbatch/example_grid/configdir/
    lsb.queues
    lsb.hosts
    lsb.params
```

A saída contém nome de cluster, parâmetros permitidos, tabelas configuradas de modelo/hosts, uma fila e limites selecionados. Um `PRE_EXEC` sintético não é exportado nem executado. `lsid`, `bhosts` e `bqueues` não são chamados no modo offline, pelo que o exemplo não comprova existência ou estado de um cluster real.

## Teste negativo de XML preservado

Uma execução anterior usou, nos exemplos Metadata e Compute, um registry sintético com uma tag de fecho em falta. O coletor registou `XML_unbalanced_tags` e rejeitou os dados desse ficheiro, sem emitir produtos nem hotfixes. As entradas e saídas anteriores foram preservadas separadamente; os exemplos positivos acima usam uma cópia corrigida e validada, em `examples/fixtures-positive`.

O registo deste teste negativo está em `/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/examples-validation-negative-registry.json`. A extração dos registries reais BIC tem testes e resultados próprios; não depende destes exemplos sintéticos.

## Como reproduzir com as entradas de exemplo

Os diretórios abaixo são exemplos de caminhos; substituir pelas localizações em que os ficheiros sintéticos foram colocados. A saída deve ficar fora das raízes de origem.

```sh
sh collect_sas94.sh --non-interactive --yes --offline \
  --client SYNTHETIC_EXAMPLE --environment TEST \
  --server-label synthetic-metadata --roles metadata \
  --sas-home /caminho/fixtures/metadata/SASHome \
  --config-root /caminho/fixtures/metadata/config/Lev1 \
  --plan /caminho/fixtures/metadata/plan.xml \
  --output-root /var/tmp/sas94-exemplos/metadata

sh collect_sas94.sh --non-interactive --yes --offline \
  --client SYNTHETIC_EXAMPLE --environment TEST \
  --server-label synthetic-compute --roles compute,workspace,object-spawner \
  --sas-home /caminho/fixtures/compute/SASHome \
  --config-root /caminho/fixtures/compute/config/Lev1 \
  --output-root /var/tmp/sas94-exemplos/compute

sh collect_sas94.sh --non-interactive --yes --offline \
  --client SYNTHETIC_EXAMPLE --environment TEST \
  --server-label synthetic-grid --roles grid \
  --grid-config /caminho/fixtures/grid/lsf/conf \
  --output-root /var/tmp/sas94-exemplos/grid
```

Para uma recolha real, a entrada normal continua a ser apenas `sh collect_sas94.sh`, com perguntas e uma confirmação. Não usar `--offline` quando o objetivo é observar o servidor Linux e executar as consultas SAS.

Para inspecionar os exemplos existentes, usar `tar -tzf <pacote.tar.gz>` para listar o conteúdo e ler os JSON/JSONL da pasta de resultados. Se `sha256sum` estiver disponível, executar `sha256sum -c manifest/SHA256SUMS` a partir dessa pasta. Não editar uma pasta selada antes da importação; os hashes deixariam de corresponder.

## Caminhos completos desta validação

- metadata: [sas94-viyadoc-20261102T154724Z-244443-1.tar.gz](/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/examples/outputs-positive-hardened/metadata/sas94-viyadoc-20261102T154724Z-244443-1.tar.gz)
- compute: [sas94-viyadoc-20261102T154724Z-244442-1.tar.gz](/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/examples/outputs-positive-hardened/compute/sas94-viyadoc-20261102T154724Z-244442-1.tar.gz)
- grid: [sas94-viyadoc-20261102T154724Z-244444-1.tar.gz](/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/examples/outputs-positive-hardened/grid/sas94-viyadoc-20261102T154724Z-244444-1.tar.gz)

Registo detalhado: `/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/examples-validation.json`. As árvores de entrada estão em `/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/examples/fixtures-positive`. Os comandos, return codes, hashes, contagens, resultados de importação e limites encontram-se nesse registo. Não existe relatório Word nesta etapa.

# SAS 9.4 — recolha, rastreabilidade e relatório experimental

Este fluxo evolui a aplicação existente. O coletor Linux é autónomo; a análise, consolidação e geração são comandos da aplicação em `app/platforms/sas94/`. As rotinas Word reutilizáveis ficam em `app/documents/`. A interface web e os comandos Viya conservam o comportamento anterior.

## Do template ao dado

O contrato controlado em `app/platforms/sas94/assets/template-contract.json` inventaria os 307 campos do template recebido, as 63 tabelas originais, capítulos, blocos e regiões genéricas. `template.coverage_catalog()` liga cada campo à informação exigida, fontes, componente, método automático/manual e validação. A entrega exporta essa matriz em JSON e Excel e associa-lhe a cobertura efetiva do caso.

`report-templates/sas94/SAS94_Installation_Report_Template.docx` é a cópia neutra consumida pelo gerador. O original privado permanece intacto. Valores, imagens particulares e propriedades da instalação de exemplo não são fontes. O modelo conserva estilos, numeração, tema, geometria e conteúdo genérico. Os quatro blocos de servidor desiguais do exemplo são generalizados para uma família que conserva os tipos de tabela e os rótulos necessários; a quantidade de blocos acompanha os hosts identificados. Assim, número de tabelas, texto e paginação variam com a topologia. Não se promete igualdade de páginas com um exemplo de outra instalação.

Os estados de observação são `confirmed`, `inferred`, `not_found`, `not_applicable`, `error` e `conflict`. `confirmed` significa que a observação tem suporte na origem indicada. `evidence_class` distingue planeamento, configuração registada, inventário, ficheiro de licença, consulta SAS e observação local. Uma licença fornecida não comprova aplicação; uma porta configurada não comprova escuta; uma consulta bem-sucedida não prova visibilidade completa de metadados. Ausência de resultado não significa não aplicabilidade.

Os argumentos explícitos de cliente/ambiente têm uma fonte `operator_context`, separada dos ficheiros. Em CSVs SAS, `recorded_at` preserva a hora declarada pela consulta e `collected_at` a hora de recolha/empacotamento, quando conhecida. Não se inventa timezone nem se usa a data do ficheiro como data da instalação.

## Fontes comerciais

Tratar os quatro ficheiros comerciais autorizados de forma independente.
Conservar a estrutura e a proveniência do SOI após a proteção das chaves.
Confirmar os hashes do original e do conteúdo sanitizado, a entrada no
manifesto e os campos no servidor. Uma falha de interpretação não elimina a
fonte. Na validação isolada, importar apenas os ficheiros comerciais
verificados. Excluir o sistema de ensaio e as respetivas medições.
Consultar [Software Order](SOFTWARE_ORDER.md) e [arquitetura](PAGE_10.md).

## Recolher em Linux

Ver [guia do coletor](../../collectors/sas94/README.md). `collect_sas94.sh` usa POSIX Shell, AWK e utilitários Linux disponíveis, sem Python nem dependências da aplicação no servidor. Copiar o pacote completo para o servidor e executar apenas:

```bash
sh collect_sas94.sh
```

Na versão 5.1, a descoberta de componentes é independente dos Tiers e da seleção inicial; ver [validação da revisão All-in-One](ALLINONE_INVENTORY_VALIDATION.md). O menu aceita papéis múltiplos e pede cliente/ambiente, **pasta de saída escolhida pelo utilizador**, caminhos de instalação, executável/configuração SAS e ligação ao Metadata Server. As sugestões de caminhos resultam de deteção local. A porta 8561 e o repositório Foundation são sugestões a confirmar. A password é pedida sem eco no terminal, sem argumento CLI ou variável de ambiente.

A descoberta de leitura ocorre antes da confirmação final, incluindo a consulta Metadata quando houver credenciais. A revisão propõe incluir os componentes adicionais. Após confirmação, a extração local e a sessão runtime prosseguem automaticamente; a consulta Metadata já efetuada é reutilizada. Recusar adicionais conserva o inventário e assinala a extração excluída como parcial.

A listagem All-in-One fornecida serviu para melhorar a procura, não como fonte de valores de configuração. A v5.1 distingue sampleplans/templates e variantes históricas; adia apenas árvores web reconhecidas de grande volume e regista o âmbito não analisado como parcial. O catálogo de 188 regras inclui os fragmentos Apache, PostgreSQL e configurações dos componentes adicionais.

Cada execução Shell cria uma pasta exclusiva e um TAR na saída escolhida, por exemplo `/var/tmp/sas94-resultados-sessao`, com gzip quando disponível; não substitui recolhas anteriores. Os comandos têm limites de tempo/output, e a leitura de ficheiros tem limites de quantidade/profundidade/bytes. Valores encontrados nos ficheiros não são usados como comandos.

A recolha seleciona informação do SO, hardware apresentado à máquina, discos/filesystems, rede, processos/serviços, portas, configuração SAS, inventários e, conforme o papel, Grid/LSF e certificados públicos. Metadados TLS não substituem um teste de cadeia de confiança ou acesso HTTP. Caminhos partilhados não identificam, isoladamente, o produto proprietário. Os pacotes não incluem chaves privadas, palavras-passe, tokens nem configurações/logs brutos.

Desde a versão 4, o Shell gera os drivers, inicia batches SAS locais e executa os programas fornecidos `Collect-SAS94-Runtime.sas` e `Collect-SAS94-Metadata.sas`. Na v5.1, a biblioteca `discovery_sas94.sh`, os cinco parsers AWK, os dois programas SAS e o catálogo devem acompanhar o Shell na mesma pasta; não é necessário submetê-los manualmente. A sessão tem um timeout próprio, verifica os outputs/estados das consultas e importa apenas resultados selecionados. O driver com credenciais e os logs batch são temporários privados, removidos ao terminar, falhar ou cancelar normalmente. As passwords não entram no pacote final.

É uma nova sessão **batch local em UTF-8**, com WORK/SASUSER próprios, tracing e XCMD desativados, sem executar autoexecs da instalação. Produtos, licença, opções e bibliotecas descrevem esse contexto; bibliotecas atribuídas apenas por autoexec num Workspace existente podem não aparecer. A consulta de metadados complementa o inventário dentro da visibilidade da conta. A ligação a Metadata remoto não executa sessões Workspace nem recolhe hardware dos restantes servidores.

Sem executável SAS local, a recolha Linux continua e as consultas SAS ficam como não executadas. Falhas de ligação/permissões e resultados incompletos mantêm o pacote parcial. `--skip-sas` recolhe Linux/ficheiros; `--offline` analisa cópias sem iniciar SAS ou consultar Linux/Grid. A automação Shell exige `--non-interactive --yes`; credenciais Metadata usam o diálogo interativo. A opção `--sas-results` pertence apenas ao coletor Python anterior, conservado para compatibilidade.

Os CSVs de metadados são relacionados por URI, atributo e associação dentro do contexto de recolha: grupos, bibliotecas/diretórios e endpoints. Valores ambíguos permanecem por confirmar. O host da sessão que consulta metadados não é atribuído como host físico de todos os objetos consultados. As referências por campo conservam as várias linhas/ficheiros usados numa relação.

## Analisar ficheiros e gerar

```bash
.venv/bin/python -m app.cli sas94 review \
  cases/sas94/bic \
  cases/sas94/bic/reports/nova-revisao \
  --client BIC --environment unknown
```

O identificador BIC foi fornecido pelo utilizador. `unknown` conserva a falta de confirmação do ambiente; um hostname com `dev` não autoriza assumir DEV. A leitura é recursiva, mas exclui relatórios anteriores, referências Word, diagnósticos e código dos coletores. Os ficheiros originais não são alterados. `Instructions.html` é excluído como fonte.

Para obter análise/matriz sem conservar um Word, usar `sas94 analyze` com os mesmos argumentos. O motor de resolução é o mesmo. Cada entrega exige um diretório novo.

## Instalações distribuídas

```bash
.venv/bin/python -m app.cli sas94 consolidate /caminho/consolidado \
  /caminho/servidor-a.tar.gz /caminho/servidor-b.tar
.venv/bin/python -m app.cli sas94 generate /caminho/consolidado /caminho/entrega
```

Os pacotes são verificados sem extrair caminhos arbitrários. Manifestos/hashes detetam alteração de conteúdo; não são assinaturas da máquina de origem. A consolidação exige identidades de cliente/ambiente compatíveis, conserva conflitos e elimina apenas duplicação exata. Hosts e papéis mantêm contexto próprio. Inventários copiados sem hostname ficam ligados ao ficheiro/grupo de origem e não são atribuídos automaticamente a um servidor.

Quando existir uma confirmação explícita de origem, `--bindings` aceita JSON que associa ficheiro ou diretório relativo a um host. Exemplo de formato, sem pressupor uma associação real:

```json
{
  "servidor-a/registry.xml": {
    "host": "host-confirmado",
    "status": "manual",
    "actor": "Responsável identificado",
    "reason": "Origem confirmada pelo responsável e registo da recolha"
  }
}
```

Uma associação com `status: inferred` permanece candidata. Contradições com o hostname declarado numa fonte ficam assinaladas. Nomes de pasta não substituem uma declaração de origem.

## Rever lacunas e proveniência

Cada entrega inclui:

| Ficheiro | Finalidade |
| --- | --- |
| `SAS94_Installation_Report.docx` | Relatório experimental, com lacunas a amarelo |
| `collection.json` | Observações normalizadas, hosts, inventários e referências |
| `Template_Structure.json` | Estrutura completa do template e classificação das regiões |
| `Template_Coverage_Matrix.xlsx/.json` | Rastreabilidade dos 307 campos de origem |
| `Coverage_Report.json` | Cobertura das secções e ocorrências do relatório gerado |
| `Evidence_Inventory.xlsx` | Fontes e factos extraídos |
| `Evidence_Analysis.md` | Interpretação das fontes e limites |
| `Gap_Analysis.xlsx/.json/.md` | Lacunas específicas deste caso e como as obter |
| `provenance.json` | Origem de cada preenchimento, incluindo respostas manuais |
| `Validation_Report.json` | Integridade, conflitos e validação documental |
| `manifest.json`, `SHA256SUMS` | Integridade dos ficheiros entregues |

Preencher a coluna **Resposta do técnico** do `Gap_Analysis.xlsx` e guardar uma cópia. Usar `--answers <ficheiro.xlsx>` numa nova geração; JSON indexado pelo identificador de campo também é aceite. Respostas vazias não inventam informação. Fórmulas Excel e valores secretos não são aceites. As respostas precisam de âmbito e responsável; datas de licença/ficheiros não são datas da intervenção.

O inventário pode conter informação útil sem correspondência visual direta no Word, como detalhes de certificados ou diferenças entre snapshots. Essa evidência permanece no pacote; não se altera o significado de um campo do template para a fazer caber. Em particular, o tamanho medido do depot não é o espaço mínimo exigido, e campos CPU/MODEL de uma licença não são inventário de hardware.

## Testes e limites de aceitação

Os testes portáveis exercitam parsers, menus, limites, segredos, XML/ZIP malformados, consolidação, conflitos, respostas manuais, topologias com mais de quatro hosts e estrutura/proveniência Word. A execução automática é testada com um executável simulado: diálogo completo, password oculta, permissões, falhas, timeout/cancelamento, filtragem e pacote final. Isto valida a orquestração, não o motor SAS nem a autenticação num Metadata Server real. Um teste marcado `private_fixture` verifica o conjunto BIC real, quando presente. Os comandos Linux foram testados também na máquina local, com identidade diferente do cliente.

A configuração de logging e a captura `PROC PRINTTO` de produtos/licença exigem confirmação na instalação real. Ficheiros/estados em falta não permitem declarar a sessão completa. Ver [validação Shell](SHELL_VALIDATION.md), [catálogo de ficheiros](SHELL_FILE_INVENTORY.md) e [diferenças funcionais](SHELL_FEATURE_MATRIX.md).

O relatório experimental BIC não prova execução de SAS/LSF, disponibilidade das aplicações, autenticação ou restauro. Esses resultados exigem acesso ao ambiente real e permanecem explícitos. A pré-visualização PDF, quando produzida para revisão, não regrava o Word principal. Rever paginação no Microsoft Word antes da aceitação final.

O Docker inclui o código/contrato/template SAS94 necessários aos comandos da aplicação. O coletor remoto, casos privados, testes e diagnósticos ficam fora da imagem. O serviço continua em `app.main:app`, UID 10001, `/data`, porta 8000 e um worker. Não foi acrescentada seleção SAS94 à interface web nesta fase.
# Shared CLI and web processing — 11 December 2026

The CLI and web adapters use `app.platforms.sas94.processing` for archive loading,
consolidation, attributed architecture answers, original identity capture recovery,
diagrams, Word generation and automatic document validation. No AI service,
credentials or runtime agent is used. Excel remains optional.

Existing single-input commands remain supported. Multiple native Collector
archives can be generated directly without manual extraction or an intermediate
workbook:

```sh
python -m app.cli sas94 generate /private/metadata.tar.gz /private/new-report \
  --additional-collection /private/compute.tar.gz \
  --additional-collection /private/midtier.tar.gz
```

Use a new output directory for every version. The same archive set and attributed
answers produce equivalent technical Word content and diagrams through CLI and
web. ZIP timestamps, execution audit timestamps and publication paths may differ.
Normalized JSON without original identity captures remains a valid draft input;
the engine never reads arbitrary recorded server paths to manufacture a final
identity approval. `hostname -s` is retained as a separate original short-name
capture when `uname -n` reports a full FQDN.

Consolidation rejects contradictory physical identities sharing one host scope.
Different configured SAS aliases can refer to one machine only when the original
OS identity evidence supports that association. Technical facts and their sources
remain preserved. Large web publications stream JSON and retain unchanged
in-memory evidence branches instead of duplicating entire bundles for UI metadata.

Private JSON artifacts above 4 MiB use deterministic gzip storage. The publication
manifest hashes the exact stored bytes; authenticated provenance downloads retain
the JSON API with HTTP gzip encoding. Large SQLite evidence fields use a versioned
gzip envelope with logical byte count and SHA-256 verification. Historical plain
JSON remains supported. Existing memory, expansion and disk limits are retained;
compression does not discard evidence or bypass a resource limit.

Large CLI normalized exports keep the `collection.json` filename and use the
same strict `gzip-json-v1` envelope (logical byte count, SHA-256 and base64 gzip
payload). Small normalized JSON and historical directory/ZIP packages remain
supported. Both `sas94 consolidate` and report/review exports can be reloaded
through the shared loader. Only this recognized normalized envelope may exceed
the 16 MiB raw-source/member cap: its stored limit is 128 MiB, within the unchanged
512 MiB normalized package total, and its logical expansion is bounded by
`MAX_EXPANDED_MB` (2048 MiB by default). Unknown envelope versions, incomplete
metadata, modified hashes and expansion mismatches are refused. The writer
applies the same stored/logical limits before publishing the collection file.
Hashes check integrity, not trust or authenticity of the original machine.

Oversized CLI JSON sidecars use `.json.gz`; `manifest.json` remains plain and
records exact stored bytes. Use `app.json_storage.read_json_artifact(path)` to
read plain, gzip or versioned JSON artifacts transparently. The original
Collector archive formats and their limits are unchanged. Normalized inputs
without original machine identity captures still produce drafts.

Metadata joins use a shared capture boundary: independently recorded package
path/hash, original query directory, query host and capture time. A repeated
caller-supplied collection ID cannot link complementary rows from two packages.
Legacy normalized inputs use their preserved source catalog for the same checks.
Per-row query timestamps remain provenance; they may legitimately vary during
one SAS Metadata query and do not identify separate executions by themselves.

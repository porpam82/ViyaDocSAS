# SAS 9.4 v5 — descoberta independente da arquitetura

> Histórico da versão 5.0.0. A revisão atual baseada no inventário All-in-One está em [ALLINONE_INVENTORY_VALIDATION.md](ALLINONE_INVENTORY_VALIDATION.md).

Implementação e validação de 2026-11-03. O comando continua a ser `sh collect_sas94.sh`, sem Python no servidor de recolha. As funções indicadas pelo operador deixaram de filtrar a descoberta; servem para comparar e confirmar o âmbito da extração.

## Problemas encontrados e alterações

| Implementação anterior | Correção efetiva |
| --- | --- |
| `match_file` filtrava regras pelo papel antes de descobrir outros componentes | Pesquisa inicial independente de `--roles`; classificação por componente e autorização posterior |
| Diretórios e ficheiros fora das 132 regras não apareciam como componentes | Inventário de diretórios/ficheiros, assinaturas em nomes personalizados e componentes desconhecidos explícitos |
| Uma SASHome e uma raiz de configuração | Opções repetíveis, raízes adicionais no diálogo, vários níveis/contextos/instâncias |
| Grid dependia da seleção inicial | Pesquisa de raízes LSF indicadas/detetadas e sinais de processos; Control/Execution não são inferidos de `lsf.conf` |
| Metadata era inventário de objetos/endpoints sem projeção de componentes | `sas.components` com objetos, relações, localidade, caminhos registados e proveniência |
| Regras de ficheiros sobrepostas podiam determinar um papel incorreto | Autorização pelo componente proprietário; configuração partilhada/Foundation usam `all` |
| Um return code zero do parser podia deixar o inventário completo apesar de XML não interpretado | Estado do parser e limites de exportação propagados ao resultado do ficheiro/componente |
| Cancelamento não tinha fase de descoberta | Prévia de leitura, comparação, decisão sobre adicionais e confirmação final; cancelamento elimina os resultados próprios da prévia |
| A biblioteca incompleta podia permitir continuar sem a função de confirmação | Falha explícita na leitura/verificação das funções, antes de prosseguir com a recolha |

Uma regressão foi encontrada nos testes BIC: deduplicar raízes apenas pelo caminho fazia uma vista de logs esconder os parsers de response files da mesma diretoria. A versão final deduplica por **tipo de raiz + caminho**; o classificador consolida os ficheiros depois de combinar as regras aplicáveis. O teste específico verifica uma única extração/inventário por ficheiro e hashes corretos.

## Componentes e responsabilidades

```text
collectors/sas94/
  collect_sas94.sh                    # diálogo, credenciais, fases e pacote
  discovery_sas94.sh                  # descoberta local, âmbito e autorização
  classify_sas94_components.awk       # assinaturas, ownership, componentes/estados
  parse_sas94_files.awk               # campos permitidos e endpoints configurados
  parse_sas94_results.awk             # sessão SAS, grafo Metadata e componentes
  parse_sas94_system.awk              # Linux e consultas Grid
  sas94_json.awk                      # JSON/UTF-8, segredos e proveniência
  file_catalog.tsv                   # 132 regras de ficheiros conhecidos
  Collect-SAS94-Runtime.sas            # preservado
  Collect-SAS94-Metadata.sas           # preservado
app/platforms/sas94/evidence.py        # inventário dedicado discovered_components
tests/test_sas94_discovery.py
tests/test_sas94_component_classifier.py
tests/test_sas94_component_metadata.py
```

Não existem regras para enumerar combinações como Metadata+Compute ou Metadata+Grid. Cada componente é descoberto e classificado separadamente. O [catálogo de componentes](DISCOVERY_COMPONENTS.md) explica os marcadores, os candidatos, os ficheiros desconhecidos e os limites. A [projeção Metadata](METADATA_DISCOVERY.md) explica as associações e a distinção local/remoto.

Componentes do filesystem, do Metadata e candidatos de runtime usam namespaces diferentes. Não se fundem por semelhança de nome. Ficheiros, processos, serviços e parâmetros de endpoints locais são relacionados por caminhos observados; Metadata usa relações explícitas. Um caminho registado no Metadata nunca autoriza uma pesquisa local.

`identification_status` distingue identified/candidate/unknown. `collection_status` distingue completed/partial/failed/not_available, no âmbito das evidências selecionadas. Nenhum destes campos certifica saúde operacional. Candidatos/desconhecidos, exclusões, parsing incompleto e limites ficam parciais ou indisponíveis. Os serviços/processos candidatos sem caminho identificável mantêm caminhos nulos.

## Fluxo do operador

O diálogo solicita identidade, funções conhecidas, diretoria de resultados e caminhos reais, permitindo mais raízes. Se houver SAS local, solicita ligação Metadata e password oculta. Segue-se a descoberta de leitura, incluindo Metadata quando a ligação for fornecida. A revisão apresenta os componentes e propõe incluir todos os adicionais; recusar mantém o inventário, com a extração desses componentes explicitamente excluída.

Após a confirmação final, a recolha prossegue automaticamente. A consulta Metadata da prévia é reutilizada. Não são executados scripts/autoexecs encontrados, não há mudanças de configuração nem escrita Metadata/Grid. As permissões 0700/0600, isolamento das credenciais, limites e empacotamento privado da v4 foram mantidos.

## Testes de topologia e comportamento

Os 15 cenários exigidos foram exercitados com o Shell real sobre fixtures, usando Metadata como orientação inicial mesmo quando os restantes componentes eram diferentes:

| Cenário | Verificação |
| --- | --- |
| Metadata isolado | Marcadores e configurações Metadata |
| Compute isolado | Workspace e Object Spawner descobertos apesar da seleção Metadata |
| Middle Tier isolado | Web Application Server e Web Server |
| Metadata + Compute | Ambos preservados |
| Metadata + Middle Tier | Ambos preservados |
| Compute + Middle Tier | Ambos preservados |
| Metadata + Compute + Middle Tier | Todos preservados |
| Metadata + Grid Control | Configuração LSF e sinal de processo de controlo |
| Compute + Grid Execution | Configuração LSF e sinal de processo de execução |
| VAAR separado | Candidato VAAR preservado sem afirmar serviço ativo |
| All-in-One | Conjunto de componentes sem exclusão por Tier |
| Componentes em caminhos personalizados | Níveis, contextos e nomes de instâncias arbitrários |
| Componentes desconhecidos | Inventário e estado parcial |
| Metadata inacessível | Descoberta/extração local conservada |
| Instalação parcialmente configurada | Diretoria candidata sem configuração não fica completa |

Outros testes verificam menu auto/all, raízes múltiplas, Foundation sem inferir Compute, recusa de adicionais na CLI/diálogo, serviço com nome personalizado, processos/serviços sem caminhos, symlinks, XML inválido, proveniência dos endpoints, pacotes v4, biblioteca truncada e sobreposição de raízes logs/configuração.

Os testes de Metadata verificam igualdade exata com hostname/FQDN observado, máquinas partilhadas, aliases não confirmados, endpoints VIP, componentes irmãos, relações explícitas, caminhos remotos e limites. A comparação com o backup demonstrou que os cinco modos anteriores do parser mantêm stdout/stderr e return codes; os programas SAS não foram alterados.

A baseline teve **379 testes aprovados**, incluindo navegador. A suite final teve **461 testes aprovados em 201,77 segundos**, incluindo navegador, com os mesmos dois avisos de depreciação anteriores. Comando: `PWSH=/tmp/viyadocsas-powershell-validation/7.4.22/pwsh .venv/bin/python -m pytest -q -m ""`. O comando e resultado estão em `tests-after-command.json` e `tests-after-final.txt` no diretório de evidência. Os hashes do código/testes antes e depois coincidem (`sources_unchanged: true`); uma execução intermédia anterior à correção das raízes foi preservada separadamente e não constitui a validação final.

## BIC e regressão de conteúdo

Só são utilizadas as quatro raízes originais do BIC: `Meta,CS,MID`, `VaaR`, `license`, `planfile`. O programa SAS recebido não é executado nem copiado; Word de referência e relatórios anteriores não fornecem dados.

A repetição após corrigir as raízes recuperou a paridade factual com a v4: **13 parsers**, **137 registos de configuração**, **63 portas**, XML **373 produtos/158 hotfixes**, TXT **375/158**, plano **3 máquinas/73 componentes/156 deployments**. A divergência XML/TXT permanece explícita. Os sete factos adicionais esperados são quatro componentes, política de descoberta, resumo e uma entrada de inventário de ficheiro.

Os quatro componentes offline estão parciais, três não classificados. Nenhum host físico foi inferido; nenhum hardware da máquina de análise foi atribuído ao BIC. Manifestos, ligações às fontes, permissões e pesquisa de 23 candidatos de credenciais passaram sem divulgar valores. A geração experimental é um teste da integração, mantendo a entrega BIC anterior preservada.

A comparação preservou semanticamente **2 097/2 097 factos anteriores**, incluindo valores, estados e referências de ficheiro/hash/linha/locator. No Word, os **10 110 elementos, atributos e estrutura do documento principal** coincidem; só mudam o texto da data gerada e os timestamps de criação/modificação. **23/25 partes DOCX descomprimidas** são byte-idênticas. Os 176 campos mantêm os mesmos estados: 50 confirmados, 122 em falta, 3 gerados e 1 ocultado por sensibilidade. IDs e timestamps da nova recolha mudam na proveniência; não se afirma equivalência binária nem aceitação visual em Word.

A regressão Viya mudou apenas três datas geradas pelo relógio atual. Com o relógio do baseline fixado em memória, **50/50 membros DOCX são iguais**. Não houve alteração do código Viya para o teste. Não se afirma igualdade do ZIP comprimido nem aceitação visual de paginação.

## Distribuição portátil

O TAR v5 contém 10 ficheiros de execução, cinco documentos e um `SHA256SUMS`, sem Python, PowerShell, testes ou dados privados BIC. O guia foi adaptado para links locais dentro do pacote; a validação distribuída contém um resumo sem caminhos/dados de cliente. Os ficheiros de execução são byte-idênticos às fontes da suite final. Foram verificados checksums internos/externos, equivalência do TAR com a expansão do TAR.GZ e links dos documentos distribuídos.

Foram executadas duas recolhas com o pacote realmente extraído, usando `/bin/sh` e um PATH sem Python/jq/xmlstarlet nem ferramentas opcionais de serviços/rede/LSF. Ambas descobriram Metadata, Workspace e componentes desconhecidos em caminhos personalizados apesar da orientação inicial Metadata. A importação e a validação pela aplicação passaram. Com SHA-256 disponível, os hashes foram verificados; sem a ferramenta, o pacote declarou corretamente ausência de verificação criptográfica. Modos 0700/0600, ausência de marcadores secretos sintéticos e de 23 candidatos BIC foram verificados. Estes ensaios são offline e não substituem aceitação SAS real.

## Preservação, runtime e limites

O backup completo anterior à alteração verificou **5 362 ficheiros**. Os casos anteriores, incluindo a distribuição v4, templates, estado, dependências e índice Git permanecem preservados. Não houve staging, reset ou commit. O índice anterior e a ausência de HEAD não são apresentados como estado Git limpo.

`app.main:app`, as rotas e os caminhos dos templates foram verificados localmente. Docker conserva COPY/allowlist e dependências; o pacote remoto não entra na imagem. **Não foi efetuado build/runtime Docker nesta sessão**: continuam indisponíveis privilégios de daemon e pré-requisitos rootless. Verificações estáticas não substituem execução num container.

Limitações explícitas:

- A descoberta cobre raízes fornecidas/identificadas e sinais acessíveis, com limites declarados. Não pode garantir identificar componentes completamente fora dessas raízes e sem qualquer sinal local.
- Nomes de diretórios ou serviços podem ser candidatos. Componentes desconhecidos são inventariados; nem todos os parâmetros personalizados podem ser interpretados.
- Metadata não comprova instalação local nem disponibilidade dos endpoints; o inventário depende da visibilidade da conta.
- Várias instalações podem ser inventariadas, mas a sessão batch usa o executável/configuração selecionados. Não se inicia automaticamente um batch por instalação adicional.
- SAS/Metadata/LSF reais, autenticação, logging/PRINTTO e variantes de produtos precisam de aceitação no servidor de destino. Os processos, serviços e resultados SAS dos testes de topologia são simulados.
- Os limites e exclusões de segurança da v4 permanecem: XML não é genérico, logs não transportam mensagens, códigos de licença/chaves/passwords não são fontes exportáveis, e uma interrupção não constitui pacote validado.

## Caminhos de entrega e evidência

Guia: [collectors/sas94/README.md](../../collectors/sas94/README.md).

Pacote: `/mnt/Lab/ViyaDocSAS/cases/sas94/bic/reports/coletor-sas94-v5/SAS94_Collector_v5.tar`, também em `.tar.gz`, com checksums. Manter os ficheiros extraídos juntos.

Backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-component-discovery-20261103T094937Z/`.
SHA-256: `448df967e2b769ecc6b2254ddb4efdd421dcdf38e20f0298174a88db04571398`.

Evidência: `/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-component-discovery-20261103T094937Z/`:

- `tests-before.txt`, `tests-after-final.txt`, `tests-after-command.json`.
- `classifier-smoke-postfix/validation.json` — repetição sobre as fontes finais; a execução anterior está em `classifier-smoke-final/`.
- `metadata-discovery-validation/Metadata_Discovery_Validation.md`.
- `bic-discovery-validation/retry-typed-roots/` — paridade factual, segredo, integridade e Word experimental.
- `Viya_Preservation_Validation.md` e `runtime-docker-validation/Runtime_Docker_Validation.md`.
- `distribution-validation.json` e `final-repository-audit.json`.

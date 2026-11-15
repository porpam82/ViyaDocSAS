# SAS 9.4 — validação do coletor Shell v4

> Histórico da versão 4. A versão atual acrescenta descoberta independente dos Tiers; consultar [DISCOVERY_VALIDATION.md](DISCOVERY_VALIDATION.md).

Data: 2026-11-02. O coletor Linux v4 está implementado em POSIX Shell/AWK, com execução automática dos programas SAS existentes. A validação local cobre execução sem Python, parsing BIC real, falhas simuladas, segurança, importação e geração experimental. **SAS, Metadata e LSF reais continuam por validar no servidor de destino.**

## Análise e decisão de implementação

A versão anterior tinha um coletor Linux Python 3.6+ de biblioteca padrão, um coletor Windows PowerShell, dois programas SAS e uma aplicação Python de análise/Word. Reutilizaram-se os programas SAS e a aplicação. A orquestração Linux e a projeção dos resultados foram reimplementadas em Shell/AWK para eliminar Python do servidor de recolha. O Python da aplicação e dos testes não é uma dependência do pacote remoto.

A [matriz de funcionalidades](SHELL_FEATURE_MATRIX.md) identifica implementação anterior/nova, fontes, dependências, cobertura e reduções explícitas. O [inventário por função](SHELL_FILE_INVENTORY.md) documenta as **132 regras** executáveis de [file_catalog.tsv](../../collectors/sas94/file_catalog.tsv), incluindo limites, sensibilidade, leitura e comportamento perante ausência.

Estrutura final dos componentes desta alteração:

```text
collectors/sas94/
  collect_sas94.sh                  # entrada Linux v4
  sas94_json.awk                    # JSON, UTF-8, filtragem e proveniência
  parse_sas94_system.awk            # Linux, hardware e consultas LSF
  parse_sas94_files.awk             # projeções dos ficheiros catalogados
  parse_sas94_results.awk           # resultados SAS/Metadata e endpoints
  file_catalog.tsv
  Collect-SAS94-Runtime.sas         # programa existente reutilizado
  Collect-SAS94-Metadata.sas        # expansão de identidades opcional na v4
  collect_sas94.py                  # compatibilidade v3; fora do pacote v4
  Collect-SAS94.ps1                 # Windows; fora do pacote v4
  README.md
app/platforms/sas94/
  shell_collection.py              # leitor de TAR/JSONL na máquina de análise
  evidence.py                      # integração com normalização/consolidação
tests/test_sas94_shell_*.py
docs/sas94/SHELL_*.md
```

Não foram deslocados casos privados nem removidas versões anteriores. Mantêm-se `app.main:app`, templates, dependências, código Viya e configuração Docker. A extensão Metadata para Person/AuthenticationDomain é ativada pela v4; o comportamento anterior continua por omissão para os coletores anteriores. Não são consultados Login objects/passwords nem realizadas escritas Metadata.

## Testes executados

A baseline anterior à alteração foi **236 testes aprovados**, incluindo navegador. A suite final teve **379 testes aprovados em 141,24 segundos**, incluindo navegador e os testes de permissões com ACL, com os mesmos dois avisos de depreciação. Os hashes do código e testes mantiveram-se iguais durante a execução. O resultado, comando e hashes antes/depois estão em `tests-after-final.txt` e `tests-after-command.json` no diretório de evidência abaixo.

| Área | Verificação efetiva |
| --- | --- |
| Entrada Linux | `/bin/sh`, PATH sem Python/python3/jq/xmlstarlet, ferramentas opcionais ausentes, sem TAR/gzip/SHA-256 |
| Interação | PTY real, funções múltiplas, sugestões CFG, caminhos com espaços, uma confirmação, cancelamento |
| Credenciais | Eco desligado antes do pedido, password com aspas/caracteres SAS, ausência em argv/ambiente/transcrições/pacote |
| Permissões | ACL herdada real; modos 0700/0600 nos resultados e membros TAR; chmod recusado ou ineficaz interrompe antes de escrever o segredo |
| Falhas | SAS ausente, autenticação simulada recusada, outputs incompletos, timeout com/sem setsid, SIGTERM e limpeza de descendentes |
| Ficheiros | Ausência, permissões insuficientes, symlinks, limites de profundidade/volume, logs grandes/antigos e código não executado |
| Parsers | XML/CFG/response/registry/SID/autoexec/LSF, CSV multilinha, estados de query, endpoints por relações explícitas, UTF-8 e omissão de segredos |
| Linux/TLS | `/proc` real, topologia CPU completa/incompleta, RAM, filesystems, origem de comandos, rede, PEM/DER públicos |
| Pacotes | TAR/pasta sem extração arbitrária, nomes/tipos/limites/JSON/manifestos, hashes opcionais, duplicados e conflitos |
| Aplicação | Importação/consolidação, múltiplos hosts, Word/proveniência, regressão Viya e navegador |

Os executáveis SAS usados nos testes de orquestração são simulações POSIX. Não validam sintaxe no motor SAS, autenticação real, visibilidade Metadata nem comportamento `LOGCONFIGLOC`/`PROC PRINTTO`. Os parsers AWK foram exercitados nas implementações disponíveis; isso não constitui certificação de todas as distribuições Linux.

## Caso BIC: dados reais, recolha offline

Foram usados exclusivamente os diretórios originais `Meta,CS,MID`, `VaaR`, `license` e `planfile` de `/mnt/Lab/ViyaDocSAS/cases/sas94/bic/`. Nenhum relatório, Word de referência ou `Instructions.html` forneceu valores. O programa SAS recebido não foi executado nem incluído no pacote.

| Fonte | Resultado verificado |
| --- | --- |
| Registry XML | 373 produtos / 158 hotfixes |
| Registry TXT | 375 produtos / 158 hotfixes |
| Deployment Plan | 3 máquinas planeadas / 73 componentes / 156 deployments |
| Preservação | 14 originais e 53 ficheiros anteriores de relatórios BIC inalterados |

A divergência XML/TXT permanece por fonte. O pacote contém 2 235 factos normalizados, sem atribuir hardware da máquina de análise ao BIC. Os ficheiros offline não estabelecem a associação física de cada fonte a um servidor; essa ligação não foi inventada.

O ciclo Shell → TAR → importação → consolidação → Word experimental foi executado. A cobertura deste ensaio offline é de **50 ocorrências confirmadas, 3 geradas, 1 omitida por política e 122 sem dados**. Há 6 secções parciais e 19 em falta. Este ensaio verifica o novo formato de recolha; não substitui o relatório BIC anterior nem afirma cobertura equivalente ao levantamento completo dos originais. O coletor no servidor acrescentará a identidade local e as observações acessíveis de Linux/SAS/Metadata. As lacunas continuam identificadas a amarelo.

O ensaio verificou 69 referências de proveniência e preservou 251 fragmentos genéricos. A pesquisa por 23 candidatos de credenciais nos outputs, Word e XLSX passou sem divulgar esses valores. A paginação visual em Microsoft Word não foi certificada.

## Linux local e exemplos

Uma execução real nesta máquina de desenvolvimento, identificada como cliente `ViyaDocSAS development validation`/ambiente `LOCAL`, recolheu 28 factos no formato Shell, convertidos em 91 observações normalizadas. Hostname/RAM/proveniência foram comparados com `/proc`; modos 0700/0600 e limpeza dos temporários foram verificados. Não foi iniciado SAS nem atribuída esta informação ao BIC.

Os [três exemplos sintéticos](SHELL_EXAMPLES.md) foram gerados pelo próprio Shell sem Python no PATH: Metadata com 30 factos, Compute/Workspace/Spawner com 27 e Grid com 28. Os exemplos positivos de Metadata/Compute extraem realmente um produto e um hotfix cada. Manifestos, proveniência, importação, limites de visibilidade e modos privados passaram. Um exemplo anterior com XML desequilibrado permanece como teste negativo: o parser rejeitou-o, sem inventar produtos.

## Regressão e preservação

O novo documento Viya difere do baseline anterior apenas em três datas geradas pelo relógio atual: 49 dos 50 membros DOCX são byte a byte iguais. Uma segunda execução isolada com a data de baseline fixada em memória produziu **50/50 membros iguais**. Não foi alterado o código para esta comparação nem se afirma igualdade do ZIP comprimido.

A auditoria comparou hashes de 346 ficheiros de casos anteriores, 5 templates, 6 ficheiros de estado, dependências, configuração de deployment, código Viya/documentos/web e índice Git: preservados. Não houve staging, reset ou commit. O repositório já não tinha HEAD e tinha um índice anterior invulgar; o estado Git não é apresentado como limpo.

Docker: os caminhos e a allowlist mantêm `app/`, os templates runtime e `requirements/runtime.lock`, excluindo coletores remotos, testes, casos, diagnósticos e estado. **A validação de build/runtime ficou bloqueada**: a tentativa de iniciar um daemon isolado terminou com código 1 por falta de privilégios; os pré-requisitos rootless não estão disponíveis. Não houve instalação nem sudo. Verificação estática não substitui uma execução Docker.

## Limites que permanecem explícitos

- XML portátil cobre o subconjunto catalogado; UTF-16, namespaces, DTD/CDATA e formatos não reconhecidos ficam indisponíveis. Não há parser XML genérico externo.
- O depot mede espaço alocado por `du`, sem total lógico independente. Não mede o mínimo necessário para instalar SAS.
- Logs conservam contagens/posições, não mensagens confidenciais. Configuração registada e erros de logs não provam estado funcional.
- Bibliotecas/opções da nova sessão batch sem autoexec podem diferir do Workspace habitual. CPUCOUNT e licença nunca substituem hardware Linux.
- A autenticação implementada usa utilizador/password e SAS Bridge configurado; SSO/Kerberos requer aceitação específica. TLS/certificados públicos não constituem handshake validado.
- A conta Metadata limita visibilidade de objetos. Endpoints são registos, sem testes de conectividade. Consultas LSF dependem do ambiente e autorização locais.
- Root/a própria conta, SIGKILL e falha de energia podem ultrapassar as garantias de privacidade/limpeza. Não se promete apagamento físico em filesystems com snapshots. Sem setsid, processos reparentados podem escapar à identificação de descendentes.

Para aceitação no ambiente real: executar o pacote completo com `sh collect_sas94.sh` em cada papel, confirmar parâmetros, verificar `validation/events.jsonl` e os resultados runtime/Metadata/endpoints, comparar uma amostra com a configuração administrativa e consolidar os pacotes. Não são necessárias submissões manuais de programas SAS.

## Evidência e entrega

Backup completo verificado, anterior à alteração:
`/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-posix-shell-20261102T144751Z/` — 4 787 ficheiros; SHA-256 do arquivo `d9b2d3bea035d349fefe22382594263bd48fd49f3b7fb8eadfc5ed526ba66183`.

Evidência desta execução:
`/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-posix-shell-20261102T144751Z/`.

- `tests-before.txt`, `tests-after-final.txt`, `tests-after-command.json`.
- `final-bic-validation/permission-hardened/BIC_Validation.md` e `validation.json`.
- `final-bic-validation/permission-hardened/experimental-word/SAS94_Installation_Report.docx` e `Gap_Analysis.xlsx`.
- `final-local-linux-validation/permission-hardened/local-linux-verification.json`.
- `examples-validation.json`, `Viya_Preservation_Validation.md`, `preservation-validation.json`.
- `docker-validation/Docker_Validation.md` e `validation.json`.
- `distribution-validation.json` e `final-repository-audit.json`.

Distribuição: `/mnt/Lab/ViyaDocSAS/cases/sas94/bic/reports/coletor-sas94-v4/SAS94_Collector_v4.tar`, também disponível em `.tar.gz`, com `SHA256SUMS`. Inclui Shell, quatro parsers AWK, catálogo, dois programas SAS e documentação. Não inclui Python, PowerShell, dependências da aplicação, testes ou ficheiros privados BIC.

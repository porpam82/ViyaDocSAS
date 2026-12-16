# CHANGELOG — SAS94 Collector v5.2.65

## v5.2.65 — Protected commercial sources and account discovery

- Resolve literal current Grid, Process Manager, installer and service user
  candidates through bounded numeric identity and membership probes.
- Retain commercial SID letter lines across spacing and CRLF variations.
  Exclude activation payloads and keep technical dates outside the letter.
- Preserve independent commercial XML and HTML, including HTML-only locations.
- Protect installation keys across wrapped table cells and record omitted sources.
- Preserve restricted local licence evidence from the configured Grid path.
- Keep report decisions on the server and retain the existing command.

## v5.2.64 — Current configuration and commercial sources

- Exclude retained configuration copies while preserving active backup policies.
- Keep independent technical settings when removing sensitive shell and CFG values.
- Preserve authorised order XML and HTML when preliminary order recognition fails.

## v5.2.63 — Private sources by default

- Preserve selected current sources and read-only outputs for server parsing.
- Distinguish original bytes, sanitised copies, restricted projections and omissions.
- Include matched commercial sources with key protection. Keep extracts optional.
- Recognise the literal SAS/SHARE*NET product in the shared SETINIT parser.

## v5.2.62 — Current service configuration

- Include current CONNECT Spawner usermods, Web Application Server startup prerequisites and LSF daemon control scripts in existing bounded discovery.
- Exclude historical copies. Preserve original and filtered modes. No new commands.

## v5.2.61 — Automatic installation resources

- Remove Depot and Deployment Plan questions. Preserve the remaining dialogue and CLI overrides.
- Resolve installed and configured orders before collecting selected local and complementary commercial fields.
- Distinguish recorded paths, available media, occupied size and applicable retained plan copies.
- Preserve licence evidence, service behaviour and existing bounds. Local candidate only.

## v5.2.60 — Complete source-bound public service operands

- Preserve literal dash aliases and public Usage when dispatcher extraction is
  explicitly partial. Bound multiline strings, continuations, heredocs and help
  tables without executing scripts or treating opaque content as shell code.
- Extract the explicitly selected Environment Manager Agent bundle and join only
  its captured helper interfaces to the matching outer control and argument
  branch. Require source hashes, the same capture and filesystem path observations.
- Collect a sanitized selector and the selected helpers through existing read
  limits; no service execution, arbitrary bundle choice or raw properties copy.
- Retain existing Collector interfaces, archive formats, licence completeness,
  supported topologies and SAS Viya workflows. Runtime processing requires no AI.

This local candidate requires the release gate and fresh private acceptance.
Results for earlier versions below do not certify this version.

## v5.2.59 — Report-quality corrections

- Narrow observed-log filename classification; executable names containing
  `_log` do not establish logging destinations. Explicit logging configuration
  and genuine log files remain supported.
- Capture documented public service operands and bounded service/source evidence
  without executing management scripts or evaluating shell expressions.
- Capture sanitized startup-directory evidence for context-specific library
  resolution; preserve unresolved relative paths when a base is unproved.
- Preserve successful explicit-empty Common Vault settings distinctly from failed
  queries. Project only required local backup configuration fields in both
  collection modes; never copy backup contents or raw BackupServer.ini.
- Discover the same sanitized local-backup projection when the selected
  configuration root contains deployment levels, preserving scan bounds and
  historical/payload pruning in both collection modes.
- Preserve complete licence discovery and existing archive/CLI interfaces.
- Correct BusyBox AWK portability and reject NUL from original file/stdin bytes
  before projection, preserving source lines and DTD/entity rejection.

These sources are consumed by the shared CLI/web processing engine. The release
regression gate and report DOCX integrity gate are mandatory. Validation evidence
for this candidate is recorded separately; historical results below apply only
to the named previous version.

## v5.2.58

Data: 7 de dezembro de 2026. Base: v5.2.56 mais as correções já realizadas na
v5.2.57. Os arquivos anteriores permanecem intactos.

## Alterações desta entrega

- Identificação automática do servidor e seleção dos tiers antes de ambiente,
  identidade do relatório, saída e caminhos; bibliotecas dos menus preservadas.
- Política de tiers calculada antes da descoberta e partilhada pelas decisões
  de interface, execução SAS e nome dos resultados; seleção múltipla preservada.
- Cliente, website HTTPS e autor pedidos uma única vez em Metadata/Single Machine.
- Depot e Deployment Plan condicionados aos mesmos tiers. A ausência voluntária
  não produz factos de caminho em falta nem lacunas do catálogo Depot/Plan.
- Grid/LSF tem uma condição independente, baseada nos tiers ou em instalação
  detetada. Descoberta e recolha Process Manager preservadas.
- Middle Tier/Web e Grid Control isolado deixam de pedir ou executar Foundation.
  Compute, Metadata, Grid Node, VAAR e Single Machine mantêm a recolha Runtime.
- Pastas `SAS94-RESULTADOS_<tiers>` e pacotes com sufixo de tiers em ordem estável;
  hostname, timestamp UTC, PID, sequência e overrides da saída preservados.
- Manifesto acrescenta `selected_roles`, `tier_identifier` e
  `report_identity_applicable`; cliente pode ser null quando não aplicável.
- Importador valida esse contrato e aceita pacotes sem identidade do relatório.
  Consolidação independente da ordem, sem sobrescrever cliente, website ou autor
  Metadata por valores ausentes; conflitos reais continuam a ser rejeitados.
- Eventos/inventário acrescentam `outcome`: SUCCESS, NOT_APPLICABLE, SKIPPED,
  WARNING ou FAILED. Estados técnicos antigos e retorno dos comandos preservados.
- Resumo usa leitura do nível superior do JSON. Contadores de operações separados
  de limitações dos factos; estados aninhados não são novamente contabilizados.
- Exclusões voluntárias e caminhos opcionais omitidos são SKIPPED; ações fora do
  tier são NOT_APPLICABLE. Falhas reais e avisos continuam visíveis no resumo.
- `ERROR:` no batch.log passa a FAILED na validação local, mesmo com retorno zero.
- Consultas Metadata também passam a ocorrer após confirmação no modo de extratos.
- Documentação, matriz por tier e testes atualizados; comando de entrada permanece
  `sh collect_sas94.sh`, sem novas dependências no servidor.

## Correções anteriores preservadas nesta versão

- PRX compatível com delimitadores @; GETOPTION sem keyword para opções booleanas;
  retenção de `_ERROR_` nos estados da consulta Metadata.
- Remoção do limite de 1.500 candidatos por tipo; limites globais permanecem.
- Importação Metadata até 128 MiB por parser, registos até 1 MiB com proveniência,
  maior orçamento de factos/tempo e divisão das saídas de extratos por registos.
- Identificação de erros no log da mesma invocação SAS através de host, comando,
  diretoria, data e hash, sem associar logs de outra execução.
- Prioridade a processos SAS/LSF/PM; limite de 4.096; não invocar readlink em
  executáveis inacessíveis; systemctl em lotes de 16 sem templates não instanciados.
- Descoberta de jfd, js.conf e instalações PM; jadmin -V/-h; showstatus apenas se
  anunciado na ajuda instalada. Nenhuma operação de alteração de flows/serviços.
- Limites de pesquisa 20.000 entradas, profundidade 12, 180 segundos por raiz;
  comandos gerais 30 segundos, fontes 16 MiB e total de originais 256 MiB.
- Integridade SHA-256, ficheiros/pastas privados, exclusões de dados e credenciais
  dedicadas, modo original e modo de extratos, fallbacks e proveniência preservados.

Ver CAUSAS.md para a análise das 1.660 falhas e VALIDACAO.md para o âmbito efetivo
dos testes. A aplicação de análise foi atualizada juntamente com o Collector;
um gerador anterior que exija cliente em todos os pacotes precisa dessa atualização.

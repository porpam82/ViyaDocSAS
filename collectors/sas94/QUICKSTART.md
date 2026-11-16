# SAS 9.4 technical collector — 5.2.53

Copy **SAS94_Collector_v5.2.53.tar.gz** to the Linux SAS server. This one archive
contains all required companion files. In the directory containing the archive,
paste the following block; `&&` stops the sequence if extraction or directory
selection fails:

```sh
tar -xzf SAS94_Collector_v5.2.53.tar.gz &&
cd SAS94_Collector_v5.2.53 &&
sh collect_sas94.sh
```

The optional `.tar.gz.sha256` file is not required to start collection. If you
copied it too and `sha256sum` is available, you can check the archive separately
with `sha256sum -c SAS94_Collector_v5.2.53.tar.gz.sha256` in the archive's directory.
Do not run that optional command when the checksum file has not been copied.

The collector starts with `SAS 9.4 — recolha técnica | Collector v5.2.53` and the
`Cliente:` prompt. Answer the dialogue in the same terminal. If it is already
showing this prompt, collection setup has started; do not paste shell commands
into that prompt. Results default to `SAS94_Collector_v5.2.53/SAS94-RESULTADOS`,
inside the extracted collector folder. Enter accepts this location; type another
absolute path at the output prompt to change it. The collector creates the folder
when needed. This default also applies when started from another directory or
without interaction. An explicit `--output-root /path/to/results` replaces the
default suggestion; omit that option to use the internal folder.

Run the package on every SAS machine in a multi-machine environment. Keep the
same customer/environment spelling across those machines and select the tier
of the current server. Choose 7 / Single Machine (All in One) only when the
complete environment is on this machine. Enter 1,2 when Metadata and Compute
share the current server.
Return each machine's intact result archive, keeping environments separate.

No Python, jq or additional software installation is required. Keep the shell,
AWK, TSV and SAS companion files together. Use an account authorised to read
the installation and, if applicable, execute SAS batch and read Metadata.

## Guia dos campos

O arranque mostra a versão em execução. Se ainda aparecer 5.2.38 no nome da
pasta, copie e extraia o novo arquivo e execute o script dentro de
`SAS94_Collector_v5.2.53`. Uma cópia antiga não se atualiza automaticamente.

Na escolha do ambiente, a lista aparece no próprio diálogo, sem mudar de ecrã
nem apagar as perguntas anteriores. Marque **uma** opção:

```text
1 [ ] Development
2 [ ] Test
3 [ ] Pre-Production
4 [ ] Production
5 [ ] Other
```

- Num terminal compatível, clique na linha ou prima 1–5: surge `[x]` nessa opção.
- Prima Enter ou clique em **Confirmar** para aceitar. As setas movem o foco;
  Espaço ou `x` marcam a opção. Nenhum ambiente fica selecionado à partida.
- **Other** permite escrever a designação usada pela sua organização.
- **0** ou Escape abre o menu simples: escreva o número e prima Enter.
- Em terminais sem suporte, sem `stty` ou com menos de 72 colunas/18 linhas,
  o menu simples aparece automaticamente. Também aceita nomes como `QA` ou `TEST`.

O rato depende do suporte do terminal SSH a eventos de rato do tipo xterm/SGR.
Se o terminal não indicar a posição do cursor, a mesma lista continua a aceitar
teclado. Se a janela for redimensionada durante a escolha, surge o menu simples.
Não exige instalação de Python, dialog ou whiptail no servidor. O modo do
terminal e do rato é reposto ao sair do menu, incluindo em caso de interrupção.
`--environment 'Nome'` continua a aceitar valores explícitos sem abrir o menu.

O collector já não pede participantes, alterações ou finalidades de grupos.
Esses detalhes ficam para a preparação do relatório.

Em **Servidor a analisar**, o nome é detetado e mostrado automaticamente;
já não é pedido ao utilizador. A pasta de resultados é pedida a seguir,
em **Onde guardar os resultados**. Enter aceita `SAS94-RESULTADOS` dentro da
pasta do collector; para mudar, escreva outro caminho absoluto.

O **website oficial do cliente** serve para procurar o logótipo na preparação
do relatório, no posto de trabalho. O collector apenas guarda o endereço.
O **autor do documento** preenche o campo de autor no relatório. Enter salta
qualquer um destes campos para ser completado mais tarde.

O diálogo está dividido em secções. Nas perguntas de sim/não, responda `s` ou `n`;
Enter escolhe a letra em maiúscula (`[s/N]` = não; `[S/n]` = sim). Também são aceites
`sim`, `não`, `nao`, `y`, `yes` e `no`. Texto inválido faz repetir a pergunta.

Nos caminhos, **saltar** significa continuar sem preencher esse campo:

- **Enter para saltar**: continua sem indicar um caminho.
- **Enter aceita; - salta**: Enter usa o caminho sugerido; `-` continua sem ele.

Em **SASConfig/SASCFG**, indique de preferência a pasta que contém Lev1/Lev2,
por exemplo `/opt/sasinside/SASConfig`. Também pode indicar diretamente
`/opt/sasinside/SASConfig/Lev1` como raiz inicial desse nível. Outras raízes
indicadas ou caminhos identificados nos processos podem acrescentar componentes.

O executável SAS é procurado em `SASHome/SASFoundation/9.4/sas`. Quando encontrado,
é usado automaticamente, sem mostrar o caminho no diálogo. O `sasv9.cfg` dessa mesma instalação também
é usado automaticamente. Se faltar, procura-se uma configuração BatchServer ou
WorkspaceServer na raiz indicada ou nos seus níveis. Uma única candidata é usada;
várias candidatas exigem escolha. Sem configuração indicada, pode usar o padrão
do SAS. Não é escolhido outro SAS do PATH quando falta o da instalação indicada.

Exemplo do fluxo normal:

```text
--- Caminhos SAS ---

SASHome (Enter para saltar): /opt/sasinside/SASHome

SASConfig/SASCFG (ou Lev1/Lev2) (Enter para saltar): /opt/sasinside/SASConfig

--- Caminhos opcionais ---

SAS Software Depot (Enter para saltar):

Deployment Plan (pasta ou plan.xml) (Enter para saltar):
```

| Campo | O que indicar |
| --- | --- |
| SASHome | Pasta dos produtos instalados. |
| SASConfig/SASCFG | Pasta que contém Lev1/Lev2, ou um nível específico. |
| Executável SAS | Automático quando encontrado; caso contrário, indicar o caminho ou saltar. Saltar mantém a recolha local, sem sessões SAS/Metadata. |
| Configuração batch | Automática quando identificada; em caso de dúvida, indicar um `sasv9.cfg` completo ou usar o padrão do SAS. |
| SAS Software Depot | Pasta dos ficheiros de instalação, se disponível. |
| Deployment Plan | Pasta que contém `plan.xml`, ou o caminho completo do ficheiro. |
| Grid/LSF | Pasta de configuração Grid/LSF, se existir. |
| Metadata Server | Obtido da configuração quando há um endereço único; só é pedido se não for identificado com segurança. |

Em Deployment Plan, pode escrever `/opt/sasinside/Plan_SID`: o collector valida
`/opt/sasinside/Plan_SID/plan.xml`. Também aceita esse caminho completo. Se faltar
o ficheiro, pede outra pasta/caminho. Não procura outros XML por adivinhação.

As perguntas sobre logs adicionais, configurações/certificados e outra raiz
foram retiradas. A recolha nas raízes indicadas continua. Para fontes fora delas,
use `--logs /pasta`, `--additional /pasta` ou repita `--sas-home`/`--config-root`.
São fontes para configurações, localização de logs e inventário técnico; nem
tudo é apresentado no documento.

No tier Metadata (ou All in One), o Collector procura `metaparms.sas` em
`SASConfig/Lev*/<contexto>/MetadataServer/`, ou a partir do nível indicado.
Se encontrar um único ficheiro válido, usa a ligação e as credenciais sem
perguntas. Lê apenas opções literais; não executa o ficheiro nem o inclui no
pacote. Se faltar, estiver inválido ou houver vários, pede a ligação e as
credenciais, aproveitando os endereços encontrados nos `sasv9*.cfg`.
Enter no utilizador vazio ou `--skip-metadata` salta essa consulta.
Nos restantes tiers não faz perguntas nem consultas Metadata.

O Collector invoca automaticamente o SAS com os programas distribuídos:
`Collect-SAS94-Metadata.sas` no tier Metadata e `Collect-SAS94-Runtime.sas`
localmente onde o executável estiver disponível. Recolhe os resultados em
JSONL e cria o pacote. Não é necessário executar os `.sas` manualmente.
As fontes das localizações de logs continuam a ser recolhidas nos caminhos
indicados, sem perguntas adicionais. Fontes ausentes ficam assinaladas.

Para substituir os valores automáticos, use `--sas-executable /caminho/sas` e
`--sas-config /caminho/sasv9.cfg`. `--sas-config -` usa o padrão do SAS;
`--skip-sas` desativa sessões SAS e consultas Metadata. Os ficheiros recolhidos
continuam sujeitos à disponibilidade e às permissões da conta.

Selecionar funções locais ou fornecer `plan.xml` não substitui a ligação Metadata.
Quando indicada, a consulta Metadata de leitura decorre durante a descoberta,
antes da confirmação final; a password continua oculta e não é pedida se omitir.

## Confirmar a recolha

No resumo, `Servidor Metadata` identifica o destino da consulta SAS. O nome do
repositório, normalmente Foundation, continua a ser usado internamente e não
ocupa uma linha no resumo. Os caminhos dos logs vêm das configurações recolhidas.

`Iniciar a recolha? [S/n]:` — Enter ou s inicia; n cancela.

## Relatório legível da recolha

No final, abra **`reports/RELATORIO_RECOLHA.txt`** na pasta de resultados.
O caminho completo aparece no ecrã. Não precisa de ler os JSONL.

O relatório mostra:

- O que foi executado e se as consultas SAS produziram resultados.
- As falhas e limitações que precisam de revisão.
- Os ficheiros originais e o que foi extraído de cada um.
- A pasta e o nome do resultado em `ficheiros/`, seguindo o caminho original.
- Os ficheiros legíveis de sistema, hardware, produtos, serviços e logs.

Os extratos mantêm caminhos e referências de origem. Um ficheiro apenas
inventariado não tem necessariamente conteúdo exportado. O Collector guarda
campos técnicos selecionados em `nome-original.extrato.txt`. Só mantém o nome
original quando possui uma cópia integral segura, verificada por bytes e SHA-256.
Os extratos não servem para restaurar a instalação.
As vistas em texto têm limites de tamanho, assinalados caso sejam atingidos.

A recolha está limitada às fontes do relatório: configurações SAS e de logs,
produtos/hotfixes, identidade de rede, hardware, serviços, contas e consultas SAS.
Não recolhe logs operacionais, JARs, bibliotecas genéricas ou certificados.
O Deployment Registry é lido dos ficheiros existentes na instalação.


**Estado: parcial** significa que há informação incompleta ou indisponível.
A criação do pacote não confirma que todas as consultas resultaram.
Se o SAS falhar, o relatório mostra o código de saída e, quando reconhecido,
o tipo de erro de arranque. As credenciais e os logs SAS brutos não são exportados.

Antes de iniciar, o ecrã apresenta apenas servidor, tiers, caminhos e tipos de
informação previstos. A lista detalhada fica nos resultados, sem ocupar o ecrã.

## Servidores de dados e contextos SASApp

O resumo identifica os contextos SASApp e as instâncias de servidores de dados
observados nas raízes analisadas. As configurações PostgreSQL permitem reconhecer
instâncias com outros nomes, além de WebInfrastructurePlatformDataServer,
AdvancedAnalyticsCommonDataServer e DecisionManagerCommonDataSvr.

A contagem refere-se a instâncias encontradas, não a bases de dados dentro de cada
instância nem a serviços comprovadamente ativos. Pastas sem marcadores suficientes
ficam candidatas. As ligações a bases externas dependem das configurações e dos
resultados Metadata disponíveis; ligações criadas apenas por jobs podem ficar fora
da recolha. Não são executadas consultas SQL nem recolhidos dados das tabelas.

## Report information

The dialogue asks for customer/project, official customer website, environment,
author, output directory, server tier and actual SAS paths. The server name is
detected automatically.
The SAS executable is selected automatically from the supplied SASHome when available.
On the Metadata tier a valid, unique metaparms.sas supplies the connection;
otherwise manual credentials are requested with password echo disabled.
Review discovered local components and confirm collection. Local tiers guide
discovery. Only an explicit All in One choice declares the complete environment
to be on this machine; other tiers do not decide the number of machines.

The dialogue asks **Autor do documento (preenche o campo de autor no relatório; Enter para saltar)**
after the environment question. You can provide it with `--document-author 'Name'`.
It is recorded as a manual declaration, not inferred from the login account.
The report uses that same author name in Reviewed By; no second name is requested.
The UTC extraction date is recorded automatically. At report generation, its
month/year becomes a yellow default for visual review. Document History uses
version 1.00 and the standard distribution rows SAS Project Team and
(Customer) Project Team. The report's Document Name and published filename use
SAS® 9.4 CustomerName - Environment - Post-Engagement Implementation Report v1.00.
These defaults do not assert a completed human review or distribution.

Participant names, custom changes and group purposes are no longer requested in
the collector dialogue. Complete these at the report workstation. Existing
--customer-contacts, --sas-contacts, --report-custom-changes and
--report-group-purposes flags remain available for explicit automated input;
these declarations are never inferred from accounts or current file settings.
No questions are added after collection starts.

For section 4.1.9, report defaults are Modification; Performance for setenv.sh;
Configuration for all other missing reasons. Xmx/Xms keep source units and
remain yellow for user review. Current file values retain source provenance
and do not prove a historical change. Optional explicit declarations override
the defaults. Send the intact output archive: evidence/files.jsonl links every
original path to its sanitized extract, including same-named files from different
instances. See reports/configuration-input.txt inside the collected package.

Version 5.2.17 also reads selected Metadata application context roots, web-server
assignments, backup retention and VA properties. It includes deployed/service
component associations for endpoint ownership. Raw Notes and command operands
are not exported. Metadata queries remain bounded; truncated/inaccessible Notes
stay partial. The revised SAS query requires validation on a real SAS engine;
the release tests use simulated Metadata results and local Shell fixtures.

The report owner designated section 3.3 as standard text. The generator retains
its original wording and substitutes only customer, environment and installed
SAS version. The engagement date reuses the month/year in Document History and
stays yellow for visual verification. No separate questions about engagement
dates, preparation, collaboration/migration or scope are needed.

Participant declarations are environment-wide and need only be collected once.
Use `--customer-contacts` and `--sas-contacts` for unattended collection. Facts
are saved in `collection/system/facts.jsonl` with operator provenance. Conflicting
participant lists require resolution at the report workstation. The legacy
`--engagement-dates`, `--engagement-preparation`, `--engagement-collaboration`
and `--engagement-scope` options still record supplied observations for backwards
compatibility; the approved report rules no longer consume them.

## Tier deste servidor

Depois da pasta de resultados, selecione um ou vários tiers. Nos terminais
compatíveis, clique nas linhas para marcar/desmarcar `[x]`; também pode usar os
números, as setas e Espaço/x. Enter ou Confirmar aceita a seleção, sem abrir outra
janela. `0` muda para o menu por números abaixo; `q` sai. Se o terminal não
suportar o menu interativo, aparece diretamente a alternativa por números:

```text
--- Quais são os tiers deste servidor? ---

1 Metadata
2 Compute
3 Middle Tier
4 Grid Control/Management
5 Grid Node
6 Visual Analytics/VAAR
7 Single Machine (All in One)
0 Sair

Tiers deste servidor (1-7; ex.: 1,2):
```

Indique os números separados por vírgulas: **1,2** seleciona Metadata e Compute
no mesmo servidor; **1,2,3** acrescenta Middle Tier. Selecionar vários tiers não
afirma que o ambiente completo está nesta máquina. **7** declara Single Machine
(All in One). A opção **9** foi removida do menu.

Nos caminhos, indique a **SASHome** que contém os produtos instalados. A pasta
SASConfig não é aceite como SASHome apenas por existir. O executável é procurado
automaticamente em `SASHome/SASFoundation/9.4/sas`.

Para **SASConfig/SASCFG**, indique uma pasta com níveis `Lev1`, `Lev2`, etc., ou
o próprio nível, como `/caminho/SASConfig/Lev1`. Uma pasta sem um nível `Lev`
seguido apenas de números é rejeitada. As validações aplicam-se aos caminhos
indicados no diálogo; entradas CLI/offline avançadas mantêm recolhas parciais.

A descoberta de componentes continua a funcionar internamente. Os tiers que
escolheu são guardados separadamente dos componentes adicionais encontrados,
para preencher o relatório sem misturar classificações internas. Os pacotes
anteriores mantêm os seus valores originais.

Na automação, `--deployment-type single|multi|auto` aceita uma declaração explícita.
Os nomes e números antigos de `--roles` mantêm os seus significados CLI; prefira
nomes na automação. `--roles all-in-one` declara Single Machine; combiná-lo com
`--deployment-type multi` é rejeitado. `--server-label` permite uma referência
explícita sem alterar o hostname observado.

You select the output directory. To suggest it while keeping the dialogue:

```sh
sh collect_sas94.sh --output-root /var/tmp/sas94-resultados-sessao
```

Each run creates a new result directory and TAR (gzip when available).
`reports/collected-files.txt` links original files to the selected, sanitised
technical evidence delivered under `evidence/configuration/`. Inspect
`validation/report.json` and `validation/events.jsonl` even when a package is
produced. Missing tools, inaccessible sources and limits are recorded; archive
creation does not mean all probes succeeded. `--help` lists the collection limits.

For report page 01, this package collects the customer/environment declaration,
deployment declaration, Linux release from `/etc/os-release`, SID `tletter.txt`
product summaries and named registry components. Provide the actual Depot or
an additional directory containing the relevant SID. SID names describe
licensing; they do not prove installation or active use. Report version/date
are generated later. The new `--customer-website` option or website prompt records the official HTTPS site with manual provenance; no website is contacted from the SAS server. The site is used later at the report workstation to obtain a logo with its source URL and hashes. Word templates are never installation evidence.

The collector does not install software, restart services, modify Metadata or
execute arbitrary configuration/autoexec code. It extracts selected fields,
not unrestricted original configuration files or credentials. Optional SAS
batch/Metadata queries remain subject to availability and access. Linux,
configuration and evidence export continue when these queries fail.

For Software Order Information (original template page 7), version 5.2.5 also reads selected safe attributes from
`order_data/*/order.xml` in the selected depot and `order.xml` copies under the
additional input root. Existing SID/registry evidence remains available. Order
numbers, site identifiers and media metadata retain their source/hash/line;
installation keys are excluded. `order_ext.xml` and `platreq.xml` are inventoried
only. Media timestamps are not treated as the commercial Order Date. Commercial
order date and commercial/contract site identifiers still require the relevant
order e-mail or an attributed customer answer.

Version 5.2.7 runs `du -sh` against the selected **full SAS Software Depot**
directory and retains `du -sk` for precise allocated KiB and portable fallback
when `-h` is unavailable. Both probes use the configured command timeout; neither
follows directory symlinks. The two observations are separate scans, so an active
Depot can change between them. No additional operator question is required.
`collection/sas_installation/facts.jsonl` records `sas.paths.depot_size_human`
and `sas.paths.depot_size_bytes`, with host, source command, time and status.
Missing commands, access failures and timeouts are recorded without losing the
rest of the package. Offline copies are not measurements of the client host.

By report-owner instruction, Software Order's customer representative field
uses the existing customer/project answer. Its depot-space field can use the
measured value labelled **occupied**; the original template label is preserved,
but this does not claim a vendor minimum. A case-specific provisional value is
highlighted for review. There is no built-in 20GB value for other installations.

Return each machine's result TAR/TAR.GZ for consolidation. The role menu, Single Machine declarations, website provenance and automatic discovery are unchanged in 5.2.7.
Local tests exercise the real shell, importer and synthetic SAS responses;
they are not evidence of successful SAS/Metadata access in your environment.

OS group collection defaults to sas,sasdemo,sassrv. For different account names,
add `--os-accounts installer,demo,service`. The report uses observed Linux/NSS
groups; Metadata groups are inventoried separately.

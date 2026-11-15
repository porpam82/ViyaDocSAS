# SAS 9.4 technical collector — 5.2.41

Copy **SAS94_Collector_v5.2.41.tar.gz** to the Linux SAS server. This one archive
contains all required companion files. In the directory containing the archive,
paste the following block; `&&` stops the sequence if extraction or directory
selection fails:

```sh
tar -xzf SAS94_Collector_v5.2.41.tar.gz &&
cd SAS94_Collector_v5.2.41 &&
sh collect_sas94.sh --output-root /tmp/sas94-resultados
```

The optional `.tar.gz.sha256` file is not required to start collection. If you
copied it too and `sha256sum` is available, you can check the archive separately
with `sha256sum -c SAS94_Collector_v5.2.41.tar.gz.sha256` in the archive's directory.
Do not run that optional command when the checksum file has not been copied.

The collector starts with `SAS 9.4 — recolha técnica | Collector v5.2.41` and the
`Cliente:` prompt. Answer the dialogue in the same terminal. If it is already
showing this prompt, collection setup has started; do not paste shell commands
into that prompt. The selected output directory is suggested during the dialogue
and is created by the collector when needed.

Run the package on every SAS machine in a multi-machine environment. Keep the
same customer/environment spelling across those machines, choose `9` for automatic
collection of discovered local components (`A` has the same scope), and declare `Multi-Machine Deployment`. Choose
`7` / All in One only when the complete environment is on that machine. Return
each machine's intact result archive, keeping different environments separate.

No Python, jq or additional software installation is required. Keep the shell,
AWK, TSV and SAS companion files together. Use an account authorised to read
the installation and, if applicable, execute SAS batch and read Metadata.

## Guia dos campos

O arranque mostra a versão em execução. Se ainda aparecer 5.2.38 no nome da
pasta, copie e extraia o novo arquivo e execute o script dentro de
`SAS94_Collector_v5.2.41`. Uma cópia antiga não se atualiza automaticamente.

Na escolha do ambiente, marque **uma** opção:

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
Não exige instalação de Python, dialog ou whiptail no servidor. O modo do
terminal e do rato é reposto ao sair do menu, incluindo em caso de interrupção.
`--environment 'Nome'` continua a aceitar valores explícitos sem abrir o menu.

O collector já não pede participantes, alterações ou finalidades de grupos.
Esses detalhes ficam para a preparação do relatório.

Em **Identificação do servidor**, o nome detetado é mostrado automaticamente.
**Referência da recolha** permite uma etiqueta opcional: Enter mantém o valor
entre `[ ]`. Esta referência não altera nem substitui o hostname observado.
A pasta de resultados é pedida a seguir, em **Onde guardar os resultados**.

O diálogo está dividido em secções. Nas perguntas de sim/não, responda `s` ou `n`;
Enter escolhe a letra em maiúscula (`[s/N]` = não; `[S/n]` = sim). Também são aceites
`sim`, `não`, `nao`, `y`, `yes` e `no`. Texto inválido faz repetir a pergunta.

Nos campos de caminhos e no servidor Metadata:

- **Enter com sugestão entre `[ ]`** aceita essa sugestão.
- **Enter com `[ ]` vazio** não fornece um valor.
- **`-`** omite o valor, mesmo quando há uma sugestão.

Omitir não apaga nem altera ficheiros. Pode reduzir a informação recolhida;
a descoberta através de outras raízes/processos pode ainda encontrar essa origem.

| Campo | O que indicar / efeito de omitir |
| --- | --- |
| SASHome | Diretoria dos produtos SAS instalados. |
| Configuração SAS | Diretoria que contém Lev1/Lev2, ou o próprio nível. |
| Executável SAS | Ficheiro `SASFoundation/9.4/sas`. Se omitir, não são iniciadas sessões SAS nem consultas Metadata; mantém-se a recolha de ficheiros/sistema. |
| Configuração batch completa | `sasv9.cfg` completo usado ao iniciar SAS, não apenas `sasv9_usermods.cfg`. Enter aceita a sugestão; `-` usa os defaults do executável. |
| SAS Software Depot | Diretoria dos ficheiros de instalação descarregados da SAS; pode já não estar presente. |
| Deployment Plan | Ficheiro `plan.xml` usado na instalação, com componentes e distribuição planeada pelas máquinas. Pode não refletir alterações posteriores. É opcional; se omitido, usam-se as restantes fontes. |
| Logs/configurações/certificados adicionais | Outras diretorias relevantes fora das raízes já indicadas. |
| Outra raiz SAS | Outra instalação/configuração na mesma máquina; Enter termina a lista. |
| Grid/LSF | Diretoria de configuração do gestor de trabalhos, se usado no ambiente. |
| Metadata Server | Hostname/IP usado na ligação Metadata (pode ser um alias de serviço), não um caminho. Omitir impede a consulta Metadata nesta execução; ficheiros locais e sessão SAS continuam. As definições acessíveis apenas por essa consulta ficam em falta. |

Selecionar funções locais ou fornecer `plan.xml` não substitui a ligação Metadata.
Quando indicada, a consulta Metadata de leitura decorre durante a descoberta,
antes da confirmação final; a password continua oculta e não é pedida se omitir.

## Report information

The dialogue asks for customer/project, official customer website, environment, **deployment of the complete
environment**, optional collection reference, output directory, local roles and actual SAS paths.
The SAS executable is suggested from the selected SASHome. If available, supply
Metadata connection details; its password is entered without terminal echo.
Review discovered local components and confirm collection. Local roles guide
discovery and never establish the environment-wide deployment type.

The dialogue now asks **Autor do documento (nome completo; Enter se ainda não confirmado)**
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

## Escolher os componentes a recolher

Depois da diretoria de resultados, surge um menu com título e uma opção por linha:

```text
--- Que componentes SAS pretende recolher nesta máquina? ---
Se não souber quais estão instalados, escolha 9.

1 Metadata — definições de servidores, bibliotecas e permissões
2 Compute — execução de programas SAS
3 Middle Tier — aplicações e serviços Web
4 Grid Control/Management — gestão do Grid
5 Grid Node — execução de trabalhos no Grid
6 Visual Analytics/VAAR — análise e relatórios visuais
7 Single Machine (All in One) — ambiente completo nesta máquina

9 Deteção automática — procurar os componentes SAS nesta máquina
A Todos os componentes locais — mesma recolha que a opção 9
0 Sair

A opção 9 procura nos caminhos que indicar a seguir e nos processos/serviços.
Depois mostra os componentes encontrados para rever antes de confirmar.

Use 7 apenas se TODO o ambiente SAS estiver nesta única máquina.
Com 1 a 6, também poderá incluir outros componentes encontrados.

Opção (ou várias, por exemplo 1,2):
```

A opção **9** permite avançar sem saber que componentes estão instalados.
Os caminhos SAS são pedidos a seguir; os componentes encontrados são apresentados
antes da confirmação. A consulta Metadata também contribui quando a ligação é
fornecida. A recolha continua sujeita aos acessos e limites do collector.

A opção **A** faz atualmente a mesma recolha que **9**; fica registada a opção
escolhida. Ambas podem ser usadas numa instalação com uma ou várias máquinas.
Execute o collector em cada máquina que pretenda documentar.

A opção **7** regista a sua confirmação de que todo o ambiente está nesta máquina.
As restantes opções são seguidas de uma pergunta separada:

```text
--- O ambiente SAS está numa ou em várias máquinas? ---
Considere todos os servidores que fazem parte deste ambiente.

1 Uma máquina (Single Machine Deployment)
2 Várias máquinas (Multi-Machine Deployment)

Arquitetura (1/2; Enter se não souber):
```

Enter deixa a arquitetura por confirmar para análise das evidências na geração
do relatório. As opções 1 a 6 permitem indicar componentes conhecidos; os restantes
componentes encontrados podem ser incluídos na revisão.

Os números do menu e as opções CLI existentes são preservados. Na automação,
use nomes em `--roles`, pois os números CLI históricos diferem dos do menu.
`--roles all-in-one` regista Single Machine; combiná-lo com `--deployment-type multi`
continua a ser rejeitado. A descoberta de LASR continua disponível sem acrescentar
texto técnico ao menu inicial.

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

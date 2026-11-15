Current draft: [4.1.7 through section 11, including SAS Training](REMAINING_SECTIONS.md).
Lloyds v36 contains both complete report drafts, sources, gaps and PDF review
indexes. Earlier reviewed content is retained from v35. Collector 5.2.17 adds
selected Metadata properties/relationships and optional owner report details.
This draft awaits the owner's page-by-page review; live SAS validation remains
outstanding. Entries below are historical page reviews.

Previous review: [4.1.6 Location of SAS log files](LOG_LOCATIONS.md).
Lloyds v35 preserves all other Word sections. Pre-production has seven absolute
locations, fourteen relative names/patterns and seven missing destinations;
Production has four, fourteen and ten respectively. Collector 5.2.15 extends
selected Metadata/local log projection. Live SAS validation remains outstanding.
The notes below retain earlier review history.

Latest review: 4.1.5 now includes the explicitly authorized Metadata backup
directory. Lloyds v33 has eight sourced rows per environment. Collector 5.2.14
adds the selected LogicalServer Note property; see
[PRODUCT_REPOSITORIES.md](PRODUCT_REPOSITORIES.md).

Current section review: [4.1.5 SAS Product Repositories](PRODUCT_REPOSITORIES.md).
Lloyds v32 uses seven explicit repository paths per environment; portable
collector 5.2.13 adds the selected Metadata Note projection. Live SAS validation
of that query remains outstanding. Section 4.1.6 has not been revised.

# SAS 9.4 — recolha e relatório experimental

Reusable report-owner instructions and the reviewed-page index are maintained
in [REPORT_RULES.md](REPORT_RULES.md). It separates global rules from case-specific
answers and records the implemented scope and remaining limitations.

Latest generated section awaiting owner review: [Key Configuration Files, 4.1.4](KEY_CONFIGURATION.md).
Lloyds v31 maps all 33 entries in both environments: one owner-confirmed path,
three explicit configuration-directory references and 29 derived standard paths
highlighted yellow for verification. Source/derivation and collection checks are
recorded per field. Only 4.1.4 changed. The collector remains 5.2.12; complete
original-path packages are needed to verify the inferred locations.

Previous correction: [Product Bundle installation folders, section 4.1.2](PRODUCT_FOLDERS.md).
The owner's strict template instruction is reaffirmed in [REPORT_RULES.md](REPORT_RULES.md).
Lloyds v29 restores the complete original paragraph and removes the three
incorrectly transplanted path paragraphs. All 184 registry rows remain, sorted
by product name as specified in the original. Section 4.1.3 is preserved.

Previous page review: [SAS Product Hot Fixes installed, section 4.1.3](HOTFIXES.md).
Lloyds v28 records 86 hotfix IDs across 58 products in each environment, grouped
and sorted with the original prose and table format. Only this section changed.
Source mappings and `Hotfixes.pdf` accompany both deliveries. The review stops
before 4.1.4 Key Configuration Files. Collector 5.2.12 already collects the
required registry records; no new target dependency is needed.

Previous review: [Configuration Details / General Summary](GENERAL_SUMMARY.md).
The two Lloyds v27 deliveries retain the complete summary and disk inventories.
The three paths confirmed by the owner are no longer yellow. Web authentication
defaults to `SAS Authentication` in yellow, pending visual verification.
Collector 5.2.12 adds optional hypervisor discovery and Foundation configuration
checks. Product Bundle installation folders were also confirmed: 184 rows per
environment from registry product `displayname` and `location`.
[Page 11](PAGE_11.md) retains the approved registry list.
Collector selections have priority; absent Plan selections may use recorded
responsefile evidence without implying a new filesystem check. Collector 5.2.10
continues to collect the selected Plan before scanning. See
[Production v24 validation](PAGE_11_PRODUCTION_V24.md).

Latest correction: [Original page 10 standard text](PAGE_10_TEXT.md). Lloyds v20
restores the original section 3.5/3.5.1 introductions with only installation
account, environment, SAS release and revision substituted. Diagnostic text
stays in the evidence/mapping files. Existing collector 5.2.9 covers these fields.

Latest page review: [Deployed Physical Architecture — original page 10](PAGE_10.md),
with [validation results](PAGE_10_VALIDATION.md). Lloyds v19 provides an English,
source-backed diagram for each environment. Missing service relationships remain
yellow. Existing collector 5.2.9 already supplies the mapped input categories.

Previous review: [Licensed Software Components — original page 9](PAGE_09.md),
with [validation results](PAGE_09_VALIDATION.md). Lloyds v18 fills the licence
tables and retains previous pages. Only Contracts Site Number remains missing
in this section; existing collector 5.2.9 projections already cover the technical inputs.

Previous review: [Engagement Summary — original page 8](PAGE_08.md),
with [validation results](PAGE_08_VALIDATION.md). Collector 5.2.9 asks only participant details; Lloyds v16 reuses the Document
History date and the original standard section 3.3 wording. Earlier approved
pages remain preserved.

O fluxo reutilizável está implementado em `app/platforms/sas94/`, com recolha Linux autónoma sem Python em `collectors/sas94/collect_sas94.sh`. Analisa fontes existentes, verifica/consolida pacotes de vários servidores e gera Word, matriz completa, inventário, lacunas e proveniência. A interface web mantém o fluxo Viya.

O guia atual é [COLLECTION_WORKFLOW.md](COLLECTION_WORKFLOW.md). As instruções de execução remota estão no [README dos coletores](../../collectors/sas94/README.md).

O caso de validação de conteúdo do relatório é `cases/sas94/bic/`. Uma listagem independente de um ambiente All-in-One, em `cases/sas94/inventario_sas.txt`, orienta a revisão do coletor v5.1 e não é atribuída ao BIC. O cliente foi identificado pelo utilizador; o ambiente permanece por confirmar. Fontes sem identificação do host não são associadas por proximidade de pasta. As entregas BIC são independentes do caso anterior e das suas 381 perguntas.

A entrega a rever mantém-se em `cases/sas94/bic/reports/validacao-automatizada-v2/`, com Word, matriz, lacunas e proveniência. O coletor atual está em `cases/sas94/coletor-sas94-v5.2/SAS94_Collector_v5.2.tar`; as versões anteriores foram preservadas. A [revisão e validação v5.1](ALLINONE_INVENTORY_VALIDATION.md) e o [inventário por função](SHELL_FILE_INVENTORY.md) descrevem a implementação atual. A [validação Shell v4](SHELL_VALIDATION.md), a [matriz de funcionalidades v4](SHELL_FEATURE_MATRIX.md) e a [validação anterior do relatório](VALIDATION.md) permanecem como histórico, com os resultados e limitações de cada fase.

No servidor Linux, extrair o pacote v5.2 e executar `sh collect_sas94.sh`, sem Python. O diálogo pede a pasta de destino definida pelo utilizador, funções, caminhos SAS e dados de ligação Metadata, incluindo a password sem eco. A descoberta inclui a consulta Metadata de leitura quando forem fornecidas credenciais; a seguir apresenta os componentes e propõe incluir os adicionais. A confirmação final inicia a extração local e a sessão batch de runtime, reutilizando os resultados Metadata. Guarda uma pasta e um TAR novos nessa localização, com gzip quando disponível. `/var/tmp/sas94-resultados-sessao` é um exemplo de escolha, não um destino fixo. O coletor Python v3 permanece disponível separadamente para compatibilidade.

A sessão automática é batch local em UTF-8, com autoexecs da instalação desativados. A configuração/opções/bibliotecas observadas podem diferir de uma sessão Workspace existente; ligar ao Metadata Server não recolhe hardware remoto. Sem SAS local, continua a recolha Linux e ficam registadas as consultas não executadas. Os testes com executável simulado validam o fluxo, mas autenticação, logging e consultas SAS exigem execução na instalação real.

A [versão v5.2](COLLECTION_CONTENT_VALIDATION.md) corrige a seleção do executável e entrega extratos técnicos por ficheiro, com um índice que distingue conteúdo extraído de simples inventário.

O template controlado é `report-templates/sas94/SAS94_Installation_Report_Template.docx`. O contrato executável inventaria os 307 campos e todas as regiões do original. Os valores/imagens particulares do Word nunca fornecem dados da instalação; apenas estrutura, formatação e conteúdo genérico. As lacunas ficam a amarelo, com valores conhecidos sem destaque. Os blocos repetem-se conforme os hosts/licenças demonstrados pelas fontes, pelo que a paginação e quantidade de tabelas podem variar.

A [correção exclusiva da capa](COVER.md) utiliza `sas94 cover`: recupera a lista de produtos/soluções e a formatação original dos campos, preservando byte a byte o conteúdo posterior à capa de uma entrega anterior.

Continuam a exigir execução no ambiente real: recolha de cada host SAS, sessões SAS configuradas, Grid/LSF e validações de funcionamento/autenticação/restauro. Dados humanos e contratuais exigem registos ou respostas identificadas. Não confundir configuração registada com instalação validada.

## Histórico preservado do primeiro caso

O texto seguinte descreve a fase anterior, em `cases/sas94/instalacao-01/`, não a implementação atual nem o estado BIC.


Os ficheiros do primeiro caso estão em `cases/sas94/instalacao-01/`. A revisão atual está em **`reports/revisao-responsefiles-v4/`**, preenchida com evidência dos oito XML e dos oito responsefiles. O Word fornece estrutura, apresentação, texto genérico e tabelas; nunca valores da instalação de exemplo. A geração SAS 9.4 ainda não está integrada na aplicação; a aplicação continua a gerar relatórios Viya 4.

O ficheiro a rever é `cases/sas94/instalacao-01/reports/revisao-responsefiles-v4/SAS94_Installation_Report_Responses_v4.docx`, acompanhado pelo PDF de 50 páginas. Os 307 campos são substituídos por valores com fonte ou por **Por confirmar a amarelo**. Apenas a informação em falta fica destacada. `Campos_por_confirmar_com_instrucoes.xlsx` contém 381 perguntas e instruções por campo; `COMO_OBTER_INFORMACAO.md` inclui as fontes/comandos para a recolha. As respostas estão vazias. `provenance.json` identifica as fontes. Dados de planeamento e escolhas do Deployment Wizard não são tratados como comprovação operacional.

A v4 mantém as 63 tabelas e a formatação OOXML original: estilos, numeração, tema, margens, cabeçalhos/rodapés e geometria de tabelas/células. O Word principal não foi gravado pelo LibreOffice; o PDF é uma exportação separada e apenas os valores em cache de paginação foram atualizados no Word. Os inventários suplementares estão nos Excel. As linhas variáveis e a paginação dependem dos dados; não se afirma identidade visual absoluta com o exemplo preenchido.

Foram analisadas 811 propriedades dos responsefiles, excluindo 48 valores sensíveis. As 104 comparações com propriedades XML equivalentes não encontraram conflitos. Acrescentaram-se caminhos de plano/configuração, serviços, grupos, portas e opções. Onze perguntas antigas com a mesma identidade campo/localização ficaram respondidas; os novos serviços também acrescentaram perguntas, pelo que a contagem final não corresponde apenas a subtrair respostas da versão anterior.

Foram repostos todos os parágrafos genéricos, tabelas e links do modelo, incluindo a orientação geral de backup, suporte e formação. Os valores por omissão da documentação não passam a configuração confirmada da instalação. Na secção 4.1.4 e tabelas semelhantes, as chaves internas dos XML deixaram de aparecer como nomes de produtos. Quando o caminho existe nos XML mas a associação a um produto não está estabelecida, só a célula do produto fica Por confirmar a amarelo.

A versão `exemplo-preenchido-v1/` foi ultrapassada: reutilizava dados do Word como referência, o que o utilizador explicitamente proibiu em 2026-10-28. Foi preservada sem alteração para histórico e não deve ser usada como relatório da instalação.

A revisão `revisao-xml-v2/` também está preservada; foi substituída pela v3 para corrigir a identificação visual das lacunas, repor conteúdo genérico e melhorar os nomes de produtos.

A v3 foi substituída pela v4 para acrescentar os responsefiles e recuperar a formatação original. A sua gravação pelo LibreOffice tinha alterado margens/larguras/estilos e incluía quatro tabelas suplementares. `recolha-pendente-20261028/` preserva as instruções produzidas quando os responsefiles ainda estavam vazios.

## Ficheiros fornecidos

| Local | Ficheiros | Finalidade inicial |
| --- | --- | --- |
| `reference/` | `SAS 9.4 Installation Report - TEMPLATE.docx` | Exemplo preenchido para estudar a estrutura e o resultado pretendido |
| `input/` | `DocB_SASLibraries_17DEC2025.xml`, `DocB_ServerComponents_17DEC2025.xml`, `DocB_SoftwareComponents_17DEC2025.xml` | Exportações de metadados a analisar |
| `input/` | `plan 1.xml` | Plano fornecido para análise |
| `input/` | `registry_Metadata.xml`, `registry_compute.xml`, `registry_mid.xml`, `registry_vaar.xml` | Registos de componentes a analisar |
| `input/` | Oito `SDW_*.response` de instalação/configuração | Escolhas registadas do SAS Deployment Wizard; valores secretos excluídos dos derivados |
| `reports/revisao-responsefiles-v4/` | Word, PDF, inventários, questionários, instruções, proveniência e validação | Revisão atual; formato original e lacunas a amarelo |
| `reports/revisao-xml-v3/` | Revisão XML anterior | Histórico anterior aos responsefiles e à recuperação da formatação original |
| `reports/revisao-xml-v2/` | Revisão XML anterior | Histórico anterior às correções de apresentação |
| `reports/exemplo-preenchido-v1/` | Primeira entrega preservada | Ultrapassada; não usar como relatório da instalação |

O Word recebido contém informação preenchida e está em `cases/sas94/instalacao-01/reference/`, com o nome e os bytes preservados. SHA-256: `67a4b0abafe7a0109850bf8dc0713c24e09b5d9f9d1b897e12bf2f18ed22d2b5`.

Quando existir um modelo suportado, será colocado em `report-templates/sas94/`; essa pasta ainda não foi criada. Os dados pessoais, hardware, licenças, comandos e imagens do exemplo não podem preencher novos documentos, mesmo com atribuição. Cada valor necessita de evidência nos ficheiros de recolha ou resposta explícita do técnico.

Existe agora um rascunho Word para revisão, com 307 campos e uma pré-visualização PDF de 33 páginas. O [contrato do modelo](TEMPLATE_CONTRACT.md) indica os ficheiros da versão 3, o catálogo de campos e as regras de preenchimento. O rascunho está em diagnósticos, separado do original e dos templates runtime suportados.

## Análise concluída

O [mapeamento de fontes e proposta de geração](SOURCE_MAPPING.md) identifica a estrutura do Word, os dados extraíveis, os limites de cada fonte e as alterações concretas necessárias na aplicação. O detalhe privado deste caso está em `cases/sas94/instalacao-01/source-mapping.md`.

Os metadados identificam quatro máquinas. Os registry não têm um campo próprio de hostname; o qualificador de uma conta instaladora é apenas um indício. A revisão atual apresenta produtos/hotfixes por ficheiro e mantém a máquina de origem **Por confirmar** para os quatro registry. Não usa correspondências com o Word para atribuir os ficheiros aos servidores.

Os quatro responsefiles de configuração contêm o hostname local explícito, coerente com os metadados. Os quatro de instalação não o contêm; a associação física destes e dos registry continua pendente de confirmação. Os nomes dos ficheiros ou o caminho de um SID não estabelecem, por si só, essa origem nem o conteúdo da licença.

CPU, cores, RAM, discos, IPs físicos, Windows Server 2022, licenças, contactos e atividades da intervenção não são preenchidos a partir do Word. O inventário Excel contém 580 registos produto/versão, 64 pares produto/hotfix, oito bibliotecas, quatro máquinas e 33 ligações descritas, além de 43 IDs de ligação sem definição. A configuração é extraída dos XML com contexto; não foram realizados testes de saúde dos servidores SAS.

## Recolha direta sem Instructions.html

Os três programas estão em [collectors/sas94/](../../collectors/sas94/README.md):

- `Collect-SAS94.ps1`: executar localmente em cada servidor Windows para hardware, SO, serviços, portas, inventário e configuração selecionada.
- `Collect-SAS94-Runtime.sas`: executar na sessão SAS configurada para a instalação/contexto a documentar, incluindo produtos e licença aplicada.
- `Collect-SAS94-Metadata.sas`: executar com a ligação SAS Metadata e visibilidade adequadas no repositório pretendido.

O guia dessa pasta contém os comandos, os ficheiros de saída e os limites. Os resultados destinam-se a `cases/sas94/instalacao-01/input/recolha-direta/`. O Word v4 e as entregas anteriores permanecem preservados; criar os coletores não preenche automaticamente o relatório. Os coletores não usam `Instructions.html`, não executam ações de instalação/controlo de serviços e não copiam configurações brutas. A execução dos comandos Windows e dos programas SAS requer o ambiente real.

A recolha pode resolver hardware, identidades de serviços e outros dados técnicos atualmente em falta, mas não garante todas as 381 respostas. Contactos, âmbito/datas da intervenção, motivos de decisões, contratos e testes que nunca foram executados continuam a exigir evidência própria ou confirmação. Lacunas permanecem amarelas até existir uma fonte válida.

## Próximo trabalho

1. Executar os coletores seguindo o guia, analisar os estados parciais/erros e fornecer os resultados. Rever a **revisão com responsefiles v4** no Microsoft Word e responder às questões que não sejam resolvidas por evidência direta, incluindo origens históricas dos ficheiros e dados da intervenção.
2. Consolidar o contrato de preenchimento SAS 9.4 a partir dessa revisão, incluindo a expansão dos blocos/coleções conforme o número e papel dos servidores.
3. Implementar extração, resolução, perguntas e geração SAS 9.4 quando essa fase for iniciada, com testes por formato/contexto e proveniência dos valores.
4. Integrar a seleção persistente da plataforma, uploads e templates na aplicação, mantendo os fluxos Viya e a execução Docker validados.

A organização dos casos está em [../STORAGE.md](../STORAGE.md). O mapa da migração de pastas está em [../migrations/2026-10-architecture.md](../migrations/2026-10-architecture.md).

# SAS 9.4 — implementação e validação BIC

A implementação reutilizável cobre recolha Linux, parsing de fontes, consolidação de vários pacotes, matriz do template e geração experimental de Word. Os fluxos Viya e o contrato `app.main:app` mantêm-se. Não foi acrescentada seleção SAS94 à interface web.

## Resultado verificável

| Verificação | Resultado |
| --- | --- |
| Suite completa antes | 142 testes aprovados, incluindo browser |
| Suite completa final | 205 testes aprovados, incluindo browser; dois avisos preexistentes |
| Template original | 307 campos, 610 elementos do corpo e 1.611 células classificados; nenhum elemento sem classificação |
| BIC | 14 ficheiros originais + contexto explícito do operador; 2.425 observações |
| Word BIC v2 | 450 ocorrências: 195 com evidência, 3 geradas, 251 por confirmar e 1 campo secreto excluído |
| Word / estrutura | 2 contextos de servidor, 2 de licença e 39 tabelas; propriedades de formatação, texto genérico e referências validados |
| Pré-visualização | PDF de 29 páginas; Word principal não regravado |
| Viya | 50/50 componentes internos DOCX idênticos entre baseline e implementação; comparação Docker também idêntica |
| Docker | Build, UID/GID 10001, `/data`, `app.main:app`, health, HTTP, CSRF, originais, anexos e CLI Viya/SAS94 aprovados |
| Preservação | 327 ficheiros protegidos comparados; casos, relatórios anteriores, estado, Viya, dependências e índice Git inalterados |
| Segredos | 61 valores sensíveis selecionados dos originais procurados nos 66 componentes dos outputs; nenhuma ocorrência |

A única alteração intencional num dos ficheiros protegidos é a consulta do atributo `Service` em `Collect-SAS94-Metadata.sas`, necessária ao caminho dos URLs. A versão anterior está preservada. Nenhum programa SAS do cliente foi executado.

## Localização das entregas

- Word/matriz/lacunas/evidência: `cases/sas94/bic/reports/validacao-automatizada-v2/`.
- Pré-visualização independente: `cases/sas94/bic/reports/validacao-automatizada-v2-preview/`.
- Coletor distribuível: `cases/sas94/bic/reports/coletor-sas94-v2.1/SAS94_Collector_v2.1.zip`.
- Validação consolidada da execução: `cases/sas94/bic/reports/validacao-automatizada-v2-verificacao/`.
- Logs e provas técnicas: `diagnostics/operations/sas94-linux-pipeline-20261028T173926Z/`.

Os ficheiros BIC e os diagnósticos são privados e não integram o checkout/imagem. A versão v1 e o ZIP 2.0 permanecem preservados; a v2 corrige flags que apareciam como caminhos e separa os destinos de logs da tabela de configuração.

## Recolha portátil e parsing direto

O coletor 2.1 foi testado sobre os originais BIC. A importação do ZIP recupera 748 registos de produtos, 316 de hotfixes, 2 licenças, 23 produtos licenciados e um plano com 3 máquinas, 73 componentes e 156 deployments. Os registos de produtos/hotfixes incluem fontes sobrepostas: não são uma contagem de produtos únicos instalados. As máquinas do plano não são automaticamente hosts físicos.

O ciclo ZIP → validação → consolidação idempotente → pacote normalizado → Word passou. Os resumos de SID e os elementos do plano não recebem um host físico. Nenhum hardware da máquina de desenvolvimento foi usado no BIC.

O parsing direto da aplicação também interpreta os endpoints do antigo `GetTCPConnections.log`. O coletor portátil usa os CSVs do programa seguro de metadados para esse fim. As contagens de propriedades/caminhos/portas diferem conforme a granularidade; não se afirma equivalência global entre todos os formatos. O Word BIC usa diretamente os 14 originais, abrangendo a evidência disponível nesses ficheiros.

## Limites e próxima recolha

O ambiente BIC permanece por confirmar. Inventários sem identificação explícita não são associados a um servidor pela pasta. Uma licença fornecida não prova aplicação nem hardware; configuração, planeamento e consulta em execução mantêm classes distintas.

Hardware, serviços efetivos, resultados de sessões SAS, Grid/LSF, autenticação, disponibilidade e restauro ainda exigem o ambiente real. O coletor Linux foi executado nesta máquina de desenvolvimento e em fixtures; os programas SAS têm validação estática. A sintaxe do coletor é compatível com Python 3.6; a execução efetiva foi testada em Python 3.12. Contactos, intervenção e contratos precisam de registos ou respostas identificadas.

O espaçamento original da capa coloca a data na página 2 no LibreOffice. Estilos/margens não foram alterados para ocultar essa diferença. Rever a paginação no Word; não se promete identidade de páginas com um exemplo de outra topologia. As lacunas estão a amarelo, e a origem de cada preenchimento consta de `provenance.json`.

## Alterações e decisões de arquitetura

```text
app/
  cli.py                         # acrescenta o subcomando sas94
  documents/text_ranges.py       # operações OOXML reutilizáveis
  platforms/sas94/
    parsers.py                   # formatos SAS, sem executar código recebido
    evidence.py                  # fontes, estados, consolidação e integridade
    template.py                  # matriz e requisitos
    report.py                    # resolução, Word, proveniência e auditoria
    cli.py                       # entregas Word/Excel/JSON
    assets/template-contract.json
collectors/sas94/
  collect_sas94.py               # executável remoto autónomo
  Collect-SAS94-Metadata.sas
  Collect-SAS94-Runtime.sas
  Collect-SAS94.ps1
  README.md
report-templates/sas94/
  SAS94_Installation_Report_Template.docx
tests/
  test_sas94_pipeline.py
  test_sas94_linux_collector.py
  test_sas94_collection_report.py
  test_sas94_metadata_evidence.py
  test_sas94_supplied_license_adapter.py
docs/sas94/
  COLLECTION_WORKFLOW.md
  VALIDATION.md
```

Não foram movidos ficheiros existentes nesta fase. O perfil SAS94 contém funcionalidades reais; o coletor remoto conserva independência da aplicação e usa apenas a biblioteca padrão. Essa compatibilidade justifica parsers limitados nos dois runtimes, verificados através de testes de integração. Não há um framework de plugins nem abstrações vazias.

Os blocos Word repetem protótipos originais conforme o contexto; a quantidade de tabelas do exemplo não é imposta a outra instalação. `report-templates/` conserva a propriedade dos recursos, `cases/` a dos inputs/entregas, `app-state/` a do serviço e `diagnostics/` a das verificações. Estes três últimos conteúdos continuam excluídos de Git e Docker. A imagem admite apenas código/recursos de runtime, lock e os dois templates controlados.

O backup integral está em `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-linux-pipeline-20261028T173926Z/`, com 4.242 ficheiros verificados. Nenhum commit, staging ou reset foi efetuado. O repositório já tinha alterações e um índice sem HEAD; a comparação desta fase usa o inventário do backup, não uma interpretação do `git diff` como se fosse uma árvore limpa.

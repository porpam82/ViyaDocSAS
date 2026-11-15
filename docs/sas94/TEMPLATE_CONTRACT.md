# SAS 9.4 — contrato do rascunho Word

> Documento histórico do rascunho e da revisão do primeiro caso. O contrato executável atual é `app/platforms/sas94/assets/template-contract.json`, com template neutro em `report-templates/sas94/`. O [fluxo atual](COLLECTION_WORKFLOW.md) generaliza os blocos por host/licença, classifica todo o corpo original e publica cobertura/proveniência por ocorrência. Os rascunhos abaixo não são o recurso usado pelo novo gerador.

O rascunho deriva do Word preenchido fornecido, cujo SHA-256 é `67a4b0abafe7a0109850bf8dc0713c24e09b5d9f9d1b897e12bf2f18ed22d2b5`. O original permanece intacto. Este contrato prepara o modelo para revisão e futura implementação; não é um gerador SAS 9.4 nem altera a aplicação Viya.

Para rever o **resultado preenchido**, usar `cases/sas94/instalacao-01/reports/revisao-responsefiles-v4/SAS94_Installation_Report_Responses_v4.docx` e o PDF adjacente. Os ficheiros abaixo documentam o rascunho com parâmetros. A v4 usa XML/responsefiles e Por confirmar a amarelo; mantém as 63 tabelas originais e entrega os inventários por ficheiro em Excel. As versões anteriores estão preservadas.

A instrução mais recente exige a formatação e estrutura do original. A v4 reaplica as receitas de campos diretamente ao OOXML original, preservando propriedades de estilos, secções, tabelas, células, parágrafos e texto. Não usa como modelo a v3 gravada pelo LibreOffice, nem os ajustes de pré-visualização do rascunho. O PDF é exportado sem regravar o Word principal; no principal apenas os valores de paginação dos campos são atualizados. A substituição de dados e repetição de linhas pode mudar a paginação. As exceções de conteúdo são as variáveis, os dois recursos gráficos particulares substituídos por imagens neutras e o destaque amarelo das lacunas.

O contrato preserva estrutura, rótulos, formatação, texto genérico e todas as tabelas. Proíbe reutilizar dados da instalação de exemplo, mesmo como referência atribuída: hardware, CPU/cores/RAM, IPs, licenciamento, contactos particulares, intervenção, comandos específicos, logótipo ou diagrama físico. Campos sem fonte admissível ficam Por confirmar a amarelo. O texto genérico de backup e as referências públicas mantêm-se como orientação do modelo, distinguida da configuração efetiva por uma nota breve.

O amarelo pertence exclusivamente às lacunas: valores preenchidos, texto genérico e notas editoriais não o recebem. Células mistas conservam os segmentos conhecidos sem destaque. Em tabelas de ficheiros de configuração, a coluna SAS Product mostra o nome suportado pelos XML; chaves como `config.lev.*` ficam na proveniência. Se o caminho for conhecido e o produto não, apenas o produto fica a amarelo. A revisão v3 valida a preservação de 111 parágrafos genéricos, 274 células estáticas e os fragmentos/links de parágrafos mistos do rascunho.

## Ficheiros para revisão

O rascunho atual está em `diagnostics/operations/sas94-template-20261027T185328Z/`:

- `SAS94_Installation_Report_Template_Draft_v3.docx`: Word com campos variáveis, quatro posições de servidor e dois grupos de licença separados.
- `preview-v3/SAS94_Installation_Report_Template_Draft_v3.pdf`: apresentação de revisão produzida com LibreOffice.
- `fields-v3.csv`: catálogo dos 307 campos, respetivo contexto e ocorrências.
- `template-contract-v3.json`: localizadores no rascunho, número de linhas antes/depois por tabela e regras estruturais.
- `front-tail-recipe.json`, `server-recipe.json`: decisões de transformação ancoradas no Word original.

Estes ficheiros são evidência de preparação, excluída de Git/Docker. O modelo só passará para `report-templates/sas94/` quando houver contrato validado, implementação compatível e revisão da apresentação. Não foi acrescentado um recurso runtime sem consumidor.

## Identidade dos campos

Os marcadores usam `{{campo}}`. São identificadores de preparação do documento, não uma API pública já implementada.

| Contexto | Exemplo | Regra |
| --- | --- | --- |
| Documento | `{{document.author}}`, `{{document.project_name}}` | Informação da entrega, não inferida da máquina ou da autoria do exemplo |
| Cliente/intervenção | `{{customer.name}}`, `{{engagement.dates}}` | Identidade e trabalhos efetivamente realizados, com origem própria |
| Encomenda | `{{software_order.order_number}}` | Não confundir encomenda, site contratual, site técnico ou SiteID |
| Licença 1 / licença 2 | `{{license_site_01.site_name}}`, `{{license_site_02.site_name}}` | Duas posições distintas; não atribuir o mesmo valor aos dois grupos por partilharem um rótulo |
| Servidor 1–4 | `{{server_01.summary.machine_name}}` | Posições de layout por preencher. Não equivalem automaticamente a Metadata/compute/mid/vaar |
| Linha repetível de servidor | `{{server_01.installation_folders.item.product_bundle}}` | Um item protótipo; os valores de todas as colunas pertencem ao mesmo registo e servidor |
| Linha repetível geral | `{{libraries[].name}}`, `{{libraries[].engine}}` | A identidade do objeto e o contexto permanecem na proveniência, mesmo sem coluna própria no Word |
| Media | `{{customer.logo}}`, `{{deployment.architecture_diagram}}` | Imagens próprias da instalação; os campos também constam do texto alternativo das imagens de substituição |

As notações `.item` e `[]` identificam protótipos nos dois grupos de receitas. O catálogo documenta os identificadores exatos; a futura implementação deverá normalizar o modelo de coleções explicitamente. Não se deve interpretar os marcadores como uma linguagem de templates já suportada.

Uma ocorrência repetida pode ser o mesmo campo na capa, secção ou índice. Campos de servidores/licenças diferentes têm identificadores diferentes. A futura repetição dos blocos tem de atribuir IDs de contexto estáveis e renovar bookmarks/IDs de desenho quando clonar conteúdo.

## O que foi preservado e transformado

O rascunho conserva 63 tabelas no corpo, uma no cabeçalho, uma no rodapé, as 11 secções principais, estilos, numeração, tema e os três ficheiros JPEG de identidade SAS. Os 143 pares de bookmarks e os destinos internos continuam coerentes.

| Área original | Tratamento no rascunho |
| --- | --- |
| Capa | Cliente, ambiente, produtos, versão/data e identidade visual substituídos por campos; indicação visível de rascunho |
| T01 | Texto legal e geometria preservados; datas do copyright/template original não são datas da nova intervenção |
| T02–T08 | Dados da entrega, revisores, distribuição e intervenientes variáveis; listas reduzidas a um item protótipo |
| T09–T10 | Rótulos e células fundidas preservados; valores e produtos variáveis, com contexto de licença separado |
| T11/T21/T28/T42 | Resumos de máquina: primeira coluna preservada, todos os valores da segunda substituídos, incluindo a primeira linha |
| Restantes T11–T54 | Cabeçalho e uma linha protótipo; nomes de produtos, comandos, contas e antigos “Not Applicable” não são defaults |
| T55 | Cabeçalhos preservados; corrigida a inversão do exemplo: nome de biblioteca na primeira coluna, engine na segunda |
| T56–T60 | Contas, grupos, configurações, balanceamento e URLs variáveis; não deduplicar apenas pelo nome apresentado |
| T61 | Vault, retenção e versão da ferramenta como campos, sem herdar os valores do exemplo |
| T62–T63 | Orientação e links públicos SAS preservados; sites específicos substituídos. A validade atual dos links não foi verificada na rede |
| Texto narrativo | Afirmações sobre produção, instalação, testes, conhecimento transferido e suporte substituídas por campos ou descrições neutras |

As listas de produtos em texto também foram reduzidas a um item protótipo. Mantiveram-se as quatro estruturas de servidor diferentes para revisão, sem lhes atribuir máquinas reais. Isso não limita o futuro relatório a quatro servidores.

O original tem títulos de algumas coleções sem tabela, sobretudo no segundo bloco. A ausência de uma tabela no exemplo não significa ausência de produtos/hotfixes na instalação. Antes de suportar geração, é necessário definir a inserção de tabelas dessas famílias e a remoção de secções não aplicáveis com base em evidência; não forçar cada novo servidor a caber na forma de um dos quatro exemplos.

## Imagens, propriedades e navegação

- O logótipo do cliente e o diagrama EMF da instalação foram substituídos por imagens neutras que mantêm as proporções dos respetivos frames. Os binários originais não estão no rascunho.
- Autor, último editor, impressão histórica, referência ao template local SAS 9.3 e caches de propriedades foram retirados ou substituídos por metadados deste rascunho.
- Foi removida a ligação a um ficheiro `.dotx` local do computador de origem. Os links SAS públicos foram conservados como referências, sem os apresentar como testes de conectividade.
- O texto do índice foi refeito a partir dos títulos atuais. Os resultados antigos de PAGE/NUMPAGES/PAGEREF foram neutralizados e os campos marcados para atualização. A paginação deve ser atualizada no Word antes de uma entrega.

A versão 1 foi uma saída intermédia que ainda continha um nome antigo numa entrada do índice com dois tabuladores; a versão 2 corrigiu-o. A revisão visual da versão 2 motivou os ajustes da versão 3: quebra de página antes da tabela legal, linhas de tabela sem quebra interna, cabeçalhos repetidos e mantidos com a primeira linha de dados, e substituição do contorno do logótipo por um retângulo. As larguras das tabelas e os campos mantêm-se. A versão 3 é a indicada para revisão; as anteriores ficam preservadas apenas como diagnóstico privado.

## Regras para o preenchimento futuro

1. Associar cada fonte ao seu contexto antes de preencher valores por servidor. A associação dos quatro registry continua pendente; o conteúdo desses ficheiros não identifica hostname.
2. Preservar a distinção entre planeado, configurado, registado como instalado, confirmado pelo técnico e ainda desconhecido. Não transformar ausência em “não aplicável”.
3. Guardar ficheiro/hash e objeto/atributo ou entrada de registo para cada valor. Datas da intervenção, manutenção, exportação e criação do documento não são intercambiáveis.
4. Preencher todas as colunas de uma linha a partir do mesmo objeto/contexto. Não juntar nomes de um servidor com caminhos ou portas de outro.
5. Remover marcadores apenas quando o conteúdo tiver origem válida ou for substituído por indicação explícita de informação em falta. Uma entrega não pode conservar tokens `{{...}}` inadvertidamente.
6. Aplicar as regras de proveniência e formatação SAS94 quando forem implementadas. A exceção Viya para certas tabelas de contas não se aplica automaticamente a este modelo.

O modelo não tem campos próprios para todos os detalhes desejáveis — por exemplo, âmbito/agendamento/resultado do backup. A evidência adicional e a eventual extensão dessas secções têm de ser mapeadas, em vez de apresentadas como uma configuração já provada pelo texto genérico do fabricante.

## Validação e limites

A preparação verifica os campos, a remoção de valores identificadores do exemplo, a preservação de recursos genéricos, a geometria das tabelas mantidas e a integridade de relações, bookmarks e campos. A conversão em PDF confirma que o Word é aberto por LibreOffice; não substitui aceitação de paginação em Microsoft Word nem validação factual de uma instalação.

Aplicação, dependências, testes, template Viya e configuração Docker permanecem inalterados. Não se repetiu a suite da aplicação para uma preparação documental; são verificados os hashes dos recursos e originais, as transformações OOXML e a apresentação do rascunho. A última validação integral da migração continua a ser 123 testes passados.

O backup completo anterior a esta preparação está em `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-template-20261027T185328Z/`. O [mapeamento de fontes](SOURCE_MAPPING.md) e o caso privado contêm a evidência e as lacunas que este contrato utiliza.

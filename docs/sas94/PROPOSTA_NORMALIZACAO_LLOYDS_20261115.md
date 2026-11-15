# Proposta de normalização tipográfica e editorial

Lloyds Banking Group — SAS 9.4 — Pre-production e Production  
15 de novembro de 2026

Esta proposta define a apresentação global recomendada. A revisão entregue aplica as correções específicas das secções 3.3, 3.4 e 4.1; a conversão integral dos estilos abaixo constitui uma etapa distinta, ainda não aplicada aos relatórios.

## Diagnóstico

O modelo define Times New Roman como fonte predefinida, usa Arial nos títulos e em vários blocos e inclui Arial Narrow em formatação direta. Há corpo de texto com 10 e 11 pt, identificadores com 12 pt e títulos com diferentes combinações de tamanho, cor e negrito. Os estilos e as substituições locais produzem hierarquias visuais diferentes entre secções. Na secção 4.1, o estilo MachineSystemNameLong acrescentava 1,27 cm de recuo aos campos Name/Tier e herdava texto azul.

A solução recomendada é uma família principal, Arial, acompanhada apenas por Consolas para sintaxe técnica. A escolha mantém continuidade com os títulos atuais e evita depender de fontes recentes do Microsoft 365. Deve usar-se o mesmo conjunto de fontes na edição e na exportação; qualquer substituição exige uma nova verificação de paginação.

## Hierarquia recomendada

| Elemento / estilo | Fonte e peso | Tamanho | Entrelinhas | Espaço antes / depois |
|---|---|---:|---|---|
| Título da capa | Arial negrito | 26 pt | 1,0 | 0 / 12 pt |
| Subtítulo e ambiente da capa | Arial regular | 14 pt | 1,1 | 0 / 8 pt |
| Título de nível 1, por exemplo 3 | Arial negrito | 20 pt | 1,1 | 18 / 10 pt |
| Título de nível 2, por exemplo 3.3 | Arial negrito | 16 pt | 1,1 | 16 / 8 pt |
| Título de nível 3, por exemplo 4.1.1 | Arial negrito | 13 pt | 1,1 | 12 / 6 pt |
| Título de nível 4 | Arial negrito | 11 pt | 1,1 | 10 / 4 pt |
| Corpo de texto | Arial regular | 11 pt | 1,15 | 0 / 6 pt |
| Listas | Arial regular | 11 pt | 1,15 | 0 / 3 pt |
| Rótulos Name/Tier | Arial negrito; valor regular | 11 pt | 1,15 | 0 / 3 pt |
| Texto de tabelas | Arial regular | 10 pt | 1,0 | 0 / 3 pt |
| Cabeçalhos de tabelas | Arial negrito | 10 pt | 1,0 | 0 / 3 pt |
| Código, comandos e blocos de configuração | Consolas regular | 9,5 pt | 1,1 | 6 / 6 pt |
| Caminhos, hosts e parâmetros no texto | Consolas regular | 10 pt | Herdada do parágrafo | Sem espaçamento adicional |
| Legendas e notas | Arial regular | 9 pt | 1,0 | 4 / 6 pt |
| Cabeçalhos e rodapés | Arial regular | 8,5 pt | 1,0 | 0 / 0 pt |
| Índice, nível 1 | Arial negrito | 11 pt | 1,1 | 6 / 3 pt |
| Índice, níveis 2 e 3 | Arial regular | 10 pt | 1,1 | 0 / 3 pt |
| Caixas de nota | Arial regular; rótulo negrito | 10 pt | 1,1 | 6 / 6 pt |

Títulos de nível 1: azul institucional único `#000080`. Títulos dos restantes níveis e corpo: preto `#222222`. Negrito identifica hierarquia ou rótulos; não deve ocupar parágrafos inteiros de explicação. Reservar sublinhado para hiperligações funcionais. Manter a grafia oficial dos produtos SAS e o símbolo ® nas posições previstas pelo modelo.

## Parágrafos, títulos e paginação

Aplicar estilos nomeados, incluindo Heading 1–4 e TOC 1–3, em vez de substituir fonte, tamanho e recuo em cada parágrafo. Todos os títulos do mesmo nível devem ter o mesmo estilo. A numeração deve provir de uma única lista multinível ligada aos estilos de título.

Alinhar o corpo e os rótulos à margem esquerda, sem recuo de primeira linha. Usar espaçamento de parágrafo, sem linhas vazias para criar distância. Configurar títulos para acompanhar o parágrafo seguinte; ativar controlo de linhas órfãs e viúvas. Evitar entrelinhas exatas que possam cortar símbolos ou texto com tamanhos diferentes. Manter o formato de página, as margens, os cabeçalhos, os rodapés e os logótipos do modelo institucional.

No bloco Name/Tier, usar um único ponto de tabulação para os valores; os dois rótulos começam na margem do corpo. Nas listas, aplicar recuo pendente de 0,5 cm, com o texto a 0,75 cm. No índice, usar recuos de 0 / 0,5 / 1 cm por nível, páginas alinhadas à direita e pontilhado uniforme.

## Tabelas

Usar um único estilo de tabela, à largura útil da página e com colunas dimensionadas pelo conteúdo. Cabeçalho com fundo azul `#243F6B` e texto branco; linhas do corpo brancas, com alternância opcional `#F3F6FA`, sempre aplicada de forma uniforme. Limites cinzentos `#CBD2D9` de 0,5 pt. Margens internas: 0,15 cm na vertical e 0,2 cm na horizontal.

Alinhar texto à esquerda e ao topo; alinhar quantidades numéricas à direita quando isso facilitar comparação. Repetir o cabeçalho nas páginas seguintes. Manter linhas curtas inteiras; permitir divisão quando uma única célula, como inventários extensos de discos ou logs, ultrapassar a altura de página. Não reduzir a fonte para fazer caber uma tabela: ajustar colunas, dividir por assunto ou usar página horizontal quando necessário.

Caminhos e comandos em células usam Consolas 9,5 pt. Conservar cada carácter, maiúscula/minúscula e separador; permitir quebra visual sem acrescentar hífen, espaço ou outro carácter ao valor técnico.

## Blocos técnicos e caixas de destaque

Blocos técnicos: fundo `#F3F4F6`, margem interna de 0,2 cm, sem aspas tipográficas automáticas nem correção ortográfica dentro da sintaxe. Preferir pequenos blocos editáveis a imagens de comandos.

Caixas de nota: fundo `#EEF4F8`, limite esquerdo azul de 2 pt e margem interna de 0,25 cm. Usar um rótulo curto, como Note ou Important, seguido da mensagem. A cor deve acompanhar um rótulo, nunca constituir a única indicação de significado. Evitar caixas flutuantes, sombras e efeitos decorativos.

Os realces amarelos existentes identificam itens específicos de revisão e não são um estilo de nota. Conservá-los até ao fecho do respetivo item; a normalização tipográfica não equivale à aprovação do seu conteúdo.

## Diagramas e regra física 1:1

Criar uma caixa principal por host distinto comprovado pelo inventário. Um alias, um endpoint, uma licença ou um componente lógico não cria outro servidor. Agrupar dentro de cada caixa apenas os componentes instalados/configurados e os serviços atribuídos a esse host. Distinguir presença no inventário de estado operacional observado.

Em máquina única, representar as funções dentro da mesma caixa e indicar comunicação interna; não desenhar barramentos, firewalls, switches ou links entre tiers lógicos. Em ambiente distribuído, desenhar N caixas para N hosts. Só acrescentar ligações e velocidades de rede quando houver evidência das ligações reais.

Manter pelo menos 9 pt à dimensão final de leitura, uma paleta uniforme e legendas consistentes. Se um ambiente de 2, 4, 10 ou mais hosts exceder a área disponível, usar páginas horizontais ou distribuir as caixas por páginas numeradas, preservando a contagem total 1:1. Não comprimir o diagrama até perder legibilidade nem omitir servidores. Para diagramas divididos, indicar claramente as referências entre páginas quando existirem ligações comprovadas.

## Revisão linguística e controlo de consistência

Definir explicitamente o idioma inglês adotado pelo modelo para o texto narrativo; não misturar variantes na mesma revisão. Conservar nomes oficiais de produtos, texto contratual aprovado e valores técnicos. Excluir da revisão ortográfica apenas os identificadores e a sintaxe técnica. Não desativar a revisão de toda a prosa para esconder erros.

Antes da publicação, resolver alterações controladas e comentários com base nas decisões efetivamente aprovadas. Confirmar consistência de fonte, tamanho, peso, numeração, tabulações e legendas. Verificar a versão exata do deployment e o isolamento dos valores de cada ambiente.

## Aplicação e aceitação

A migração global começa por uma cópia preservada dos Word confirmados, com mapeamento dos estilos existentes para esta hierarquia. Depois de aplicar os estilos, rever todas as tabelas e quebras de página e concluir o índice na versão final do Microsoft Word usada para entrega. Não ativar a atualização automática de campos ao abrir como substituto dessa finalização.

Critérios de aceitação: hierarquia uniforme; nenhuma linha ou tabela cortada; diagramas com N caixas para N hosts; tabelas e blocos técnicos legíveis; hiperligações e marcadores íntegros; índice coerente com a paginação final; ausência de pedidos de recuperação e de atualização de campos ao abrir. A validação XML e a exportação PDF complementam, mas não substituem, a abertura no Microsoft Word.

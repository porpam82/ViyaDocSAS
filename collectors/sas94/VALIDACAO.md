# Validação — SAS94 Collector v5.2.65

O teste test_sas94_renewal_letters verifica a preservação
de linhas comerciais e a remoção de material de ativação. Simula nomes
variáveis, administradores partilhados, seletores, cópias antigas, contas
ausentes, grupos primários e suplementares e proteção de campos restritos.
A melhoria de descoberta não cria observações retroativas em arquivos antigos.

Os testes dirigidos em test_sas94_commercial_sources cobrem
HTML e XML independentes, chaves protegidas, precedência e validade de datas,
caminhos de licença externos, ficheiros ausentes ou proibidos e associação por
hash. A validação de fontes omitidas em arquivos
anteriores está limitada aos bytes disponíveis.

# Validação — SAS94 Collector v5.2.64

Passaram 472 casos dirigidos e 243 verificações de
rastreabilidade. A execução sem opções usou SAS simulado. Verificaram-se
os dois modos, cópias sanitizadas, exclusões, integridade e compatibilidade
com arquivos anteriores. Não houve nova recolha de cliente, regressão
completa ou geração integral de Word nessa validação local.

# Validação — SAS94 Collector v5.2.62

Dois casos sintéticos em test_sas94_current_controls passaram nos modos
original e extracts. Confirmaram os três ficheiros atuais, a exclusão de
cópias históricas e a leitura estática. Sem recolha real.

# Validação — SAS94 Collector v5.2.61

Verificações locais dirigidas da v5.2.61 — 53 casos passaram. Um caso
opcional não foi executado por falta de BusyBox. Incluem diálogo, descoberta
de recursos, seleção de encomendas, projeção comercial e compatibilidade.
Sem recolha real nem geração completa de documentos.

Esta versão é uma candidata local. A validação de qualidade usa a matriz em
`docs/sas94/SPECIFICATION_TRACEABILITY.json`, o comando
`scripts/specification_regression.py` e a validação Microsoft Open XML SDK em
desenvolvimento/CI. Os resultados da execução atual e da aceitação SAS real ficam
em armazenamento privado; não são os totais históricos abaixo.

Uma abertura nativa no Microsoft Word sem recuperação continua sendo um requisito
de aceitação separado. Nem a geração do DOCX, nem a conversão para PDF substituem
essa verificação. Não há publicação ou implantação de produção autorizada.

## Registo histórico — v5.2.58

A validação executa o Collector real em POSIX sh, através de terminais PTY e de
execuções não interativas. Os programas SAS e os comandos LSF/PM são simulados
quando esses serviços seriam necessários; não foi utilizado um servidor SAS real.

## Resultados da execução final

| Grupo | Resultado |
| --- | --- |
| Entrada, caminhos, SAS simulado, menus, segurança e fluxo por tier | 218 testes passaram |
| Pacotes, parsers, descoberta, importação e relatórios | 422 testes passaram |
| Total de casos distintos na execução final | 640 passaram; zero falhas; zero testes ignorados |
| Sintaxe dos quatro scripts shell | 12 verificações passaram: sh, Bash POSIX e BusyBox |
| Sintaxe Python dos ficheiros alterados | 17 ficheiros verificados |
| Dependências da distribuição e ligações locais da documentação | Sem ficheiros em falta nem ligações quebradas |
| Preservação das correções anteriores | 10 ficheiros de suporte idênticos aos da v5.2.57 |

Os 25 testes novos do fluxo v5.2.58 estão incluídos nos 218; as 254 seleções
canónicas fazem parte de um desses testes, não são somadas novamente ao total.
As execuções de desenvolvimento anteriores ficam conservadas nos diagnósticos;
os resultados acima correspondem ao código estabilizado da entrega.

Antes da publicação, o arquivo é extraído numa pasta nova e sujeito a mais
15 verificações dirigidas e à repetição dos 25 testes do fluxo por tier. O registo
desse ensaio, a igualdade dos 20 membros com o código fonte e o SHA-256 do arquivo
ficam em `Validation.json` e `extracted-workflow.xml`, na diretoria de diagnósticos
indicada no final. Estas repetições não aumentam o total de casos distintos.

## Cenários verificados

| Cenário | Verificação executada |
| --- | --- |
| Metadata | Ordem das perguntas, identidade/Depot/Plan uma vez, nome Metadata, omissão SAS explícita, importação |
| Compute | Sem identidade/Depot/Plan, Runtime aplicável, nome Compute, pacote sem cliente |
| Middle Tier | Sem identidade/Depot/Plan/executável SAS; NOT_APPLICABLE para Runtime; nome MiddleTier |
| Grid Control/Management | Grid/LSF aplicável, sem Foundation por omissão; nome GridControl |
| Grid Node | Grid/LSF e Runtime aplicáveis; nome GridNode |
| Visual Analytics/VAAR | Runtime aplicável; sem identidade/Depot/Plan; nome VAAR |
| Single Machine | Identidade/Depot/Plan uma vez; âmbito completo; nome SingleMachine |
| Metadata + Compute | Perguntas sem duplicação; nome Metadata_Compute |
| Compute + Grid Node | Sem identidade/Depot/Plan; nome Compute_GridNode |
| Outros múltiplos tiers | MiddleTier_GridControl_VAAR e Metadata_MiddleTier_GridControl_GridNode_VAAR em execução completa |
| Todas as combinações do menu | 127 combinações, em duas ordens: 254 seleções e nomes canónicos verificados |
| SAS ausente | Omissão interativa SKIPPED; falta de executável necessário em CLI WARNING; Middle Tier NOT_APPLICABLE |
| Caminhos opcionais ausentes | Sem erros de Depot/Plan nem factos vazios que substituam informação consolidada |
| Diretoria manual | Default junto ao script, override CLI e override interativo; espaços e aspas preservados |
| Grid detetado noutro tier | Middle Tier com LSF_ENVDIR: pergunta Grid/LSF, sem perguntas Metadata ou Foundation |
| Pacotes | tar.gz, fallback tar/pasta, SHA-256, membros, caminhos, permissões privadas e reimportação |
| Consolidação | Três hosts distintos de teste, em ambas as ordens; cliente/website/autor Metadata preservados; Word gerado |
| Consolidação incompleta | Compute/Mid sem Metadata importáveis, identidade pendente; posterior Metadata preenche a identificação |
| Conflitos | Clientes/ambientes incompatíveis rejeitados; falso SKIPPED sobre estado failed rejeitado |
| Erros reais | Retorno não zero, ERROR no batch.log com retorno zero, falhas de leitura/exportação preservadas |
| Contadores | Apenas nível superior dos eventos/inventário; projeções aninhadas não multiplicam FAILED |
| Cancelamento e terminal | Teclado, rato, setas, fallback, redimensionamento, Ctrl-C/TERM e reposição de echo/mouse |

## Evidência recebida e compatibilidade anterior

Os três arquivos recebidos foram novamente verificados com o importador atualizado:
manifestos, tamanhos, hashes e contrato de identidade antigo válidos. O resumo novo,
aplicado aos eventos/inventários originais, conserva 512 + 663 + 485 = 1.660 falhas.
Os arquivos originais não foram alterados. A recuperação dos dados Metadata pelos
parsers corrigidos já tinha sido executada na correção anterior e está preservada.

Os testes incluem pacotes de esquemas anteriores e os modos original/extracts.
A aplicação atualizada aceita o novo contrato sem cliente nos tiers restantes.
Geradores antigos que imponham cliente em todos os pacotes precisam do importador
atualizado; essa alteração foi implementada no código fonte deste projeto.

## Limites da validação

Executado localmente: shell, menus, filesystem de teste, nomes, arquivos,
manifestos, segurança, parsers, importação, consolidação e geração de Word com
dados sintéticos. Verificação de sintaxe em sh, Bash POSIX e BusyBox. Não foi
introduzida qualquer dependência de Python no servidor de recolha.

Simulado: arranque SAS, CSV/logs de consultas, respostas de processos/serviços,
comandos LSF e Process Manager, falhas e timeouts controlados.

Pendente em SAS real: execução dos dois programas SAS em M9, PRX/GETOPTION,
consulta dos candidatos Property adicionais, permissões/visibilidade Metadata,
configuração de arranque, volume máximo real e disponibilidade dos comandos PM.
As recolhas podem continuar parciais por avisos ou falhas reais. A versão não
certifica o estado operacional, não corrige licenças/permissões do ambiente e
não reproduz integralmente os antigos XMLs DocBuilder.

Os registos detalhados de validação e hashes da entrega estão no projeto em
`diagnostics/operations/sas94-release-5.2.58-20261207/`.

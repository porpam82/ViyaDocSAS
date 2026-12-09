# Matriz de perguntas — SAS94 Collector v5.2.58

Ordem comum: identificação automática do servidor → tiers → ambiente → identificação
do relatório, se aplicável → diretoria de resultados → SASHome/SASConfig → executável
SAS/configuração batch, se aplicável → caminhos opcionais → ligação Metadata, se
necessária → preparação → resumo e confirmação → recolha → resultados.

| Tier | Cliente / website / autor | Depot / Deployment Plan | Executável SAS se não detetado | Grid/LSF | Sufixo da diretoria e do pacote |
| --- | --- | --- | --- | --- | --- |
| Metadata | Sim, uma vez | Sim | Sim | Se detetado | Metadata |
| Compute | Não | Não | Sim | Se detetado | Compute |
| Middle Tier | Não | Não | Não | Se detetado | MiddleTier |
| Grid Control/Management | Não | Não | Não; juntar Compute se esse servidor também executar SAS | Sim | GridControl |
| Grid Node | Não | Não | Sim | Sim | GridNode |
| Visual Analytics/VAAR | Não | Não | Sim | Se detetado | VAAR |
| Single Machine (All in One) | Sim, uma vez | Sim | Sim | Se detetado ou Grid também selecionado | SingleMachine |
| Metadata + Compute | Sim, uma vez | Sim, uma vez | Sim, uma vez | Se detetado | Metadata_Compute |
| Compute + Grid Node | Não | Não | Sim, uma vez | Sim, uma vez | Compute_GridNode |
| Middle Tier + Grid Control + VAAR | Não | Não | Sim, por VAAR | Sim | MiddleTier_GridControl_VAAR |
| Metadata + Middle Tier + Grid Control + Grid Node + VAAR | Sim, uma vez | Sim, uma vez | Sim, uma vez | Sim, uma vez | Metadata_MiddleTier_GridControl_GridNode_VAAR |

Todos os tiers mantêm o menu de ambiente e a possibilidade de alterar a diretoria
de resultados. SASHome e SASConfig podem ser omitidos; uma SASHome apenas Web é
válida. As perguntas cujo valor já foi fornecido pela CLI não são repetidas,
exceto a confirmação da diretoria proposta e os controlos de ligação existentes.

Website e autor são opcionais. Nos caminhos, Enter aceita a sugestão, se existir;
`-` salta. Sem sugestão, Enter salta. No executável SAS, saltar é registado como
SKIPPED. Em execução não interativa, a ausência de um executável necessário é
WARNING; o restante pacote é conservado. `--skip-sas` e `--skip-metadata` mantêm
as omissões explícitas; offline não executa consultas live.

Grid/LSF é independente de Depot/Plan. A deteção inicial usa caminhos Grid/PM
legíveis indicados no ambiente ou comandos instalados. A descoberta posterior
pode localizar configurações e componentes adicionais. Process Manager só pede
uma pasta se o processo/instalação for observado e a configuração não for localizada.
O resumo permite confirmar a inclusão de componentes adicionais, como antes.

A ordem canónica dos sufixos é Metadata, Compute, MiddleTier, GridControl,
GridNode, VAAR. A ordem de seleção e seleções repetidas não mudam o nome.
Single Machine prevalece como identificador quando selecionado. Os aliases CLI
workspace/object-spawner/stored-process correspondem a Compute, web a MiddleTier
e lasr a VAAR. Grid genérico, Auto, All e Custom mantêm identificadores próprios
para compatibilidade da CLI; não são novas opções do menu.

Exemplo de pacote: `sas94-host-Compute_GridNode-20261207T170000Z-12345-1.tar.gz`.
A descoberta não altera o sufixo escolhido. O hostname, timestamp UTC, PID e
sequência continuam presentes. Sem gzip usa `.tar`; sem tar conserva a pasta
importável e assinala o aviso.

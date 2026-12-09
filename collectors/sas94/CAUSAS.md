# Causas identificadas e limites do diagnóstico — v5.2.58

## Fluxo, âmbito e identidade

A interface pedia cliente e website antes da seleção dos tiers; a pasta de
resultados era proposta antes dessa seleção e tinha um nome fixo. As perguntas
de Depot, Plan e Grid eram incondicionais. A deteção/solicitação do executável
SAS dependia de `--skip-sas`, sem distinguir um Middle Tier apenas Web.
Estas são limitações do Collector, não imposições do SAS.

O manifesto exigia cliente em todos os hosts. O importador rejeitava a ausência
e a consolidação exigia pares cliente/ambiente idênticos em todos os pacotes.
A v5.2.58 explicita a seleção original dos tiers e a aplicabilidade da identidade.
A aplicação aceita a ausência deliberada nos pacotes restantes, preserva a
proveniência e não gera valores vazios que substituam a identidade Metadata.
Clientes não vazios incompatíveis e ambientes diferentes continuam rejeitados.

O modo de extratos executava a consulta Metadata durante a descoberta, antes
da confirmação final. A consulta passa para a fase de execução em ambos os modos.
A preparação continua a efetuar descoberta local em leitura, como anteriormente.

## As 1.660 falhas da recolha recebida

Foi analisado o arquivo `20261207104441-Pre_Prod_Collect.7z`, SHA-256
`3628665dd957fd1445bf23bef9342475d67c65e2cb754c4c69d1c102548ddf19`.
Os três pacotes originais tinham manifestos válidos.

| Recolha | readlink em /proc/PID/exe | systemctl | Total registado |
| --- | ---: | ---: | ---: |
| Metadata | 511 | 1 | 512 |
| Compute/Grid | 662 | 1 | 663 |
| Middle Tier | 484 | 1 | 485 |
| Total | 1.657 | 3 | 1.660 |

Os retornos de `readlink` não permitem distinguir retroativamente, em cada caso,
permissões, processos terminados durante a consulta ou processos sem executável.
Não são 1.657 falhas do SAS Foundation. A descoberta tentava ler processos sem
seleção adequada; a correção filtra processos relevantes e verifica a
acessibilidade, preservando falhas que ainda ocorram em comandos executados.

As três consultas `systemctl show` incluíram o template `autovt@.service` sem
instância. O erro interrompeu a consulta conjunta e prejudicou a descoberta de
serviços SAS. A correção exclui templates sem instância, consulta pequenos lotes
e repete individualmente as unidades de lotes falhados. Os erros efetivos
continuam registados, mesmo se uma consulta posterior recuperar outros resultados.

O resumo antigo pesquisava todas as ocorrências textuais de `status`, incluindo
objetos aninhados nos factos e índices. Isso mistura operações, cópias de estados
e limitações de interpretação. No caso recebido, os 1.660 FAILED têm a origem
concreta acima; não se concluiu que fossem todos contagens duplicadas. O novo
resumo conta os registos de operações no nível superior e separa os achados dos
factos. NOT_APPLICABLE e SKIPPED não incrementam `effective_failures`.

## Erros SAS e falhas de cobertura confirmados

O processo SAS devolveu zero nas consultas recebidas, mas o log Metadata tinha
erros PRX na expressão `/^@.*@$/`, rejeitada pelo interpretador. A expressão usa
agora delimitadores `[@]`; a captura de `_ERROR_` e a verificação de `ERROR:`
impedem que o retorno zero oculte esse erro. Não é uma limitação inevitável do SAS:
é uma incompatibilidade no código do programa do Collector.

A consulta cortava cada tipo a 1.500 objetos. Foram reportados 3.795 candidatos
Property e 2.295 ficaram por visitar. O corte por tipo foi removido, mantendo
limites globais explícitos. O importador também descartava uma projeção Metadata
que excedia 16 MiB e dois componentes cuja proveniência excedia o limite por
registo. Os limites corrigidos permitem recuperar informação do arquivo original;
não recuperam objetos que nunca chegaram a ser consultados.

O limite inicial de 512 processos era aplicado antes de escolher processos SAS,
LSF e PM. No Grid, os processos relevantes surgiam depois desse limite. A
consulta de PM e a descoberta de `jfd`/`js.conf` estavam incompletas. A versão
entregue preserva as correções de prioridade, descoberta PM e consultas em leitura.

`Extract_Metadata_For_docBuilder.sas` e `GetTCPConnections.sas` não eram invocados
pela distribuição analisada. Os programas distribuídos são
`Collect-SAS94-Metadata.sas` e `Collect-SAS94-Runtime.sas`. Não foi introduzida
uma alegação de equivalência integral aos extratores DocBuilder antigos.

## Limitações que permanecem explícitas

Permissões do sistema, visibilidade da conta Metadata, ausência real de produtos,
licenças inválidas, erros de arranque, limites de tempo/tamanho e expressões de
configuração dinâmicas continuam a poder limitar a recolha. A versão não altera
serviços, permissões ou configurações SAS, nem executa os scripts encontrados.
Os limites de segurança não são removidos para obter um estado concluído.

É necessária uma nova execução no ambiente SAS para confirmar a expressão PRX,
as opções GETOPTION, o volume adicional de Property, as permissões da conta e
os comandos PM da versão instalada. Nenhum teste local substitui essa validação.

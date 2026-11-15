# SAS 9.4 v5.1.1 — deteção e validação do executável

## Defeito e correção

A v5.1 aplicava ao lançador SAS a mesma validação que impede seguir links simbólicos nas fontes pesquisadas. Um `<SASHome>/SASFoundation/9.4/sas` válido, quando era link, desaparecia da sugestão e era rejeitado na introdução manual. O erro apresentado não distinguia links de caminhos inexistentes ou inacessíveis. O transcript do operador é compatível com este defeito; por si só não demonstra o tipo nem as permissões do ficheiro no servidor remoto.

A v5.1.1 separa a validação do executável: exige caminho absoluto, ficheiro regular, leitura e execução, permitindo a resolução normal de links pelo Linux apenas para este lançador. Executa o caminho selecionado, sem o substituir por um destino canónico, pois o lançador SAS pode depender de `$0`/SASROOT. A sugestão parte de SASHome e permite aceitar com Enter. A CLI também procura nessa SASHome quando não recebe um executável explícito. `--skip-sas` e `--offline` continuam a impedir consultas SAS.

Não acrescenta dependências nem exige `readlink`/`realpath`. A pesquisa, os ficheiros de configuração, os outputs e os resultados das consultas mantêm a rejeição de links. O caminho do lançador verificado é registado no facto `sas.paths.executable`, com origem e data, sem transformar essa disponibilidade em prova de sucesso das consultas.

## Verificação

O código v5.1 preservado passou os 24 testes existentes da entrada Shell (50,16 segundos). Os **21 novos testes** da correção passaram em **49,42 segundos**. A etapa intermédia apenas do executável passou **511 testes, com 18 omitidos e dois avisos (263,05 s)**. Essa etapa não foi publicada: a entrega foi alargada à recolha de conteúdo e passou a v5.2; ver [validação atual](COLLECTION_CONTENT_VALIDATION.md).

Os novos cenários executam o script real com `/bin/sh` e lançadores SAS simulados, num PATH sem Python, readlink, realpath, jq ou xmlstarlet: sugestão/Enter a partir de SASHome, links relativos/absolutos/em cadeia, diretoria intermédia ligada, espaços no caminho, preservação do `$0`, execução runtime e Metadata, credenciais ocultas e pacotes importáveis. Verificam também executáveis indisponíveis, links quebrados/circulares, ausência de execução e manutenção das fronteiras de configuração e saída.

## Entrega e limites

Extrair o pacote completo v5.2 e executar `sh collect_sas94.sh`. Para instalações extensas pode usar-se `sh collect_sas94.sh --scan-seconds 180`. A v5.1 anterior e as recolhas anteriores são preservadas; o operador escolhe novamente a pasta para os resultados.

Estes testes demonstram o comportamento Shell e a orquestração simulada. Não demonstram autenticação, consultas Metadata ou execução SAS 9.4 no servidor do cliente. Se o executável continuar inacessível, é necessário verificar a existência e as permissões com a mesma conta Linux. O coletor não altera permissões da instalação, links, configurações nem serviços.

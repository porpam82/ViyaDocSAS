# SAS 9.4 v5.2 — conteúdo recolhido e correção do lançador

A v5.1 tinha duas falhas demonstradas pelo teste do operador: rejeitava o lançador SAS quando era um link simbólico e tratava vários ficheiros do levantamento apenas como inventário de nome/tamanho. Isso não equivalia a entregar o conteúdo técnico necessário. A v5.2 separa explicitamente descobrir, ler, interpretar, exportar e validar cada fonte.

## Conteúdo entregue

| Fonte | Conteúdo técnico selecionado |
| --- | --- |
| `registry.xml` | Produtos/versões/manutenção e campos reconhecidos do registry; estrutura XML não suportada permanece parcial |
| `sasv9.cfg`, `sasv9_local.cfg`, `sasv9_usermods.cfg` | Opções SAS, caminhos, portas e referências literais; não executar autoexecs ou resolver macros |
| `install.properties` | Propriedades técnicas reconhecidas de instalação/configuração; campos desconhecidos ou inseguros são omitidos e tornam o resultado parcial |
| `sasenv*`, `level_env*` e scripts SAS de controlo reconhecidos | Atribuições literais permitidas de caminhos/ambiente SAS; lógica Shell não é executada |
| `setenv.sh` | Java/SAS paths, flags JVM selecionadas e omissões das expressões dinâmicas; não prova opções efetivas da JVM |
| `wrapper.conf` | Paths, classe Java, memória configurada e flags JVM permitidas; comandos, credenciais e includes não são executados |

O catálogo tem **202 regras**: 22 usam `shell_env`, uma usa `java_wrapper` e 20 permanecem apenas inventário por conterem credenciais, material criptográfico, payloads dos repositórios, binários/bibliotecas ou scripts SysV com contrato de inventário de serviços. O [inventário completo](SHELL_FILE_INVENTORY.md) identifica a política por regra. As regras e fallbacks aplicam-se dentro das raízes pesquisadas, incluindo contextos personalizados.

Cada ficheiro interpretado com evidência exportável tem um extrato em `evidence/configuration/<sequência>-<nome>.jsonl`. As linhas contêm campos técnicos selecionados e a sua proveniência, incluindo o estado/omissões do parser. `reports/collected-files.txt` liga o caminho original ao extrato e explica as exclusões. `evidence/files.jsonl` inclui `content_status` e `collected_content`; a ausência de extrato nunca é apresentada como entrega do conteúdo original.

**Os extratos não são cópias integrais dos ficheiros originais.** Não se renomeia JSONL como XML/CFG/Shell para sugerir que preserva o original. Uma linha original pode conter simultaneamente configuração e passwords, pelo que são exportados apenas os campos reconhecidos. Logs continuam a fornecer resumos/posições e licenças os campos permitidos; chaves, credenciais e dados dos repositórios não são copiados.

Os extratos têm limites explícitos: até 2 000 ficheiros, 16 MiB por ficheiro e o orçamento agregado `--max-total-bytes` (64 MiB por omissão). Uma falha/limite mantém os factos já obtidos e marca a entrega de conteúdo como parcial. O importador verifica manifesto, origem, hash declarado, ligação ao inventário e igualdade dos extratos com os factos recolhidos, sem importá-los duas vezes. Pacotes antigos continuam suportados.

## Executável SAS

SASHome fornece a sugestão `<SASHome>/SASFoundation/9.4/sas`. O operador aceita com Enter ou escolhe outro executável. Um link legítimo é aceite se o destino for um ficheiro legível e executável; o caminho original do lançador é mantido ao executar. Links não são autorizados genericamente na pesquisa ou na saída. Não há requisito de `readlink`, Python, jq ou xmlstarlet.

A mensagem da v5.1 era compatível com a rejeição de links, mas o transcript sozinho não prova o tipo/permissões do ficheiro no servidor. A correção distingue melhor caminhos inexistentes, links inacessíveis, diretórios e falta de execução. Sem SAS, conserva-se a recolha local e registam-se as consultas omitidas.

## Validação

- Baseline da entrada Shell, executando o código v5.1 preservado: **24 testes aprovados**.
- Etapa intermédia apenas do executável: **511 aprovados, 18 omitidos, dois avisos**; essa etapa foi preservada e não é a validação final da recolha de conteúdo.
- Parsers novos/existentes: **54 aprovados**, incluindo AWK, GNU AWK em modo POSIX e BusyBox.
- Catálogo/classificador/parsers: **91 aprovados**, incluindo um TAR real gerado pelo coletor sobre nove fontes sintéticas. O teste verifica conteúdo útil além de diagnósticos, ficheiros presentes no TAR, índice, hash/linha de origem, fontes inalteradas, ausência dos marcadores secretos e ausência de execução dos scripts.
- Importação dos extratos: validação de caminhos, fontes, hashes, dados divergentes, segredos e compatibilidade com pacotes anteriores.

A suite integral final, incluindo o navegador, passou **578 testes, com 18 omitidos e dois avisos em 293,94 segundos**. As omissões são testes PowerShell indisponíveis no ambiente de desenvolvimento; não são dependências do coletor Shell. Os **96 hashes de código e testes** permaneceram iguais durante a execução. O teste adicional dos limites dos extratos verifica que ausência de conteúdo/limite de exportação não se transforma em entrega bem-sucedida. Uma execução intermédia foi interrompida para corrigir a consolidação de múltiplas flags JVM/omissões; não é contada como validação final.

## Limites da demonstração

As fontes dos testes são sintéticas e estão identificadas como tal. O inventário All-in-One fornecido contém caminhos, não o conteúdo dos ficheiros; não permite validar o schema real de `install.properties`, expressões Shell particulares nem permissões no cliente. Nenhum teste local comprova autenticação, execução ou consultas SAS/Metadata/LSF reais. Expressões, includes e campos não suportados continuam parciais e precisam de evidência adicional; não se declara recolha completa só porque foi produzido um TAR.

A distribuição genérica é `SAS94_Collector_v5.2.tar`, também com gzip e checksums. Contém o runtime Shell/AWK/SAS e guias; não contém clientes, casos privados, Python, testes ou credenciais. Executar `sh collect_sas94.sh`; em instalações extensas pode usar-se `--scan-seconds 180`. O operador escolhe a pasta de resultados e deve devolver o TAR da recolha, incluindo o índice e os estados parciais.

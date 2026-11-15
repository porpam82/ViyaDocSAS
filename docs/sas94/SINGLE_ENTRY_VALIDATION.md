# SAS 9.4 — validação do coletor de entrada única v3

Data: 2026-10-29. A alteração adapta o coletor existente ao pedido de executar apenas `python3 collect_sas94.py`. O diálogo pede funções do servidor, cliente/ambiente, pasta de saída, caminhos SAS e ligação Metadata. O Python inicia e importa automaticamente os dois programas SAS distribuídos. A geração do Word continua na aplicação, depois de receber os pacotes.

O guia de execução é [collectors/sas94/README.md](../../collectors/sas94/README.md). Distribuição: `cases/sas94/bic/reports/coletor-sas94-v3/SAS94_Collector_v3.zip`. O destino `/var/tmp/sas94-resultados-sessao` é um exemplo escolhido pelo operador, sem valor fixo no código. Cada execução acrescenta uma pasta e um ZIP próprios.

## Implementação e compatibilidade

- `collectors/sas94/collect_sas94.py`: versão 3.0.0, seleção da saída, deteção de executável/configuração, password oculta, lançamento batch, limites, importação e limpeza. Mantém biblioteca padrão e sintaxe Python 3.6; a execução local usa Python 3.12.
- `tests/test_sas94_single_entry.py`: 31 casos novos, com executável SAS simulado lançado como subprocesso real.
- Documentação atualizada no README principal, guia dos coletores, workflow, arquitetura, desenvolvimento e handover.
- Os dois programas `.sas` e o PowerShell existentes mantêm os mesmos bytes. Não foram acrescentadas dependências, módulos da aplicação ou recursos Docker.

O modo interativo lança SAS por omissão. `--skip-sas` conserva apenas recolha Linux/ficheiros; `--offline` não lança SAS. `--non-interactive` preserva o comportamento anterior, salvo pedido explícito de execução runtime com `--run-sas`. A ligação Metadata automática utiliza o diálogo interativo. `--sas-results` continua disponível para importar resultados externos.

A sessão automática é batch local, UTF-8, com WORK/SASUSER temporários e overrides de autoexec, INITSTMT, TERMSTMT, XCMD e tracing. Não representa uma sessão Workspace remota já existente. Bibliotecas atribuídas apenas pelo autoexec podem ficar ausentes deste contexto; os metadados complementam o inventário segundo a visibilidade da conta.

## Credenciais e resultados parciais

A password usa `getpass`, sem fallback para entrada visível. Não existe argumento CLI de password e a credencial não segue em argv nem no ambiente do processo. O driver transitório usa literais SAS escapados; pastas privadas têm modo 0700 e ficheiros 0600. Driver, stdout/stderr e log batch bruto não entram no pacote. Apenas nomes de resultado permitidos são importados; a limpeza cobre sucesso, falha, timeout, Ctrl+C e SIGTERM.

Os CSVs são sanitizados depois de descodificar as células, incluindo passwords com aspas. Valores redigidos não se tornam factos confirmados. Um exit code zero sem ficheiros/estados esperados não basta: logs de procedimentos vazios, sem campos reconhecidos ou com erro mantêm estado parcial. Ausência de executável SAS não impede guardar a recolha Linux, mas regista `not_run`.

O lançamento usa `-logconfigloc basic:INFO`, documentado para logging tradicional no [SAS 9.4 Logging Configuration and Programming Reference](https://documentation.sas.com/api/docsets/logug/9.4/content/logug.pdf), secção LOGCONFIGLOC, páginas 30–33. Um DATA step verifica esse valor e as cinco opções de tracing antes das instruções com credenciais. A compatibilidade efetiva entre este modo e `PROC PRINTTO` requer validação no SAS real; não se inventou um modo OFF nem um appender reservado.

## Evidência executada

Registos completos: `/mnt/Lab/ViyaDocSAS/diagnostics/operations/sas94-single-entry-20261029T031957Z/`.

| Verificação | Resultado / registo |
| --- | --- |
| Backup completo anterior | 4 661 ficheiros verificados, incluindo casos privados, Git e ambiente; `backup-verification.json` na preservação |
| Suite anterior, incluindo browser | 205 testes aprovados; `tests-before.txt` |
| Suite final, incluindo browser | **236 testes aprovados**, 2 avisos de depreciação preexistentes; `tests-after-final.txt` e `tests-after-final-command.json` |
| Fluxo interativo e falhas | 31 testes: prompts, saída escolhida, descoberta real de configs sintéticas, credenciais, subprocessos, permissões, logs, timeout e SIGTERM |
| Linux local sem SAS | 33 observações; pacote parcial importado pela aplicação; `local-linux-import.json` |
| SAS simulado → ZIP → consolidação → Word | Comandos concluídos e Word criado; `simulated-workflow-validation.json` |
| Preservação de casos | 343 ficheiros anteriores iguais, incluindo 14 fontes BIC, 17 ficheiros da entrega v2 e 3 da distribuição v2.1 |
| Aplicação, templates e dependências | 52 ficheiros da aplicação, 5 templates e 6 ficheiros de requirements iguais à baseline |
| Docker | 57 inputs da imagem iguais; validação Docker anterior preservada. Não foi repetido build/runtime para esta alteração externa à imagem |
| Git | Índice igual à baseline; 13 verificações de exclusão/recursos passaram; sem staging, commit ou reset |

Backup: `/mnt/Lab/ViyaDocSAS-preservation/backups/sas94-single-entry-20261029T031957Z/`. SHA-256 do arquivo completo: `6b8ff32e4b7d28c5e23acf9e584b5a85aefe7c1137bafdc8474d36fd3617a727`.

Os testes descobriram e corrigiram uma referência incorreta ao helper de remoção de comentários na deteção de configurações; o teste usa agora ficheiros reais sintéticos, sem simular esse parser. A verificação experimental de geração rejeitou corretamente uma fonte sintética sem locator; corrigiu-se o produtor de teste, sem alterar a aplicação.

## Limites e aceitação no ambiente real

Não existe SAS 9.4 nem Metadata Server neste ambiente. O subprocesso simulado comprova a orquestração e integração, não autenticação, execução da linguagem SAS ou compatibilidade da instalação. O pacote Linux local pertence à máquina de desenvolvimento e nunca fornece hardware BIC.

No servidor SAS, executar apenas o comando do guia, indicar a pasta pretendida e os dados da instalação e devolver o ZIP. Rever `validation/report.json`, especialmente `automatic_sas_session`, para confirmar runtime, Metadata, produtos e licença. Uma recolha completa dentro da visibilidade da conta não prova cobertura integral de todos os objetos, testes de aplicações, restauro ou dados contratuais.

O documento BIC permanece `cases/sas94/bic/reports/validacao-automatizada-v2/SAS94_Installation_Report.docx`, sem alterações. Não há nova evidência real para preencher mais campos BIC nesta tarefa. O Word produzido pelo teste simulado fica apenas em diagnósticos.

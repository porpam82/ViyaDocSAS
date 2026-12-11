# Começar — SAS 9.4 Collector v5.2.60

Copie `SAS94_Collector_v5.2.60.tar.gz` para cada servidor SAS e execute na pasta
onde colocou o arquivo:

```sh
tar -xzf SAS94_Collector_v5.2.60.tar.gz &&
cd SAS94_Collector_v5.2.60 &&
sh collect_sas94.sh
```

O comando de entrada continua a ser apenas `sh collect_sas94.sh`.

1. Confirme o servidor identificado e selecione os tiers; pode escolher vários.
2. Selecione o ambiente, com o mesmo nome em todas as máquinas.
3. Em Metadata ou Single Machine, indique cliente e, opcionalmente, website e autor.
4. Confirme a pasta de resultados, proposta com os tiers no nome; pode alterá-la.
5. Indique SASHome e SASConfig/SASCFG (pasta com LevN ou o próprio nível).
6. Indique executável/configuração SAS apenas quando solicitados para o tier.
7. Em Metadata/Single Machine, indique Depot e Deployment Plan, se disponíveis.
   Grid/LSF e Process Manager são tratados separadamente quando aplicáveis.
8. Aguarde a preparação, reveja o resumo e confirme `Iniciar a recolha? [S/n]:`.
9. Entregue o pacote completo apresentado no fim.

Por exemplo, Metadata propõe `SAS94-RESULTADOS_Metadata`; Compute + Grid Node
propõe `SAS94-RESULTADOS_Compute_GridNode`. Single Machine só se aplica quando
todo o ambiente está nessa máquina.

Nos menus compatíveis pode usar o rato ou os números. Nos caminhos, Enter aceita
uma sugestão; se não existir sugestão, salta o campo.

O SAS é invocado como `sas driver.sas -log caminho`. O Collector chama os programas
SAS necessários e gera o Deployment Registry automaticamente. Não precisa de
executar os programas individualmente.

No fim, abra `reports/RELATORIO_RECOLHA.txt` dentro da pasta de resultados.
O modo padrão guarda projeções técnicas filtradas e os respetivos caminhos,
hashes e limitações. Conserva apenas as capturas originais de identidade
validadas de `uname -n`, `hostname -s` e `hostname -f`, necessárias para identificar o servidor.
`reports/COMANDOS.txt` mostra o que foi executado e onde está a saída.
A aplicação valida e processa o pacote; não precisa de ler JSONL manualmente.
O modo explícito `--file-content original` mantém a compatibilidade com cópias
integrais, que podem conter credenciais; mantenha esses arquivos privados.

Carregue diretamente na aplicação o `.tar.gz` completo gerado (`.tar` quando
gzip não está disponível). Uma recolha parcial pode conter informação
útil, mas as consultas falhadas continuam identificadas como informação em falta.

O ficheiro `.tar.gz.sha256` é opcional. Se o copiou, pode verificar o arquivo com:

```sh
sha256sum -c SAS94_Collector_v5.2.60.tar.gz.sha256
```

Não execute essa verificação se não tiver copiado o ficheiro `.sha256`.
Consulte [README.md](README.md) para o âmbito, limites e comportamento detalhado.

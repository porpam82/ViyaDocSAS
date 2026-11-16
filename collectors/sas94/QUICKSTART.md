# Começar — SAS 9.4 Collector v5.2.55

Copie `SAS94_Collector_v5.2.55.tar.gz` para cada servidor SAS e execute na pasta
onde colocou o arquivo:

```sh
tar -xzf SAS94_Collector_v5.2.55.tar.gz &&
cd SAS94_Collector_v5.2.55 &&
sh collect_sas94.sh
```

Quando aparecer `Cliente:`, responda ao diálogo. Não cole comandos de shell
nesse campo.

1. Indique cliente, ambiente e autor. Website e autor podem ficar por preencher.
2. Confirme a pasta de resultados. Enter usa `SAS94-RESULTADOS` dentro do Collector.
3. Selecione os tiers deste servidor; pode escolher vários. `7` significa ambiente completo numa máquina.
4. Indique SASHome e SASConfig/SASCFG. A configuração pode ser a pasta que contém `Lev1`, `Lev2`, etc., ou o próprio nível.
5. Indique o Deployment Plan, se o tiver: aceita a pasta ou o ficheiro `plan.xml`.
6. Reveja o resumo. Enter em `Iniciar a recolha? [S/n]:` inicia a recolha.

Nos menus compatíveis pode usar o rato ou os números. Nos caminhos, Enter aceita
uma sugestão; se não existir sugestão, salta o campo.

O SAS é invocado como `sas driver.sas -log caminho`. O Collector chama os programas
SAS necessários e gera o Deployment Registry automaticamente. Não precisa de
executar os programas individualmente.

No fim, abra `reports/RELATORIO_RECOLHA.txt` dentro da pasta de resultados.
Encontrará os ficheiros completos em `ficheiros/` e os resultados completos
dos comandos, Registry e consultas SAS em `gerados/`, quando disponíveis.
`reports/COMANDOS.txt` mostra o que foi executado e onde está a saída.
A aplicação faz o parse ao receber o pacote; não precisa de ler JSONL manualmente.
Os originais podem conter credenciais de configuração; mantenha o pacote privado.

Entregue o `.tar.gz` completo gerado. Uma recolha parcial pode conter informação
útil, mas as consultas falhadas continuam identificadas como informação em falta.

O ficheiro `.tar.gz.sha256` é opcional. Se o copiou, pode verificar o arquivo com:

```sh
sha256sum -c SAS94_Collector_v5.2.55.tar.gz.sha256
```

Não execute essa verificação se não tiver copiado o ficheiro `.sha256`.
Consulte [README.md](README.md) para o âmbito, limites e comportamento detalhado.

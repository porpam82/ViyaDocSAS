# Baseline universal fechada

Prioridade de materialização

1. Conteúdo de `.orig` ou `.unx.orig` disponível.
2. Ficheiro instalado no caminho lógico `sashome/` ou `sasconfig/`.
3. Conteúdo sanitizado ou exportado pelo Collector.

Só os caminhos com bytes materializados entram na baseline fechada e podem ser comparados com futuros clientes. As lacunas estão separadas em `BASELINE_GAPS.csv` e não são tratadas como baseline. O índice completo está em `BASELINE_INDEX.csv`.

## Exclusões aprovadas para a baseline

Foram excluídos ficheiros pelas extensões aprovadas e também todo o conteúdo de caminhos sob qualquer diretório terminado em `.war`, sob os segmentos `sas_webapps`, `Configurable`, `Deployment` ou `Static/wars`.

As extensões excluídas incluem `.jar`, `.gif`, `.js`, `.jsp`, `.html`, `.png`, `.svg`, `.css`, `.json`, `.policy`, `.appxml`, `.zos`, `.win`, `.jboss`, `.websphere`, `.config`, `.sql`, `.ini`, `.srv`, `.mf`, `.vtl`, `.subprop`, `.vfabrictcsvr` e `.template`.

A lista dos ficheiros restantes está em `BASELINE_GAPS_REQUIRED.csv`.

## Estado da baseline

A baseline está fechada para o escopo aprovado. O único ficheiro que estava pendente foi materializado com os bytes do caminho ativo `sasconfig` e validado contra o SHA-256 recolhido no servidor. `BASELINE_GAPS_REQUIRED.csv` não tem entradas pendentes.

O conteúdo bruto permanece em `sasconfig/Lev1/Web/WebServer/conf/extra/httpd-ssl.conf`.

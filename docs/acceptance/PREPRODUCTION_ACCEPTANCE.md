# ViyaDocSAS — aceitação local e preparação de produção

2026-12-10. Apenas dados sintéticos. Sem acesso a produção, commit, push, merge,
alteração Coolify/Cloudflare ou migração de produção. Este documento complementa
o relatório de implementação; não repete a auditoria nem autoriza deployment.

## Aplicação para avaliação pessoal

**URL: http://127.0.0.1:8000** — ligada apenas ao loopback do computador onde o
projeto está a correr. Utilizador inicial: `sas`. Use a palavra-passe temporária
anteriormente acordada; o valor não consta dos artefactos. A aplicação obriga a
definir uma palavra-passe pessoal com pelo menos 12 caracteres e a iniciar sessão
novamente. A conta desta pré-visualização não foi utilizada pelos agentes.

Se o navegador estiver noutro computador, `127.0.0.1` apontará para esse outro
computador. Use um túnel SSH para a máquina do projeto, com o endereço/utilizador
SSH que já utiliza, por exemplo:

```sh
ssh -N -L 18000:127.0.0.1:8000 UTILIZADOR@MAQUINA_DO_PROJETO
```

Nesse caso abra `http://127.0.0.1:18000`. Não há URL pública criada para esta
pré-visualização. O domínio de produção não foi consultado.

A imagem efetivamente em execução é
`sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`.
Os 159 ficheiros do manifesto coincidiam com o código no início da aceitação.
A inspeção demonstrou três defeitos: o rótulo fixo `Status: Final` na capa Viya
com informação por completar, a ausência das alternativas/fontes na linha de
conflito RAM Grid e FQDN/funções já resolvidos apresentados como ausentes na
tabela de servidores. Receberam correções dirigidas, testes e revisão independente,
confirmadas na imagem reconstruída. Apenas quatro ficheiros runtime mudaram;
o manifesto final de 159 ficheiros está em `diagnostics/acceptance/corrected-image/`. O Compose de produção
permanece igual ao final da implementação. Os overrides locais mantêm a porta
8000 e usam HTTP/loopback; `COOKIE_SECURE=false` só se aplica a este ambiente.

Volume da pré-visualização:
`viyadocsas-acceptance-20261210t134222-b1f00a-data`, montado em `/data`.
SQLite: `/data/reports.sqlite3`. O motor Docker é o motor de testes isolado em
`unix:///home/porpam/.local/share/viyadocsas-test-tools/docker.sock`.
O motor e o serviço principal ficam ligados para os testes pessoais.
A cópia QA foi parada após validação. Os três ficheiros temporários de
credenciais foram removidos; a conta principal mantém o primeiro login intacto.

## Demonstrações e percurso recomendado

| Instalação | Conteúdo |
|---|---|
| Viya 4 — demonstração | Uma coleção TGZ, respostas/notas, evidência e informação por completar; Word v1/v2 e novo v3 de revisão. |
| SAS 9.4 — Single Machine | Um servidor com várias funções; fontes de identidade; Word v1/v2. |
| SAS 9.4 — Multi-Tier | Três servidores: Metadata, Compute/Object Spawner e Midtier; Word v1/v2. |
| SAS 9.4 — Grid e infraestrutura partilhada | Sete servidores: Metadata, Compute, Grid Control, dois Grid Nodes, Midtier e infraestrutura/armazenamento partilhado; Word v1/v2. |

1. Teste login, alteração obrigatória e novo login. Explore Início, Instalações,
   Relatórios, Coletores, Ajuda e Definições, em Claro/Escuro/Sistema.
2. Abra cada instalação e os separadores de revisão, fontes/servidores,
   evidências/conflitos e versões. Existem lacunas intencionais; os documentos
   não representam instalações reais nem uma revisão técnica concluída.
3. No Grid, examine RAM de `grid-compute`: as fontes sintéticas dizem 128 GiB e
   96 GiB. O conflito permanece explícito, com fontes/hashes distintos. Os
   diagramas não inventam ligações de rede. Declarações manuais mantêm a sua
   classificação.
4. Compare Word v1 e v2. O autor e a nota foram revistos em v2; v1 permanece
   intacta. Em Viya existe também v3, com a correção da capa; v1/v2 conservam o
   antigo rótulo herdado `Final`, que não constitui aprovação documental.
   Pode editar respostas/notas e gerar uma nova versão para acompanhar
   o progresso real de processamento.
5. Para testar uploads desde o início, extraia o
   [kit sintético](../../diagnostics/acceptance/ViyaDocSAS-synthetic-demo-kit.zip)
   e siga o [guia das recolhas](../../diagnostics/acceptance/fixtures/README.md).
   Envie um TGZ Viya, um ZIP Single, três ZIP Multi-Tier ou sete ZIP Grid.
   Não envie o ZIP exterior do kit como coleção. Para SAS94 use cliente
   `Exemplo Sintético — ViyaDocSAS` e ambiente `TEST`.
6. Em Viya, veja **Opções avançadas → Excel — Compatibilidade**. Excel é opcional;
   o fluxo SAS94 não tem integração Excel. Teste também downloads de coletores,
   instruções de recolha, Ajuda, Definições e logout.

## Imagens e exemplos Word

- [Pacote para download: 16 capturas, exemplos Word, PDFs e diagramas](../../diagnostics/acceptance/ViyaDocSAS-acceptance-examples.zip).
  Inclui também três capturas adicionais da aceitação corrigida e a nova capa
  Viya. Não inclui base de dados, sessões, palavras-passe ou coleções originais.
- [Galeria das 16 capturas reais da interface](../../diagnostics/implementation/frontend/index.html).
  Reutiliza as capturas verificadas da implementação; não são novos mockups.
- [Word Viya 4 v3](../../diagnostics/acceptance/specimens/viya4-demo/report-v3.docx).
- [Word SAS94 Single Machine](../../diagnostics/acceptance/specimens/sas94-single/report.docx).
- [Word SAS94 Multi-Tier](../../diagnostics/acceptance/specimens/sas94-multi-tier/report.docx).
- [Word SAS94 Grid](../../diagnostics/acceptance/specimens/sas94-grid/report.docx).
- [Word Grid adicional gerado na imagem corrigida](../../diagnostics/acceptance/corrected-grid-generation/output/report.docx).
  Ensaio separado do motor, sem alterar as nove versões guardadas na aplicação.
- [Diagrama Grid com sete servidores](../../diagnostics/acceptance/specimens/sas94-grid/diagrams/architecture.svg).
  Os painéis individuais estão no mesmo diretório; o Word inclui as figuras.

Os exemplos são cópias exatas do Viya v3 e dos três SAS94 v2 da demonstração.
O Viya v3 foi gerado pela imagem corrigida; os SAS94 anteriores foram preservados
e revalidados. As nove versões estão disponíveis pela aplicação, após autenticação. As coleções originais são downloads
restritos separados; nenhum original não sanitizado está embebido nos novos Word.

## Resultados e limites da validação

O resultado de regressão mantém-se: **1.662 passaram; 18 testes dependentes de
PowerShell ignorados; 1 falha histórica SAS94 mantida; 9 casos privados não
executados**. É o resultado mais recente por identificador de teste, com execuções
sobrepostas deduplicadas, não uma nova execução integral sem falhas. PowerShell
não foi instalado; o teste histórico não foi alterado para obter verde.

Evidência adicional desta aceitação, separada daquela contagem:

- Quatro cenários, nove versões Word e doze arquivos de recolha; conta inicial
  intacta. Pacotes DOCX completos aprovados pelo validador de confidencialidade;
  SAS94 com verificações de identidade e diagramas, incluindo sete hosts.
- Backup final de 196 ficheiros, SQLite e ficheiros associados; restauro numa cópia isolada
  com todos os hashes iguais, integridade SQLite válida e zero violações de FK.
- Reinício real do contentor principal: IDs/dados/respostas/notas preservados,
  nove hashes Word e doze hashes de originais iguais, primeiro login preservado.
- Navegador final: quatro instalações, nove Word e doze originais verificados;
  linha exata do conflito com 128/96 GiB e fontes/hashes, sete identidades Grid,
  temas, notas, coletores, Excel secundário e barreiras de autenticação/download.
  Seis estados axe sem violações automáticas; `color-contrast` e
  `link-in-text-block` têm resultados inconclusivos documentados.
- Correções: 38 testes dirigidos Word, 10 UI/evidência e 37 do motor SAS94
  passaram. Os sete testes novos foram também reexecutados pelo revisor
  independente. Estas execuções sobrepõem-se parcialmente à regressão histórica;
  não são somadas aos 1.662. A suite completa não foi repetida após as correções.
- Geração adicional Grid na imagem corrigida, sem rede nem volumes principais:
  sete identidades verificadas, dois Grid Nodes, oito painéis PNG/SVG e pacote
  DOCX validado. O conflito conserva os dois valores e hashes; o Word mantém
  RAM por confirmar, sem escolher um vencedor. As 41 hashes de artefactos e as
  recolhas originais foram verificadas. Resultado em
  `diagnostics/acceptance/corrected-grid-generation/result.json`.
- [Validação de navegador/acessibilidade](preview-validation.md),
  [revisão de segurança/deployment](security-deployment-review.md),
  [Word e diagramas](word-diagrams-review.md) e
  [avaliação independente de release](independent-release-review.md).

Registos executáveis/JSON encontram-se em `diagnostics/acceptance/`:
`preview-current-result.json`, `final-backup-restore-result.json`,
`final-restart-result.json`, `corrected-image/result.json` e
`browser-final/results.json`. Os registos anteriores permanecem disponíveis. A cópia QA usa outro
volume; a sua alteração de palavra-passe não afeta o teste pessoal.

Os nove casos privados cobrem um arquivo real Viya/OpenShift, inventários SAS94,
registry/hotfixes/planos, reconhecimento de fontes e omissão de segredos, três
variantes de controladores, a sua recolha portátil e templates de serviços.
O [quadro por teste](auth-migration-coolify.md#nine-private-cases-remain-unexecuted)
identifica as nove invocações. A ausência é uma limitação material para afirmar
paridade de parsing/inventário **e confidencialidade desses dados reais**. Não
impede avaliar esta demonstração sintética, mas os testes sintéticos não resolvem
essa incerteza de produção. Nenhum conteúdo privado foi aberto.

A inspeção PDF SAS94 mantém duas limitações de apresentação: a data da capa
aparece isolada na página seguinte no LibreOffice e existem campos de índice
por atualizar. A atualização de campos/paginação em Microsoft Word não foi
executada. Os documentos sintéticos continuam com lacunas intencionais e não
são entregas técnicas finais.

As verificações automáticas de acessibilidade e teclado não constituem
certificação completa WCAG 2.2 AA. A inspeção pessoal continua necessária.

## Migração, ownership, backup e rollback de produção

O [procedimento operacional completo](auth-migration-coolify.md) distingue
comandos realmente existentes de snippets de manutenção e inclui inventário,
backup validado, restauro, migração, associação e rollback.

**Conhecido pela configuração:** SQLite em `/data/reports.sqlite3`, armazenamento
persistente montado em `/data`, migrações versionadas 1–4 e porta interna 8000.
**Desconhecido sem acesso autorizado:** nome/mount real do volume Coolify,
inventário de instalações/workspaces, proprietários, imagem anterior, permissões
e endereços reais dos proxies. Não foi inventado um inventário de produção.

Checklist para a futura janela expressamente aprovada:

1. Autorizar inventário de produção e registar volume/mount real, imagem anterior,
   instalações, IDs, workspaces, versões e hashes. Preservar um eventual bind
   mount existente; não convertê-lo silenciosamente num volume vazio.
2. Preparar um manifesto de associação por workspace, com **todos** os IDs dessa
   workspace. A proposta de utilizador `sas` exige confirmação concreta; IDs de
   propriedade desconhecida ficam preservados e restritos. Reconciliar também
   workspaces omitidas do manifesto. Aprovar mapping e janela antes de executar.
3. Parar todos os escritores/instâncias, restringir acesso e fazer backup completo
   SQLite + `/data` para destino protegido separado. Verificar inventário, hashes,
   referências de uploads/Word, integridade SQLite e chaves estrangeiras.
4. Restaurar esse backup num volume isolado e testar migração/associação/acesso
   nessa cópia. O restauro sintético já realizado não substitui este ensaio da
   cópia real autorizada.
5. Executar migração offline com novo backup prévio validado; inicializar a conta
   por ambiente protegido; aplicar apenas o manifesto aprovado. Nunca recriar
   a base de dados, mudar IDs ou atribuir silenciosamente propriedade.
6. Arrancar a imagem aprovada com o **mesmo** armazenamento e
   `REQUIRE_EXISTING_DATA=true`. Comparar inventário/hashes, versões, respostas,
   notas/proveniência, autenticação e reinício; validar ambos os percursos SAS.
7. Validar HTTPS/proxies/cookies/downloads/cache/uploads no domínio existente
   antes de reabrir tráfego. Estes passos de produção ainda não foram executados.
8. Se houver rollback: parar escritores, preservar também todo o estado/trabalho
   posterior, verificar o backup escolhido, deslocar o estado falhado sem o
   apagar e restaurar base de dados **e ficheiros da mesma geração** no volume
   original. Usar imagem compatível; manter acesso restrito e reconciliar trabalho
   posterior. Nunca usar `down -v` nem reabrir uma versão sem autenticação.

## Coolify e Cloudflare

A [tabela completa de variáveis](auth-migration-coolify.md#exact-environment-contract)
indica nome, finalidade, obrigatoriedade, sensibilidade, configuração e remoção,
incluindo quais variáveis o Compose realmente transmite ao contentor.

Configuração essencial: `DATA_VOLUME_NAME` com o nome existente confirmado;
`DATA_DIR=/data`; `REQUIRE_EXISTING_DATA=true`; `AUTH_BOOTSTRAP_USERNAME=sas`;
`AUTH_BOOTSTRAP_PASSWORD` apenas para inicialização; `COOKIE_SECURE=true`;
`FORWARDED_ALLOW_IPS` com os proxies reais confirmados. Os limites de uploads e
processamento estão documentados com os defaults exatos.

Introduzir a palavra-passe temporária apenas na configuração protegida de
ambiente **runtime**, não em argumentos de build, Dockerfile, Git, screenshots,
logs ou dumps de Compose. Remover a variável secreta após bootstrap/alteração
inicial. Reinícios não repõem credenciais existentes. A recuperação administrativa
offline usa `AUTH_RECOVERY_PASSWORD` temporária, removida após utilização.

**Não existe variável `SESSION_SECRET` nesta arquitetura.** Cada login gera
automaticamente um segredo opaco de 256 bits com `secrets.token_urlsafe(32)`;
SQLite guarda só o hash. Não é necessário gerar/copiar uma chave global para
Coolify. As sessões são revogáveis e as palavras-passe usam Argon2id.

O [checklist HTTPS/Cloudflare](auth-migration-coolify.md#coolify--cloudflare-checklist-for-the-future-authorized-https-validation)
abrange `https://viyadocsas.porpamtech.com`, TLS, Secure/HttpOnly/SameSite, login/
logout, Origin/CSRF, headers e redirects, URLs diretos, ownership/downloads,
`Cache-Control: no-store` e limites do plano/proxy para uploads. A configuração
existente mantém-se; alterações só após identificação e aprovação de problema
concreto. Nenhum teste local certifica a cadeia Coolify/Cloudflare real.

## Gate de decisão

Esta entrega disponibiliza a avaliação pessoal local. A decisão de produção
continua separada: requer aceitação da interface, tratamento explícito das
limitações, inventário/mapping concretos, ensaio da cópia real e aprovação da
janela. Nenhum push/merge/deployment está autorizado por esta entrega.

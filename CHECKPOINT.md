# Atualização do checkpoint — Collector 5.2.58, 7 de dezembro de 2026

Entrega completa em `dist/SAS94_Collector_v5.2.58.tar.gz`, com 20 ficheiros e
checksum adjacente. Entrada: `sh collect_sas94.sh` na pasta extraída.
SHA-256: `0ae3b4c5693f5c82d21311bb6e94bbda1e3aafa5e6192ba3d57500d20a02122e`.

Tiers precedem as perguntas dependentes; identidade/Depot/Plan apenas em
Metadata/Single Machine; Foundation condicionado ao âmbito; pastas e pacotes
identificados pelos tiers. Estados SUCCESS/NOT_APPLICABLE/SKIPPED/WARNING/FAILED,
contagem de operações no nível superior e preservação de erros reais. Importador
e consolidação atualizados para identidade ausente nos restantes tiers.
As correções da v5.2.57 permanecem preservadas.

Validação final: 640 casos distintos passaram (218 + 422), sem falhas nem skips;
25 testes repetidos e 15 verificações dirigidas passaram no arquivo extraído.
Sintaxe: 12 verificações shell e 17 ficheiros Python. Arquivo recebido e versões
anteriores inalterados. SAS M9, LSF e PM reais ainda exigem validação no cliente.
Documentação: CHANGELOG, CAUSAS, MATRIZ_PERGUNTAS e VALIDACAO dentro do pacote.
Evidência: `diagnostics/operations/sas94-release-5.2.58-20261207/`.

# Atualização do checkpoint — Collector 5.2.57, 7 de dezembro de 2026

Corrigidos os bugs da recolha Pre-Production: PRX incompatível com SAS M9,
GETOPTION booleano, erros SAS com retorno zero, corte Metadata por tipo,
limites de importação e de componentes, descoberta de processos/serviços e
cobertura Process Manager. Os limites de pesquisa e exportação foram alinhados.
Mantém-se `sh collect_sas94.sh` após extrair o pacote e entrar na pasta.

As três recolhas recebidas passaram importação, normalização e validação.
Metadata: 40 603 registos recuperados, 128 componentes Metadata (antes 126),
108 endpoints preservados; 53 550 registos de entrada e 58 975 normalizados.
Grid: 21 607 / 33 027. Midtier: 29 517 / 43 319. O arquivo recebido mantém o hash.
Erros e truncagens da recolha antiga continuam parciais; os 2295 candidatos
Property omitidos exigem nova recolha.

Validação local: 422 casos distintos passaram, incluindo repetição das duas
fixtures antigas corrigidas após reproduzir as falhas na v5.2.56; 14 verificações
do pacote extraído. Shell, sincronização das regras geradas e diff verificados.
SAS M9 e Process Manager reais ainda requerem validação no cliente.

Pacote: `dist/SAS94_Collector_v5.2.57.tar.gz`.
SHA-256: `b6cb3cf4b75d36da8ac3dcf404eb7b77aa5f6bba701ea2c2e5bc92a663ee904e`.
Evidência: `diagnostics/operations/sas94-release-5.2.57-20261207/`.

# Atualização do checkpoint — Collector 5.2.56, 16 de novembro de 2026

A recolha real v5.2.55 de 14:01:37Z passou a verificação de integridade e a
importação estrutural. Runtime funciona; Metadata não consultou objetos porque
o guard comparava `'Foundation'` com `Foundation`. Dois streams de um comando
systemctl com 6.306 caracteres também ficaram por exportar.

A v5.2.56 corrige as duas causas: normaliza aspas apenas na comparação do
repositório e aceita descrições de comandos até 8.192 caracteres, preservando os
restantes limites. Os 73 testes locais passaram; falta executar a correção no SAS
real. Não foram preenchidos retroativamente os dados em falta no TAR recebido.

Mantêm-se os limites de descoberta atingidos (5.000 entradas / 256 serviços),
a distinção de três contextos configurados face a nove candidatos de teste/template,
os 104 grupos de valores divergentes na importação e as limitações de arquitetura/
identidade/Word anteriormente auditadas. Detalhes e validações em HANDOVER.md.
Relatório legível: diagnostics/operations/sas94-audit-20261116T140227Z/ANALISE_RECOLHA.md.
Pacote: dist/SAS94_Collector_v5.2.56.tar.gz
SHA-256: 6cfd9db821016ca8ec78c18e2c9573e6d6e898747feeb1c22435225bbea35f95

---

# Atualização do checkpoint — Collector 5.2.55, 16 de novembro de 2026

O modo normal preserva agora fontes completas em todo o percurso técnico:
configurações, ficheiros de sistema, stdout/stderr dos comandos, resultados CSV
SAS, logs de procedimentos/arranque e TXT/HTML do Registry. Os índices ligam cada
output ao comando, diretoria de execução, estado, código de saída e hash.
`reports/COMANDOS.txt` apresenta essas referências de forma legível.

A aplicação interpreta os ficheiros, comandos Linux e resultados SAS após validar
o pacote. A descoberta local mantém a leitura necessária para encontrar fontes,
mas preserva as observações e inputs para revisão. Continuam a existir limites
explícitos de tamanho/tempo/entradas; uma omissão ou saída parcial não é uma
recolha completa. O âmbito técnico selecionado não inclui dados das tabelas.

A recolha real v5.2.54 de 03:18:27Z confirmou Runtime com código 0 e resultados
válidos; Metadata falhou com código 2. Corrigidos no programa e no gerador dois
erros de sintaxe: funções dentro de IN e um ponto e vírgula prematuro em %put.
O cabeçalho do CSV de estado é agora criado antes do passo principal. É necessária
nova execução real para confirmar o Metadata; testes locais usam SAS/Java simulados.

A auditoria do TAR está em
`diagnostics/operations/sas94-audit-20261116T031930Z/ANALISE_RECOLHA.md`.
A importação real passou validação estrutural, mantendo limitações de descoberta
e divergências de valores que requerem resolução de âmbito. As questões de
arquitetura/identidade/Word da auditoria original abaixo continuam pendentes.
Detalhes da entrega e validações no início de HANDOVER.md.
Pacote: `dist/SAS94_Collector_v5.2.55.tar.gz`.
SHA-256: `214ece5438ea86f3f1b3903c63c2aba43d8dbe46fa35f2850a51a305d192260e`.

---

# Atualização do checkpoint — Collector 5.2.54, 16 de novembro de 2026

A recolha agora preserva os ficheiros originais de configuração e entrega-os à
aplicação, que valida o pacote e executa o parser. Inclui fontes sem campos
reconhecidos, como sasv9_local.cfg. Existe índice de originais com hashes, tamanhos,
origens e parser; os pacotes antigos continuam suportados.

O Registry é gerado automaticamente com ViewRegistry e saída privada, separando
inventário atual de histórico. O comando SAS foi simplificado para
`sas driver.sas -log caminho`. Mensagens de arranque são conservadas quando a
execução ou a validação falha. Os originais podem conter valores sensíveis;
continuam privados. O driver Metadata não é exportado.

A última recolha recebida (v5.2.52) ainda falhou nas duas consultas com código 17.
A causa não consta do pacote antigo. A v5.2.54 foi validada com SAS/Java simulados;
falta executar no ambiente real e analisar os novos resultados. As limitações
mais amplas de arquitetura, identidade e geração Word da auditoria abaixo não
foram declaradas resolvidas por esta alteração.

Pacote: dist/SAS94_Collector_v5.2.54.tar.gz
SHA-256: d83ef7d7c5b91d6a9bd5f82f1955861428e3168c7d8c04b8d36e9fcc9c8ecbaf
Estado e validações detalhados no início de HANDOVER.md. A análise da recolha está
em diagnostics/operations/latest-collection-audit-20261116/ANALISE.md.

---

## Auditoria original preservada

# Checkpoint técnico — 15 de novembro de 2026, 19:55 UTC

## Conclusão

**O pipeline não é 100% agnóstico à arquitetura.** A leitura e o modelo de
evidências suportam múltiplas máquinas, mas há limitações de identidade,
consolidação, layout e integração dos validadores. A geração completa e as
revisões pontuais também não percorrem exatamente os mesmos controlos.

Esta sessão fez uma auditoria rápida, executou testes existentes e preparou
preservação do estado. **Não alterou código, testes, templates ou relatórios.**
Os problemas abaixo ficaram registados para trabalho posterior autorizado.

## Arquitetura atual

| Camada | Responsabilidade e estado |
| --- | --- |
| `collectors/sas94/` | Recolha local Linux em Shell/AWK/SAS; coletores anteriores Python/PowerShell preservados. Um pacote local não prova toda a topologia. |
| `app/source_files.py`, `sas94/shell_collection.py` | Leitura limitada de arquivos, validação de caminhos, tamanhos, membros e hashes; ficheiros de origem não são executados. |
| `sas94/parsers.py`, `evidence.py` | Adaptadores, factos, inventários, proveniência, âmbito por máquina e consolidação por cliente/ambiente. |
| `sas94/report.py` e módulos de secção | Resolução de evidências e geração Word; repetição de blocos conforme hosts/licenças. Existem também revisões pontuais de documentos anteriores. |
| `sas94/architecture.py`, `physical_diagram.py` | Dois renderizadores: o primeiro está integrado na geração Word e tem limites fixos; o segundo cresce com o inventário mas não substituiu o primeiro no fluxo principal. |
| `app/documents/` | Operações OOXML/Excel e edição localizada, separadas da semântica de plataforma. |
| `sas94/toc.py`, `word_review.py`, `word_integrity.py` | Índices, paginação/campos e integridade. Não substituem validação da identidade ou do conteúdo técnico. |
| `sas94/host_identity.py` | Verificador separado de Word/SVG e fontes declaradas; regra operacional obrigatória, mas sem chamada automática no gerador/CLI principal. |
| `app/platforms/viya4/` | Pipeline próprio para evidências Kubernetes/Viya. Não é a mesma abstração de topologia do SAS 9.4. |
| `app/web/`, `jobs.py`, `workflows.py` | Aplicação HTTP/fila/persistência; interface web de geração centrada em Viya. SAS 9.4 é operado pela CLI. |
| `report-templates/`, `cases/`, `app-state/`, `diagnostics/` | Templates controlados; casos privados; estado SQLite/uploads; evidências de operações e testes, respetivamente. |

## Riscos e bugs identificados

### 1. Alto — colisão de nomes curtos na consolidação, reproduzida

`app/platforms/sas94/evidence.py:1006` agrega hosts pela chave
`host['hostname'].casefold()`, sem incorporar FQDN ou identidade física estável.
`deployment.py:27` também junta grupos que partilham esse nome.

Uma prova sintética com `worker.a.example` e `worker.b.example`, ambos com nome
curto `worker`, produziu **uma entrada de host e uma máquina observada**. Os dois
factos FQDN e um conflito foram preservados; isso não preservou a cardinalidade
das máquinas. Há risco de redução indevida de secções e de mistura de âmbito.

Falta: identidade estável por máquina/origem, tratamento explícito de nomes
curtos ambíguos e testes de consolidação entre domínios.

### 2. Alto — controlo de identidade limitado a uma máquina e não integrado

`host_identity.py:85` rejeita entradas repetidas de ambiente e `:110` seleciona
um único FQDN esperado para todas as referências desse relatório. Logo, um
relatório legítimo com várias máquinas no mesmo ambiente não pode passar.

A pesquisa de chamadas em `app/` confirmou que `report.py` e `cli.py` não chamam
este módulo. A obrigatoriedade atual está em `AGENTS.md`/documentação e depende
da execução do comando separado; **não existe um bloqueio automático universal
na geração**. A promessa anterior de prevenção deve ser entendida com este limite.

Falta: manifesto com várias máquinas por ambiente, resolução por secção e
execução obrigatória de um controlo final comum a todas as vias de entrega.

### 3. Alto — identidades resolvidas de formas diferentes entre secções

`general_summary.py:106` prefere o nome curto ligado ao instalador;
`installation_distribution.py:47` prefere `system.fqdn`; `architecture.py:53`
seleciona o nome mais longo, favorecendo nomes com ponto. Estes critérios não
equivalem a uma classificação comum entre máquina física e alias SAS.

Consequência já observada: Production v51 identifica a máquina como `appluva860`,
apesar de `Collect_Info/Prod/install.properties:137` documentar
`appluva860.onprem.cloud.group`. Pre-production usa o FQDN. A nova verificação
separada deteta 26 referências desatualizadas em Production.

Falta: um resolvedor partilhado, com proveniência e classificação dos aliases,
usado em todos os títulos, tabelas, narrativas e diagramas. Não dar prioridade
cega ao nome de uma propriedade: em Pre-production a propriedade FQDN do
instalador contém o alias SAS.

### 4. Alto — capacidade fixa do diagrama usado pelo gerador

`architecture.py:128` recusa mais de quatro máquinas. O mesmo renderizador
recusa mais de seis componentes principais ou cinco instâncias Web numa
máquina (`:166`, `:172`). O Word espera um único espaço de imagem e o destino
`media/template-architecture.png` (`:202`). Um ensaio com cinco hosts confirmou
a exceção; o comportamento é uma falha explícita, não truncagem silenciosa.

O renderizador `physical_diagram.py` suporta inventários maiores e tem testes
com dez hosts, mas `apply_architecture()` continua a chamar `diagram_png()`.
O teste de cinco hosts em `test_sas94_pipeline.py:212` usa responsefiles; não
prova o caminho de cinco máquinas observadas no diagrama.

Falta: integrar layout paginado/adaptativo no Word e testar a geração completa
com 1, 2, 4, 5 e 10 máquinas observadas, nomes longos e inventários extensos.

### 5. Alto — diagrama alternativo afirma topologia não demonstrada

`physical_diagram.py:63` acrescenta “All tiers share this host; communication
is internal (localhost / inter-process).” sempre que existe uma única máquina
no inventário. Isso não prova que todas as camadas foram recolhidas, nem que
a comunicação usa localhost.

A prova sintética manteve `deployment.value = null` / `status = not_found`,
mas a afirmação apareceu no layout. É um bug semântico confirmado nesse
renderizador; a sua integração deve ser precedida de correção.

### 6. Médio/alto — ambientes desconhecidos podem ser consolidados

`evidence.py:982` compara apenas a igualdade textual de cliente e ambiente.
Dois pacotes com ambiente `unknown` foram aceites no ensaio. Igualdade de
valores desconhecidos não estabelece que pertencem ao mesmo ambiente.

Falta: impedir consolidação definitiva de âmbitos desconhecidos ou exigir
uma associação atribuída. Manter a análise de rascunhos com lacunas separada
da aprovação de uma consolidação para entrega.

### 7. Médio — contrato Word rígido e associação posicional

`report.py:670` e `:783` usam índices do template para escolher e repetir
protótipos. Isso permite múltiplos hosts, mas exige o template exato.
Revisões como `remaining_sections.py:204`, `product_folders.py:59` e
`general_summary.py:290` encontram títulos e fazem `zip(secções, hosts)`.
Uma ordem diferente de hosts pode bloquear uma revisão mesmo com os mesmos
servidores. Existem guardas de identidade; não se concluiu que toda revisão
posicional troque dados silenciosamente.

O guarda de `general_summary.py:297` usa correspondência por substring:
`node-a` pode corresponder a `node-a-extra`. É um risco latente de associação
incorreta quando combinado com uma base incompatível; não foi reproduzida uma
troca completa de tabelas nesta auditoria.

Os scripts históricos de entrega têm índices ainda mais específicos:
`diagnostics/operations/sas94-hostname-consistency-20261115/review_names.py:22`
fixa posições, uma tabela de máquina e 42 entradas de índice. Não são
generalizáveis a uma topologia multi-node ou a outra revisão estrutural.

Falta: associação por identidade estável/bookmark, comparação exata e testes
de reordenação e revisão incremental. Preservar os scripts antigos como história.

### 8. Médio — validação visual e semântica incompleta

`host_identity.py:133` depende de estilos/títulos ingleses, ignora as tabelas
técnicas salvo Machine Name e analisa o SVG, não os pixels incorporados nem o
PDF. A declaração `classification_reason` é revista pelo operador, não provada
automaticamente. Um SVG correto não garante que o PNG no Word corresponde.

Hashes, esquemas OOXML e índices válidos não demonstram topologia correta.
A paginação atual foi medida no LibreOffice; não há validação equivalente
de abertura/paginação no Microsoft Word desktop.

Falta: vincular SVG/imagem incorporada, validar o artefacto final, testar estilos
alternativos suportados e manter revisão visual com limites explícitos.

## Verificação executada

Seleção de testes existentes, sem criar ou alterar testes:

```sh
.venv/bin/python -m pytest -q \
  tests/test_architecture.py tests/test_sas94_pipeline.py \
  tests/test_sas94_architecture.py tests/test_sas94_physical_diagram.py \
  tests/test_sas94_host_identity.py tests/test_sas94_installation_distribution.py \
  tests/test_sas94_remaining_sections.py
```

**Resultado: 81 passed em 21,85 segundos.** Os ensaios adicionais em memória
confirmaram os pontos 1, 4, 5 e 6. Resultados guardados em
`diagnostics/operations/project-checkpoint-20261115/audit-probes.json`.
Hashes de referência de 229 ficheiros de código, testes, coletores, templates
e especificações de dependências foram registados para verificar preservação.

Não foi executada a suite integral, um teste de serviços SAS reais, uma
auditoria completa do pipeline Viya ou uma validação no Word desktop.
Os resultados positivos são cobertura parcial, não certificação de agnosticismo.

## Estado das entregas e próximos trabalhos

- Entregas atuais: Pre-production v80 e Production v51, PDFs com 44 e 43 páginas.
  Não foram regeneradas nesta sessão.
- Corrigir o FQDN de Production na próxima revisão autorizada, incluindo SVG,
  imagem incorporada, títulos, narrativa, Name/Machine Name e TOC.
- Prioridade seguinte: identidade estável por máquina, consolidação sem colisão,
  resolvedor único e controlo final automático com suporte multi-node.
- Depois: integrar diagramas paginados, retirar a afirmação indevida de
  co-localização e robustecer revisões contra reordenação de hosts.
- Completar a matriz de testes e validar os documentos renderizados.
- As lacunas comerciais, participantes, caminhos relativos e valores por
  confirmar dos relatórios permanecem documentadas nas revisões anteriores.

## Preservação desta sessão

Arquivo: `backups/ViyaDocSAS_20261115T195520Z.tar.gz`.

O arquivo inclui código, testes, coletores, templates, especificações de
dependências, documentação, este checkpoint, casos/entregas, diagnósticos,
estado da aplicação e metadados Git do commit de snapshot. Exclui `backups/`
para impedir recursão, ambientes de dependências e caches/bytecode regeneráveis.
`dist/` é conservado por conter pacotes de distribuição do coletor.

A base SQLite é copiada pela API de backup para uma imagem consistente,
incorporada no caminho original dentro do arquivo; WAL/SHM transitórios não
são usados como substituto de um backup consistente. Links de testes são
preservados como links, sem incorporar as ferramentas do sistema para que
apontam. `/tmp`, a instalação de Python, LibreOffice, ferramentas .NET e o
repositório externo `ViyaDocSAS-preservation` estão fora deste snapshot.

Git estava em `main` sem qualquer commit ao iniciar esta auditoria. Será criado
um commit local do estado atual de código/templates/documentação/checkpoint;
casos privados, estado, diagnósticos e o arquivo binário ficam no backup.
Um segundo commit regista o recibo de verificação, hashes e o commit exato do
snapshot em `docs/checkpoints/backup-20261115T195520Z.json`. O recibo é posterior
ao arquivo, evitando uma dependência circular de hashes. Não é feito push.

Para recuperar: verificar o SHA-256 externo, extrair o arquivo para uma pasta
nova e consultar o manifesto interno. Recriar `.venv` a partir dos ficheiros em
`requirements/`. Os caminhos absolutos históricos de evidências podem exigir
restauro em `/mnt/Lab/ViyaDocSAS` ou um remapeamento explícito. O recibo final
regista a verificação do arquivo e o ensaio de recuperação efetuado.

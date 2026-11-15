# SAS 9.4 — fontes, modelo Word e preparação da geração

> Registo histórico da preparação do primeiro caso, anterior ao fluxo reutilizável SAS94. As afirmações abaixo sobre geração ainda não integrada descrevem essa etapa. Para a implementação atual, o contrato completo e a validação BIC, consultar [COLLECTION_WORKFLOW.md](COLLECTION_WORKFLOW.md) e [README.md](README.md). As contagens deste caso não se aplicam ao BIC.

Análise dos oito XML e do Word preenchido recebidos para o primeiro caso. A aplicação continua a gerar apenas Viya 4. Este trabalho documenta o que pode ser aproveitado e o que falta esclarecer; não cria um gerador, um modelo limpo ou um pacote SAS 9.4 vazio.

Regra confirmada pelo utilizador em 2026-10-28: o Word fornece estrutura, apresentação, texto genérico e tabelas, mas nunca valores da instalação de exemplo. A [revisão v4 com responsefiles](README.md) preserva a formatação original e o conteúdo genérico e assinala Por confirmar a amarelo; valores conhecidos ficam sem destaque. As chaves internas dos XML não são nomes de produtos: quando não há associação comprovada, só o produto fica por confirmar, mantendo o caminho conhecido. Os inventários suplementares são apresentados em Excel por ficheiro. As versões anteriores estão preservadas. Estes exercícios não integram geração SAS94 na aplicação.

Atualização com responsefiles: os oito ficheiros já têm conteúdo, totalizando 811 propriedades; 48 valores sensíveis são excluídos dos derivados. Os quatro de configuração têm localhost explícito, coerente com os XML, e permitem preencher caminhos, nomes/opções de componentes, serviços, grupos e portas. Os quatro de instalação não têm identidade local explícita. As 104 comparações de propriedades sobrepostas não encontraram conflitos substantivos. Conservar caminhos Windows literais: estes exemplos têm barras invertidas simples, pelo que aplicar indiscriminadamente escapes Java corromperia sequências como `\r` e `\t`. A proveniência regista ficheiro, hash, linha e chave. Escolhas registadas não demonstram configuração atual nem sucesso da execução.

O detalhe específico da instalação fica em `cases/sas94/instalacao-01/source-mapping.md`, excluído de Git. Os inventários de análise ficam em `diagnostics/operations/sas94-analysis-20261027T181724Z/`. Os originais permanecem em `input/` e `reference/`.

A preparação seguinte produziu um rascunho Word com campos, sem implementar geração. Consulte o [contrato do rascunho](TEMPLATE_CONTRACT.md) para o resultado e os limites dessa etapa.

## O que os ficheiros representam

| Família | Estrutura observada | O que permite concluir |
| --- | --- | --- |
| `DocB_SASLibraries_*.xml` | Resposta `GetMetadataObjects`, oito objetos raiz `SASLibrary` | Bibliotecas definidas em metadados e associações exportadas |
| `DocB_ServerComponents_*.xml` | Mesma resposta; 25 `ServerComponent`, 13 `LogicalServer`, três `ServerContext` | Servidores/contextos configurados, ligações, máquinas e propriedades disponíveis |
| `DocB_SoftwareComponents_*.xml` | 713 objetos raiz de sete tipos, incluindo os tipos de servidor acima | Componentes definidos/deployed/configured/service e configuração associada; não são 713 produtos instalados |
| Quatro `registry_*.xml` | `Registry`, versão de formato `3`, árvore `Key`/`Value` | Registos de produtos/versões e manutenção por ficheiro; sem campo próprio de hostname, mas com indícios nas contas qualificadas e conteúdo |
| `plan 1.xml` | `Metadata`, objetos com `Id` e referências `ObjRef`; cinco definições de `Machine` | Planeamento de papéis/componentes. Não demonstra instalação ou execução efetiva |
| Word preenchido | 63 tabelas no corpo, uma no cabeçalho e uma no rodapé; blocos técnicos para quatro servidores | Estrutura e exemplo de resultado pretendido; os valores preenchidos não são valores predefinidos do gerador |

Os três exports DocB indicam o mesmo repositório. Os quatro nomes de máquina e os quatro hostnames de ligações TCP/IP encontrados nesses exports também aparecem no Word. Não foram encontrados conflitos entre atributos não vazios dos IDs partilhados. Isto sustenta a relação entre o Word e os metadados fornecidos, sem estabelecer validade atual, datas de instalação ou correspondência dos registos de instalação.

O plano define os papéis Metadata Server, Compute, Middle Tier, VaaR e Clients. Os campos de nome físico, versão do sistema operativo, CPU, RAM, disco e rede estão vazios; a plataforma Windows x64 está indicada. Há 75 elementos `Machine`, mas apenas cinco definições: os restantes 70 são referências. O papel Clients não deve criar automaticamente um quinto servidor no relatório.

Os registos não têm um campo próprio de hostname. Os qualificadores de `install_user` podem coincidir com nomes curtos de máquinas dos metadados, mas não comprovam a máquina que produziu cada ficheiro. As comparações históricas com produtos, caminhos ou hotfixes do Word não são fonte admissível para preencher o novo relatório. Na revisão atual, todos os inventários são apresentados por ficheiro e as quatro associações físicas permanecem Por confirmar.

Existe também concordância comercial parcial: `OrderNumber` do plano coincide com `last_order` nos quatro registos e com a única encomenda indicada nos respetivos registos de produtos; o valor aparece no Word. `CustomerName` e `TSSiteNumber` do plano aparecem no Word. `SiteID` é outro campo e não foi encontrado literalmente no texto do exemplo; não o substituir por `TSSiteNumber`.

## Regras de leitura e de atribuição

1. Separar objetos reais em `GetMetadataObjects/Objects` de `Options/Templates`. Contar os modelos da própria consulta duplicaria objetos que não são resultados.
2. Indexar definições de objetos por repositório, tipo e ID, mantendo a origem de cada ocorrência. Resolver associações exportadas sem transformar referências parciais em novos servidores/componentes. Representações repetidas podem fornecer atributos complementares; conflitos devem permanecer visíveis.
3. No plano, distinguir elementos com `Id` de elementos com `ObjRef`. Resolver as referências e preservar a classificação de informação planeada.
4. Nos registos, distinguir produto/versão de entradas de manutenção. `displayname` aparece em ambas as categorias; contar todas as ocorrências como produtos está errado.
5. Preservar códigos de estado dos registos enquanto a sua semântica não estiver estabelecida. Há valores `-1000` e um registo sem `status`; não os converter automaticamente em sucesso/falha ou instalação válida.
6. As propriedades de texto em `Notes/TextStore/@StoredText` incluem pares chave/valor e escapes. Extrair apenas chaves compreendidas, conservando a referência à nota; não tratar todo o conteúdo como texto descritivo do relatório.
7. Guardar a classe de evidência: planeamento, metadados configurados, registo de instalação ou resposta explícita do técnico. O Word pertence apenas ao contrato de apresentação; nem os seus valores nem associações derivadas por comparação com ele são dados para uma nova instalação.

Todos os XML fornecidos são analisáveis sem DTD ou namespaces. O futuro leitor deve manter resolução de entidades e acesso de rede desativados e limitar tamanho/profundidade/quantidade de elementos. Esta propriedade dos exemplos não deve tornar o parser dependente de ficheiros sempre bem formados.

Os exports DocB têm BOM UTF-8 e pequenas diferenças de capitalização no envelope (`ReposId`/`Reposid`, `NS`/`ns`). O valor textual `SAS` no campo NS do protocolo não é um namespace XML. Algumas notas contêm XML interno; uma segunda análise precisa dos mesmos limites e política de entidades.

## Localizadores de origem

Para os registos, `M` representa `/Registry/Key[@name='Machine']`, `C` representa `M/Key[@name='COMMON']` e `P` representa `M/Key[@name='INSTALL']/Key/Key/Key`, isto é, plataforma/produto/versão. Estes são localizadores da análise, não uma nova API da aplicação.

| Dado | Localizador |
| --- | --- |
| Produto, versão e diretório registado | `P/@name`, `P/Value[@name='displayname']/@data`, `P/Value[@name='location']/@data`; códigos de plataforma/produto nos dois ancestrais `Key` |
| SASHome, instalador e última encomenda | `C/Value[@name='sashome' or @name='install_user' or @name='last_order']/@data` |
| Diretório de configuração | `M/Key[@name='CONFIG']/Key[@name='Configuration001']/Value[@name='location']/@data` |
| Encomenda/estado/data/log do produto | `P/Value[@name='order' or @name='status' or @name='timestamp' or @name='logfile']/@data` |
| Manutenção/hotfix | `P/Key[@name='maintenance']/Key/Value[@name='id' or @name='displayname']/@data` |
| Versão, maintenance e shipment do plano | `/Metadata/Group/Properties/Property[@Name='SasVersion' or @Name='MaintLevel' or @Name='ShipEvent']/@DefaultValue` |
| Cliente/encomenda/sites planeados | Mesmo conjunto de propriedades, selecionando separadamente `CustomerName`, `OrderNumber`, `TSSiteNumber` e `SiteID` |
| Máquinas/papéis planeados | `/Metadata/Group/Members/Machine[@Id]`, com propriedades em `Properties/Property` |
| Servidor e máquina nos metadados | `/GetMetadataObjects/Objects/ServerComponent`, seguindo `AssociatedMachine/Machine/@Id` para a definição e respetivo `@Name` |
| Contexto e servidor lógico | `ServerContext/UsingComponents/LogicalServer/@Id`, seguido de `LogicalServer/UsingComponents/ServerComponent/@Id` |
| Porta/host configurado | `ServerComponent/SourceConnections/TCPIPConnection/@HostName` e `@Port`, resolvendo associações; para SASClientConnection, `@RemoteAddress` e `@Port` |
| Biblioteca e localização | `Objects/SASLibrary/@Name`, `@Libref`, `@Engine`; `UsingPackages/Directory/@DirectoryName` e `@IsRelative` |
| Biblioteca LASR | `UsingPackages/DatabaseSchema/@Name` e `LibraryConnection/SASClientConnection`, quando exportados |
| Propriedades e notas | `Properties/Property/@PropertyName`, `@DefaultValue`, `CustomizedProperties/Property`, `Notes/TextStore/@StoredText` |

A união dos três exports DocB tem 2 595 IDs distintos, incluindo 641 apenas referenciados. Das 69 ligações TCP/IP distintas, 43 só têm ID; não podem ser apresentadas com hostname/porta inventados. Vinte e quatro dos 25 `ServerComponent` têm associação a uma máquina. As oito bibliotecas incluem cinco BASE e três SASIOLA, e a exportação contém apenas uma `PhysicalTable` explícita: não representa um inventário completo das tabelas de dados.

## Cobertura dos campos do Word

“Automatizável” abaixo significa que existe uma fonte estruturada para o dado indicado; não significa que a geração já esteja implementada ou que os restantes campos da secção estejam completos.

| Área do relatório | Fonte utilizável | Tratamento necessário |
| --- | --- | --- |
| Identificação de servidores e contextos SAS | DocB: máquinas, servidores, contextos e associações | Automatizar os valores configurados; conservar distinção entre máquina física, servidor lógico e contexto |
| Inventário de produtos por servidor | Registos de produtos/versões | Automatizar por ficheiro; atribuir a servidor apenas após confirmar a associação da fonte |
| Manutenção e hotfixes | Registos de manutenção associados a cada produto/versão | Manter código, nome e sequência; distinguir maintenance release de hotfix. O estado pertence ao registo do produto, não às entradas individuais de manutenção |
| Versão global SAS | Plano e registos da Base SAS | O plano e três registos corroboram M9; não generalizar a todas as máquinas sem evidência |
| Distribuição planeada | Plano, relações entre máquinas/papéis/componentes | Mostrar como planeada até existir evidência de instalação/configuração correspondente |
| Bibliotecas SAS | `Objects/SASLibrary` e associações | Automatizar nome/libref/engine e locais/contextos apenas quando exportados; não inventar tabelas ou provar acesso aos dados |
| Portas e endpoints | Ligações TCP/IP e propriedades dos metadados | Valores configurados, não teste de conectividade nem lista exaustiva de portas abertas |
| Aplicações e URLs web | Componentes configurados, ligações e propriedades/notes | Manter o contexto do componente; não inferir disponibilidade HTTP |
| Diretórios e comandos | Registos de SASHome/configuração/produto e propriedades explicitamente exportadas | Cobertura parcial. Distinguir diretório de instalação, configuração, biblioteca, logs e caminho previsto no plano |
| Contas de serviço | Propriedades de configuração/notes com valores não vazios | Algumas identidades são extraíveis; propriedade vazia não justifica uma conta predefinida |
| Grupos, permissões e serviços do sistema operativo | Evidência adicional do sistema/técnico | Definições SAS não comprovam existência, permissões, modo de arranque ou estado de serviços Windows |
| Arquitetura física, CPU, RAM, disco, rede e sistema operativo exato | Inventário do sistema ou confirmação do técnico | Campos físicos vazios no plano; rótulo de plataforma x64 não comprova Windows Server 2022 |
| Repositórios e logs | Associações/propriedades específicas, quando presentes | Não transformar caminhos convencionais em caminhos observados; identificar informação em falta |
| Configuração customizada, balanceamento, backup e validação operacional | Configuração efetiva, resultados de testes e técnico | Produtos presentes não comprovam configuração, operação bem-sucedida ou desenho aprovado |
| Cliente | `CustomerName` do plano, corroborado pelo exemplo | Conservar a origem planeada e confirmar a identidade de entrega; não derivar do hostname |
| Intervenção, pessoas, distribuição, revisão e aceitação | Técnico/documentação da intervenção | Não inferir das datas dos registos/exportação nem herdar atividades realizadas no exemplo |
| Encomenda e sites | Encomenda do plano/registos; campos de site específicos do plano | Preservar entidades separadas; a concordância de encomenda não estabelece todas as relações de site/licença |
| Software licenciado e validade da licença | Evidência de licença apropriada | Duas tabelas de licença/site no Word; inventário instalado não prova direitos de utilização ou validade |

Em particular, `IsLicensed='0'` aparece nos 41 objetos raiz do export de servidores e não deve ser convertido numa conclusão de que a instalação está sem licença. Um objeto `searchStatusProperties` contém timestamps/contadores a zero e não constitui evidência de execução.

As datas `MetadataUpdated` pertencem aos objetos de metadados. A data no nome do XML é um indício de exportação. A data de cópia do ficheiro, os metadados do DOCX e as datas da intervenção são conceitos diferentes.

## Versões e manutenção: ambiguidades concretas

Os quatro registos contêm, respetivamente, 173, 181, 45 e 181 combinações produto/versão; há 17, 20, nove e 18 entradas explicitamente denominadas Hotfix. Estes números descrevem os ficheiros recebidos, sem certificar que todos os registos representam instalações bem-sucedidas ou produtos independentes.

O Word afirma SAS 9.4 TS1M9 e revisão `940_25w38`. O plano indica `MaintLevel=9.4_M9`; os registos Metadata, compute e vaar contêm manutenção da Base SAS identificada como `9.4_M9`, além dos hotfixes `P7F001` a `P7F004`.

Os índices internos não são números de maintenance release: `maintlevel='2'` aponta para uma entrada identificada como M9, e `lastmaint='6'` aponta para a manutenção mais recente, um hotfix. Não interpretar esses índices como M2/M6. As entradas individuais de manutenção não têm timestamp: a data do produto não pode passar a data de instalação de todos os hotfixes.

O plano fornece `ShipEvent=25w38`; isto apoia o código de distribuição, mas o texto completo `TS1M9, Rev. 940_25w38` não ocorre literalmente no plano/registos. A versão exata Windows Server 2022 não consta dessas fontes. O plano confirma a plataforma Windows x64, com OS Version em branco.

Há correspondência direta para os componentes: `registry_vaar.xml` contém `wx6/bisrvmid/7.53` e `wx6/bidbldmid/7.53`, correspondentes a Visual Analytics Services e Visual Data Builder; `registry_mid.xml` contém `wx6/svrbakupevm/9.47`, a ferramenta de backup/recovery. O plano tem os mesmos identificadores/versões. São evidências de versão por fonte; a associação ao servidor físico e a configuração/validação do serviço permanecem questões distintas.

## Preparação do modelo Word

O documento recebido não tem content controls (`w:sdt`) para preencher. Tem 11 secções principais e 540 parágrafos diretamente no corpo. Duas secções principais usam o estilo default com `outlineLvl=0`, não um estilo Heading. A estrutura exige um mapa explícito de campos, tabelas e blocos, sem depender apenas dos nomes dos estilos.

Os quatro blocos de servidor ocupam as tabelas do corpo T11–T54, com 10, sete, 14 e 13 tabelas. Não são quatro cópias idênticas: há listas de configuração com várias tabelas e títulos sem tabela. A repetição deve respeitar o tipo de conteúdo e a aplicabilidade por servidor/contexto, permitindo mais ou menos servidores que o exemplo.

Não há tabelas aninhadas nem caixas de texto. Existem cinco ficheiros de media, incluindo um diagrama EMF de arquitetura física, um índice TOC com 78 PAGEREF e 143 bookmarks únicos/equilibrados. O índice tem texto em cache; limpar apenas os campos/secções mapeados, sem atualizar ou limpar esse cache, deixaria referências antigas no documento.

Preservar o original byte a byte em `reference/`. Preparar posteriormente uma cópia controlada em `report-templates/sas94/` com um contrato de preenchimento que distinga:

- Texto estável, títulos, estilos, numeração, cabeçalhos/rodapés e estrutura aprovada.
- Valores variáveis em texto corrido, títulos com nomes de servidor, células, notas, hiperlinks, propriedades e imagens.
- Blocos repetíveis por servidor e linhas repetíveis por produto, hotfix, porta, biblioteca ou identidade.
- Texto do exemplo que afirma configuração/validação realizada e que precisa de evidência própria antes de aparecer num relatório novo.

Não basta substituir nomes em parágrafos ou apenas a primeira linha de cada tabela. A limpeza deve percorrer todas as partes OOXML relevantes e rever as imagens; screenshots da instalação de exemplo não podem tornar-se evidência de outra instalação. As lacunas devem manter-se identificadas, seguindo a política de proveniência e formatação que for aprovada para SAS 9.4.

As tabelas de contas SAS94 são conteúdo específico da instalação. A regra Viya que preserva determinadas tabelas de contas do seu template não deve ser herdada automaticamente. Frases sobre produção, testes, transferência de conhecimento e a política de backup também precisam de confirmação; não são texto fixo por já estarem no exemplo.

## Consequências para a aplicação

A organização atual comporta o novo perfil sem duplicar Word, Excel ou embedding. Ainda existem pressupostos Viya explícitos nas interfaces e workflows, preservados intencionalmente na migração. A futura implementação precisa de alterações concretas, não apenas de mais uma pasta.

| Componente atual | Alteração necessária ao introduzir SAS 9.4 |
| --- | --- |
| `app/platforms/` | Acrescentar o perfil SAS 9.4 com leitores dos três formatos reais, resolução, campos, template/report e validação próprios |
| `app/config.py` | Resolver o template por plataforma; preservar o comportamento atual de `REPORT_TEMPLATE` para Viya e tornar a configuração SAS94 explícita |
| `app/db.py` | Persistir a identidade da plataforma da instalação; migração idempotente que classifique registos existentes como Viya 4, sem alterar versões/respostas |
| `app/jobs.py` | Escolher a recolha/renderização pela plataforma; o fluxo atual espera um único `input/archive.tgz` |
| `app/workflows.py`, `app/cli.py` | Introduzir o fluxo SAS94 com conjunto de XML e associação de fontes, mantendo comandos/argumentos existentes de Viya compatíveis |
| `app/web/routes.py` e apresentação | Formulários, uploads, resumo e campos adequados à plataforma; o resumo atual pressupõe namespace, Kubernetes, nós e pods |
| `app/documents/xlsx.py`, `app/questionnaire.py` | Reutilizar serialização e merge; acrescentar suporte comprovadamente necessário para linhas/campos por servidor. O Excel atual tem tabelas especiais fixas e IDs de campo sem contexto de servidor |
| Importação de questionários | Identificar plataforma, instalação e formato; rejeitar mistura de questionários incompatíveis, mesmo quando alguns IDs de campo coincidam |
| Docker | Incluir apenas o template SAS94 efetivamente suportado e os recursos runtime desse perfil; casos privados continuam fora da imagem |

O atributo atual `summary.platform` representa a infraestrutura Viya, por exemplo OpenShift. Não deve ser reutilizado silenciosamente como identidade `sas94`/`viya4`. A escolha da plataforma pertence à instalação e deve permanecer estável durante regenerações.

Um facto por servidor precisa de valor, estado, servidor/contexto e referência à fonte — ficheiro/hash e objeto/atributo ou entrada do registo. Não juntar tudo num dicionário global em que o último servidor substitui os anteriores. Respostas do técnico e versões anteriores devem conservar o mesmo contexto.

## Ordem recomendada de implementação

1. Confirmar a associação dos quatro registos a servidores e fechar o contrato do template limpo. Identificar explicitamente os dados que continuarão como perguntas ao técnico.
2. Implementar e testar a extração/resolução SAS94 com exemplos sintéticos dos formatos observados: referências repetidas/parciais, contextos diferentes, estados desconhecidos, entradas sem campos e fontes contraditórias. O caso privado dá cobertura adicional, não substitui fixtures portáteis.
3. Implementar a geração local com Word/Excel/proveniência, validando repetição dos blocos, remoção dos valores do exemplo e preservação da estrutura aprovada.
4. Integrar seleção da plataforma, migração da base de dados, uploads e interface. Manter o contrato `app.main:app`, a persistência `/data` em Docker e os fluxos Viya existentes.
5. Reexecutar a validação Viya antes/depois, incluindo comparação dos componentes DOCX, e validar ambos os perfis no contentor. Para SAS94, acrescentar revisão visual no Word e aceitação do conteúdo; um XML estruturalmente válido não comprova paginação.

Não foram escolhidos valores de cliente, licenças, contas, caminhos ou resultados de testes por convenção. O próximo passo técnico concreto é resolver as associações de fontes e preparar o contrato do modelo, usando este mapa.

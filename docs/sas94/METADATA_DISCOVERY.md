# Descoberta de componentes a partir do Metadata

O coletor Shell mantém o inventário Metadata e acrescenta uma projeção de componentes, sem modificar o repositório Metadata nem executar uma segunda consulta para construir o grafo. A projeção usa os CSV produzidos pelo programa SAS existente. Não usa um documento Word como fonte e não exige Python no servidor.

## Dados preservados e projeção

- `sas.metadata`: todos os objetos, atributos e associações permitidos efetivamente devolvidos pela consulta, incluindo máquinas e objetos remotos.
- `sas.endpoints`: todas as ligações TCP/IP e SAS reconhecidas, incluindo os destinos remotos. As relações identificam os contextos; partilhar uma máquina não estabelece essa relação.
- `sas.components`: uma linha por objeto `ServerContext`, `LogicalServer`, `ServerComponent` ou `SoftwareComponent` visível. Os IDs têm a forma `metadata:<URI>`. Componentes de filesystem usam outro namespace: não são fundidos por semelhança de nomes.

Máquinas, bibliotecas, diretórios, schemas, catálogos, propriedades e identidades continuam no inventário Metadata. A projeção de componentes não constitui uma nova consulta nem uma exportação integral do repositório. A visibilidade depende da conta usada e dos limites declarados pelo programa SAS.

## Contrato do parser

O mesmo parser AWK suporta `mode=components` além dos modos anteriores. O chamador fornece os cinco CSV da mesma execução Metadata e os nomes observados diretamente no Linux:

```sh
S94_LOCAL_HOST="$observed_hostname" S94_LOCAL_FQDN="$observed_fqdn" \
  awk -v mode=components -v salvage=1 \
    -f sas94_json.awk -f parse_sas94_results.awk \
    metadata-context.csv metadata-objects.csv metadata-attributes.csv \
    metadata-associations.csv metadata-status.csv
```

O script principal invoca o parser automaticamente. Um nome não observado deve ser uma cadeia vazia. `S94_HOST`, usado na identificação do pacote, não estabelece a localização física de um componente; pode conter um valor introduzido pelo operador.

| Campo do componente | Significado |
|---|---|
| `id`, `uri`, `query_type` | Identidade e tipo do objeto Metadata, sem hash inventado. |
| `name`, `public_type`, `type` | Nome registado e classificação conservadora. `PublicType` reconhecido identifica a função; um nome livre não basta. Tipos não reconhecidos permanecem candidatos. |
| `host`, `associated_machines`, `locality` | Associações explícitas `AssociatedMachine` e atributos `Machine.DNSName`/`HostName`, com fontes. |
| `query_session_host` | Máquina que executou a consulta SAS; não substitui o host do componente. |
| `paths.metadata_references` | Caminhos registados em propriedades autorizadas ou diretórios associados, com origem e relação. |
| `paths.root`, `paths.scan_root`, `paths.level` | Sempre `null` nesta projeção. Metadata não autoriza uma pesquisa local de ficheiros. |
| `scan_root_eligible` | Sempre `false`, mesmo quando o componente foi associado à máquina local. |
| `endpoints`, `relations`, `contexts` | Ligações e relações Metadata explícitas, incluindo a sequência de associações usada. |
| `files`, `logs`, `processes`, `services` | Vazios nesta projeção. Um registo Metadata não prova que um processo existe nem que a configuração local foi lida. |
| `sources`, `field_sources` | CSV, linha física, atributo e instante de recolha. |
| `identification_status` | `identified`, `candidate` ou `unknown`, sem adivinhar funções a partir de nomes livres. |
| `collection_status`, `query_completed` | Completude do inventário visível e da projeção, não o estado operacional do servidor. |
| `collection_scope`, `physical_configuration_collected` | `metadata_visible_inventory` e `false`: recolha Metadata, sem inspeção remota de configuração. |
| `limitations` | Falhas, ambiguidades, limites e restrições de visibilidade. |

## Local, remoto e não determinado

A localidade de cada máquina associada usa igualdade exata entre um `DNSName` ou `HostName` registado e o hostname/FQDN observado pelo coletor. Não remove domínios, não expande nomes curtos, não consulta DNS para inventar equivalências e não usa `Machine.Name`. Também não usa o hostname da sessão SAS nem o destino de um endpoint como prova: esse destino pode ser um VIP ou proxy.

- `local`: uma associação explícita contém um nome exatamente observado nesta máquina.
- `remote`: os nomes registados não correspondem exatamente aos nomes locais observados. Isto não prova conectividade nem que um alias aponta para outra máquina física; apenas impede tratá-lo como local sem evidência.
- `undetermined`: faltam nomes observados/atributos ou o componente está associado a várias máquinas. As máquinas individuais mantêm as suas próprias classificações.
- `conflict`: o mesmo atributo relevante tem valores incompatíveis; o coletor não escolhe um arbitrariamente.

Um contexto distribuído pode apontar legitimamente para várias máquinas. Por isso, múltiplas associações não são, por si só, um erro de configuração.

## Relações e limites

Os endpoints de um componente seguem relações descendentes `UsingComponents`/`UsedByComponents` e ligações explícitas `SourceConnections`. O parser não sobe ao contexto para atribuir a um servidor os endpoints dos seus irmãos, nem atravessa `AssociatedMachine` para estabelecer pertença.

Mantém-se o limite do programa SAS de 5 000 objetos e 30 000 relações. A projeção limita cada percurso a quatro relações, 256 objetos e 200 endpoints/relações diretas por componente. Se atingir um limite, conserva os factos disponíveis e marca a projeção parcial. Os percursos são provas de relação; não pretendem enumerar todas as rotas possíveis num grafo com ciclos.

Se a autenticação ou consulta Metadata falhar, o coletor continua com a descoberta local disponível. Resultados Metadata parciais não são promovidos a recolhas completas. Um código de retorno zero do SAS não substitui a validação dos CSV, do contexto, do resumo de consulta e do estado da execução.

## Validação

`tests/test_sas94_component_metadata.py` usa CSV sintéticos e executa os parsers AWK reais, incluindo as implementações POSIX disponíveis. Cobre nomes de contexto arbitrários, componentes locais/remotos, ausência de inferência por nome curto, máquinas partilhadas, relações explícitas, caminhos remotos sem autorização de scan, conflitos e falhas da consulta.

Estes testes não demonstram conectividade ou funcionamento em produção SAS. A enumeração efetiva, as permissões Metadata e as variantes de tipos/associações disponíveis precisam de confirmação num servidor SAS 9.4 real.

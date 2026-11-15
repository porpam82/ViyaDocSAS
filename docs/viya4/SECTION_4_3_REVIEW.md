# Revisão da secção 4.3 — LTS 2026.03

Verificado em 18 de setembro de 2026 contra a documentação oficial aplicável à instalação recolhida. A secção contém os passos principais de renovação, mas não é um procedimento completo para todos os métodos e cenários. Os comandos do template foram revistos e preservados; esta alteração acrescenta a nota solicitada e corrige os destinos da documentação.

O ficheiro de cadence indica `Long-Term Support 2026.03 RELEASE 20260915.1789465952004`. O catálogo oficial associa LTS 2026.03 a `v_074`, tanto em `sasadmincdc` como em `itopscdc`. O `v_068` corresponde a LTS 2025.09. Não se calcula este identificador por aritmética nem se usa automaticamente a release mais recente.

| Elemento de 4.3 | Resultado da comparação | Observação |
| --- | --- | --- |
| Download da licença em My SAS e seleção do ficheiro JWT | Conforme | A sequência está presente na página oficial de renovação. |
| Bloco `secretGenerator` com `sas-license`, `type: sas.com/license`, `behavior: merge` e `SAS_LICENSE` | Conforme | A documentação também indica que deve existir apenas um bloco `secretGenerator` e que não se altera conteúdo alheio à licença. |
| `kustomize build` e sequência de aplicação por seletores | Conforme com o guia de deployment | Os seis comandos iniciais constam da sequência oficial. A página de renovação remete para esse guia. |
| Último comando, com `--prune-allowlist=autoscaling/v2/HorizontalPodAutoscaler` | Condicional | A SAS apresenta este comando para atualizações sem Contour. Com Contour, acrescenta também `--prune-allowlist=projectcontour.io/v1/HTTPProxy`. A condição não está explicitada no template. Não foi presumido qual dos casos se aplica só com base na plataforma OpenShift. |
| Exemplo `sas-orchestration deploy` | Abreviado | Termina em `...`; faltam no exemplo os argumentos de namespace, deployment data, licença, user content e cadence. Inclui montagens do plugin Google/GKE, que pertencem a esse cenário. Não constitui um comando completo para a instalação OpenShift deste relatório. |
| Criação e aplicação do `SASDeployment` | Conforme como exemplo | O exemplo com `lts`, `2021.1` e caminhos ilustrativos continua presente no próprio guia selecionado pela coleção de 2026.03. Esses valores não demonstram a versão instalada. A licença nova e os valores da instalação devem ser usados quando se executar o procedimento. |
| Evitar atualização de software durante a renovação | Conforme, exige atenção aos valores | A página oficial refere `updatePolicy: never` ou cadence correspondente à instalação atual. O guia explica que `--cadence-release ""` seleciona a release mais recente dessa versão; uma renovação pode desencadear atualizações se forem usados valores inadequados. |
| Âmbito completo da página oficial | Resumo parcial | A página também inclui o método `viya4-deployment` e a renovação do segredo do Copilot quando ativado. Estes temas não estão descritos no template. |

A nota imediatamente abaixo de **4.3 License Renewal** é:

> For more information and detailed instructions, consult the SAS documentation for LTS 2026.03.

O texto da documentação é clicável e aponta para a página de renovação da release identificada. Em outros relatórios, o texto e os destinos seguem a release estabelecida pelas fontes. Na ausência de uma correspondência confirmada, o relatório apresenta o portal e uma indicação de que é necessário selecionar a release; não mantém um link fixo para uma versão diferente.

## Fontes oficiais consultadas

- [How to Apply a New License — LTS 2026.03](https://go.documentation.sas.com/doc/en/sasadmincdc/v_074/callicense/n14rkqa3cycmd0n1ub50k47x7lbb.htm)
- [Deployment — LTS 2026.03](https://go.documentation.sas.com/doc/en/sasadmincdc/v_074/dplyml0phy0dkr/p127f6y30iimr6n17x2xe9vlt54q.htm)
- [Create the SASDeployment Custom Resource — LTS 2026.03](https://go.documentation.sas.com/doc/en/sasadmincdc/v_074/dplyml0phy0dkr/p0nid9gu3x2cvln1pzpcxa68tpom.htm)
- [Manage Updates — LTS 2026.03](https://go.documentation.sas.com/doc/en/sasadmincdc/v_074/dplyml0phy0dkr/p13z9dnyxyi28yn131dnppnwpics.htm)
- [Catálogo de releases de Administration](https://go.documentation.sas.com/api/collections/sasadmincdc/versions?locale=en)
- [Conteúdo da coleção Administration v_074](https://go.documentation.sas.com/api/collections/sasadmincdc/v_074/docsets?locale=en)
- [Catálogo de releases de Operations](https://go.documentation.sas.com/api/collections/itopscdc/versions?locale=en)

Os identificadores de uma coleção e de um manual individual são distintos. A coleção `sasadmincdc/v_074` seleciona `callicense/v_006` e `dplyml0phy0dkr/v_072`. Consultaram-se os manuais escolhidos por essa coleção, e não um manual com o mesmo número da coleção. O manual Licensing é partilhado por várias releases; os seus links internos foram resolvidos na coleção de 2026.03.

Esta é uma comparação documental. Nenhum comando foi executado no cluster. A confirmação de funcionamento do anexo HTML no Word Windows foi fornecida pelo utilizador para a v20 e é preservada nesta alteração.

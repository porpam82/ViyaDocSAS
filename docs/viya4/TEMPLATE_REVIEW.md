# Pontos do modelo a rever com o responsável

O DOCX original foi preservado. O modelo ativo é agora o v2 fornecido pelo utilizador, incluindo os cabeçalhos brancos e as alterações à secção 4. Esta lista regista a auditoria e o estado das correções; não constitui aprovação dos procedimentos operacionais. O texto e os comandos do modelo não são classificados como conteúdo de IA. Os parâmetros de exemplos escolhidos pelo leitor não originam avisos de informação em falta.

| Secção | Constatação | Próxima revisão |
| --- | --- | --- |
| Perform an Ad Hoc Backup | O v2 corrigiu o exemplo para `--from=cronjob/sas-scheduled-backup-all-sources <backup-job-name>`. | Preservar o comando e o parâmetro escolhido pelo leitor; o aviso antigo sobre sas-start-all foi removido. |
| Get the status / Restart a Pod | Alguns exemplos conservam travessões tipográficos. O v2 mais recente corrigiu `--prune` em License Renewal. | Manter o diagnóstico dos exemplos no audit; a correção geral desses comandos não faz parte desta revisão. |
| Get the status / Restart a Pod / View the logs | O v2 removeu o argumento `all` e o namespace repetido. | Preservar os comandos corrigidos. |
| License Renewal | O v2 mais recente inclui `kustomize build`, a sequência de aplicação e HPA prune. | A sequência consta do guia LTS 2026.03; explicitar o cenário sem Contour numa futura revisão dos comandos. Ver [revisão de 4.3](SECTION_4_3_REVIEW.md). |
| Start a Pod | `scale deployments/... --replicas=1` pressupõe um Deployment e uma réplica. | Considerar o controlador e a contagem pretendida, operator e HPA. |
| License Renewal / Internal Accounts | O exemplo antigo de cadence em License Renewal também consta do manual oficial selecionado. Internal Accounts permanece fora deste pedido. | Distinguir os parâmetros ilustrativos dos valores da instalação e preservar as secções 3.4/3.4.1. |
| License Renewal / Additional Resources | Os links usam agora a release instalada, obtida do catálogo oficial, e o idioma inglês. Há uma nota clicável logo abaixo de 4.3. | Manter o catálogo verificado; não presumir a edição mais recente quando a release está ausente. |

Os campos do modelo são preservados e recebem os valores recolhidos ou fornecidos. Valores de exemplo são substituídos apenas nos campos específicos da instalação; as secções de contas 3.4 e 3.4.1 permanecem intactas. Dados e referências ficam normais; apenas conteúdo criado e notas geradas de validação recebem a marcação amarela de IA. Exemplos operacionais estáticos não são tratados como prova da configuração instalada. As regras atuais estão em [REPORT_RULES.md](REPORT_RULES.md).

O campo de índice do Word está configurado para atualizar ao abrir. Sem um processador Word instalado no servidor, a paginação do índice só fica recalculada quando o Word atualiza os campos; o modelo, estilos, secções, imagens, cabeçalhos e rodapés são preservados.

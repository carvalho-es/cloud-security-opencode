---
name: kql
description: Escreve, explica e revisa Kusto Query Language para Microsoft Sentinel e Log Analytics com limites e testes.
---
# KQL de investigação

Confirme o produto. Não transfira tabelas de Log Analytics para Advanced Hunting, Resource Graph ou Kibana sem conferir dialeto, campos e relógio. Leia apenas o exemplo em consultas/kql/ que se aplica.

| Arquivo | Interpretação e validação |
| --- | --- |
| entradas-entra.kql | Falhas por origem e identidades em blocos de 10 min. ResultType não zero pode incluir interrupção de MFA. Reveja códigos, VPN e NAT. "Ambos" não implica ordem temporal. |
| rbac-azure.kql | Alteração de atribuição Azure RBAC bem-sucedida. Confira papel, alvo e escopo na fonte. Caller é o executor. |
| trilha-aws.kql | Alterações na auditoria. Requer AWSCloudTrail e confirmação no destino. Remova duplicatas por conta e AwsEventId. |
| frescor-azure.kql | Esperadas à esquerda preserva assinaturas silenciosas. Substitua os aliases localmente. Último evento não mede sozinho latência de ingestão. |
| laboratorio.kql | Dados inline para testar o filtro de entradas sem conector. A origem B deve ficar fora. |

1. Valide tabela, tipos e conectores pelos metadados autorizados. Para descobrir estados reais, use por exemplo `AzureActivity | where TimeGenerated >= ago(1h) | summarize Eventos=count() by ActivityStatusValue | take 20`.
2. Use janela UTC semiaberta e limite também pelo escopo autorizado. Filtre cedo, reduza colunas antes de junções e verifique a cardinalidade das chaves. Ajuste o seletor de tempo da interface. `take` limita retorno, não garante baixo custo.
3. Entregue KQL, dependências, resultado esperado e contraexemplo. Explique valores nulos, duplicatas, perda nas bordas de bin, atrasos e campos pessoais a retirar. Para regra agendada, declare sobreposição e deduplicação entre janelas. Marque como não executada até haver evidência do workspace.

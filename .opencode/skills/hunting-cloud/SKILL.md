---
name: hunting-cloud
description: Estrutura hunting defensivo por hipótese, linha de base, evidências contrárias e critérios de escalonamento.
---
# Investigação orientada por hipótese

Use modelos/hunting.md. Escreva um comportamento verificável em ativos próprios, período e cenário legítimo concorrente. Determine se a pergunta é observável antes de interpretar resultados.

| Hipótese | Sinal inicial | Corroboração independente | Explicação alternativa |
| --- | --- | --- | --- |
| Perda de auditoria AWS | Alteração de trail ou seletores | Entrega e destino antes e depois | Migração com cobertura paralela |
| Privilégio Azure além da janela | AzureActivity e ativações PIM | Escopo e duração vigentes | Plantão aprovado |
| Acesso novo em projeto GCP | Mudança de política em Admin Activity | Diferença de membros e uso posterior nos logs disponíveis | Reconciliação por IaC |
| Mudança de acesso na OCI | Evento de IAM no Audit | Política efetiva e alcance pelos compartments | Alteração versionada pela equipe de identidade |
| Carga OpenShift fora do padrão | Admissão com SCC diferente | Digest, revisão do controlador e auditoria | Atualização de operador aprovada |

Compare com períodos de atividade equivalentes por equipe, papel, região e tipo de carga. Registre o denominador, lacunas e mudanças de instrumentação. Use kql quando compatível. Correlacione sucesso, mudança persistente e uso posterior como eventos distintos. Dados de sessão não identificam sozinhos a pessoa responsável.

Classifique como sustentada, enfraquecida ou inconclusiva. Um indício de impacto em andamento justifica escalonamento imediato. Se repetível, especifique regra candidata com exceções delimitadas e data de revisão. Se invisível, abra requisito de telemetria com teste de aceitação.

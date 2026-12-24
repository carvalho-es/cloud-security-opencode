---
name: gestao-riscos
description: Organiza fila de riscos, exceções com validade, indicadores de cobertura, vencimentos e decisões executivas.
---
# Reunião de risco

Fixe data UTC de corte, unidade de contagem e população aplicável. Diferencie achado técnico, risco de negócio e tarefa. Consolide achados da mesma causa e preserve vínculos. Nunca invente SLA.

- Descreva cenário, serviço e impacto. Priorize dano em curso e riscos com privilégio amplo, exposição comprovada ou recuperação difícil. Declare o que reduziria a prioridade.
- Para aceitar temporariamente um risco exija dono, autoridade, decisão registrada, justificativa, medida compensatória testada, validade e gatilho de reavaliação. Use modelos/excecao.md. Exceção expirada volta à decisão. Não renove automaticamente.
- Para o painel use exemplos/painel.json e docs/painel.md. O analista pode calcular os valores com scripts/painel.py fora do modelo. Valide a coorte antes de comparar períodos.
- Separe cobertura de avaliação, fração de desvios, achados vencidos e exceções vigentes ou expiradas. Informe amostras pequenas e base ausente. Exceção vigente mantém o desvio visível.

Entregue até três decisões com opções, risco residual, recomendação, aprovador, data e métrica de resultado. Se só houver inventário parcial, explicite a população ausente.

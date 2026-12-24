---
name: postura-cloud
description: Avalia postura de segurança multicloud, exposição efetiva, desvio de configuração e prioridades de correção.
---
# Revisão de postura

Estabeleça data de corte, inventário esperado por plataforma, serviço crítico, classificação do dado e regra aplicável. Separe produção de teste e serviço gerenciado de infraestrutura própria. Escolha amostra por criticidade e documente limites de extrapolação.

| Eixo | Prova mínima | Erro comum |
| --- | --- | --- |
| Identidade | Permissão efetiva, condições, revisão e último uso coberto | Tratar nome de papel como prova |
| Exposição | Entrada, rota, política, autenticação e alvo efetivo | Confundir IP público com dado público |
| Dados | Obrigatoriedade de proteção, criptografia, chave, acesso, retenção | Considerar apenas a opção de criptografia |
| Detecção | Evento conhecido recebido e consultável no período | Aceitar conector cadastrado como cobertura |
| Resiliência | Restauração testada, integridade e tempo observado | Usar sucesso do backup como prova de recuperação |
| Cargas | Imagem em uso, procedência e correção do fornecedor | Contar cópias inativas como serviços afetados |

Use controles-cloud para definir o critério. Para cada par recurso/controle atribua atendido, desvio, desconhecido ou não aplicável justificado. Registre exceção em coluna separada, preservando o desvio. Consolide alertas repetidos por causa, sem perder o conjunto de ativos.

Priorize dano observado, alcance, sensibilidade, privilégio e compensações validadas. Para o maior risco, descreva correção na origem, piloto, impacto, reversão e reteste independente. Use modelos/achado.md. Para percentuais informe numerador e denominador.

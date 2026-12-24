---
name: resposta-incidentes
description: Orienta triagem, preservação, contenção proposta e recuperação de incidentes de segurança cloud.
---
# Coordenação de incidente

Abra modelos/incidente.md. Registre impacto confirmado ou potencial, serviço, urgência, primeiro e último sinais em UTC e fonte. Escale de imediato ao plantão dano ativo, comprometimento privilegiado plausível ou interrupção crítica de auditoria. Use a classificação local quando disponível.

1. **Preservar.** Identifique evidências perecíveis, prazo de retenção e lacunas. Oriente o custodiante a preservar originais em repositório autorizado com integridade, horário, origem e histórico de acesso. Referencie apenas aliases. Evite copiar conteúdo sensível.
2. **Delimitar.** Correlacione sujeito, sessão, ações, recursos e contas. Marque explicitamente tentativa, sucesso, persistência de efeito e acesso a dados. Use cobertura-logs para limites da investigação.
3. **Decidir.** Para identidade suspeita, avalie redução temporária de privilégio e invalidação de sessão com o dono do serviço. Para exposição de dados, avalie restringir o ponto de entrada e manter consumo autorizado. Para falha de logging, priorize fonte alternativa e preservação do intervalo. Compare urgência, evidência que pode ser perdida, dependências, impacto e reversibilidade.
4. **Recuperar.** Exija responsável e autorização para cada ação externa. Registre quem confirmou execução. Verifique acesso legítimo, interrupção do comportamento, retorno da telemetria e integridade da configuração. Defina janela monitorada e gatilho de reabertura.

Conclua com próxima comunicação, decisão pendente, causa ainda desconhecida e ações de melhoria com responsável. Consulte NIST SP 800-61 Rev. 3 em docs/controles.md.

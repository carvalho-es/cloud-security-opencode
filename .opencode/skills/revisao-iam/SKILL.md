---
name: revisao-iam
description: Reconstrói autorização efetiva, privilégios excessivos, acessos temporários e segregação de funções.
---
# Revisão de acesso

Defina sujeito pseudônimo, ação, recurso, instante e contexto. Reconstrua cada salto com informação de origem. Separe quem solicita, aprova e usa a autorização. Identifique identidades de carga compartilhadas.

| Plano | Conferir |
| --- | --- |
| AWS | Principal e sessão, confiança, política de identidade e recurso, condições, SCP, boundary e política de sessão quando aplicáveis. Verifique como o principal foi referenciado. |
| Azure | Funções Entra e Azure RBAC separadas, grupos, escopo herdado, deny assignments, condições e janelas PIM. Verifique Actions e DataActions. |
| GCP | Principal e delegações, vínculo na hierarquia, papel, condição, política de negação e limite de acesso aplicáveis. Trate restrição de organização separadamente. |
| OCI | Domínio de identidade, grupo dinâmico ou principal de recurso, verbo e condições da política, escopo da tenancy e herança de compartments. |
| OpenShift | Usuário ou service account, grupos, escopo do binding, verbos, sub-recursos e admissão. RBAC e SCC respondem perguntas diferentes. |

Monte matriz de acesso requerido, concedido, usado e justificado. Verifique cobertura dos logs e tarefas sazonais antes de recomendar redução. Sem evidência suficiente, marque indeterminado. Para privilégios permanentes indique alternativa temporária com aprovador independente.

Proponha teste positivo para operação necessária e negativo para operação fora do escopo, em ambiente de validação controlado, com critério de reversão e acesso de emergência preservado. Não altere vínculos.

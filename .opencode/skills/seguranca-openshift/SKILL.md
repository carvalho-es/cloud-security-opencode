---
name: seguranca-openshift
description: Revisa nuvem privada OpenShift com foco em SCC, isolamento, operadores, identidade, rede e recuperação.
---
# OpenShift on-premises em nuvem privada AWS

Separe a admissão e a rede do cluster da conectividade com a camada AWS. Confirme as dependências regionais, quem opera o hardware e o que continua funcionando se o enlace externo cair. Não deduza a topologia pelo nome do provedor.

Solicite versão e topologia pseudonimizadas. Use oc-cli para leituras pontuais. Trabalhe com uma carga e um projeto por vez, ampliando apenas com evidência compartilhada.

1. **Admissão.** Compare template, pod, anotação `openshift.io/scc` e permissão de uso da SCC pelo criador ou service account. Verifique UID, capabilities, seccomp, host namespaces, volumes hostPath e privilégios efetivos por contêiner, incluindo init. SCC autorizada pode não ter sido selecionada. Não recomende editar SCC padrão.
2. **Identidade.** Distinga grupo de IdP, usuário, service account, RoleBinding e ClusterRoleBinding. Confira escopo, verbos, recursos e consumo efetivo de tokens. Um RoleBinding para ClusterRole permanece vinculado ao namespace para recursos namespaced.
3. **Rede.** Trace Route, terminação TLS, Service, endpoints e seleção por labels. Para cada direção confira isolamento, união de permissões, suporte do plugin e políticas administrativas adicionais. Reavalie DNS, ingress controller, monitoramento e registro interno antes de propor bloqueio.
4. **Cadeia de fornecimento.** Confira digest admitido, origem, revisão de imagem e assinatura segundo a política local. Em ambiente desconectado verifique sincronização do espelho, idade da base de vulnerabilidades e atualização de catálogos. Separe imagem reportada de carga ativa.
5. **Plataforma.** Compare saúde dos operadores, atualização de nós, certificados, auditoria, proteção de etcd, backups de volumes e último teste de restauração. Identifique dependências externas de identidade, DNS, storage, energia e hipervisor.
6. **Conformidade.** Anote perfil, tailoring, versão e data do Compliance Operator. Separe FAIL de MANUAL, ERROR e NOT-APPLICABLE. Uma remediação que afeta nós exige avaliação de disponibilidade e janela.

Entregue escopo por camada, teste mínimo, impacto e evidência de encerramento. Exemplo em exemplos/onprem.md. Confirme detalhes na versão instalada usando docs/fontes.md.

---
name: oc-cli
description: Executa leituras aprovadas com consulta_cli ou consulta_cloud e orienta verificações oc de contexto, autorização própria, SCC efetiva e rede de um projeto OpenShift.
---
# Leitura OpenShift

Para consultas reais use consulta_cli com o alias local e argumentos em vetor, por exemplo `["oc","get","deployments","--selector","app=exemplo"]`. Para resumos específicos, consulta_cloud mantém os atalhos onprem-pod, onprem-rota e onprem-rede. Consulte docs/consultas.md para conhecer parâmetros e limites. Cada chamada exige a confirmação do operador no confirmador local. Em caso de recusa, pare. Os exemplos abaixo são para conferência manual e podem retornar mais dados que a ferramenta.

Use oc compatível com o cluster. O analista verifica localmente o contexto e a identidade esperada. Pare em divergência, erro de certificado ou autorização insuficiente. Não use impersonação. A revisão de autorização abaixo verifica a sessão atual e não o acesso da conta do pod.

```bash
oc config current-context
oc --context="${CONTEXTO:?}" whoami
oc --context="${CONTEXTO:?}" -n "${PROJETO:?}" auth can-i get pods
oc --context="${CONTEXTO:?}" -n "${PROJETO:?}" get pod "${POD:?}" -o 'custom-columns=SA:.spec.serviceAccountName,SCC:.metadata.annotations.openshift\.io/scc,HOSTNET:.spec.hostNetwork'
oc --context="${CONTEXTO:?}" -n "${PROJETO:?}" get networkpolicy -o 'custom-columns=POLITICA:.metadata.name,TIPOS:.spec.policyTypes'
```

Para uma rota identificada, limite os campos. YAML completo de Route pode conter chave privada.

```bash
oc --context="${CONTEXTO:?}" -n "${PROJETO:?}" get route "${ROTA:?}" -o 'custom-columns=TLS:.spec.tls.termination,HTTP:.spec.tls.insecureEdgeTerminationPolicy,TIPO:.spec.to.kind'
```

Informe apenas os atributos necessários e aliases. Campo ausente não garante configuração segura. A existência de política não prova seleção do pod. Use seguranca-openshift para interpretar controles. Fontes em docs/fontes.md.

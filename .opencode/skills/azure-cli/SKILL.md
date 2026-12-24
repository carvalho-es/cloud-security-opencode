---
name: azure-cli
description: Executa leituras aprovadas com consulta_cli ou consulta_cloud e prepara consultas az de contexto, configurações de diagnóstico e Activity Log de um recurso Azure delimitado.
---
# Leitura Azure

Para consultas reais use consulta_cli com o alias local e argumentos em vetor, por exemplo `["az","network","nsg","list","--resource-group",":grupo"]`. Para resumos específicos, consulta_cloud mantém os atalhos azure-conta, azure-diagnostico e azure-atividade. Consulte docs/consultas.md para conhecer parâmetros e limites. Cada chamada exige a confirmação do operador no confirmador local. Em caso de recusa, pare. Os exemplos abaixo são para conferência manual e podem retornar mais dados que a ferramenta.

Use sessão já autenticada com leitura mínima. O analista define localmente assinatura e ID completo de um recurso dessa assinatura. Confira tenant e assinatura no primeiro resultado antes de continuar. Não mude os padrões da sessão.

```bash
az account show --subscription "${ASSINATURA:?}" --query '{tenant:tenantId,assinatura:id,estado:state}' -o json
az monitor diagnostic-settings list --resource "${RECURSO_ID:?}" --subscription "${ASSINATURA:?}" -o json
az monitor activity-log list --subscription "${ASSINATURA:?}" --resource-id "${RECURSO_ID:?}" --start-time "${INICIO_UTC:?}" --end-time "${FIM_UTC:?}" --max-events 50 --query '[].{hora:eventTimestamp,acao:operationName.value,estado:status.value,correlacao:correlationId}' -o json
```

Use ISO 8601 em UTC e uma janela curta. Verifique configurações por categoria ou grupo e destino. Compare com a chegada no workspace. A exportação do Activity Log da assinatura tem escopo distinto dos diagnósticos de recurso. Se o limite for atingido, reduza a janela antes de contar.

Confirme o desfecho final de cada operação e o estado atual. Reporte apenas IDs substituídos por aliases e campos necessários. Erro de autorização ou tipo sem suporte implica lacuna. Para consulta no destino use kql. Fontes em docs/fontes.md.

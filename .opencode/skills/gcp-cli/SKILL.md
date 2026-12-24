---
name: gcp-cli
description: Executa leituras aprovadas com consulta_cli ou consulta_cloud e prepara filtros do Cloud Logging e verificações de sinks com gcloud em projeto Google Cloud autorizado.
---
# Leitura Google Cloud

Para consultas reais use consulta_cli com o alias local e argumentos em vetor, por exemplo `["gcloud","compute","firewall-rules","list","--limit","20"]`. Para resumos específicos, consulta_cloud mantém os atalhos gcp-sink e gcp-iam. Consulte docs/consultas.md para conhecer parâmetros e limites. Cada chamada exige a confirmação do operador no confirmador local. Em caso de recusa, pare. Os exemplos abaixo são para conferência manual e podem retornar mais dados que a ferramenta.

Confirme fora do chat a configuração selecionada, conta, eventual impersonação e projeto. Use uma configuração existente de leitura. Se houver solicitação para habilitar API ou mudar configuração, pare. Use apenas nomes locais validados. Substitua a janela ilustrativa por um intervalo UTC autorizado.

```bash
gcloud logging sinks describe "${SINK:?}" --project="${PROJETO:?}" --account="${CONTA:?}" --format='json(disabled,destination,filter,exclusions)'
gcloud logging read 'log_id("cloudaudit.googleapis.com/activity") AND timestamp >= "2026-01-12T10:00:00Z" AND timestamp < "2026-01-12T11:00:00Z" AND protoPayload.methodName:"SetIamPolicy"' --project="${PROJETO:?}" --account="${CONTA:?}" --limit=50 --order=desc --format='table(timestamp,protoPayload.serviceName,protoPayload.methodName,protoPayload.status.code)'
```

O primeiro exemplo é para sink de projeto. Confirme separadamente sinks da pasta ou organização e se o destino consegue receber eventos. O segundo filtro busca um fragmento do método. Valide o método exato do serviço e a diferença entre políticas antes de atribuir mudança. Reduza a janela se houver 50 linhas. Não compartilhe filtros com identificadores.

Para leitura de dados valide se Data Access estava habilitado para o serviço e se o leitor enxerga esses registros. Informe fonte, janela, truncamento e estado desconhecido quando faltar telemetria. Fontes em docs/fontes.md.

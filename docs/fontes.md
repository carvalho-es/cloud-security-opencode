# Referências técnicas

Consulte a versão aplicável no ambiente autorizado. Os agentes não precisam navegar para executar os exercícios. As referências complementam o [guia de controles](controles.md).

## AWS

- [Avaliação de políticas IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html), [bloqueio público S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html) e [AWS Foundational Security Best Practices](https://docs.aws.amazon.com/securityhub/latest/userguide/fsbp-standard.html).
- [Eventos CloudTrail](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-event-reference.html). Na CLI consulte [identidade](https://docs.aws.amazon.com/cli/latest/reference/sts/get-caller-identity.html), [estado da trilha](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/get-trail-status.html), [seletores](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/get-event-selectors.html) e [bloqueio do bucket](https://docs.aws.amazon.com/cli/latest/reference/s3api/get-public-access-block.html).

## Azure e Kusto

- [Microsoft cloud security benchmark](https://learn.microsoft.com/en-us/security/benchmark/azure/overview), [Azure RBAC](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview) e [histórico de mudanças](https://learn.microsoft.com/en-us/azure/role-based-access-control/change-history-report). Confira a edição adotada e se há recursos em prévia.
- Azure CLI para [conta](https://learn.microsoft.com/en-us/cli/azure/account), [diagnósticos](https://learn.microsoft.com/en-us/cli/azure/monitor/diagnostic-settings) e [Activity Log](https://learn.microsoft.com/en-us/cli/azure/monitor/activity-log).
- Esquemas de [SigninLogs](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/signinlogs), [AzureActivity](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/azureactivity) e [AWSCloudTrail](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/awscloudtrail). Confira [colunas de tempo](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/log-standard-columns) e [agregações](https://learn.microsoft.com/en-us/kusto/query/summarize-operator).

## Google Cloud

- [IAM](https://docs.cloud.google.com/iam/docs/overview), [Cloud Audit Logs](https://docs.cloud.google.com/logging/docs/audit) e [Security Command Center](https://docs.cloud.google.com/security-command-center/docs/concepts-security-command-center-overview).
- gcloud para [consultar eventos](https://docs.cloud.google.com/sdk/gcloud/reference/logging/read) e [descrever o encaminhamento](https://docs.cloud.google.com/sdk/gcloud/reference/logging/sinks/describe).

## Nuvem privada

- Exemplos de referência do OpenShift 4.19 para [SCC](https://docs.redhat.com/en/documentation/openshift_container_platform/4.19/html/authentication_and_authorization/managing-pod-security-policies), [auditoria](https://docs.redhat.com/en/documentation/openshift_container_platform/4.19/html/security_and_compliance/audit-log-view), [Compliance Operator](https://docs.redhat.com/en/documentation/openshift_container_platform/4.19/html/security_and_compliance/compliance-operator) e [CLI oc](https://docs.redhat.com/en/documentation/openshift_container_platform/4.19/html/cli_tools/openshift-cli-oc). Selecione a versão instalada antes de interpretar padrões.
- Kubernetes para [RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) e [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

## Vulnerabilidades

Use o [catálogo KEV da CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) e o [EPSS da FIRST](https://www.first.org/epss/) junto com o parecer do fornecedor e as condições de uso do ativo.

---
name: aws-cli
description: Executa leituras aprovadas com consulta_cli ou consulta_cloud e prepara comandos AWS CLI v2 para conferir identidade, entrega CloudTrail e bloqueio público S3 em recursos conhecidos.
---
# Leitura AWS

Para consultas reais use consulta_cli com o alias local e argumentos em vetor, por exemplo `["aws","ec2","describe-instances","--max-items","20"]`. Para resumos específicos, consulta_cloud mantém os atalhos aws-identidade, aws-trilha, aws-seletores e aws-bucket. Consulte docs/consultas.md para conhecer parâmetros e limites. Cada chamada exige a confirmação do operador no confirmador local. Em caso de recusa, pare. Os exemplos abaixo são para conferência manual e podem retornar mais dados que a ferramenta.

Peça ao operador que defina localmente perfil temporário de leitura, região de origem da trilha e ARN autorizado. Mantenha identificadores fora da conversa. Os exemplos são Bash, escolha apenas o bloco pertinente. Pare se a conta ou o papel diferirem do esperado.

```bash
aws sts get-caller-identity --profile "${PERFIL:?}" --region "${REGIAO:?}" --query '{conta:Account,papel:Arn}' --no-cli-pager
aws cloudtrail get-trail-status --name "${TRILHA_ARN:?}" --profile "${PERFIL:?}" --region "${REGIAO:?}" --query '{ativa:IsLogging,entrega:LatestDeliveryTime,erro:LatestDeliveryError}' --no-cli-pager
aws cloudtrail get-event-selectors --trail-name "${TRILHA_ARN:?}" --profile "${PERFIL:?}" --region "${REGIAO:?}" --query '{basicos:EventSelectors,avancados:AdvancedEventSelectors}' --no-cli-pager
```

Valide categorias, recursos, inclusão de leitura e escrita e exclusões. Compare última entrega com eventos esperados no destino. Uma trilha ativa pode não selecionar o evento investigado. Remova ARNs e detalhes de erro antes de compartilhar.

Para um bucket conhecido, use região e proprietário do bucket.

```bash
aws s3api get-public-access-block --bucket "${BUCKET:?}" --expected-bucket-owner "${DONO:?}" --region "${REGIAO_BUCKET:?}" --profile "${PERFIL:?}" --query PublicAccessBlockConfiguration --no-cli-pager
```

Registre os quatro indicadores separadamente. Configuração ausente, acesso negado e configuração explícita são resultados distintos. Cruze com bloqueios superiores e políticas efetivas antes de concluir exposição. Fontes em docs/fontes.md.

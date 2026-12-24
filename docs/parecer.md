# Da solicitação à verificação da implantação

## 1. Emitir o parecer

Envie ao `/parecer` a descrição sanitizada do caso. Inclua objetivo, etapa, serviço e região de cada nuvem, dados e classificação, fluxo entre componentes, exposição, identidades, integrações externas, continuidade e restrições conhecidas. Cite o nome e a versão da política aplicável se houver. Para preparar testes automáticos, indique aliases locais que representem recursos específicos. Não envie segredos, IDs reais ou o arquivo de alvos.

O [especialista](../.opencode/agents/parecer.md) pode analisar PDF, Word e diagramas. Siga o [guia de anexos e emissão](documentos.md) para preparar a pasta local. O agente grava o [parecer](../modelos/parecer.md) em Word e o roteiro em JSON na mesma versão e informa os caminhos no chat. Guarde o par no sistema de gestão autorizado. Ao alterar o desenho ou uma regra, registre nova versão.

| Recomendação proposta | Quando usar |
| --- | --- |
| Favorável | Desenho suficiente para a etapa, risco residual justificado e sem bloqueio técnico identificado |
| Favorável com condições | A etapa pode avançar dentro de limites explícitos, com responsáveis, evidências e marcos para saneamento |
| Desfavorável | Há condição impeditiva demonstrada ou tratamento insuficiente para um risco incompatível com a etapa |
| Inconclusivo | Faltam fatos decisivos para avaliar o risco. Indique quais informações destravam a análise |

Esses critérios são uma proposta de trabalho. Use a política fornecida quando existir. Registre se a condição vale para o piloto, produção ou operação contínua. Uma recomendação favorável ao desenho não atesta a configuração implantada.

**Exemplo de rastreabilidade** — No [caso fictício](../exemplos/parecer.md), o risco R01 de exposição pública leva à regra C02. T02 examina quatro indicadores de bloqueio e T03 consulta a política do bucket. T04 complementa a avaliação com revisão de permissões efetivas. Nenhuma verificação isolada demonstra que só o parceiro correto tem acesso.

## 2. Conferir o roteiro

Leia o [exemplo de oito testes](../exemplos/roteiro.json). A ferramenta `consulta_validar_roteiro` recebe um objeto `roteiro` com `parecer`, `versao` e `itens`. Use de 1 a 40 testes por roteiro e divida iniciativas maiores em lotes identificados. IDs usam letras, números, ponto, hífen ou sublinhado, até 48 caracteres. Cada item inclui `id` único, `risco`, `controle` e `metodo`.

| Método | Outros campos | Aplicação |
| --- | --- | --- |
| manual | evidencia | Descreva qual prova o custodiante deve examinar, em até 500 caracteres |
| consulta_cloud | alvo, operacao, esperado | Testar campos booleanos dos atalhos abaixo |
| consulta_cli | alvo, argumentos, esperado | Comparar atributos individuais retornados pelas [CLIs autorizadas](consultas.md) |

`esperado` é um objeto de igualdade exata com 1 a 12 campos. Os pontos nos nomes abaixo fazem parte da chave JSON. Cada teste deve apontar para um recurso e uma regra. Confira os critérios contra o parecer antes de usar. A ferramenta verifica estrutura e tipos, mas não comprova a autenticidade do parecer nem a correção da análise humana.

- **Atalhos** — aws-identidade aceita contaConfere, azure-conta aceita assinaturaConfere, ambos exigem `true`. aws-bucket aceita bloquearACL, ignorarACL, bloquearPolitica e restringirBucket. aws-trilha aceita ativa e erroEntrega. gcp-sink aceita desativado e possuiFiltro. onprem-pod aceita hostNetwork. Como a API do cluster omite esse campo quando é `false`, a ausência em um pod lido com sucesso conta como `false`. Sem resposta no formato esperado, o teste fica inconclusivo. A regra vale só para esse atalho, não para `spec.hostNetwork` em consulta_cli.
- **Campos individuais** — a tabela `PROPERTIES` em [cli.py](../.opencode/mcp/cli.py) define os campos e valores aceitos. Exemplos incluem PolicyStatus.IsPublic e Status em S3, allowBlobPublicAccess e minimumTlsVersion no Azure Storage, public_access_prevention e uniform_bucket_level_access no Google Cloud Storage, public-access-type e versioning no Object Storage da Oracle. Para a OCI, por exemplo, use `["oci","os","bucket","get","--namespace-name",":namespace","--bucket-name",":bucket"]` em oracle-lab com `{"public-access-type":"NoPublicAccess"}`. Revise separadamente políticas e acesso pré-autenticado. O formato da saída pode variar com a versão. Valores ausentes ou desconhecidos permanecem inconclusivos.
- **Revisão humana** — use para IAM efetivo, caminhos de rede, conteúdo de logs, acordos contratuais, restauração, retenção, eficácia ou qualquer critério que não possa ser demonstrado por igualdade individual. Não converta uma contagem agregada em prova de sucesso.

Exemplos alternativos de itens, para adaptação ao parecer e aos aliases efetivamente revisados:

```json
[
  {
    "id": "T-AZ",
    "risco": "R01",
    "controle": "C01",
    "metodo": "consulta_cli",
    "alvo": "assinatura-lab",
    "argumentos": ["az", "storage", "account", "show", "--name", ":armazenamento", "--resource-group", ":grupo"],
    "esperado": {"allowBlobPublicAccess": false, "enableHttpsTrafficOnly": true}
  },
  {
    "id": "T-GCP",
    "risco": "R01",
    "controle": "C02",
    "metodo": "consulta_cli",
    "alvo": "projeto-lab",
    "argumentos": ["gcloud", "storage", "buckets", "describe", ":bucket"],
    "esperado": {"public_access_prevention": "enforced"}
  }
]
```

## 3. Validar depois da implantação

Para conferir um par já gerado, informe ao [validador](../.opencode/agents/validador.md) o ID, a versão e o ambiente. Comece pela revisão. Solicite execução somente após comparar os recursos e os critérios com a implantação.

```text
/validar-projeto Revise a emissão local PC-42 versão 1.0. Não execute consultas.
/validar-projeto Execute o roteiro revisado de PC-42 versão 1.0 no escopo do alias auditoria e gere o relatório Word.
```

O especialista usa `documentos_ler_emissao` para ler o Word e o JSON. A ferramenta `consulta_validar_emissao` recebe somente ID, versão e a referência da leitura. O servidor verifica novamente o par e usa o JSON local para executar e gerar o [relatório em Word](documentos.md#relatório-de-validação). Se a emissão mudar, revise a nova versão. Para um roteiro avulso sem Word, `consulta_validar_roteiro` recebe diretamente o JSON e retorna a avaliação no chat. Não combine os dois fluxos.

O [executor](../.opencode/mcp/roteiro.py) valida todos os itens antes da primeira chamada, preserva a ordem e pede uma confirmação individual para cada CLI no confirmador local, com parecer, versão, teste, alias e operação. Os valores locais são resolvidos no início. Se mudar um alias, recuse o pedido e revise o roteiro antes de reiniciar.

| Estado | Significado |
| --- | --- |
| ATENDIDO | Todos os valores verificados coincidiram com os critérios do teste |
| DESVIO | Pelo menos um valor conhecido divergiu, mesmo que falte outro campo |
| INCONCLUSIVO | Falta campo, confirmação ou resposta válida |
| PENDENTE_MANUAL | A etapa exige revisão humana |
| NAO_EXECUTADO | Uma interrupção impediu o início do teste |

Recusa, cancelamento, erro de execução ou divergência na confirmação da conta ou assinatura interrompem as próximas chamadas. Desvios de configuração são registrados e a sequência pode continuar com nova permissão. Uma lacuna não constitui desvio comprovado nem atendimento. Não há retomada automática.

O [relatório](../modelos/validacao.md) deve vincular cada condição pendente ao responsável e ao reteste. A ferramenta não altera a nuvem, não cria exceção, não aceita risco e não libera produção.

## Referências

A análise pode usar [NIST SP 800-30 Rev. 1](https://csrc.nist.gov/pubs/sp/800/30/r1/final) para risco e [NIST SP 800-53A Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final) para desenho da avaliação, em conjunto com o [guia de controles](controles.md). Para arquitetura, confira [AWS](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html), [Azure](https://learn.microsoft.com/en-us/azure/well-architected/security/) e [Google Cloud](https://docs.cloud.google.com/architecture/framework/security). Para os exemplos de armazenamento, consulte [bloqueio público S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html), [Azure Storage](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-prevent) e [Cloud Storage](https://docs.cloud.google.com/storage/docs/public-access-prevention).

## 4. Acompanhar correções

Depois de uma validação, peça `/retestar Execute o reteste de PC-42 versão 1.0 com o último relatório.` O [reteste seletivo](documentos.md#reteste-seletivo) usa o JSON original e repete somente verificações automáticas com desvio ou pendência, com nova autorização por consulta. O Word compara a evolução e mantém em separado as evidências anteriores e as verificações manuais.

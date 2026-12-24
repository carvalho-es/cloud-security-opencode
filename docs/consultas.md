# Consultas de leitura com autorização individual

Use `consulta_cli` para montar uma consulta de leitura ou `consulta_cloud` para um dos 12 atalhos com resumo especializado. O agente `@parecer` tem as consultas bloqueadas. Os demais agentes podem solicitar leituras. O [roteiro de parecer](parecer.md) usa a mesma autorização por comando. O shell continua bloqueado.

## Configuração local

1. Use o OpenCode interativo em uma máquina confiável. Os dois servidores MCP são iniciados pelo OpenCode conforme a chave `mcp` do [opencode.json](../opencode.json). Exigem `python3` 3.10 ou superior no PATH, sem pacotes adicionais, e foram testados no OpenCode 1.19.6 em Linux. Abra o OpenCode na raiz do clone, pois os caminhos dos servidores são relativos. A primeira abertura pode instalar dependências do próprio OpenCode. Revise [o servidor](../.opencode/mcp/consulta.py), [as permissões](../opencode.json) e [o catálogo](../.opencode/mcp/provedores.py) antes de trabalhar com perfis reais.
2. Instale só as CLIs necessárias no PATH do processo OpenCode e autentique-se fora do chat. Use AWS CLI v2, Azure CLI, Google Cloud CLI, Oracle OCI CLI ou oc compatível com o cluster. Use perfis com permissões mínimas de leitura na própria plataforma. Revise a origem dos binários, plugins de autenticação, configurações e credenciais herdadas. O kit não faz login nem altera permissões.
3. No computador onde o OpenCode roda, copie o [exemplo fictício](../exemplos/alvos.exemplo.json) para `~/.config/cloud-security-opencode/alvos.json`. Em Linux, na raiz do clone, os comandos abaixo preservam um arquivo existente.

```bash
mkdir -p "$HOME/.config/cloud-security-opencode"
(umask 077 && cp -n exemplos/alvos.exemplo.json "$HOME/.config/cloud-security-opencode/alvos.json")
```

4. Edite a cópia privada, remova os alvos que não usa e substitua os valores fictícios. Nunca inclua tokens ou senhas. Cada alias começa por letra minúscula e admite letras minúsculas, números e hífens até 40 caracteres. Use aliases distintos por conta, região e recurso. O servidor lê a configuração a cada solicitação. Se alterar o arquivo com uma autorização pendente, rejeite o pedido antigo.
5. Em outro terminal, na raiz do clone e com o mesmo usuário, execute `python3 .opencode/mcp/aprovar.py` e mantenha-o aberto. Ele funciona em Linux, macOS e WSL.
6. Abra uma sessão nova. Por exemplo, escreva `@aws Verifique aws-identidade no alvo auditoria`. No OpenCode, selecione **Allow once** para encaminhar a chamada. No confirmador, confira a ferramenta, o alvo `auditoria` e o comando `aws sts get-caller-identity`. Digite `s` para executar ou Enter para recusar. Confira o escopo antes de prosseguir com novas consultas.

O cadastro é opcional para usar o restante do kit. Sem um alvo válido e o confirmador aberto, nenhuma CLI é iniciada. Não envie o arquivo de configuração ao agente. Diretórios de configuração remotos ou de contêineres são os do processo que executa o OpenCode.

## Consultas com argumentos

Peça em linguagem natural, por exemplo `@azure Liste os grupos de segurança de rede do grupo :grupo no alvo assinatura-lab`. O agente fornece um alias e um vetor com o executável, os componentes do comando, os parâmetros posicionais e depois as opções. Cada elemento é um argumento separado. Confira todo o vetor e o alias antes de aprovar.

```json
{"alvo":"auditoria","argumentos":["aws","ec2","describe-instances","--max-items","20"]}
```

| Plataforma | Outros exemplos do campo argumentos |
| --- | --- |
| AWS | `["aws","iam","list-roles"]` ou `["aws","s3api","get-bucket-encryption","--bucket",":bucket"]` |
| Azure | `["az","network","nsg","list","--resource-group",":grupo"]` |
| Azure Monitor | `["az","monitor","log-analytics","query","--workspace",":workspace","--analytics-query","AzureActivity | count"]` |
| Google Cloud | `["gcloud","projects","get-iam-policy",":projeto"]` ou `["gcloud","logging","read","severity=ERROR","--limit","20"]` |
| Oracle Cloud | `["oci","compute","instance","list","--compartment-id",":compartimento","--limit","20"]` |
| OpenShift | `["oc","get","deployments","--selector","app=exemplo"]` ou `["oc","logs",":pod","--tail","50"]` |

**Oracle e OpenShift.** Use `@oci` ou `/oci` para Oracle Cloud Infrastructure com `provedor: oci`, perfil, região e OCID do compartimento no campo `compartimento`. Use `:compartimento` na opção `--compartment-id`. Outros OCIDs usam marcadores locais em `valores`. Para Red Hat OpenShift on-premises em nuvem privada AWS use `@onprem` ou `/onprem` com `provedor: onprem`, contexto e projeto. A CLI do cluster é `oc`. Para consultar infraestrutura pela AWS CLI use um segundo alvo AWS. Os alvos antigos com provedor `ocp` continuam vinculados exclusivamente ao OpenShift. Migre-os para `onprem` e atualize o prefixo dos três atalhos de cluster.

**Valores privados.** Use `:conta` para o ID numérico AWS e `:projeto`, `:bucket`, `:trilha`, `:recurso`, `:sink`, `:pod` e `:rota` para campos do alvo. Outros marcadores como `:grupo` vêm do objeto local `valores` do mesmo alvo. Use nomes simples ou IDs de recurso permitidos. Não use marcadores para segredos. O pedido de autorização mostra os marcadores, sem expor seus valores. Para `gcloud storage buckets describe`, informe o nome simples do bucket. A ferramenta acrescenta o esquema de armazenamento.

**Limites.** O servidor fixa perfil e região AWS, assinatura Azure, projeto e conta Google, perfil e região Oracle ou contexto e namespace OpenShift. Esses padrões não substituem IAM ou RBAC. Alguns serviços são globais ou aceitam referências a recursos externos. Use uma identidade de leitura com escopo restrito. Não use perfis que herdem permissões de escrita, plugins ou aliases de CLI não revisados.

Use opções longas e valores simples. As opções aceitas estão nas tabelas `OPTIONS` e `SWITCHES` do [validador](../.opencode/mcp/cli.py). A consulta pode ter até 48 elementos ASCII e 1.024 caracteres serializados. Não passe comandos concatenados, arquivos, parâmetros de autenticação, formatos de saída, URLs, mudanças de contexto ou scripts. KQL aceita apenas um subconjunto tabular em consultas compatíveis. Comando ou opção sem validação fica bloqueado, mesmo com aprovação anterior.

**O que retorna.** JSON vira contagens de listas, ocorrências de estados reconhecidos e campos escalares específicos de controle. As ocorrências podem incluir objetos aninhados e não representam necessariamente recursos únicos. Saídas de texto viram contagens de linhas, linhas com sinais de erro e, quando aplicável, uma resposta yes/no. O modelo não recebe registros brutos. Se o resumo não demonstrar a condição, registre a verificação como inconclusiva e solicite prova sanitizada.

## Como a leitura é verificada

Os [índices de comandos](../.opencode/referencia) são compilados fora da sessão. Não há consulta a serviços de descoberta antes da aprovação. A versão distribuída reúne mais de 19 mil combinações candidatas de serviço, grupo e operação, antes de validar os argumentos. Isso não garante que toda combinação esteja instalada ou seja compatível com sua versão.

- AWS usa o [Service Authorization Reference](https://docs.aws.amazon.com/service-authorization/latest/reference/service-reference.html) para verificar as ações associadas ao método do SDK. A associação ao nome da CLI é aproximada. Há suporte adicional a `aws s3 ls` sem parâmetros.
- Azure usa os caminhos da [referência gerada pela Microsoft](https://github.com/MicrosoftDocs/azure-docs-cli/tree/59786577ad03245112ba52cd9dd7378b9b4bdc56/docs-ref-autogen/Latest-version/latest), com classificação pelo verbo e exclusões conservadoras. A presença na documentação não comprova ausência de efeitos colaterais. Instalação dinâmica de extensões é desativada.
- Google Cloud usa os indicadores de leitura dos metadados do SDK 596.0.2, com exclusões adicionais. Comandos de outras versões e recursos em prévia podem não estar disponíveis.
- Oracle usa nomes de comandos gerados pelo [pacote OCI CLI 3.99.1](https://pypi.org/project/oci-cli/3.99.1/) com filtragem de leitura. A CLI pode ter nomes diferentes em extensões. OCIDs são resolvidos localmente. Confirme o escopo do perfil, pois nem toda operação aceita filtro de compartimento.
- OpenShift aceita get, describe, logs, explain, consulta de autorização de leitura, métricas e informações de API, versão e sessão. Inclui recursos personalizados, com restrições para dados sensíveis. Não aceita exec, proxy, escrita, acesso bruto à API ou alteração de namespace.

O [gerador](../scripts/gerar_referencia.py) é um utilitário de manutenção. Para reconstruir, use `python3 scripts/gerar_referencia.py local/referencia` em ambiente de desenvolvimento. Ele baixa referências públicas, reutiliza o cache e grava os quatro índices. Revise as versões e o diff antes de adotar atualizações. O cache AWS é uma fotografia do momento da coleta. Para renovar, use um diretório vazio. As versões Azure, Oracle e Google estão fixadas no script.

## Atalhos de consulta_cloud

| Operação | CLI e escopo local | Resumo devolvido |
| --- | --- | --- |
| aws-identidade | aws sts get-caller-identity com perfil e região | Conta corresponde ao valor esperado |
| aws-trilha | aws cloudtrail get-trail-status com nome na região de origem | Atividade, erro e última entrega |
| aws-seletores | aws cloudtrail get-event-selectors na trilha | Quantidades de seletores e básicos com dados |
| aws-bucket | aws s3api get-public-access-block no bucket e proprietário esperados | Quatro indicadores de bloqueio |
| azure-conta | az account show na assinatura | Correspondência e estado da assinatura |
| azure-diagnostico | az monitor diagnostic-settings list no ID de recurso | Configurações, destinos de workspace e logs habilitados |
| azure-atividade | az monitor activity-log list no ID de recurso, última hora, até 50 | Total da amostra, falhas e limite |
| gcp-sink | gcloud logging sinks describe no projeto | Desativação, presença de filtro e exclusões |
| gcp-iam | gcloud logging read no projeto, Admin Activity com SetIamPolicy, última hora, até 50 | Total da amostra, erros e limite |
| onprem-pod | oc get pod no contexto e projeto | SCC conhecida e hostNetwork, com campo ausente lido como `false` |
| onprem-rota | oc get route no contexto e projeto | Terminação TLS e política HTTP |
| onprem-rede | oc get networkpolicy no contexto e projeto | Quantidade de políticas |

Use perfil e região em todas as consultas AWS. A conta é obrigatória para identidade e bucket. Trilha e bucket usam nomes simples. Use assinatura em todas as consultas Azure e o ID ARM completo para o recurso. Em GCP informe projeto, conta e, para o sink, seu nome. Em OpenShift use contexto e projeto (namespace) explícitos. Pod e rota só são necessários para a consulta correspondente. Valores fora dos formatos aceitos são recusados.

## Limites da autorização

- Uma autorização cobre uma invocação da CLI. A própria CLI pode paginar, renovar credenciais, gravar caches locais ou efetuar várias chamadas de leitura. Consultas podem gerar custos. O limite local é de 30 segundos e 1 MiB por fluxo de saída. Falhas não retornam o erro bruto ao modelo.
- **Duas etapas.** Para ferramentas MCP, o OpenCode 1.19.6 mostra só o nome da ferramenta e não informa ao servidor se a resposta foi **Allow once** ou **Allow always**. Por isso essa permissão apenas encaminha a chamada. A autorização de cada consulta é a resposta no [confirmador local](../.opencode/mcp/autorizacao.py), que exibe etapa, alias e comando. Escolher **Allow always** elimina o primeiro aviso, nunca o segundo. As validações e os retestes de emissões usam só o confirmador, com um pedido por consulta.
- O pedido expira em cinco minutos. Confirmador fechado, recusa, cancelamento e expiração impedem a execução. Teclas digitadas antes do pedido são descartadas e respostas automáticas por redirecionamento não são aceitas.
- Não automatize o confirmador nem use contas de sistema compartilhadas. A comunicação usa um soquete em `~/.config/cloud-security-opencode/aprovacao`, pasta restrita ao seu usuário. Um programa executado com o mesmo usuário poderia se passar pelo confirmador. O mecanismo não comprova a identidade humana de quem respondeu.
- **Separação entre agentes.** O protocolo MCP não informa qual agente fez a chamada. A exclusividade de `@parecer` e `@validador` depende das permissões no [opencode.json](../opencode.json) e nos [agentes](../.opencode/agents). Não libere `consulta_*` ou `documentos_*` de forma geral. Outro cliente MCP que carregue estes servidores precisa aplicar restrições equivalentes.
- Os resumos, o alias e o pedido podem ficar no histórico e seguir para o modelo. As respostas das CLIs são reduzidas localmente. Uma contagem de políticas não demonstra isolamento, e a existência de seletores não comprova cobertura. Consulte as [referências técnicas](fontes.md).
- Ao atualizar CLIs ou extensões, revalide os comandos em ambiente de teste. Se a leitura não puder ser confirmada, registre a lacuna sem habilitar o shell.

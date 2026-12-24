# Consultas de leitura com autorização individual

Os oito agentes usam a mesma ferramenta, `consulta_cloud`. Ela recebe apenas o nome da operação e o alias do alvo. A operação define os argumentos e os campos que podem voltar ao modelo. O shell continua bloqueado.

## Configuração local

1. Use o OpenCode interativo em uma máquina confiável. O plugin foi testado no OpenCode 1.19.6 em Linux. A primeira abertura pode instalar dependências do OpenCode. Revise [o plugin](../.opencode/plugins/consulta.js), [as permissões](../opencode.json) e [o catálogo](../.opencode/lib/provedores.mjs) antes de trabalhar com perfis reais.
2. Instale só as CLIs necessárias no PATH do processo OpenCode e autentique-se fora do chat. Use AWS CLI v2, Azure CLI, Google Cloud CLI ou oc compatível com o cluster. Use perfis com permissões mínimas de leitura na própria plataforma. Revise a origem dos binários, plugins de autenticação, configurações e credenciais herdadas. O kit não faz login nem altera permissões.
3. No computador onde o OpenCode roda, copie o [exemplo fictício](../exemplos/alvos.exemplo.json) para `~/.config/cloud-security-opencode/alvos.json`. Em Linux, na raiz do clone, os comandos abaixo preservam um arquivo existente.

```bash
mkdir -p "$HOME/.config/cloud-security-opencode"
(umask 077 && cp -n exemplos/alvos.exemplo.json "$HOME/.config/cloud-security-opencode/alvos.json")
```

4. Edite a cópia privada, remova os alvos que não usa e substitua os valores fictícios. Nunca inclua tokens ou senhas. Cada alias começa por letra minúscula e admite letras minúsculas, números e hífens até 40 caracteres. Use aliases distintos por conta, região e recurso. O plugin lê a configuração a cada solicitação. Se alterar o arquivo com uma autorização pendente, rejeite o pedido antigo.
5. Abra uma sessão nova. Por exemplo, escreva `@aws Verifique aws-identidade no alvo auditoria`. Confira no pedido de permissão o alias e a operação, como `consulta_cloud auditoria | aws sts get-caller-identity | Allow once`. Para executar, selecione **Allow once**. Para recusar, escolha **Reject**. Confira o escopo antes de prosseguir com novas consultas.

O cadastro é opcional para usar o restante do kit. Sem um alvo válido o plugin não inicia uma CLI. Não envie o arquivo de configuração ao agente. Diretórios de configuração remotos ou de contêineres são os do processo que executa o OpenCode.

## Catálogo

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
| ocp-pod | oc get pod no contexto e projeto | SCC conhecida e hostNetwork |
| ocp-rota | oc get route no contexto e projeto | Terminação TLS e política HTTP |
| ocp-rede | oc get networkpolicy no contexto e projeto | Quantidade de políticas |

Use perfil e região em todas as consultas AWS. A conta é obrigatória para identidade e bucket. Trilha e bucket usam nomes simples. Use assinatura em todas as consultas Azure e o ID ARM completo para o recurso. Em GCP informe projeto, conta e, para o sink, seu nome. Em OCP use contexto e projeto (namespace) explícitos. Pod e rota só são necessários para a consulta correspondente. Valores fora dos formatos aceitos são recusados.

## Limites da autorização

- Uma autorização cobre uma invocação da CLI. A própria CLI pode paginar, renovar credenciais, gravar caches locais ou efetuar várias chamadas de leitura. Consultas podem gerar custos. O limite local é de 30 segundos e 1 MiB por fluxo de saída. Falhas não retornam o erro bruto ao modelo.
- A [verificação](../.opencode/lib/consulta.mjs) exige solicitação e resposta `once` com a mesma sessão e o mesmo pedido. **Allow always** não aprova nem esta execução nem as seguintes. Permissão já liberada sem evento de confirmação, cancelamento ou ausência de suporte no cliente impedem a execução.
- Não use aprovação automática, clientes que respondem por você, servidores compartilhados ou integrações que enviem respostas de permissão. O plugin bloqueia as flags locais de aprovação automática conhecidas. Um cliente externo com acesso ao servidor pode responder `once` em nome do operador. O protocolo não comprova a identidade humana de quem clicou.
- Os resumos, o alias e o pedido podem ficar no histórico e seguir para o modelo. As respostas das CLIs são reduzidas localmente. Uma contagem de políticas não demonstra isolamento, e a existência de seletores não comprova cobertura. Consulte as [referências técnicas](fontes.md).
- Operações fora do catálogo não estão disponíveis. Para acrescentar uma, revise o verbo, escopo, argumentos fixos, projeção e testes. Não habilite shell ou padrões amplos de comandos para contornar a lista.

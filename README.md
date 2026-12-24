# Cloud Security para OpenCode

Projeto em português para equipes que investigam alertas, avaliam riscos e validam implantações em AWS, Azure, Google Cloud, Oracle Cloud Infrastructure e Red Hat OpenShift on-premises na nuvem privada AWS.

**Escolha por onde começar.** O laboratório funciona com dados fictícios. Para usar as outras rotinas, prepare somente os componentes de que precisa.

| Quero… | Por onde começar | O que vou receber |
| --- | --- | --- |
| Conhecer o projeto sem acessar contas | [Primeiro uso](#primeiro-uso) | Um caso guiado de OpenShift |
| Investigar um alerta ou revisar uma configuração | [Comandos do dia a dia](#comandos-do-dia-a-dia) | Análise com evidências, lacunas e próximas ações |
| Conferir um recurso real | [Consultas com autorização](#consultas-com-autorização) | Um resumo de leitura após sua confirmação |
| Avaliar uma iniciativa | [Parecer e validação](#parecer-e-validação) | Parecer Word, roteiro JSON e, após a execução, relatório Word |
| Consolidar indicadores | [Painel de gestão](#painel-de-gestão) | Cobertura, atendimento, prazos e exceções |

## Primeiro uso

1. Instale o [OpenCode](https://opencode.ai/docs/) e o Git. Use um modelo autorizado para os dados do caso, com suporte a chamadas de ferramentas. O projeto não fixa o provedor nem o modelo.
2. No **terminal**, clone o projeto, confira o [perfil de permissões](opencode.json) e os [servidores MCP locais](.opencode/mcp), escritos em Python 3.10+ sem dependências. Inicie o OpenCode na raiz do clone.

```bash
git clone https://github.com/carvalho-es/cloud-security-opencode.git
cd cloud-security-opencode
opencode
```

3. No **chat do OpenCode**, selecione o modelo com `/models`, confira se o agente principal é `cloud-soc` e envie `/laboratorio`.
4. O exercício usa um [pod fictício](exemplos/onprem.md) cuja política de segurança mudou durante uma atualização. Confira se o agente distingue a mudança aprovada da lacuna de auditoria e identifica quem precisa agir. Compare com os [critérios do exercício](docs/validacao.md).

O projeto foi testado no Linux com OpenCode 1.19.6. Em outra versão, confira o [guia de migração](https://opencode.ai/docs/migrate-v1/) e teste as permissões com dados fictícios. Para comparar modelos, abra sessões novas e repita o mesmo exercício.

### Como pedir ajuda

- Um **agente** é o especialista que responde. Escreva `@aws`, por exemplo, para direcionar a pergunta. Sem menção, `cloud-soc` decide quem deve participar.
- Um **comando** inicia uma rotina. Escreva `/triagem` seguido da descrição sanitizada de um alerta.
- Uma **skill** contém o procedimento que orienta o agente. Ele a carrega conforme a tarefa. Você também pode pedir que siga uma skill pelo nome.
- Uma **ferramenta** realiza uma ação específica, como ler um anexo ou consultar a nuvem. Cada invocação de CLI exige sua confirmação individual em um [terminal separado](#consultas-com-autorização).

## Parecer e validação

O `@parecer` avalia o desenho antes da implantação. O `@validador` confere a implantação contra a versão revisada. A decisão de liberar uma iniciativa cabe ao responsável pelo risco.

### 1. Preparar a leitura e a geração de Word

Na raiz do clone, execute uma vez no terminal com Python 3.10 ou superior. O servidor MCP de documentos encontra esse ambiente automaticamente.

```bash
python3 -m venv local/venv-parecer
local/venv-parecer/bin/python -m pip install -r requirements-parecer.txt
mkdir -p local/iniciativas
```

Coloque em `local/iniciativas/` apenas cópias sanitizadas dos arquivos do caso. O agente aceita PDF, Word DOCX, PNG, JPEG, WebP, draw.io, Visio VSDX, SVG, Mermaid e PlantUML. O formato DOC antigo exige `antiword`. O reconhecimento de texto em imagens usa Tesseract opcional. Para interpretar setas, ícones e fronteiras, escolha um modelo com visão. Veja os [limites de cada formato](docs/documentos.md).

### 2. Solicitar o parecer

No chat, indique os nomes dos arquivos, a fase da iniciativa e os aliases locais revisados. Um alias é um nome curto que representa um alvo configurado no computador. Configure os [alvos](#consultas-com-autorização) antes da emissão se desejar testes automáticos. Sem um alvo adequado, o especialista registra a verificação manual e a prova necessária.

```text
/parecer Analise pedido.pdf, requisitos.docx e rede.drawio. Avalie o piloto e a produção. Emita PC-42 versão 1.0. Use o alias auditoria nos testes aplicáveis.
```

Também é possível descrever a iniciativa no chat. O especialista compara as fontes, aponta conflitos e propõe o que permitir, condicionar ou vedar. A emissão não executa consultas.

| Arquivo em `local/pareceres/PC-42/v1.0/` | Como usar |
| --- | --- |
| `parecer.docx` | Leia a recomendação, os riscos, as regras, os responsáveis e os critérios de aceite. Confira a origem de cada exigência |
| `roteiro.json` | Revise os testes vinculados aos riscos e controles. Confira aliases, operações e valores esperados antes de autorizar a execução |
| `validacoes/validacao-<UTC>-<identificador>.docx` | Leia o resultado da validação integral. Os arquivos anteriores são preservados |
| `validacoes/evolucao-<UTC>-<identificador>.docx` | Compare o reteste com o relatório anterior e confira as correções e pendências |

Uma alteração do desenho exige uma nova versão. Mantenha o par original junto. Para entender a relação entre os arquivos, leia o [parecer fictício](exemplos/parecer.md), os [dados para o Word](exemplos/emissao.json) e o [roteiro de oito testes](exemplos/roteiro.json).

### 3. Revisar sem consultar

```text
/validar-projeto Revise a emissão local PC-42 versão 1.0. Liste a ordem das consultas e as provas manuais. Não execute.
```

Compare os testes com a revisão implantada, o ambiente, a janela de mudança e o escopo de cada alias. Para praticar sem gerar documentos, use `/validar-projeto Simule exemplos/parecer.md e exemplos/roteiro.json sem acessar a nuvem.`

### 4. Executar o roteiro e receber o relatório

Depois de revisar o par e configurar os alvos, substitua o ID, a versão e o alias pelos do seu caso. Envie **um único pedido** ao especialista ou use `/validar-projeto` com a mesma instrução.

```text
@validador Execute o roteiro revisado da emissão local PC-42 versão 1.0 no escopo do alias auditoria. Gere o relatório Word.
```

O agente relê o JSON local e confere se o par corresponde à revisão. Antes de **cada consulta**, confira o teste, o alias e a operação. Autorize uma vez ou recuse. Uma recusa, erro de execução ou divergência de identidade interrompe a sequência. O agente registra os resultados parciais e informa o caminho do Word quando consegue gravá-lo.

O [relatório de validação](docs/documentos.md#relatório-de-validação) mostra a cobertura, os valores exigidos e observados, os horários UTC, as recomendações de correção e os critérios de reteste. Use os IDs para voltar ao risco e à regra do parecer.

| Estado no roteiro | Como interpretar e agir |
| --- | --- |
| `ATENDIDO` | Conforme nos campos testados. Confira separadamente se o controle funciona de ponta a ponta |
| `DESVIO` | Um valor observado diverge do exigido. Encaminhe a correção ao responsável e planeje o reteste |
| `INCONCLUSIVO` | Faltou autorização, resposta válida ou evidência suficiente. Verifique a causa antes de solicitar nova coleta |
| `PENDENTE_MANUAL` | A prova depende de revisão humana. Registre a referência da evidência no sistema autorizado |
| `NAO_EXECUTADO` | Uma interrupção anterior impediu a consulta. Revise a causa antes de pedir outra execução |

No [exemplo de armazenamento em S3](docs/parecer.md), T05 verifica a trilha. Mesmo quando ela está ativa, T06 ainda exige localizar uma leitura de objeto conhecida no sistema de monitoramento. A conformidade de T05 sozinha não encerra T06.

### 5. Retestar somente desvios e pendências

Use a mesma versão do parecer e os mesmos alvos. O primeiro pedido abaixo mostra a seleção sem consultar a nuvem. O segundo inicia o reteste.

```text
/retestar Mostre a prévia de PC-42 versão 1.0 com o último relatório. Não execute consultas.
@validador Reteste os desvios e pendências de PC-42 versão 1.0 e gere o Word de evolução.
```

O agente usa o relatório mais recente da versão. Para escolher outra rodada, informe o nome exato do arquivo em `validacoes/`. A ferramenta seleciona os testes com desvio, inconclusivos ou não executados. **Cada nova consulta exige confirmação individual.** Testes conformes conservam a evidência e a data originais. Pendências manuais continuam sob revisão humana.

O novo Word compara os resultados, identifica correções confirmadas e desvios ainda abertos e mostra os próximos passos. Uma consulta recusada não encerra um desvio. Se não houver teste automático pendente, o comparativo é gerado sem consultar a nuvem. Veja [como escolher a base e interpretar a evolução](docs/documentos.md#reteste-seletivo).

## Consultas com autorização

Use o OpenCode interativo em máquina confiável. Instale somente as CLIs necessárias (`aws`, `az`, `gcloud`, `oci` ou `oc`). Faça a autenticação fora do chat com uma identidade de privilégios mínimos de leitura.

No terminal, crie a configuração privada. O comando preserva uma cópia já existente.

```bash
mkdir -p "$HOME/.config/cloud-security-opencode"
(umask 077 && cp -n exemplos/alvos.exemplo.json "$HOME/.config/cloud-security-opencode/alvos.json")
```

1. Edite `~/.config/cloud-security-opencode/alvos.json` fora do chat. Remova alvos não utilizados e substitua os valores fictícios. Nunca inclua senhas ou tokens. Consulte o [exemplo de configuração](exemplos/alvos.exemplo.json).
2. Use um alias por conta, região e recurso. Um marcador como `:bucket` resolve o nome localmente. Confira se o perfil e o recurso correspondem ao ambiente pretendido.
3. Em **outro terminal**, na raiz do clone, abra o confirmador e mantenha-o visível. Sem ele, nenhuma consulta é executada.

```bash
python3 .opencode/mcp/aprovar.py
```

4. Abra uma sessão nova e peça uma leitura, por exemplo `@aws Verifique aws-identidade no alvo auditoria.`
5. No OpenCode, escolha **Allow once** para encaminhar a chamada. Esse pedido mostra apenas o nome da ferramenta.
6. No confirmador, confira o alias e o comando completo. Digite `s` para executar somente aquela consulta. Qualquer outra resposta recusa. **Allow always** e um “sim” no chat não substituem essa etapa. Se mudar um alias, recuse o pedido pendente e revise o escopo.

Uma invocação pode paginar e gerar custos. O servidor verifica operações e parâmetros, reduz as respostas localmente e recusa comandos que não consegue validar. A cobertura excede os 12 atalhos e varia por CLI. O `@parecer` tem consultas bloqueadas. Leia os [limites e exemplos por provedor](docs/consultas.md) antes de usar dados reais.

## Agentes

| Agente | Quando chamar |
| --- | --- |
| [cloud-soc](.opencode/agents/cloud-soc.md) | Comece aqui quando o caso envolver mais de uma equipe. Coordena os especialistas e consolida conclusões |
| [@aws](.opencode/agents/aws.md) | Verificar acesso no IAM, exposição do S3 e auditoria com CloudTrail, GuardDuty e Security Hub |
| [@azure](.opencode/agents/azure.md) | Conferir identidades no Entra ID, atribuições de acesso, Azure Policy, Defender for Cloud e Sentinel |
| [@gcp](.opencode/agents/gcp.md) | Investigar permissões herdadas, Audit Logs, Security Command Center e perímetros de serviço |
| [@oci](.opencode/agents/oci.md) | Avaliar Oracle Cloud Infrastructure, compartimentos, Cloud Guard, redes, Object Storage e OKE |
| [@onprem](.opencode/agents/onprem.md) | Revisar OpenShift on-premises na nuvem privada AWS. Para a camada de infraestrutura, envolva também `@aws` |
| [@deteccao](.opencode/agents/deteccao.md) | Transformar uma suspeita em hipótese testável e avaliar falsos positivos |
| [@resposta](.opencode/agents/resposta.md) | Delimitar impacto de incidente e propor preservação, contenção e recuperação |
| [@governanca](.opencode/agents/governanca.md) | Associar evidências a controles e preparar decisões sobre riscos, exceções e indicadores |
| [@parecer](.opencode/agents/parecer.md) | Avaliar documentos e produzir o parecer Word e o roteiro JSON |
| [@validador](.opencode/agents/validador.md) | Validar a implantação ou retestar itens em aberto, com autorização por consulta e relatório Word |

## Comandos do dia a dia

Escreva o comando no chat e acrescente o contexto sanitizado. Para uma análise sem coleta, diga expressamente “não execute consultas”.

| Comando | O que informar | Entrega esperada |
| --- | --- | --- |
| `/laboratorio` | Nenhuma entrada adicional | Exercício de OpenShift com dados fictícios |
| `/triagem` | Alerta, horário, origem e escopo | Urgência, impacto provável e próxima decisão |
| `/hunt` | Hipótese, intervalo e fontes | Plano de investigação e explicações alternativas |
| `/kql` | Pergunta, tabela ou consulta Kusto | Consulta comentada, limites e teste negativo |
| `/telemetria` | Fonte, destino e último evento conhecido | Onde a coleta pode ter falhado e como confirmar |
| `/postura` | Ativos e configurações observadas | Desvios priorizados por exposição e impacto |
| `/acessos` | Identidade, função e recurso | Permissões efetivas, excessos e conflitos de função |
| `/iac` | Alteração sanitizada de infraestrutura como código | Riscos da mudança, mitigação e verificação após implantação |
| `/vulns` | Achados existentes e contexto dos ativos | Ordem de correção e critério de encerramento |
| `/oci` | Serviço Oracle e compartimento por alias | Avaliação de acesso, rede e auditoria na OCI |
| `/onprem` | Projeto, pod e mudança no cluster | Revisão das permissões, isolamento e auditoria no OpenShift |
| `/parecer` | Iniciativa, documentos, fase e aliases | Word com a recomendação e JSON com os testes |
| `/validar-projeto` | ID, versão e intenção de revisar ou executar | Revisão no chat ou relatório Word da execução local |
| `/retestar` | ID, versão e, se necessário, nome do relatório anterior | Prévia da seleção ou Word com a evolução das correções |
| `/controles` | Objetivo de segurança e evidência disponível | Associação a frameworks e lacunas de comprovação |
| `/risco` | Achados, prazos e exceções | Priorização e decisões para os responsáveis |
| `/turno` | Eventos, decisões e itens em aberto | Passagem de turno com responsáveis e prazos UTC |

## Skills

Os links abrem o procedimento usado pelo agente. Para conferir um resultado, consulte a skill correspondente e compare o escopo e as evidências solicitadas.

| Skill | O que orienta |
| --- | --- |
| [aws-cli](.opencode/skills/aws-cli/SKILL.md) | Confirmar conta, entrega do CloudTrail e bloqueios de acesso público no S3 |
| [azure-cli](.opencode/skills/azure-cli/SKILL.md) | Verificar assinatura, diagnóstico e eventos de gestão de um recurso |
| [gcp-cli](.opencode/skills/gcp-cli/SKILL.md) | Revisar filtros e destinos de logs em um projeto |
| [oci-cli](.opencode/skills/oci-cli/SKILL.md) | Delimitar leituras por perfil, região e compartimento Oracle |
| [oc-cli](.opencode/skills/oc-cli/SKILL.md) | Conferir contexto, projeto, permissões próprias e recursos no cluster |
| [seguranca-openshift](.opencode/skills/seguranca-openshift/SKILL.md) | Avaliar restrições de segurança dos pods, operadores, isolamento e recuperação |
| [kql](.opencode/skills/kql/SKILL.md) | Escrever e testar consultas para Microsoft Sentinel e Log Analytics |
| [hunting-cloud](.opencode/skills/hunting-cloud/SKILL.md) | Formular uma hipótese e procurar evidências que a sustentem ou refutem |
| [cobertura-logs](.opencode/skills/cobertura-logs/SKILL.md) | Medir atraso, ausência de eventos e retenção na cadeia de coleta |
| [resposta-incidentes](.opencode/skills/resposta-incidentes/SKILL.md) | Preservar evidências e propor ações de resposta e recuperação |
| [passagem-turno](.opencode/skills/passagem-turno/SKILL.md) | Organizar o que ocorreu, o que falta e quem assume cada ação |
| [postura-cloud](.opencode/skills/postura-cloud/SKILL.md) | Distinguir exposição efetiva de uma configuração potencialmente arriscada |
| [revisao-iam](.opencode/skills/revisao-iam/SKILL.md) | Verificar privilégios herdados, acessos temporários e segregação de funções |
| [revisao-iac](.opencode/skills/revisao-iac/SKILL.md) | Avaliar mudanças em Terraform, CloudFormation, Bicep e Kubernetes |
| [vulnerabilidades](.opencode/skills/vulnerabilidades/SKILL.md) | Priorizar achados existentes pela versão afetada, exposição e criticidade |
| [controles-cloud](.opencode/skills/controles-cloud/SKILL.md) | Relacionar evidências ao NIST CSF 2.0, CSA CCM e CIS |
| [gestao-riscos](.opencode/skills/gestao-riscos/SKILL.md) | Acompanhar riscos residuais, exceções, responsáveis e vencimentos |
| [parecer-cloud](.opencode/skills/parecer-cloud/SKILL.md) | Converter requisitos de segurança em condições e testes rastreáveis |
| [validacao-cloud](.opencode/skills/validacao-cloud/SKILL.md) | Comparar a implantação com o parecer e documentar desvios e retestes |

## Ferramentas internas

O agente escolhe a ferramenta. No uso normal, basta indicar a tarefa, o escopo e se deseja executar ou apenas revisar.

| Ferramenta | Função |
| --- | --- |
| `documentos_ler_anexo` | Lê uma parte do documento ou imagem indicado em `local/iniciativas/` |
| `documentos_emitir_parecer` | Confere os vínculos entre riscos e testes e grava o par Word e JSON sem sobrescrever versões |
| `documentos_ler_emissao` | Recupera o par local e gera uma referência para detectar mudanças durante a validação |
| `consulta_validar_emissao` | Executa o JSON do par revisado com autorização por consulta e grava o Word de resultados |
| `documentos_ler_reteste` | Confere o relatório anterior e identifica os testes em aberto sem executar consultas |
| `consulta_retestar_emissao` | Repete os testes automáticos em aberto e gera um Word comparativo, com autorização por consulta |
| `consulta_validar_roteiro` | Avalia um JSON avulso, sem o Word de origem, e retorna os resultados no chat |
| `consulta_cli` | Prepara uma leitura com argumentos específicos para uma das cinco CLIs |
| `consulta_cloud` | Usa um dos [12 atalhos de consulta](docs/consultas.md#atalhos-de-consulta_cloud) com escopo e resumo predefinidos |

## Painel de gestão

No terminal, com Python 3.10 ou superior, calcule as métricas do [inventário fictício](exemplos/painel.json). O painel usa um registro por ativo e controle e não consulta a nuvem.

```bash
python3 scripts/painel.py exemplos/painel.json --corte 2026-01-12
```

O exemplo tem cinco avaliações aplicáveis, quatro concluídas e duas conformes. A cobertura é de 80% e o atendimento entre os avaliados é de 50%. O [guia do painel](docs/painel.md) explica os denominadores, prazos e exceções.

## Materiais de apoio e manutenção

| Item | Uso |
| --- | --- |
| [AGENTS.md](AGENTS.md) e [opencode.json](opencode.json) | Instruções comuns, agente principal e permissões do projeto |
| [Agentes](.opencode/agents), [comandos](.opencode/commands) e [skills](.opencode/skills) | Personalizar especialistas, entradas do chat e procedimentos |
| [Servidores MCP](.opencode/mcp) | Revisar as ferramentas, autorizações, validação de parâmetros e tratamento dos resultados |
| [Consultas KQL](consultas/kql) | Exemplos de laboratório, entradas no Entra ID, alterações de função, eventos AWS e atraso dos logs |
| [Modelos de registro](modelos) | Estruturas para incidente, hunting, achado, controle, exceção, turno, parecer e validação |
| [Controles](docs/controles.md) e [fontes técnicas](docs/fontes.md) | Conferir o NIST CSF 2.0, o CSA CCM v4.1 e referências dos provedores |
| [Exemplos](exemplos) | Casos fictícios para experimentar sem dados da organização |
| [Processamento de documentos](scripts/documentos) | Ler anexos e gerar arquivos locais com as [dependências Python](requirements-parecer.txt) |
| [Gerador de referências](scripts/gerar_referencia.py) | Atualizar os índices de operações de leitura durante a manutenção do projeto |
| [Testes](tests) e [guia de validação](docs/validacao.md) | Verificar permissões, documentos, resultados e compatibilidade com o OpenCode |

## Privacidade e limites

**Use apenas dados sanitizados.** A pasta `local/` é ignorada pelo Git. O conteúdo lido, imagens, aliases e resumos podem permanecer no histórico da sessão e seguir para o provedor do modelo. Não envie credenciais, identificadores reais, logs brutos, arquivos de estado ou dados pessoais. Guarde evidências oficiais em sistemas autorizados.

O perfil do kit desativa o compartilhamento de sessões e snapshots e bloqueia por padrão shell, escrita geral e acesso à web. As ferramentas documentais gravam somente nas pastas previstas. Confira as permissões efetivas após atualizar modelos, servidores MCP ou configurações administrativas. Os agentes propõem correções. A equipe responsável decide e executa as mudanças pelo processo aprovado.

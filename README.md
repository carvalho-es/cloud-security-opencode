# Cloud Security para OpenCode

Kit em português para investigar alertas, revisar postura e organizar a gestão de riscos em AWS, Azure, Google Cloud, Oracle Cloud Infrastructure e Red Hat OpenShift on-premises na nuvem privada AWS. O coordenador `cloud-soc` reúne especialistas por plataforma, detecção, resposta a incidentes e governança.

**Comece com um caso fictício.** Um pod passou a usar uma SCC diferente durante uma atualização aprovada. A auditoria parou de chegar ao SIEM e o turno está acabando. O comando `/laboratorio` abre esse caso sem exigir conta de nuvem.

## Primeiro uso

Com [OpenCode](https://opencode.ai/docs/) instalado e um modelo aprovado para o tipo de dado que será tratado, execute na raiz do clone.

```bash
git clone https://github.com/carvalho-es/cloud-security-opencode.git
cd cloud-security-opencode
opencode
```

Escolha o modelo com `/models`, confirme o agente `cloud-soc` e digite `/laboratorio`. Compare a resposta com os [critérios do exercício](docs/validacao.md). Para outro teste, abra uma sessão nova e use uma das entradas abaixo.

```text
/postura Leia exemplos/multicloud.md e priorize o que precisa de correção.
/kql Explique consultas/kql/laboratorio.kql e proponha um teste negativo.
/hunt Como distinguir falha de coleta de ausência de atividade em uma conta AWS?
/risco Resuma exemplos/painel.json em 2026-01-12 para o comitê.
/oci Como verificar se o Cloud Guard cobre o compartment do projeto?
/onprem Como avaliar se uma NetworkPolicy realmente isola o pod?
@azure Que evidência falta para confirmar o resultado de uma alteração RBAC?
```

## Parecer de segurança para nuvem pública

Para habilitar a emissão, prepare o ambiente uma vez na raiz do projeto com Python 3.10 ou superior.

```bash
python3 -m venv local/venv-parecer
local/venv-parecer/bin/python -m pip install -r requirements-parecer.txt
mkdir -p local/iniciativas
```

Coloque cópias sanitizadas dos PDFs, documentos Word e diagramas em `local/iniciativas/`. O conteúdo lido pode chegar ao modelo escolhido. Use um modelo autorizado com visão para interpretar imagens. Confira os [formatos, limites e exemplos de emissão](docs/documentos.md).

Use `/parecer` com a solicitação sanitizada. O agente entrega a recomendação, as permissões e vedações propostas, os riscos, as medidas de tratamento e um roteiro versionado. Os arquivos `parecer.docx` e `roteiro.json` ficam juntos em `local/pareceres/<ID>/v<versão>/`, fora do Git. A emissão não realiza consultas. Para conferir a implantação, use `/validar-projeto` com a versão revisada. O agente avalia as respostas e aponta o que ainda exige comprovação humana.

```text
/parecer Analise pedido.pdf, requisitos.docx e rede.drawio. Emita PC-42 versão 1.0 em Word com o roteiro JSON.
/validar-projeto Revise a emissão local PC-42 versão 1.0 sem executar consultas.
/parecer Um parceiro precisa ler relatórios internos em S3 durante 30 dias. A equipe propõe um link público e uma chave compartilhada. Avalie a proposta e indique uma alternativa.
/validar-projeto Simule a revisão de exemplos/parecer.md e exemplos/roteiro.json sem acessar a nuvem.
```

Consulte o [guia do parecer e da validação](docs/parecer.md), o [parecer fictício](exemplos/parecer.md) e o [roteiro JSON](exemplos/roteiro.json).

## Qual especialista chamar?

| Agente | Quando usar |
| --- | --- |
| [cloud-soc](.opencode/agents/cloud-soc.md) | Coordenar um caso entre plataformas, reconciliar fontes e definir a próxima decisão |
| [@aws](.opencode/agents/aws.md) | IAM, Organizations, CloudTrail, S3, GuardDuty e Security Hub CSPM |
| [@azure](.opencode/agents/azure.md) | Entra ID, Azure RBAC, Policy, Defender for Cloud e Sentinel |
| [@gcp](.opencode/agents/gcp.md) | Hierarquia IAM, Audit Logs, Security Command Center e VPC Service Controls |
| [@oci](.opencode/agents/oci.md) | Oracle Cloud Infrastructure, IAM, compartments, Cloud Guard, VCN, Audit, Object Storage e OKE |
| [@onprem](.opencode/agents/onprem.md) | OpenShift on-premises em nuvem privada AWS, SCC, RBAC, rede, auditoria, Compliance Operator e infraestrutura |
| [@deteccao](.opencode/agents/deteccao.md) | Hunting, KQL, qualidade do sinal e falsos positivos |
| [@resposta](.opencode/agents/resposta.md) | Impacto, preservação, contenção proposta e recuperação |
| [@governanca](.opencode/agents/governanca.md) | Controles, indicadores, risco residual e exceções |
| [@parecer](.opencode/agents/parecer.md) | Analisar iniciativas e propor condições de segurança com testes rastreáveis |
| [@validador](.opencode/agents/validador.md) | Comparar a implantação com o roteiro e documentar desvios e pendências |

## Rotinas do turno

| Comandos | Entrega esperada |
| --- | --- |
| `/parecer` · `/validar-projeto` | Parecer, roteiro de testes e relatório de aderência |
| `/triagem` · `/turno` | Linha do tempo, urgência, próximos responsáveis e prazos |
| `/hunt` · `/kql` · `/telemetria` | Hipótese, consulta, contraexemplo e lacunas de cobertura |
| `/postura` · `/acessos` · `/oci` · `/onprem` | Critério, configuração efetiva, alcance e reteste |
| `/iac` · `/vulns` | Mudanças prioritárias, impacto e validação da correção |
| `/controles` · `/risco` | Evidência por controle, exceções e decisões executivas |
| `/laboratorio` | Exercício guiado de OpenShift com dados sintéticos |

As [19 skills](.opencode/skills) incluem roteiros de leitura com [AWS CLI](.opencode/skills/aws-cli/SKILL.md), [az](.opencode/skills/azure-cli/SKILL.md), [gcloud](.opencode/skills/gcp-cli/SKILL.md), [oci](.opencode/skills/oci-cli/SKILL.md) e [oc](.opencode/skills/oc-cli/SKILL.md). Peça ao especialista o procedimento para um recurso conhecido. Os onze agentes podem usar [consultas de leitura com aprovação individual](docs/consultas.md). A ferramenta `consulta_cli` aceita argumentos estruturados para AWS, Azure, Google Cloud, Oracle Cloud e OpenShift. Os 12 atalhos de `consulta_cloud` continuam disponíveis.

O plugin valida o comando e os parâmetros antes de pedir autorização. Operações desconhecidas, opções de escrita, troca de contexto e acesso a credenciais ficam fora da interface. Nem toda consulta das CLIs é reconhecida. A identidade local precisa ter somente os privilégios de leitura necessários.

Após configurar os aliases locais, experimente `@aws Consulte aws-trilha no alvo auditoria`. Confira a operação e o alias no pedido do OpenCode. Escolha **Allow once** para uma única execução. A opção **Allow always** não executa a consulta. A próxima chamada exige nova aprovação.

- [Consultas KQL](consultas/kql) com [guia de interpretação](.opencode/skills/kql/SKILL.md) para Entra, Azure RBAC, CloudTrail e frescor de eventos.
- [NIST CSF 2.0 e CSA CCM v4.1](docs/controles.md) com associações por objetivo, exemplos de prova e referências a CIS, ATT&CK e NIST SP 800-61 Rev. 3.
- [Modelos de registro](modelos) para incidente, hunting, achado, teste de controle, exceção e turno.
- [Painel local](docs/painel.md) em Python, sem dependências externas, para cobertura, atendimento, prazos e exceções.
- [Fontes técnicas](docs/fontes.md) e [testes para comparar modelos](docs/validacao.md).

## Modelos, privacidade e limites

A configuração não fixa provedor, modelo, temperatura ou chaves. Use um modelo que suporte chamadas de ferramentas para carregar skills e delegar. O formato de configuração é o do [OpenCode 1.x](https://opencode.ai/v1/docs/agents/), testado com a CLI 1.19.6. Para outras versões, consulte o [guia de migração](https://opencode.ai/docs/migrate-v1/) e revalide as permissões antes de usar. Para comparar modelos use sessões novas com as mesmas entradas sintéticas.

O [perfil do projeto](opencode.json) desativa o compartilhamento de sessões e snapshots, restringe a ferramenta read aos materiais do kit e bloqueia por padrão shell, escrita, web e ferramentas não listadas. Apenas o coordenador do kit delega aos dez especialistas. Revise as [instruções comuns](AGENTS.md) e a configuração efetiva do seu ambiente. Políticas administrativas, plugins, agentes externos e configurações locais podem alterar o comportamento.

**Use somente dados sanitizados.** O conteúdo da sessão pode ser enviado ao provedor do modelo e persistir no computador. As permissões de ferramentas e o `.gitignore` não impedem esse fluxo. Não anexe logs brutos, IDs reais, credenciais, arquivos de estado ou dados pessoais. Mantenha evidências e registros operacionais em sistemas autorizados fora do clone público.

As consultas são pontos de partida. Confirme schemas, escopo, custos e janelas antes de qualquer uso real. O analista é responsável pela validação de conclusões, escalonamento e aprovação de mudanças.

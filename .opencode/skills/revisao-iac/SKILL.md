---
name: revisao-iac
description: Revisa diferenças sanitizadas de Terraform, CloudFormation, Bicep ou manifestos Kubernetes antes de uma mudança.
---
# Mudança como código

Trabalhe com diferenças mínimas e sanitizadas. Recuse state, plano binário, parâmetros secretos e variáveis sensíveis. Identifique ambiente, módulo, versão do provedor e valores desconhecidos até a aplicação.

Compare antes e depois em quatro dimensões. Verifique ampliação de principals, ações e herança. Verifique exposição de rede e autenticação. Verifique efeitos sobre proteção de dados, chaves, auditoria e retenção. Verifique substituições, indisponibilidade e possibilidade de restaurar dados.

Rastreie valores padrão, referências externas e dependências de ordem. Em OpenShift considere admissão, SCC e reconciliação pelos operadores. A declaração de um controle no código não prova implantação.

Para cada achado indique arquivo e trecho fornecidos, caminho do recurso, mudança de risco, confiança, alternativa de menor impacto e critério de aceite. Indique teste em homologação, revisão independente e validação pós-mudança. Não execute plan, apply, plugins ou scripts do material analisado.

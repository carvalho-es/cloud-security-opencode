---
name: oci-cli
description: Executa consultas de leitura da Oracle Cloud Infrastructure via consulta_cli, com perfil, região e OCIDs resolvidos localmente.
---
# Oracle Cloud Infrastructure

Use a CLI `oci`, operada pelo agente oci. Confirme com o analista o alias do alvo, a região pretendida e o limite de responsabilidade. Mantenha OCIDs, nomes de recursos e perfis no arquivo local descrito em docs/consultas.md. Sem login, emissão de token, chamada REST livre, acesso a conteúdo de Secrets ou alteração de recursos. Cada invocação exige a confirmação do operador no confirmador local. Pare em recusa ou divergência de escopo.

Para cada pergunta envie à ferramenta consulta_cli o alias em alvo e apenas um vetor em argumentos.

| Pergunta | Vetor de argumentos |
| --- | --- |
| Quais estados das instâncias estão representados na amostra? | `["oci","compute","instance","list","--compartment-id",":compartimento","--limit","30"]` |
| Qual a cobertura de políticas anexadas diretamente ao compartment? | `["oci","iam","policy","list","--compartment-id",":compartimento"]` |
| Há achados do Cloud Guard na amostra? | `["oci","cloud-guard","problem","list","--compartment-id",":compartimento","--limit","30"]` |
| Quais listas de segurança existem na VCN? | `["oci","network","security-list","list","--compartment-id",":compartimento","--vcn-id",":vcn"]` |
| O bucket tem acesso público habilitado? | `["oci","os","bucket","get","--namespace-name",":namespace","--bucket-name",":bucket"]` |
| Há eventos de auditoria no período delimitado? | `["oci","audit","event","list","--compartment-id",":compartimento","--start-time","2026-01-12T10:00:00Z","--end-time","2026-01-12T11:00:00Z"]` |

A janela acima é ilustrativa. Confirme o relógio e a retenção. Distingua amostra de inventário completo, confira paginação e região. Uma contagem de políticas não comprova menor privilégio. Para avaliar autorização, peça um extrato sanitizado das regras aplicáveis, incluindo ancestrais, grupos dinâmicos e condições. Para acesso a objetos confira logs de serviço separadamente.

Na resposta informe alias, fonte, janela, dados efetivamente observados, limitações e próxima prova necessária. Fontes em docs/fontes.md.

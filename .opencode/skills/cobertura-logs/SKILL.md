---
name: cobertura-logs
description: Verifica cobertura de telemetria, ingestão, atraso, retenção e perda de evidências no SIEM.
---
# Da origem à consulta

Construa uma linha por escopo esperado e classe de evento. Obtenha o universo em inventário independente do SIEM. Distinga plano de controle, identidade, dados, rede e aplicação.

- AWS — trilha e seletores → destino S3 ou CloudWatch Logs → conector. Verifique conta, região, eventos de dados e hora da última entrega.
- Azure — Entra, Activity Log ou logs de recurso → categoria exportada → workspace e tabela. Confira filtros e retenção específicos.
- Google Cloud — tipo de Audit Log e serviço → roteamento, exclusões e sink → bucket de logs ou destino externo → acesso do leitor.
- OCI — compartimento, região e intervalo no Audit → logs do serviço para eventos de dados → encaminhamento e SIEM. Para Object Storage, confirme explicitamente a auditoria de objetos.
- OpenShift — origem de auditoria, infraestrutura ou aplicação → coletor e encaminhamento → destino. Confira perfil de auditoria, buffers e perda na saída.

Escolha evento benigno já conhecido no sistema de origem. Confronte mesmo ID e instante em cada salto. Meça atraso de ingestão menos origem, anotando relógios, percentis e tamanho da amostra. Separe recursos ociosos, falhas de emissão, falhas de entrega e visibilidade insuficiente.

Entregue matriz com último evento, retenção necessária e observada, saúde do conector e responsável. Calcule cobertura demonstrada como pares validados / pares aplicáveis esperados. Mantenha desconhecidos no denominador. Sem universo, informe somente contagens. Para repor uma fonte, defina validação de chegada e janela perdida a reconciliar.

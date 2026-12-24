---
name: vulnerabilidades
description: Prioriza vulnerabilidades já reportadas usando versão afetada, exposição, contexto de negócio, KEV e EPSS.
---
# Priorização de correções

Use apenas achados e inventários fornecidos. Confirme CVE, fonte, pacote e versão instalada, distribuição, digest em execução e data da coleta. Verifique o parecer do fornecedor, inclusive backports, componente afetado e versão corrigida. Separe imagem armazenada e carga ativa.

1. Avalie exposição do componente, privilégio necessário, controles compensatórios e impacto no serviço. Trate informação desconhecida como lacuna.
2. Registre CVSS com versão e fonte, presença no catálogo CISA KEV com data de consulta e EPSS datado, se fornecidos. EPSS estima probabilidade de exploração em 30 dias. Não é impacto nem evidência de exploração local. Ausência em KEV não implica segurança.
3. Antecipe para revisão urgente sinais de dano local ou combinação de exploração conhecida, versão confirmada e alcance relevante. Justifique exceções e dependências de atualização. Diferencie prazos aplicáveis de recomendações.
4. Agrupe por imagem base ou pacote corrigível, mantendo serviços afetados. Proponha piloto, validação funcional, reversão e confirmação do digest ou versão efetivamente em uso. Encerre com nova evidência do inventário.

Entregue fila com prioridade justificada, dono, janela e próxima verificação. Para sinal de incidente use resposta-incidentes. Fontes em docs/fontes.md.

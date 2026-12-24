# Do objetivo à evidência

Use o [NIST CSF 2.0](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=957258) para expressar resultados e comparar perfil atual e alvo. Use a [CSA Cloud Controls Matrix e CAIQ v4.1](https://cloudsecurityalliance.org/artifacts/cloud-controls-matrix-v4-1) para distribuir responsabilidades e formular perguntas sobre serviços em nuvem.

Esta tabela sugere associações por assunto. Não é uma equivalência oficial entre controles. Os códigos da CSA abaixo identificam domínios. Para atestar um item específico, confira controle, edição, aplicabilidade e evidência com o catálogo adotado.

| Função CSF | Resultado de referência | Domínio CCM | Pergunta de operação | Prova sugerida |
| --- | --- | --- | --- | --- |
| Governar | GV.RR-02 | GRC | Quem decide sobre risco residual? | Matriz de responsabilidades e última decisão aprovada |
| Identificar | ID.AM-02 | IVS | Há projeto ou cluster fora do inventário? | Reconciliação entre inventário e fonte independente |
| Identificar | ID.RA-01 | TVM | A versão afetada está em uso? | Parecer do fornecedor, digest e inventário |
| Identificar | ID.RA-06 | GRC | A resposta ao risco foi priorizada e acompanhada? | Plano, prazo, responsável e reteste |
| Proteger | PR.AA-05 | IAM | Há revisão de privilégios e segregação? | Política, concessão efetiva e amostra de recertificação |
| Proteger | PR.PS-01 | CCC | Como se verifica desvio da configuração? | Código aprovado e estado observado |
| Proteger | PR.PS-04 | LOG | O evento necessário chega à monitoração? | Evento correlacionado na origem e no destino |
| Detectar | DE.CM-09 | LOG | Uma alteração relevante na carga seria percebida? | Caso de teste aprovado e resultado da detecção |
| Responder | RS.MA-02 | SEF | O alerta foi validado e triado? | Linha do tempo, evidências e classificação |
| Recuperar | RC.RP-03 | BCR | A integridade foi verificada antes de restaurar? | Registro do teste e da validação independente |

## Exemplo de uso

O inventário declara 12 projetos que precisam de registro administrativo. Há configuração em 12 e evento correlacionado no destino em 9. O desenho abrange 12/12. A operação foi demonstrada em 9/12 (75%). Os outros três permanecem sem prova. Quais tiveram atividade no período? Verifique primeiro um evento conhecido na origem. A equipe de plataforma comprova emissão e encaminhamento, a de detecção valida ingestão e consulta. Registre PR.PS-04 e LOG como referências, com data e janela de reteste.

## Escolha de referências

- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) orientam critérios técnicos. Registre tecnologia, edição, nível, item e ressalvas do ambiente. Siga o perfil correspondente ao produto e à versão.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) orienta a integração da resposta a incidentes com a gestão de riscos. Envolva as seis funções, inclusive a melhoria após o caso.
- [MITRE ATT&CK Cloud](https://attack.mitre.org/matrices/enterprise/cloud/) ajuda a nomear comportamentos observados e oportunidades de detecção. Não derive uma nota de conformidade da quantidade de técnicas.
- Use os [guias de plataforma](fontes.md) para verificar a implementação. Em serviço gerenciado separe operação do provedor, configuração do cliente e controle compartilhado. Em nuvem privada explicite quem opera nós, rede, identidades, registro, storage e backups.

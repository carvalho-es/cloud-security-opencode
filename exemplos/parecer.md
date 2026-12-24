# PC-EXEMPLO · versão 1.0 · armazenamento de relatórios

**Caso fictício para simulação.** A equipe de dados quer disponibilizar relatórios internos a um parceiro por 30 dias em um bucket S3. Propõe um link público, uma chave compartilhada e a trilha administrativa existente. O time de plataforma informa que existe uma conta dedicada. A região, a classificação final dos relatórios e a retenção contratual ainda precisam de confirmação.

**Recomendação técnica desfavorável ao desenho apresentado.** Pode prosseguir um piloto isolado apenas com dados sintéticos e acesso privado. A produção permanece bloqueada. Uma proposta revisada deve confirmar classificação, região, contrato, retenção, identidade do parceiro e controles abaixo. O dono do risco decide após reavaliação. Estas condições são propostas para o caso.

## Regras e riscos

| Risco atual e fundamento | Regra proposta | Responsável e marco | Residual projetado |
| --- | --- | --- | --- |
| R01 alto. O link anônimo permite redistribuir relatórios sem controle de destinatário. | C01 permite piloto na conta dedicada confirmada. C02 veda acesso público. Exigir os quatro bloqueios do bucket e política privada. | Plataforma antes do piloto | Médio até revisar acessos delegados e pontos de acesso |
| R02 alto. Chaves compartilhadas dificultam atribuição e revogação. | C03 veda chave compartilhada. Permitir somente identidade federada, sessão curta, leitura do prefixo aprovado e expiração até o fim dos 30 dias. | IAM e dono dos dados antes do acesso externo | Médio pela possibilidade de cópias no parceiro |
| R03 alto. Uma trilha de gestão pode não registrar leitura de objetos. | C04 exige auditoria de dados para o bucket, entrega ao SIEM e retenção aprovada. | Detecção antes da produção e após mudança dos seletores | Baixo somente após testar entrega |
| R04 médio. Sobrescrita ou retenção indefinida aumenta o impacto de erros. | C05 condiciona produção a versionamento, recuperação testada e descarte inclusive das versões anteriores. | Dados e plataforma antes da produção | Médio até o primeiro ciclo comprovado de descarte |

Essas associações são orientativas. C01–C03 correspondem a PR.AA-05 e IAM. C04 se relaciona a PR.PS-04 e LOG. C05 se relaciona a RC.RP-03 e BCR. Reavaliar troca de parceiro, região, classificação, mecanismo de acesso ou extensão do prazo. Não há exceção aprovada.

## Como conferir

Use o [roteiro de oito testes](roteiro.json) como dado fictício. O alias auditoria representa uma conta, um bucket e uma trilha. Não execute este exemplo contra ativos reais.

| Testes | O que verificar | Tratamento |
| --- | --- | --- |
| T01 | A conta ativa coincide com a prevista. | Interromper se houver divergência. |
| T02 e T03 | Quatro bloqueios ativos e política não pública. | Bloquear piloto se houver exposição. Se faltar política ou permissão de leitura, fazer revisão manual. |
| T04 | Verificar cada principal autorizado, vínculo do parceiro, prefixo, expiração e permissões de pontos de acesso. | Exigir redução do escopo e nova revisão com IAM. |
| T05 e T06 | Conferir a trilha e correlacionar um evento de objeto já conhecido no destino. | Corrigir seleção ou entrega e repetir a correlação. |
| T07 e T08 | Confirmar versão ativa e examinar teste de recuperação com tempos medidos, retenção e descarte. | Condicionar produção à evidência e repetir o teste controlado com o custodiante. |

Uma simulação com T01, T02, T03 e T07 atendidos, T05 inativo e T04, T06 e T08 pendentes deixa quatro testes atendidos, um desvio e três pendências. A produção continua bloqueada mesmo com os quatro resultados positivos.

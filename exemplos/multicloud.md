# Caso fictício de cobertura

Corte em 12/01/2026 às 15h UTC. Para cada alvo, a política exige um evento administrativo conhecido na origem e no SIEM no intervalo de 24 horas. A tolerância de entrega é de 30 minutos. Os relógios estão sincronizados.

| Alvo | Evidência |
| --- | --- |
| AWS A | Evento A1 às 11h e mesmo ID no destino às 11h04. O conector registrou o mesmo ID duas vezes. |
| Azure B | Operação B1 às 12h, sem evento no destino. O leitor tem visibilidade confirmada e a pesquisa cobre toda a janela. |
| GCP C | Sink habilitado. O operador não teve acesso ao destino para verificar a entrega. |
| OpenShift D | Evento D1 às 13h e mesmo ID às 13h08 no destino. |

Produza a avaliação por alvo, as frações de cobertura e eficácia, a primeira hipótese a verificar e uma decisão para o dono de cada lacuna.

# Painel local de postura

Na raiz do clone, com Python 3.10 ou superior, execute fora do OpenCode.

```bash
python3 scripts/painel.py exemplos/painel.json --corte 2026-01-12
```

O [inventário fictício](../exemplos/painel.json) amplia o [caso multicloud](../exemplos/multicloud.md) com dois pares adicionais. Há cinco avaliações aplicáveis, quatro concluídas (80%), dois desvios e dois atendimentos (50% dos avaliados). Há um prazo vencido, uma exceção expirada e uma vigente.

## Como preparar a entrada

Crie um JSON local com uma linha lógica por par ativo/controle no estado da data de corte. Use somente aliases. O programa não consulta a nuvem, não acompanha histórico, não aceita outras colunas e produz apenas totais. Execute em ambiente separado dos dados originais.

| Campo | Interpretação |
| --- | --- |
| ativo, controle | Identificadores únicos em conjunto, sem distinção de maiúsculas. Inclua no alias a fronteira da conta, projeto ou cluster. |
| estado | atendido, desvio, desconhecido ou nao_aplicavel. Documente a justificativa do último no sistema de gestão. |
| prazo | Opcional para desvios. Data UTC da correção acordada. Ausência conta como desvio sem prazo. |
| excecao_ate | Opcional para desvios. Use só para aceites formalizados. O programa não verifica aprovações. |

Datas AAAA-MM-DD incluem todo o dia. O vencimento ocorre no dia seguinte. A exceção não apaga um desvio nem altera o prazo original. Os contadores podem se sobrepor. Um denominador vazio resulta em `null`.

A cobertura divide atendidos mais desvios pelo total aplicável. O atendimento divide atendidos pelos avaliados. Omissões do inventário inflam a cobertura, portanto inclua pares sem prova como desconhecidos. A presença de uma falha demonstrada conta como avaliação concluída. Meça separadamente a entrega bem-sucedida dos logs sobre todos os pares esperados.

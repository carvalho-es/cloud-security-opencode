---
description: Conferir a implantação, solicitar autorização por consulta e emitir relatório Word
agent: cloud-soc
---
Carregue a skill validacao-cloud. Encaminhe o pedido com ID e versão ao especialista validador. Para revisão ou simulação, peça apenas a leitura e a análise do par. Para execução integral explícita, peça que use documentos_ler_emissao e depois consulta_validar_emissao uma única vez. Para reteste seletivo, peça que confira o par e use documentos_ler_reteste e consulta_retestar_emissao. Respeite cada autorização. Nunca combine os dois fluxos. Devolva o caminho confirmado do relatório Word, os estados dos testes, as pendências e as correções propostas. Não duplique as chamadas. Para roteiro avulso, siga a orientação da skill.

Pedido do operador
$ARGUMENTS

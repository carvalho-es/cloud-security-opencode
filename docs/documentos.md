# Anexos, parecer em Word e roteiro em JSON

## Preparação

Use um clone confiável e um ambiente de trabalho restrito à equipe autorizada. Execute na raiz com Python 3.10 ou superior. O restante do kit funciona sem as bibliotecas de documentos.

```bash
python3 -m venv local/venv-parecer
local/venv-parecer/bin/python -m pip install -r requirements-parecer.txt
mkdir -p local/iniciativas
```

O plugin usa o Python de `local/venv-parecer` quando presente e tenta `python3` nos demais casos. O OCR opcional usa o executável Tesseract no PATH com o pacote de português (`por`) ou inglês (`eng`). Para Word binário antigo, disponibilize `antiword` no PATH ou exporte em DOCX.

**Antes de enviar** remova segredos, dados pessoais, identificadores reais e comentários sensíveis das cópias. Verifique figuras, metadados, caixas de texto, cabeçalhos e conteúdo oculto. Coloque em `local/iniciativas/` apenas os anexos autorizados para o caso. Prefira uma cópia isolada do projeto por equipe ou iniciativa. O Git ignora `local/`. Isso não impede que texto, imagens e resultados entrem no histórico de sessão e sejam enviados ao provedor do modelo. Escolha modelo, retenção e ambiente aprovados para o conteúdo.

## Uma emissão

Coloque, por exemplo, `pedido.pdf`, `requisitos.docx` e `rede.drawio` na pasta de entrada. No OpenCode indique apenas os nomes, sem caminhos, URLs ou prefixo `@`. Informe a fase a avaliar e os aliases já revisados, quando houver.

```text
/parecer Analise pedido.pdf, requisitos.docx e rede.drawio para o piloto. Compare as fronteiras de rede com os requisitos. Emita PC-42 versão 1.0 com as evidências, bloqueios e roteiro. Sem aliases disponíveis.
```

O agente `@parecer` lê os arquivos por partes, compara o pedido com a arquitetura e retorna a decisão proposta e os caminhos. Também pode trabalhar sobre uma solicitação escrita no chat. No exemplo, os caminhos são `local/pareceres/PC-42/v1.0/parecer.docx` e `local/pareceres/PC-42/v1.0/roteiro.json`. Uma nova emissão exige outra versão. Preserve o original para a conferência. Uma cópia editada exige nova revisão.

### Cobertura dos anexos

| Arquivo | Leitura disponível | O que conferir |
| --- | --- | --- |
| PDF | Texto por página. Modo visual gera uma imagem da página. Páginas com pouco texto acionam OCR em modo texto | Examine visualmente páginas com diagramas, colunas, tabelas complexas ou digitalizações. Confirme a legibilidade |
| Word DOCX | Parágrafos, tabelas, cabeçalhos, rodapés, notas e figuras em partes separadas | O número da parte não é página. Solicite PDF para SmartArt, formas sobrepostas, objetos ou paginação exata |
| Word DOC | Texto com antiword opcional | Exporte as figuras separadamente |
| PNG, JPEG, WebP | Imagem para modelo com visão ou OCR opcional | Confirme o sentido das setas e os limites das zonas. Use recortes para figuras densas |
| draw.io (`.drawio`) e Visio (`.vsdx`) | Nós, rótulos e conexões presentes no XML | Estilos e conexões visuais podem se perder. Peça PNG ou PDF se houver dúvida |
| SVG | Texto e coordenadas disponíveis | Solicite PNG para interpretar formas e caminhos |
| Mermaid e PlantUML | Código em `.mmd`, `.mermaid`, `.puml` ou `.plantuml` tratado como texto | Não há execução, inclusão externa ou renderização de código |

A leitura aceita arquivo regular de até 25 MiB, sem links e sem subpastas. Use nomes iniciados por letra ou número e evite caracteres especiais. Cada bloco textual tem até 12 mil caracteres. Pacotes ZIP têm limite de 1.500 entradas e 64 MiB descompactados. Imagens de entrada têm limite de 24 megapixels. Para material maior, protegido por senha ou com macros, forneça uma exportação sanitizada compatível. Revise avisos de truncamento, partes ilegíveis ou faltantes. O processamento local usa bibliotecas de terceiros. Mantenha-as atualizadas e faça a triagem dos anexos em ambiente isolado.

## Como o agente entrega o par

1. `ler_anexo` recebe `arquivo`, `parte` a partir de 1 e `modo` igual a `texto` ou `visual`. Confira `total`, `avisos` e, em DOCX, `partesTexto`. Use cada parte seguinte até concluir a cobertura. No modo visual, páginas PDF e imagens rasterizadas são anexos PNG. Se o modelo não receber a imagem, registre a lacuna e peça representação legível. Registre os nomes e localizadores das fontes em `fontes` e cite a evidência de cada risco no cenário ou na regra.
2. `emitir_parecer` recebe dois objetos. Passe o [relatório de exemplo](../exemplos/emissao.json) adaptado ao caso em `relatorio` e o [roteiro correspondente](../exemplos/roteiro.json) em `roteiro`. O [caso fictício](../exemplos/parecer.md) explica a análise. O exemplo automático pressupõe os alvos fictícios de teste. Não o execute contra ambientes reais.
3. Preencha os campos do relatório com texto simples. Indique a etapa e o ambiente em `escopo`, o fluxo em `arquitetura`, o dono de cada pendência em `lacunas` e as condições de revisão e exceção em `validade`. Use uma das quatro [decisões previstas](parecer.md). Cada risco precisa de uma ou mais regras. Cada regra aponta para um risco e usa `Permitido`, `Condicionado` ou `Vedado`. Descreva mitigação, origem da regra, responsável e marco. Cada teste deve ter um único `id` com verificação e reteste no relatório e o mesmo `id`, controle e risco em `roteiro.itens`.
4. A emissão confere o roteiro com o mesmo código de preparação do validador, sem acionar CLI. Para uma etapa automática, o alias precisa estar cadastrado em [alvos.json](consultas.md). Se não houver alias ou critério automático suficiente, descreva uma etapa manual verificável. Sem um roteiro válido, a ferramenta não publica o par. Verifique a coerência entre o critério textual e o teste antes de aprovar a versão.
5. ID e versão começam por letra ou número ASCII e admitem letras, números, ponto, sublinhado e hífen, até 48 caracteres, sem ponto final. Use versões como `1.0`. O par é gravado em uma pasta temporária e movido em conjunto ao destino. O Word inclui ID, versão, data UTC, decisão, riscos, regras e quadro de testes editáveis. O JSON contém apenas o roteiro aceito por `validar_roteiro`.

## Conferência posterior

```text
/validar-projeto Revise a emissão local PC-42 versão 1.0. Aponte lacunas sem executar o roteiro.
```

O `@validador` chama `ler_emissao` com `parecer`, `versao` e `parte`, confere todas as partes do Word e recupera o roteiro. A ferramenta compara uma referência do JSON armazenada no documento para detectar trocas acidentais. Essa conferência não autentica a autoria nem detecta edições no texto do Word. Guarde os dois arquivos no sistema de gestão autorizado.

Só depois da revisão, solicite explicitamente a [validação da implantação](parecer.md). Cada chamada de CLI continua exigindo **Allow once**. Uma simulação não consulta os ambientes. A decisão formal e o encerramento de testes manuais cabem aos responsáveis designados.

## Relatório de validação

Após revisar o escopo, a versão, a implantação e os aliases privados, peça ao agente que execute o roteiro. Substitua o exemplo pela sua emissão já revisada.

```text
@validador Execute o roteiro da emissão local PC-42 versão 1.0 no alias auditoria. Gere o relatório Word.
```

A ferramenta `ler_emissao` devolve uma `referencia` do conteúdo do Word e do roteiro. O agente passa essa referência, o ID e a versão a `validar_emissao`. As ferramentas comparam o par antes das consultas e novamente ao gravar o relatório. O executor lê o JSON local, valida todas as etapas e pede **Allow once** separadamente para cada consulta. As evidências chegam ao gerador direto do executor. A ferramenta não aceita do modelo um roteiro substituto ou resultados prontos.

O arquivo `local/pareceres/<ID>/v<versão>/validacoes/validacao-<UTC>-<identificador>.docx` preserva os relatórios anteriores. O documento inclui a janela de avaliação, a contagem dos [estados](parecer.md), os testes, riscos, controles, aliases e a comparação dos campos permitidos. A seta vai do valor exigido ao observado. A hora indica o fim da coleta. O relatório usa as condições, os donos e os critérios de reteste do parecer. Não inclui saídas brutas das CLIs ou os valores privados resolvidos pelo plugin.

- Na recusa, falha de consulta ou divergência de identidade, a sequência para. O Word registra a cobertura parcial e distingue os testes seguintes das revisões manuais.
- Sem testes automáticos, o relatório contém as evidências a obter com os responsáveis. Nenhuma CLI é acionada.
- Em erro de gravação ou alteração do par após a coleta, confira os resultados retornados no chat. Não repita consultas sem novo pedido. O encerramento forçado da sessão pode impedir a gravação.
- O relatório é uma proposta técnica. Encaminhe os desvios aos responsáveis, registre as evidências manuais e solicite nova validação após mudanças aprovadas.

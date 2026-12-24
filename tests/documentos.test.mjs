import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { createDocuments } from "../.opencode/lib/documentos.mjs"

const sample = name => JSON.parse(readFileSync(new URL("../exemplos/" + name + ".json", import.meta.url)))
const agent = { agent: "parecer", abort: new AbortController().signal }
const input = () => ({ relatorio: sample("emissao"), roteiro: sample("roteiro") })

test("parecer compila o roteiro sem consultar o provedor e bloqueia plano inválido", async () => {
  let calls = 0
  const { tool } = createDocuments(async () => sample("alvos.exemplo"), async (op, args) => {
    assert.equal(op, "emitir_parecer")
    calls++
    return { testes: args.roteiro.itens.length }
  })
  const request = input()
  assert.equal(JSON.parse(await tool.emitir_parecer.execute(request, agent)).testes, 8)
  request.roteiro.itens[2].argumentos[2] = "delete-bucket"
  assert.match(await tool.emitir_parecer.execute(request, agent), /Falha/)
  assert.equal(calls, 1)
})

test("roteiro manual dispensa alvos e o agente de emissão não reabre documentos", async () => {
  const { tool } = createDocuments(async () => assert.fail(), async () => ({ testes: 1 }))
  const request = input()
  request.roteiro.itens = [request.roteiro.itens[3]]
  assert.equal(JSON.parse(await tool.emitir_parecer.execute(request, agent)).testes, 1)
  assert.match(await tool.ler_emissao.execute({}, agent), /não autorizada/)
  assert.match(await tool.emitir_parecer.execute(request, { agent: "validador" }), /não autorizada/)
})

test("a figura segue como anexo e não como texto para o modelo", async () => {
  const { tool } = createDocuments(undefined, async () => ({ imagem: "AAAA", texto: "diagrama" }))
  const args = { arquivo: "rede.png", parte: 1, modo: "visual" }
  const result = await tool.ler_anexo.execute(args, agent)
  assert.equal(result.attachments[0].url, "data:image/png;base64,AAAA")
  assert.deepEqual(JSON.parse(result.output), { texto: "diagrama" })
  assert.match(await tool.ler_anexo.execute(args, { agent: "cloud-soc" }), /não autorizada/)
})

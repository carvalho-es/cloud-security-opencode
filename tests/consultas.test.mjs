import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync, mkdtempSync, writeFileSync, rmSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { createPlugin } from "../.opencode/lib/consulta.mjs"
import { operations, prepare, run } from "../.opencode/lib/provedores.mjs"

const targets = JSON.parse(readFileSync(new URL("../exemplos/alvos.exemplo.json", import.meta.url)))
const request = { operacao: "aws-identidade", alvo: "auditoria" }

function fixture() {
  const calls = []
  const prompts = []
  const plugin = createPlugin(async () => targets, async plan => { calls.push(plan); return "ok" })
  const send = (type, properties) => plugin.event({ event: { type, properties } })
  const query = (reply, args = request, sessionID = "A") => {
    const ctrl = new AbortController()
    return plugin.tool.consulta_cloud.execute(args, {
      sessionID, abort: ctrl.signal,
      async ask(input) {
        prompts.push(input)
        assert.deepEqual(input.always, [])
        assert.match(input.permission, /auditoria.*aws sts get-caller-identity/)
        if (reply === "silent") return
        if (reply === "error") throw new Error("negado")
        const id = "id-" + prompts.length
        await send("permission.asked", { ...input, id, sessionID })
        if (reply === "cancel") ctrl.abort()
        await send("permission.replied", {
          sessionID: reply === "wrong-session" ? "B" : sessionID,
          requestID: reply === "wrong-id" ? "outra" : id,
          reply: ["wrong-id", "wrong-session", "cancel"].includes(reply) ? "once" : reply,
        })
      },
    })
  }
  return { query, calls, prompts }
}

test("cada confirmação serve para uma única chamada", async () => {
  const { query, calls, prompts } = fixture()
  for (const answer of ["once", "reject", "always", "once"]) await query(answer)
  assert.equal(calls.length, 2)
  assert.equal(new Set(prompts.map(p => p.metadata.consultaID)).size, 4)
  assert.equal(calls[0].bin, "aws")
})

test("só executa com confirmação vinculada e sem cancelamento", async () => {
  const { query, calls } = fixture()
  await Promise.all(["silent", "wrong-id", "wrong-session", "error", "cancel"].map(answer => query(answer)))
  assert.equal(calls.length, 0)
})

test("rejeita verbos, flags, alvos e provedores inválidos antes da autorização", async () => {
  const { query, calls, prompts } = fixture()
  for (const patch of [
    { operacao: "aws-delete-bucket" }, { operacao: "onprem-pod" }, { operacao: "__proto__" },
    { alvo: "inexistente" }, { alvo: "auditoria; echo teste" }, { flags: "--debug" },
    { operacao: "aws-trilha && echo teste" }, { alvo: "../auditoria" },
  ]) await query("once", { ...request, ...patch })
  assert.equal(prompts.length, 0)
  assert.equal(calls.length, 0)
  assert.throws(() => prepare("aws-trilha", { ...targets.auditoria, trilha: "--debug" }))
  assert.throws(() => prepare("aws-trilha", { ...targets.auditoria, trilha: "file:///teste" }))
  assert.throws(() => prepare("azure-atividade", { ...targets["assinatura-lab"], assinatura: "11111111-1111-1111-1111-111111111111" }))
})

test("catálogo de leitura e projeções para os quatro provedores", () => {
  const known = {
    "aws-identidade": ["aws sts get-caller-identity", { Account: "000000000000", Arn: "privado" }, { contaConfere: true }],
    "aws-trilha": ["aws cloudtrail get-trail-status", { IsLogging: true, LatestDeliveryError: "privado" }, { ativa: true, erroEntrega: true, ultimaEntrega: null }],
    "aws-seletores": ["aws cloudtrail get-event-selectors", { EventSelectors: [{ DataResources: ["privado"] }] }, { basicos: 1, avancados: 0, basicosComEventosDeDados: 1 }],
    "aws-bucket": ["aws s3api get-public-access-block", { PublicAccessBlockConfiguration: { BlockPublicAcls: true } }, { bloquearACL: true, ignorarACL: null, bloquearPolitica: null, restringirBucket: null }],
    "azure-conta": ["az account show", { id: targets["assinatura-lab"].assinatura, state: "Enabled" }, { assinaturaConfere: true, estado: "Enabled" }],
    "azure-diagnostico": ["az monitor diagnostic-settings list", { value: [{ workspaceId: "privado" }] }, { configuracoes: 1, comWorkspace: 1, comLogsAtivos: 0 }],
    "azure-atividade": ["az monitor activity-log list", [{ status: { value: "Failed" } }], { eventos: 1, limiteAtingido: false, falhas: 1 }],
    "gcp-sink": ["gcloud logging sinks describe", { filter: "privado" }, { desativado: false, exclusoes: 0, possuiFiltro: true }],
    "gcp-iam": ["gcloud logging read", [{ protoPayload: { status: { code: 7 } } }], { eventos: 1, limiteAtingido: false, erros: 1 }],
    "onprem-pod": ["oc get pod", "privado|false", { scc: "outro ou ausente", hostNetwork: false }],
    "onprem-rota": ["oc get route", "edge|Redirect", { tls: "edge", http: "Redirect" }],
    "onprem-rede": ["oc get networkpolicy", "xxx", { politicas: 3 }],
  }
  assert.deepEqual(Object.keys(operations).sort(), Object.keys(known).sort())
  for (const [operation, [command, input, summary]] of Object.entries(known)) {
    const target = Object.values(targets).find(t => operation.startsWith(t.provedor + "-"))
    const plan = prepare(operation, target)
    const words = command.split(" ")
    assert.equal(plan.bin, words.shift())
    const pos = plan.bin === "oc" ? 4 : 0
    assert.deepEqual(plan.args.slice(pos, pos + words.length), words)
    assert.deepEqual(plan.summarize(input), summary)
  }
})

test("executa CLI simulada e descarta saída bruta e erros", { skip: process.platform === "win32" }, async () => {
  const dir = mkdtempSync(join(tmpdir(), "cloud-cli-"))
  const plan = prepare("aws-identidade", targets.auditoria)
  const path = process.env.PATH
  try {
    process.env.PATH = dir
    const bin = join(dir, "aws")
    writeFileSync(bin, `#!/bin/sh
echo '{"Account":"000000000000","Arn":"privado"}'
`, { mode: 0o700 })
    const signal = new AbortController().signal
    const output = await run(plan, signal)
    assert.equal(JSON.parse(output).resumo.contaConfere, true)
    assert.doesNotMatch(output, /privado|000000000000/)
    writeFileSync(bin, "#!/bin/sh\necho privado >&2\nexit 1\n")
    const failure = await run(plan, signal)
    assert.match(failure, /sem resultado/)
    assert.doesNotMatch(failure, /privado/)
  } finally {
    process.env.PATH = path
    rmSync(dir, { recursive: true, force: true })
  }
})

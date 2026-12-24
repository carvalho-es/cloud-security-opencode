import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { prepareCLI, summarize } from "../.opencode/lib/cli.mjs"
import { createPlugin } from "../.opencode/lib/consulta.mjs"
import { compile, validate } from "../.opencode/lib/roteiro.mjs"

const read = name => JSON.parse(readFileSync(new URL("../exemplos/" + name, import.meta.url)))
const targets = read("alvos.exemplo.json")
const script = read("roteiro.json")
const [aws, azure, gcp, onprem, oci] = Object.values(targets)
const args = { alvo: "auditoria", argumentos: ["aws", "ec2", "describe-instances"] }

test("reconhece serviços, grupos aninhados, CRDs, seletores e parâmetros privados", () => {
  for (const [target, command] of [
    [aws, "aws ec2 describe-instances --filters Name=instance-state-name,Values=running"],
    [aws, "aws iam list-roles --max-items=50"],
    [aws, "aws s3 ls"],
    [aws, "aws s3api get-bucket-encryption --bucket :bucket"],
    [aws, "aws cloudtrail lookup-events"], [aws, "aws guardduty list-detectors"],
    [azure, "az vm list --show-details"], [azure, "az network nsg list"],
    [azure, "az monitor activity-log list --resource-id :recurso"],
    [gcp, "gcloud projects get-iam-policy :projeto"], [gcp, "gcloud logging read severity=ERROR --limit 10"],
    [gcp, "gcloud compute firewall-rules list"], [gcp, "gcloud container clusters list"],
    [onprem, "oc get rotinas.exemplo.invalid --selector app=teste"], [onprem, "oc describe deployment app"],
    [onprem, "oc logs :pod --tail=50"], [onprem, "oc auth can-i get pods"], [onprem, "oc adm top pods"],
  ]) {
    const argv = command.split(" ")
    const plan = prepareCLI(argv, target)
    assert.equal(plan.bin, argv[0])
    assert.deepEqual(JSON.parse(plan.label), argv)
    assert.doesNotMatch(plan.label, /bucket-exemplo|pod-exemplo|projeto-exemplo/)
  }
  const plan = prepareCLI(["az","monitor","log-analytics","query","--workspace",":lab","--analytics-query","AzureActivity | count"], { ...azure, valores: { lab: "privado" } })
  assert.ok(plan.args.includes("privado"))
  assert.ok(!plan.label.includes("privado"))
})

test("bloqueia mutações, credenciais, troca de contexto, arquivos e execução indireta", () => {
  for (const [t, commands] of [
    [aws, ["aws s3 rm", "aws iam create-user", "aws iam list-users --endpoint-url x", "aws sts get-session-token",
      "aws secretsmanager get-secret-value", "aws ec2 describe-instances --profile x", "aws s3api get-object",
      "aws ec2 describe-instances --filters file://local", "aws ec2 describe-instances --filters=abc;echo",
      "aws ec2 describe-instances --max-items -1", "aws ec2 describe-instances --debug", "aws iam list-users --output text",
      "aws ec2 describe-instances --filters --profile", "aws unknown get-thing", "az vm list"]],
    [azure, ["az vm delete list", "az rest", "az aks get-credentials", "az account get-access-token",
      "az storage account keys list", "az vm list --subscription x", "az vm show --name @local", "az keyvault secret show"]],
    [gcp, ["gcloud projects delete list", "gcloud compute instances list --flags-file doc", "gcloud projects describe outro",
      "gcloud container clusters get-credentials", "gcloud logging read --account=x", "gcloud auth print-access-token",
      "gcloud compute instances list --impersonate-service-account x", "gcloud secrets versions access latest"]],
    [onprem, ["oc get secret", "oc get secrets.v1", "oc get pods --raw /", "oc exec pod", "oc get pods -o yaml",
      "oc apply -f local", "oc get pods --context x", "oc whoami --show-token", "oc describe cm", "oc get pods --as admin"]],
  ]) for (const command of commands) assert.throws(() => prepareCLI(command.split(" "), t), command)
  for (const invalid of ["x\ny", "$(id)", "abc|cat", "a&&b", "fileb://x", "--", "x\u202e"]) {
    assert.throws(() => prepareCLI([...args.argumentos, "--filters", invalid], aws))
  }
})

test("resumo não serializa texto, identificadores ou dados arbitrários", () => {
  const result = summarize({ items: [{ name: "privado", status: "Running", env: { enabled: true } }],
    Secret: "privado", publicNetworkAccess: "texto privado", allowBlobPublicAccess: false })
  assert.deepEqual(result.ocorrencias, { "status=running": 1, "allowblobpublicaccess=false": 1 })
  assert.equal(result.allowBlobPublicAccess, false)
  assert.doesNotMatch(JSON.stringify(result), /privado|Secret|env/)
})

const simulated = {
  T01: { contaConfere: true }, T02: script.itens[1].esperado,
  T03: { "PolicyStatus.IsPublic": false }, T05: { ativa: false, erroEntrega: false }, T07: { Status: "Enabled" },
}

function session(answers, document, agent = "validador") {
  const prompts = [], calls = []
  const plugin = createPlugin(async () => targets, async plan => {
    const prompt = prompts.at(-1)
    calls.push(plan.bin)
    const id = prompt.match(/T[0-9]+/)?.[0]
    return JSON.stringify({ consulta: plan.label, resumo: simulated[id] ?? {}, fimUTC: "2026-01-01T00:00:00Z" })
  }, document)
  const ctx = {
    agent, sessionID: "S", abort: new AbortController().signal,
    async ask(input) {
      prompts.push(input.permission)
      const id = String(prompts.length)
      assert.deepEqual(input.always, [])
      await plugin.event({event: {type: "permission.asked", properties: { ...input, id, sessionID: "S" }}})
      await plugin.event({event: {type: "permission.replied", properties: {requestID: id, sessionID: "S", reply: answers.shift()}}})
    },
  }
  return { calls, prompts, invoke: (name, input) => plugin.tool[name].execute(input, ctx) }
}

test("aprovação de comando genérico não vale para repetições ou outras execuções", async () => {
  const { invoke, prompts, calls } = session(["once","always","reject"])
  for (let i = 0; i < 3; i++) await invoke("consulta_cli", args)
  await invoke("consulta_cli", { ...args, argumentos: ["aws","ec2","stop-instances"] })
  assert.equal(prompts.length, 3)
  assert.deepEqual(calls, ["aws"])
  assert.ok(prompts[0].includes(JSON.stringify(args.argumentos)))
})

test("um roteiro com oito itens pede cinco permissões distintas e não confunde revisão manual com aprovação", async () => {
  const { invoke, prompts, calls } = session(Array(5).fill("once"))
  const result = JSON.parse(await invoke("validar_roteiro", { roteiro: script }))
  assert.deepEqual(result.resultados.map(i => i.estado), ["ATENDIDO","ATENDIDO","ATENDIDO","PENDENTE_MANUAL","DESVIO","PENDENTE_MANUAL","ATENDIDO","PENDENTE_MANUAL"])
  assert.equal(new Set(prompts).size, 5)
  assert.equal(calls.length, 5)
  assert.match(prompts[2], /T03.*get-bucket-policy-status/)
  assert.equal(result.interrompido, false)
})

test("recusa, falha ou divergência de identidade interrompem o roteiro", async () => {
  for (const answer of ["always", "reject"]) {
    const { invoke, calls, prompts } = session(["once", answer])
    const result = JSON.parse(await invoke("validar_roteiro", { roteiro: script }))
    assert.equal(result.interrompido, true)
    assert.equal(result.resultados[1].estado, "INCONCLUSIVO")
    assert.equal(result.resultados[1].motivo, "Sem aprovação individual")
    assert.equal(result.resultados[2].estado, "NAO_EXECUTADO")
    assert.equal(calls.length, 1)
    assert.equal(prompts.length, 2)
  }
  for (const resumo of [{ contaConfere: false }, {}, { contaConfere: null }]) {
    const result = JSON.parse(await validate(script, targets, async (_, item, plan) =>
      JSON.stringify({ consulta: plan.label, fimUTC: "2026-01-01T00:00:00Z", resumo })))
    assert.equal(result.interrompido, true)
    assert.equal(result.resultados[1].estado, "NAO_EXECUTADO")
  }
})

test("rejeita roteiro malformado por inteiro antes da primeira chamada", async () => {
  for (const patch of [{ id: "T01" }, { metodo: "shell" }, { argumentos: ["aws","s3","rm"] },
    { esperado: {} }, { esperado: { Status: "arbitrario" } }, { alvo: "outro" }, { extra: true }]) {
    const bad = structuredClone(script)
    Object.assign(bad.itens[6], patch)
    assert.throws(() => compile(bad, targets))
    const { invoke, prompts } = session(["once"])
    await invoke("validar_roteiro", { roteiro: bad })
    assert.equal(prompts.length, 0)
  }
})

test("falha de coleta e falta de evidência não produzem conformidade", async () => {
  const failure = JSON.parse(await validate(script, targets, async () => "erro interno confidencial"))
  assert.equal(failure.resultados[0].motivo, "Consulta sem resultado válido")
  assert.equal(failure.resultados[1].estado, "NAO_EXECUTADO")
  assert.doesNotMatch(JSON.stringify(failure), /confidencial/)
  const withoutField = JSON.parse(await validate(script, targets, async (_, item, plan) =>
    JSON.stringify({ consulta: plan.label, fimUTC: "2026-01-01T00:00:00Z", resumo: item.id === "T03" ? {} : simulated[item.id] })))
  assert.equal(withoutField.resultados[2].estado, "INCONCLUSIVO")
  assert.equal(withoutField.resultados[2].evidencia["PolicyStatus.IsPublic"].observado, null)
  assert.deepEqual(summarize([{ Count: 8 }]).contagem, 8)
})

test("os testes documentados de Azure e GCP operam sobre os alvos fictícios", async () => {
  const doc = readFileSync(new URL("../docs/parecer.md", import.meta.url), "utf8")
  const itens = JSON.parse(doc.split("```json")[1].split("```")[0])
  const plan = compile({ parecer: "PC", versao: "1.0", itens }, targets)
  assert.ok(plan[0].plan.args.includes("exemplo"))
  assert.ok(plan[1].plan.args.includes("gs://bucket-exemplo"))
  const result = JSON.parse(await validate({ parecer: "PC", versao: "1.0", itens }, targets, async (_, item, p) =>
    JSON.stringify({ consulta: p.label, fimUTC: "2026-01-01T00:00:00Z", resumo: p.summarize(item.id === "T-AZ"
      ? { enableHttpsTrafficOnly: true, allowBlobPublicAccess: false } : { public_access_prevention: "inherited" }) })))
  assert.deepEqual(result.resultados.map(i => i.estado), ["ATENDIDO", "DESVIO"])
})

test("Oracle e OpenShift usam executáveis e escopos distintos, inclusive para aliases antigos", async () => {
  const commands = [
    ["compute", "instance", "list"], ["iam", "policy", "list"],
    ["network", "security-list", "list"], ["cloud-guard", "problem", "list"],
    ["audit", "event", "list"],
  ]
  for (const words of commands) {
    const argv = ["oci", ...words, "--compartment-id", ":compartimento"]
    const plan = prepareCLI(argv, oci)
    assert.equal(plan.bin, "oci")
    assert.ok(plan.args.includes(oci.compartimento))
    assert.ok(!plan.label.includes(oci.compartimento))
    assert.throws(() => prepareCLI(argv, onprem))
  }
  const bucket = prepareCLI(["oci","os","bucket","get","--namespace-name",":namespace","--bucket-name",":bucket"], oci)
  const result = bucket.summarize({data: {"public-access-type":"NoPublicAccess", name:"privado"}})
  assert.equal(result["public-access-type"], "NoPublicAccess")
  assert.doesNotMatch(JSON.stringify(result), /privado/)
  assert.throws(() => prepareCLI(["oc","get","pods"], oci))
  for (const cmd of ["oci raw-request", "oci compute instance terminate", "oci os object get",
    "oci secrets secret-bundle get", "oci network vcn list --compartment-id :vcn",
    "oci iam policy list --profile outro", "oci compute instance list --compartment-id ocid1.compartment.oc1..exemplo"]) {
    assert.throws(() => prepareCLI(cmd.split(" "), oci))
  }
  const old = { ...onprem, provedor: "ocp" }
  const { prepare } = await import("../.opencode/lib/provedores.mjs")
  assert.equal(prepareCLI(["oc","get","pods"], old).bin, "oc")
  assert.equal(prepare("ocp-pod", old).bin, "oc")
  assert.throws(() => prepare("ocp-pod", oci))
  assert.throws(() => prepareCLI(["oci","os","bucket","get"], old))
})

const emission = { parecer: script.parecer, versao: script.versao, referencia: "b".repeat(64) }
function documents(saves, fail = false) {
  return async (op, args) => {
    if (op === "ler_emissao") {
      assert.deepEqual(args, { parecer: emission.parecer, versao: emission.versao, parte: 1 })
      return { referencia: emission.referencia, roteiro: structuredClone(script) }
    }
    assert.equal(op, "salvar_validacao")
    assert.equal(args.referencia, emission.referencia)
    saves.push(args.avaliacao)
    if (fail) throw new Error("motivo privado")
    return { word: "validacao.docx" }
  }
}

test("apenas o validador executa o par revisado e os resultados vêm do executor", async () => {
  const saves = []
  const { invoke, calls, prompts } = session(Array(5).fill("once"), documents(saves))
  const result = JSON.parse(await invoke("validar_emissao", emission))
  assert.equal(result.relatorio, "validacao.docx")
  assert.equal(new Set(prompts).size, 5)
  assert.equal(calls.length, 5)
  assert.equal(saves.length, 1)
  assert.deepEqual(saves[0].resultados, result.resultados)
  assert.deepEqual(result.resultados[4].evidencia.ativa, { esperado: true, observado: false })
  assert.equal(result.resultados[4].estado, "DESVIO")
  assert.equal(result.resultados[5].estado, "PENDENTE_MANUAL")
  assert.doesNotMatch(JSON.stringify(saves), /bucket-exemplo|privado/)
})

test("versão trocada, agente indevido ou evidência injetada não iniciam consultas", async () => {
  for (const [agent, args] of [
    ["validador", { ...emission, referencia: "a".repeat(64) }],
    ["validador", { ...emission, resultados: [] }],
    ["validador", { ...emission, roteiro: script }],
    ["aws", emission],
  ]) {
    const saves = []
    const { invoke, prompts } = session(["once"], documents(saves), agent)
    await invoke("validar_emissao", args)
    assert.equal(prompts.length, 0)
    assert.equal(saves.length, 0)
  }
})

test("recusa ou aprovação persistente registra relatório parcial sem nova CLI", async () => {
  for (const answer of ["reject", "always"]) {
    const saves = []
    const { invoke, calls, prompts } = session(["once", answer], documents(saves))
    const result = JSON.parse(await invoke("validar_emissao", emission))
    assert.equal(result.relatorio, "validacao.docx")
    assert.equal(calls.length, 1)
    assert.equal(prompts.length, 2)
    assert.equal(saves[0].interrompido, true)
    assert.equal(saves[0].resultados[1].motivo, "Sem aprovação individual")
    assert.equal(saves[0].resultados[2].estado, "NAO_EXECUTADO")
  }
})

test("falha do Word mantém a avaliação sem consultas adicionais", async () => {
  const saves = []
  const { invoke, calls } = session(Array(5).fill("once"), documents(saves, true))
  const result = JSON.parse(await invoke("validar_emissao", emission))
  assert.match(result.erro, /Não repita/)
  assert.equal(result.relatorio, undefined)
  assert.equal(calls.length, 5)
  assert.deepEqual(result.resultados, saves[0].resultados)
})

const retest = { ...emission, anterior: "validacao-20261224T104317Z-6f181b68e1.docx", referenciaAnterior: "c".repeat(64) }
function history(saves, selecionados, escopo) {
  return async (op, args) => {
    if (op === "ler_reteste") {
      assert.equal(args.anterior, retest.anterior)
      return { ...retest, roteiro: structuredClone(script), selecionados, escopo }
    }
    assert.equal(op, "salvar_reteste")
    saves.push(args)
    return { word: "evolucao.docx", evolucao: { anterior: args.anterior } }
  }
}

test("reteste consulta somente os IDs em aberto, na ordem do roteiro e com autorização independente", async () => {
  const saves = []
  const { invoke, calls, prompts } = session(["once", "once"], history(saves, ["T07", "T05"]))
  const result = JSON.parse(await invoke("retestar_emissao", retest))
  assert.deepEqual(result.resultados.map(r => r.id), ["T05", "T07"])
  assert.equal(calls.length, 2)
  assert.match(prompts[0], /T05.*get-trail-status/)
  assert.match(prompts[1], /T07.*get-bucket-versioning/)
  assert.equal(result.relatorio, "evolucao.docx")
  assert.equal(result.evolucao.anterior, retest.anterior)
  assert.equal(saves[0].referenciaAnterior, retest.referenciaAnterior)
  assert.doesNotMatch(JSON.stringify(result), /bucket-exemplo|escopo/)
})

test("sem itens automáticos pendentes o comparativo não inicia CLI", async () => {
  const saves = []
  const { invoke, calls, prompts } = session([], history(saves, []))
  const result = JSON.parse(await invoke("retestar_emissao", retest))
  assert.deepEqual(result.resultados, [])
  assert.equal(prompts.length + calls.length, 0)
  assert.equal(saves.length, 1)
})

test("recusa interrompe o reteste sem tentar os demais itens", async () => {
  for (const answer of ["reject", "always"]) {
    const saves = []
    const { invoke, calls, prompts } = session([answer], history(saves, ["T02", "T05", "T07"]))
    const result = JSON.parse(await invoke("retestar_emissao", retest))
    assert.equal(result.interrompido, true)
    assert.equal(prompts.length, 1)
    assert.equal(calls.length, 0)
    assert.deepEqual(saves[0].avaliacao.resultados.map(r => r.estado), ["INCONCLUSIVO", "NAO_EXECUTADO", "NAO_EXECUTADO"])
  }
})

test("reteste recusa troca de relatório, mudança de alvos e substituição da seleção", async () => {
  for (const [args, agent, scope] of [
    [{ ...retest, referenciaAnterior: "d".repeat(64) }, "validador"],
    [{ ...retest, selecionados: ["T01"] }, "validador"],
    [retest, "cloud-soc"],
    [retest, "validador", "a".repeat(64)],
  ]) {
    const saves = []
    const { invoke, prompts } = session(["once"], history(saves, ["T05"], scope), agent)
    await invoke("retestar_emissao", args)
    assert.equal(prompts.length + saves.length, 0)
  }
})

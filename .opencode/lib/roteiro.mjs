import { prepareCLI, properties } from "./cli.mjs"
import { prepare } from "./provedores.mjs"

const id = /^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}$/
const alias = /^[a-z][a-z0-9-]{0,39}$/
const fixed = {
  "aws-identidade": ["contaConfere"],
  "aws-bucket": ["bloquearACL", "ignorarACL", "bloquearPolitica", "restringirBucket"],
  "aws-trilha": ["ativa", "erroEntrega"],
  "azure-conta": ["assinaturaConfere"],
  "gcp-sink": ["desativado", "possuiFiltro"],
  "onprem-pod": ["hostNetwork"],
  "ocp-pod": ["hostNetwork"],
}

function check(ok) {
  if (!ok) throw new Error("Roteiro inválido")
}

function exact(obj, keys) {
  check(obj && typeof obj === "object" && !Array.isArray(obj))
  check(Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k)))
}

// Todos os itens são verificados antes da primeira permissão. Um plano nunca carrega código.
export function compile(script, targets) {
  exact(script, ["parecer", "versao", "itens"])
  for (const key of ["parecer", "versao"]) check(typeof script[key] === "string" && id.test(script[key]))
  check(Array.isArray(script.itens) && script.itens.length > 0 && script.itens.length <= 40)
  const used = new Set()
  const common = ["id", "risco", "controle", "metodo"]
  return script.itens.map(item => {
    for (const k of ["id", "risco", "controle"]) check(typeof item[k] === "string" && id.test(item[k]))
    check(!used.has(item.id))
    used.add(item.id)
    const record = { id: item.id, risco: item.risco, controle: item.controle }
    if (item.metodo === "manual") {
      exact(item, [...common, "evidencia"])
      check(typeof item.evidencia === "string" && item.evidencia.trim().length > 0 && item.evidencia.length <= 500)
      return { record }
    }
    const cli = item.metodo === "consulta_cli"
    check(cli || item.metodo === "consulta_cloud")
    exact(item, [...common, "alvo", "esperado", cli ? "argumentos" : "operacao"])
    check(typeof item.alvo === "string" && alias.test(item.alvo) && Object.hasOwn(targets, item.alvo))
    if (!cli) check(typeof item.operacao === "string")
    const target = targets[item.alvo]
    const plan = cli ? prepareCLI(item.argumentos, target) : prepare(item.operacao, target)
    check(!plan.text && item.esperado && typeof item.esperado === "object" && !Array.isArray(item.esperado))
    const tests = Object.entries(item.esperado)
    check(tests.length > 0 && tests.length <= 12)
    for (const [field, expected] of tests) {
      if (field === "contaConfere" || field === "assinaturaConfere") check(expected === true)
      if (cli) check(Object.hasOwn(properties, field) && properties[field].includes(expected))
      else check(fixed[item.operacao]?.includes(field) && typeof expected === "boolean")
    }
    return { record: { ...record, alvo: item.alvo }, plan, tests, method: item.metodo, operation: item.operacao }
  })
}

export async function validate(script, targets, perform, selected) {
  const steps = compile(script, targets)
  if (selected !== undefined) {
    check(selected instanceof Set && steps.filter(s => selected.has(s.record.id)).length === selected.size)
  }
  const results = []
  let stopped = false
  for (const { record, plan, tests, method, operation } of steps) {
    if (selected && !selected.has(record.id)) continue
    if (!plan || stopped) {
      results.push({ ...record, estado: plan ? "NAO_EXECUTADO" : "PENDENTE_MANUAL" })
      continue
    }
    let result
    let output
    try {
      output = await perform(method, record, plan)
      result = JSON.parse(output)
      check(result.consulta === plan.label && result.resumo && typeof result.fimUTC === "string")
    } catch {
      results.push({ ...record, estado: "INCONCLUSIVO", motivo: output === null ? "Sem aprovação individual" : "Consulta sem resultado válido" })
      stopped = true
      continue
    }
    const evidence = {}
    let different = false
    let missing = false
    for (const [field, expected] of tests) {
      const value = Object.hasOwn(result.resumo, field) ? result.resumo[field] : null
      const known = value !== null && typeof value === typeof expected
        && (method !== "consulta_cli" || properties[field].includes(value))
      evidence[field] = { esperado: expected, observado: known ? value : null }
      if (!known) missing = true
      else if (value !== expected) different = true
    }
    const estado = different ? "DESVIO" : missing ? "INCONCLUSIVO" : "ATENDIDO"
    results.push({ ...record, estado, fimUTC: result.fimUTC, evidencia: evidence })
    if (["aws-identidade", "azure-conta"].includes(operation) && estado !== "ATENDIDO") stopped = true
  }
  return JSON.stringify({ parecer: script.parecer, versao: script.versao, interrompido: stopped, resultados: results })
}

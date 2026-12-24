import { execFile } from "node:child_process"
import { homedir } from "node:os"
import { promisify } from "node:util"

const invoke = promisify(execFile)
const name = /^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$/
export const dns = /^[a-z0-9][a-z0-9.-]{0,251}[a-z0-9]$/
export const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i

export function field(value, pattern = name) {
  if (typeof value !== "string" || value.length > 1024 || !pattern.test(value)) throw new Error("Campo inválido")
  return value
}

function array(value) {
  if (!Array.isArray(value)) throw new Error("Lista ausente")
  return value
}

function bool(value) {
  return typeof value === "boolean" ? value : null
}

function choice(value, allowed) {
  return allowed.includes(value) ? value : "outro ou ausente"
}

// Cada entrada fixa o executável, os argumentos e o subconjunto retornado ao modelo.
function aws(target, command, args, summarize) {
  const flags = ["--profile", field(target.perfil), "--region", field(target.regiao),
    "--no-cli-pager", "--no-cli-auto-prompt", "--output", "json"]
  return { label: "aws " + command, bin: "aws", args: [...command.split(" "), ...args, ...flags], summarize }
}

function azure(target, command, summarize) {
  const subscription = field(target.assinatura, uuid)
  const args = [...command.split(" "), "--subscription", subscription, "--only-show-errors", "--output", "json"]
  const activity = command === "monitor activity-log list"
  if (command !== "account show") {
    const resource = field(target.recurso, /^\/subscriptions\/[a-f0-9-]+\/resourceGroups\/[a-z0-9_.()-]+\/providers\/[a-z0-9_.-]+(?:\/[a-z0-9_.-]+\/[a-z0-9_.-]+)+$/i)
    if (resource.split("/")[2].toLowerCase() !== subscription.toLowerCase()) throw new Error("Escopo incompatível")
    args.push(activity ? "--resource-id" : "--resource", resource)
  }
  if (activity) args.push("--offset", "1h", "--max-events", "50")
  return { bin: "az", label: "az " + command + (activity ? " (1h, 50)" : ""), args, summarize }
}

function gcp(target, command, args, summarize) {
  const project = field(target.projeto, /^[a-z][a-z0-9-]{4,28}[a-z0-9]$/)
  const account = field(target.conta, /^[a-z0-9][a-z0-9_.+-]*@[a-z0-9.-]+$/i)
  return { bin: "gcloud", label: "gcloud " + command + (command === "logging read" ? " (IAM, 1h, 50)" : ""),
    args: [...command.split(" "), ...args, "--project=" + project, "--account=" + account, "--no-quiet"], summarize }
}

function oc(target, kind, resource, format, summarize) {
  const context = field(target.contexto, /^[a-zA-Z0-9][a-zA-Z0-9.:_/@-]{0,252}$/)
  const args = ["--context", context, "--namespace", field(target.projeto, dns), "get", kind]
  if (resource) args.push(field(target[resource], dns))
  args.push("-o", "jsonpath=" + format, "--request-timeout=15s")
  return { bin: "oc", label: "oc get " + kind, args, text: true, summarize }
}

export const operations = {
  "aws-identidade": t => {
    const expected = field(t.conta, /^[0-9]{12}$/)
    return aws(t, "sts get-caller-identity", [], x => ({ contaConfere: x.Account === expected }))
  },
  "aws-trilha": t => aws(t, "cloudtrail get-trail-status", ["--name", field(t.trilha)], x => ({
    ativa: bool(x.IsLogging), erroEntrega: Boolean(x.LatestDeliveryError),
    ultimaEntrega: Number.isFinite(Date.parse(x.LatestDeliveryTime)) ? new Date(x.LatestDeliveryTime).toISOString() : null,
  })),
  "aws-seletores": t => aws(t, "cloudtrail get-event-selectors", ["--trail-name", field(t.trilha)], x => ({
    basicos: array(x.EventSelectors ?? []).length, avancados: array(x.AdvancedEventSelectors ?? []).length,
    basicosComEventosDeDados: (x.EventSelectors ?? []).filter(s => s.DataResources?.length).length,
  })),
  "aws-bucket": t => aws(t, "s3api get-public-access-block",
    ["--bucket", field(t.bucket, dns), "--expected-bucket-owner", field(t.conta, /^[0-9]{12}$/)], x => {
      const p = x.PublicAccessBlockConfiguration
      return { bloquearACL: bool(p.BlockPublicAcls), ignorarACL: bool(p.IgnorePublicAcls),
        bloquearPolitica: bool(p.BlockPublicPolicy), restringirBucket: bool(p.RestrictPublicBuckets) }
    }),
  "azure-conta": t => azure(t, "account show", x => ({
    assinaturaConfere: x.id.toLowerCase() === t.assinatura.toLowerCase(),
    estado: choice(x.state, ["Enabled", "Disabled", "Warned", "PastDue"]),
  })),
  "azure-diagnostico": t => azure(t, "monitor diagnostic-settings list", x => {
    const settings = array(x.value ?? x)
    return { configuracoes: settings.length, comWorkspace: settings.filter(s => s.workspaceId).length,
      comLogsAtivos: settings.filter(s => s.logs?.some(l => l.enabled === true)).length }
  }),
  "azure-atividade": t => azure(t, "monitor activity-log list", x => ({
    eventos: array(x).length, limiteAtingido: x.length >= 50,
    falhas: x.filter(e => e.status?.value === "Failed").length,
  })),
  "gcp-sink": t => gcp(t, "logging sinks describe", [field(t.sink), "--format=json(disabled,exclusions,filter)"], x => ({
    desativado: bool(x.disabled ?? false), exclusoes: array(x.exclusions ?? []).length, possuiFiltro: Boolean(x.filter),
  })),
  "gcp-iam": t => gcp(t, "logging read", [
    'log_id("cloudaudit.googleapis.com/activity") AND protoPayload.methodName:"SetIamPolicy"',
    "--freshness=1h", "--order=desc", "--limit=50", "--format=json(protoPayload.status.code,timestamp)",
  ], x => ({
    eventos: array(x).length, limiteAtingido: x.length >= 50,
    erros: x.filter(e => e.protoPayload?.status?.code > 0).length,
  })),
  "onprem-pod": t => oc(t, "pod", "pod",
    '{.metadata.annotations.openshift\\.io/scc}{"|"}{.spec.hostNetwork}', text => {
      const [scc, host] = text.split("|")
      return { scc: choice(scc, ["privileged", "anyuid", "restricted", "restricted-v2", "nonroot", "nonroot-v2", "hostnetwork", "hostnetwork-v2"]),
        hostNetwork: host === "true" ? true : host === "false" ? false : null }
    }),
  "onprem-rota": t => oc(t, "route", "rota",
    '{.spec.tls.termination}{"|"}{.spec.tls.insecureEdgeTerminationPolicy}', text => {
      const [tls, http] = text.split("|")
      return { tls: choice(tls, ["edge", "passthrough", "reencrypt"]), http: choice(http, ["Allow", "Redirect", "None"]) }
    }),
  "onprem-rede": t => oc(t, "networkpolicy", null, '{range .items[*]}{"x"}{end}', text => {
    if (!/^x*$/.test(text)) throw new Error("Formato inválido")
    return { politicas: text.length }
  }),
}

export function prepare(operation, target) {
  // A configuração antiga usava ocp para OpenShift. Nunca encaminhe esses alvos à Oracle.
  if (typeof operation !== "string") throw new Error("Operação inválida")
  operation = operation.replace(/^ocp-/, "onprem-")
  const provider = target.provedor === "ocp" ? "onprem" : target.provedor
  if (!Object.hasOwn(operations, operation) || provider !== operation.split("-")[0]) {
    throw new Error("Operação incompatível")
  }
  return operations[operation](target)
}

export async function run(plan, signal) {
  if (signal.aborted) return "Consulta cancelada."
  try {
    const result = invoke(plan.bin, plan.args, {
      shell: false, timeout: 30000, maxBuffer: 1024 * 1024, signal, cwd: homedir(),
      env: { ...process.env, AZURE_EXTENSION_USE_DYNAMIC_INSTALL: "no", AZURE_CORE_COLLECT_TELEMETRY: "no",
        CLOUDSDK_CORE_DISABLE_PROMPTS: "0", CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK: "1",
        AWS_CLI_AUTO_PROMPT: "off", AWS_PAGER: "" },
    })
    result.child.stdin?.end()
    const { stdout } = await result
    const summary = plan.summarize(plan.text ? stdout.trim() : JSON.parse(stdout))
    return JSON.stringify({ consulta: plan.label, fimUTC: new Date().toISOString(), resumo: summary })
  } catch (error) {
    if (error.code === "ENOENT") return "CLI ausente. Verifique a instalação local."
    return "Consulta sem resultado validado. Confira sessão, permissões, alvo e limites localmente. Não repita sem nova autorização."
  }
}

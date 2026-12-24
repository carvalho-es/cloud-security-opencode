import { readFileSync } from "node:fs"
import { field, uuid, dns } from "./provedores.mjs"

const index = Object.fromEntries(["aws", "az", "gcloud", "oci"].map(bin => [
  bin, JSON.parse(readFileSync(new URL("../referencia/" + bin + ".json", import.meta.url), "utf8")),
]))
const binaries = { aws: "aws", azure: "az", gcp: "gcloud", onprem: "oc", ocp: "oc", oci: "oci" }
const options = {
  oci: "compartment-id display-name name namespace-name bucket-name availability-domain lifecycle-state risk-level status sort-by sort-order start-time end-time time-start time-end limit page-size",
  aws: "name names bucket prefix delimiter path-prefix role-name user-name group-name policy-arn policy-scope scope path trail-name log-group-name log-group-name-prefix log-stream-name log-stream-name-prefix filter-pattern start-time end-time lookup-attributes event-category attribute attribute-names filters filter sort-criteria finding-criteria resource-type resource-type-filters resource-id resource-arn resource-arns arn type status state severity limit max-items page-size max-results max-records order-by detector-id standards-subscription-arn security-hub-arn key-id key-spec cluster service family table-name index-name stack-name config-rule-names compliance-types compliance-type namespace metric-name dimensions period statistics parameter-filters tag-filters tag-keys account-id account-ids resource-owner owner-ids owners partition-key version-id version-id-marker",
  az: "name resource-group resource-type namespace resource resource-id location workspace workspace-name app start-time end-time offset max-events timespan interval aggregation dimension metric metrics metadata filters filter status type top max-results max-items skip first orderby order-by graph-query analytics-query assignee assignee-object-id role scope id display-name identifier cluster-name server-name storage-account account-name vault-name policy-name nsg-name vnet-name nic-name workspace-id category severity publisher sku tag tags",
  gcloud: "region regions zone zones location locations filter limit page-size sort-by flatten order freshness query asset-types content-type resource-types read-mask scope permissions parent source service cluster instance name network start-time end-time",
  oc: "selector field-selector limit chunk-size tail since since-time container limit-bytes resource-version sort-by api-group verbs",
}
const switches = {
  oci: "all",
  aws: "no-paginate include-shadow-trails no-include-shadow-trails only-attached include-linked-accounts descending include-all-instances",
  az: "all include-inherited include-groups show-details show-all include-classic-administrators",
  gcloud: "show-deleted show-all",
  oc: "show-labels show-kind show-events no-headers previous timestamps all-containers containers namespaced",
}

function requireValid(condition) {
  if (!condition) throw new Error("Consulta não reconhecida como leitura")
}

function resolveValue(raw, target) {
  // Os valores privados são resolvidos uma única vez, antes da confirmação.
  if (/^:[a-z][a-z0-9_]{0,39}$/.test(raw)) {
    const key = raw.slice(1)
    const source = ["compartimento", "projeto", "bucket", "trilha", "recurso", "sink", "pod", "rota", "conta"].includes(key)
      ? target : target.valores
    requireValid(source && Object.hasOwn(source, key))
    return field(source[key], /^[a-zA-Z0-9/][a-zA-Z0-9_.:/-]{0,511}$/)
  }
  return raw
}

function value(raw, target, option = "") {
  const v = resolveValue(raw, target)
  requireValid(v && !v.startsWith("-") && v === v.trim())
  if (target.provedor === "oci" && raw.startsWith(":") && option.endsWith("-id")) {
    return field(v, /^ocid1\.[a-z0-9_-]+\.[a-z0-9.-]+$/i)
  }
  if (target.provedor === "azure" && raw.startsWith(":") && v.startsWith("/subscriptions/")) {
    requireValid(!v.includes("..") && !v.includes("//"))
    requireValid(["scope", "resource", "resource-id", "id"].includes(option))
    return v
  }
  requireValid(!/(:\/\/|@|\\|[;&$\x60<>]|\.\.|^[~/]|(?:^|[=,])\s*file[b]?:)/i.test(v))
  if (["analytics-query", "graph-query"].includes(option)) {
    // Kusto tabular apenas. Nada de comandos de controle ou fontes externas.
    requireValid(/^[a-z][a-z0-9_]*(\s*\||$)/i.test(v))
    requireValid(!/\b(externaldata|external_data|evaluate|invoke|cluster|database|workspace|app|union|join|plugin)\b/i.test(v))
    for (const clause of v.split("|").slice(1)) {
      requireValid(/^\s*(where|project|summarize|count|take|limit|sort|order|top|extend|distinct)\b/i.test(clause))
    }
  } else {
    requireValid(!v.includes("|"))
  }
  return v
}

function flags(bin, tokens, target, path) {
  const allowed = new Set(options[bin].split(" "))
  const boolean = new Set(switches[bin].split(" "))
  const seen = new Set()
  const result = []
  for (let i = 0; i < tokens.length; i++) {
    const m = /^--([a-z][a-z0-9-]*)(?:=(.*))?$/.exec(tokens[i])
    requireValid(m && !seen.has(m[1]))
    const [, key, inline] = m
    seen.add(key)
    if (boolean.has(key)) {
      requireValid(inline === undefined)
      result.push("--" + key)
      continue
    }
    // IDs e nomes de recursos AWS variam por serviço. Opções globais nunca vêm do agente.
    const awsSelector = bin === "aws" && /^[a-z][a-z0-9-]*-(ids?|names?|arns?)$/.test(key)
      && !/(profile|endpoint|credential|token|secret|password|session|cli-|signing)/.test(key)
    const oracleId = bin === "oci" && /^[a-z][a-z0-9-]*-id$/.test(key)
      && !/(auth|config|profile|endpoint|credential|token|secret|password|session|proxy|request|signing)/.test(key)
    requireValid(allowed.has(key) || awsSelector || oracleId)
    const input = inline ?? tokens[++i]
    requireValid(typeof input === "string")
    const v = value(input, target, key)
    if (bin === "oci" && key.endsWith("-id")) {
      requireValid(/^:[a-z][a-z0-9_]*$/.test(input) && /^ocid1\.[a-z0-9_-]+\.[a-z0-9.-]+$/i.test(v))
      if (key === "compartment-id") requireValid(input === ":compartimento" && v === target.compartimento)
    }
    if (key === "analytics-query") requireValid(/^monitor (log-analytics|app-insights) query$/.test(path))
    if (key === "graph-query") requireValid(path === "graph query")
    if (["limit", "page-size", "max-results", "max-items", "top", "tail", "first", "max-events"].includes(key)) {
      requireValid(/^[1-9][0-9]{0,3}$/.test(v))
    }
    if (bin === "az" && ["scope", "resource", "resource-id", "id"].includes(key)) {
      requireValid(v.toLowerCase().startsWith("/subscriptions/" + target.assinatura.toLowerCase() + "/"))
    }
    if (bin === "gcloud" && ["scope", "parent"].includes(key)) requireValid(v === "projects/" + target.projeto)
    if (bin === "aws" && ["account-id", "account-ids"].includes(key)) requireValid(v === target.conta)
    result.push("--" + key, v)
  }
  return result
}

function cloud(bin, words, target) {
  let end = words.length
  if (bin === "aws") end = 2
  if (bin === "gcloud") {
    end = words.findIndex((word, i) => i > 0 && index.gcloud[words.slice(0, i).join(" ")]?.includes(word)) + 1
  }
  const path = words.slice(0, end)
  const group = path.slice(0, -1).join(" ")
  requireValid(path.every(w => /^[a-z0-9][a-z0-9-]*$/.test(w)) && path.length >= 2 && Object.hasOwn(index[bin], group) && index[bin][group].includes(path.at(-1)))
  const positional = words.slice(end)
  requireValid(!positional.length || (bin === "gcloud" && positional.length === 1))
  if (positional.length) {
    const v = value(positional[0], target)
    if (group === "storage buckets") {
      requireValid(/^[a-z0-9][a-z0-9.-]{2,62}$/.test(v))
      return { path, positional: ["gs://" + v] }
    }
    if (path.join(" ") !== "logging read") requireValid(/^[a-zA-Z0-9][a-zA-Z0-9_.:/-]*$/.test(v))
    if (group.startsWith("storage ")) requireValid(/^[a-z0-9][a-z0-9.-]+$/.test(v))
    if (group === "projects") requireValid(v === target.projeto)
    if (v.startsWith("projects/")) requireValid(v.split("/")[1] === target.projeto)
    positional[0] = v
  }
  return { path, positional }
}

function openshift(words, target) {
  let [verb, ...rest] = words
  const path = [verb]
  const text = verb !== "get" && verb !== "version"
  if (["get", "describe", "explain", "logs"].includes(verb)) {
    requireValid(rest.length >= 1 && rest.length <= 2)
  } else if (verb === "adm") {
    requireValid(rest[0] === "top" && ["pod", "pods", "node", "nodes"].includes(rest[1]) && rest.length <= 3)
    path.push(...rest.splice(0, 2))
  } else if (verb === "auth") {
    requireValid(rest[0] === "can-i" && ["get", "list", "watch"].includes(rest[1]) && rest.length === 3)
    path.push(...rest.splice(0, 2))
  } else {
    requireValid(["api-resources", "api-versions", "version", "whoami", "status", "events"].includes(verb) && !rest.length)
  }
  const positional = rest.map(raw => {
    const v = value(raw, target)
    requireValid(/^[a-zA-Z0-9][a-zA-Z0-9_.-]*(\/[a-zA-Z0-9][a-zA-Z0-9_.-]*)?$/.test(v))
    requireValid(!/secret|token|credential|password|kubeconfig|configmap|^cm(?:[./]|$)|oauth|privatekey/i.test(v))
    return v
  })
  return { path, positional, text }
}

// Somente contagens e valores categóricos conhecidos podem sair do processo.
const states = new Set(("active inactive available unavailable running stopped stopping starting terminated pending " +
  "ready succeeded failed success failure error healthy unhealthy unknown critical high medium low informational " +
  "enabled disabled allowed denied allow deny compliant non_compliant passed warning open closed resolved " +
  "public private audit enforce restricted privileged true false creating updating deleting bound unbound " +
  "encrypted unencrypted attached detached edge passthrough reencrypt redirect").split(" "))
const attributes = new Set(("lifecycle-state risk-level public-access-type state status phase level severity compliance complianceStatus provisioningState " +
  "healthState powerState statusCode effect action access direction enabled encrypted public publicNetworkAccess " +
  "isPublic isLogging loggingEnabled blocked disabled version type outcome result allowBlobPublicAccess " +
  "multiRegionTrail isMultiRegionTrail logFileValidationEnabled hostNetwork privileged readOnly ready").toLowerCase().split(" "))

export const properties = {
  "public-access-type": ["NoPublicAccess", "ObjectRead", "ObjectReadWithoutList"],
  "prohibit-public-ip-on-vnic": [true, false],
  "is-public-ip-enabled": [true, false],
  "is-encryption-in-transit-enabled": [true, false],
  versioning: ["Enabled", "Suspended", "Disabled"],
  publicNetworkAccess: ["Enabled", "Disabled", "SecuredByPerimeter"],
  allowBlobPublicAccess: [true, false],
  enableHttpsTrafficOnly: [true, false],
  minimumTlsVersion: ["TLS1_0", "TLS1_1", "TLS1_2", "TLS1_3"],
  allowSharedKeyAccess: [true, false],
  public_access_prevention: ["enforced", "inherited"],
  uniform_bucket_level_access: [true, false],
  "iamConfiguration.publicAccessPrevention": ["enforced", "inherited"],
  "iamConfiguration.uniformBucketLevelAccess.enabled": [true, false],
  "PolicyStatus.IsPublic": [true, false],
  "Status": ["Enabled", "Suspended", "Disabled"],
  IsMultiRegionTrail: [true, false],
  LogFileValidationEnabled: [true, false],
  IsLogging: [true, false],
  "spec.hostNetwork": [true, false],
  "spec.hostPID": [true, false],
  "spec.automountServiceAccountToken": [true, false],
}

export function summarize(data) {
  const counts = {}
  const lists = []
  let visited = 0
  let partial = false
  function visit(node, depth, key) {
    if (++visited > 25000 || depth > 12) { partial = true; return }
    if (Array.isArray(node)) {
      if (depth < 2) lists.push(node.length)
      for (const item of node) visit(item, depth + 1, key)
    } else if (node && typeof node === "object") {
      for (const [k, item] of Object.entries(node)) {
        const field = k.toLowerCase()
        if (/secret|token|password|credential|annotation|userdata|environment|^env$|^data$|^tags$|^labels$/.test(field)) continue
        visit(item, depth + 1, field === "name" && key === "state" ? key : field)
      }
    } else if (attributes.has(key) && ["string", "boolean"].includes(typeof node)) {
      const category = String(node).toLowerCase()
      if (!states.has(category)) return
      const pair = key + "=" + category
      counts[pair] = (counts[pair] ?? 0) + 1
    }
  }
  visit(data, 0, "")
  const summary = { tamanhosListas: lists.slice(0, 20), ocorrencias: counts, parcial: partial || lists.length > 20 }
  // Contagem agregada do Log Analytics. Não repasse colunas livres nem identificadores.
  if (Array.isArray(data) && data.length === 1 && data[0] && Object.keys(data[0]).length === 1) {
    const count = data[0].Count ?? data[0].count_
    if (Number.isSafeInteger(count) && count >= 0) summary.contagem = count
  }
  // Para validação, preserve atributos escalares do recurso individual. Não procure chaves em listas ou tags.
  for (const [key, values] of Object.entries(properties)) {
    const actual = key.split(".").reduce((node, part) =>
      node && Object.hasOwn(node, part) ? node[part] : undefined, data)
    if (values.includes(actual)) summary[key] = actual
  }
  return summary
}

function textSummary(text) {
  const lines = text ? text.split(/\r?\n/) : []
  return { linhas: lines.length, resposta: /^(yes|no)$/.test(text) ? text : null,
    linhasComErro: lines.filter(line => /\b(error|failed|critical|denied)\b/i.test(line)).length }
}

export function prepareCLI(argv, target) {
  requireValid(Array.isArray(argv) && argv.length >= 2 && argv.length <= 48)
  requireValid(argv.every(s => typeof s === "string" && /^[ -~]{1,640}$/.test(s)))
  const [bin, ...tokens] = argv
  requireValid(Object.hasOwn(binaries, target.provedor) && bin === binaries[target.provedor])
  const label = JSON.stringify(argv)
  requireValid(label.length <= 1024)
  const start = tokens.findIndex(t => t.startsWith("-"))
  const words = tokens.slice(0, start < 0 ? tokens.length : start)
  if (bin === "aws" && tokens.join(" ") === "s3 ls" && tokens.length === 2) {
    return { bin, label, text: true, summarize: textSummary,
      args: ["s3", "ls", "--profile", field(target.perfil), "--region", field(target.regiao), "--no-cli-pager", "--no-cli-auto-prompt"] }
  }
  const { path, positional, text } = bin === "oc" ? openshift(words, target) : cloud(bin, words, target)
  const supplied = flags(bin, start < 0 ? [] : tokens.slice(start), target, path.join(" "))
  const args = [...path, ...positional, ...supplied]
  if (bin === "aws") {
    args.push("--profile", field(target.perfil), "--region", field(target.regiao),
      "--no-cli-pager", "--no-cli-auto-prompt", "--output", "json")
  } else if (bin === "oci") {
    if (path.at(-1) === "list" && ["compute","network","iam","cloud-guard","audit","os"].includes(path[0])) {
      requireValid(supplied.some((flag, i) => flag.endsWith("-id") && supplied[i + 1]?.startsWith("ocid1.")))
    }
    args.push("--profile", field(target.perfil), "--region", field(target.regiao), "--output", "json")
    return { bin, label, args, summarize: response => {
      requireValid(response && response.data != null)
      return summarize(response.data)
    } }
  } else if (bin === "az") {
    args.push("--subscription", field(target.assinatura, uuid), "--only-show-errors", "--output", "json")
  } else if (bin === "gcloud") {
    args.push("--account=" + field(target.conta, /^[a-z0-9][a-z0-9_.+-]*@[a-z0-9.-]+$/i),
      "--project=" + field(target.projeto, /^[a-z][a-z0-9-]{4,28}[a-z0-9]$/), "--no-quiet", "--format=json")
  } else {
    args.unshift("--context", field(target.contexto, /^[a-zA-Z0-9][a-zA-Z0-9.:_/@-]{0,252}$/),
      "--namespace", field(target.projeto, dns))
    args.push("--request-timeout=15s")
    if (!text) args.push("-o", "json")
  }
  return { bin, label, args, text, summarize: text ? textSummary : summarize }
}

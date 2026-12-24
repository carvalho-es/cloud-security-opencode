import { createHash, randomUUID } from "node:crypto"
import { readFile } from "node:fs/promises"
import { homedir } from "node:os"
import { join } from "node:path"
import { processDocument } from "./processo.mjs"
import { validate } from "./roteiro.mjs"
import { prepareCLI } from "./cli.mjs"
import { operations, prepare, run } from "./provedores.mjs"

export async function targets() {
  return JSON.parse(await readFile(join(homedir(), ".config/cloud-security-opencode/alvos.json"), "utf8"))
}

const aliasPattern = /^[a-z][a-z0-9-]{0,39}$/
const blocked = "Consulta não executada. É necessária uma autorização individual (Allow once)."

// A resolução de ask() sozinha também pode indicar uma regra preexistente de allow.
// Vincule a resposta explícita à sessão e à solicitação única desta execução.
export function createPlugin(load = targets, executePlan = run, document = processDocument) {
  const pending = new Map()
  const alias = { type: "string", pattern: aliasPattern.source, description: "Alias cadastrado localmente pelo operador" }
  async function execute(tool, args, ctx) {
    if (tool === "consulta_cloud" && typeof args?.operacao === "string") {
      args = { ...args, operacao: args.operacao.replace(/^ocp-/, "onprem-") }
    }
    const dynamic = tool === "consulta_cli"
    if (!args || typeof args.alvo !== "string" || !aliasPattern.test(args.alvo)
        || Object.keys(args).length !== 2
        || (dynamic ? !Array.isArray(args.argumentos)
          : typeof args.operacao !== "string" || !Object.hasOwn(operations, args.operacao))) {
      return "Operação ou argumentos inválidos. Nenhum comando executado."
    }
    let plan
    try {
      const config = await load()
      if (!Object.hasOwn(config, args.alvo)) throw new Error()
      plan = dynamic ? prepareCLI(args.argumentos, config[args.alvo]) : prepare(args.operacao, config[args.alvo])
    } catch {
      return "Alvo, comando ou parâmetros sem validação de leitura. Confira alvos.json e docs/consultas.md fora do chat."
    }

    return perform(tool, args.alvo, plan, ctx)
  }

  async function perform(tool, alvo, plan, ctx, prefix = "") {
    if (ctx.abort.aborted || process.argv.some(arg => /^--(auto|yolo|dangerously-skip-permissions)(=|$)/.test(arg))) return blocked
    const consultaID = randomUUID()
    // A TUI 1.x exibe o nome da permissão para ferramentas personalizadas.
    const permission = tool + " " + prefix + alvo + " | " + plan.label + " | Allow once"
    let confirm
    const answer = new Promise(resolve => { confirm = resolve })
    pending.set(consultaID, { session: ctx.sessionID, permission, confirm })
    let timer
    try {
      await ctx.ask({ permission, patterns: [consultaID], always: [], metadata: { consultaID } })
      // Os eventos do plugin podem chegar logo depois de ask().
      const expired = new Promise(resolve => { timer = setTimeout(() => resolve(false), 1500) })
      if (!await Promise.race([answer, expired]) || ctx.abort.aborted) return blocked
    } catch {
      return blocked
    } finally {
      clearTimeout(timer)
      pending.delete(consultaID)
    }
    return executePlan(plan, ctx.abort)
  }

  async function runScript(script, ctx, round = {}) {
    const config = script.itens.every(i => i.metodo === "manual") ? {} : await load()
    // Vincule os aliases à configuração efetiva sem enviar seus valores ao modelo.
    const aliases = [...new Set(script.itens.map(i => i.alvo).filter(Boolean))]
    const canonical = (_, value) => value && typeof value === "object" && !Array.isArray(value)
      ? Object.fromEntries(Object.keys(value).sort().map(k => [k, value[k]])) : value
    const scope = JSON.stringify(aliases.map(a => [a, config[a]]), canonical)
    round.scope = createHash("sha256").update(scope).digest("hex")
    if (round.previousScope && round.scope !== round.previousScope) throw new Error("Alvos alterados")
    return await validate(script, config, async (method, item, plan) => {
      const prefix = script.parecer + "/" + script.versao + "/" + item.id + " "
      const output = await perform(method, item.alvo, plan, ctx, prefix)
      return output === blocked ? null : output
    }, round.selected)
  }

  // O modelo identifica a versão revisada. Somente o executor produz os resultados.
  async function runEmission(args, ctx, retest = false) {
    const keys = ["parecer", "versao", "referencia"]
    if (retest) keys.push("anterior", "referenciaAnterior")
    if (ctx.agent !== "validador" || ctx.abort.aborted || !args || Object.keys(args).length !== keys.length
        || !keys.every(k => typeof args[k] === "string") || !/^[a-f0-9]{64}$/.test(args.referencia)
        || (retest && !/^[a-f0-9]{64}$/.test(args.referenciaAnterior))) {
      return "Emissão sem autorização ou referência inválida."
    }
    const { parecer, versao, referencia, anterior, referenciaAnterior } = args
    const round = {}
    let evaluation
    try {
      const pair = retest
        ? await document("ler_reteste", { parecer, versao, anterior }, ctx.abort)
        : await document("ler_emissao", { parecer, versao, parte: 1 }, ctx.abort)
      if (pair.erro || pair.referencia !== referencia || pair.roteiro.parecer !== parecer ||
          pair.roteiro.versao !== versao) return "Emissão alterada ou indisponível. Revise o par antes de executar."
      if (retest) {
        if (pair.anterior !== anterior || pair.referenciaAnterior !== referenciaAnterior ||
            !Array.isArray(pair.selecionados)) return "Confira o relatório anterior. Nenhum reteste iniciado."
        round.selected = new Set(pair.selecionados)
        round.previousScope = pair.escopo
      }
      const inicioUTC = new Date().toISOString()
      const result = await runScript(pair.roteiro, ctx, round)
      evaluation = { ...JSON.parse(result), inicioUTC, fimUTC: new Date().toISOString() }
    } catch {
      return "Validação interrompida. Confira a emissão, os aliases e o roteiro. Não tente novamente sem novo pedido."
    }
    // Uma recusa interrompe as CLIs. Ainda é possível registrar o resultado parcial local.
    try {
      const saved = await document(retest ? "salvar_reteste" : "salvar_validacao",
        { ...args, escopo: round.scope, avaliacao: evaluation })
      if (saved.word) return JSON.stringify({ ...evaluation, relatorio: saved.word, contagens: saved.contagens, evolucao: saved.evolucao })
    } catch { /* Preservar as evidências sanitizadas se o Word falhar. */ }
    return JSON.stringify({ ...evaluation, erro: "Não foi possível gravar o Word. Confira a versão e a pasta local. Não repita as consultas." })
  }

  return {
    async event({ event }) {
      const p = event.properties
      if (event.type === "permission.asked") {
        const request = pending.get(p.metadata?.consultaID)
        if (request && request.session === p.sessionID && request.permission === p.permission) {
          request.id = p.id
        }
      }
      if (event.type === "permission.replied" && p.requestID) {
        for (const request of pending.values()) {
          if (request.id === p.requestID && request.session === p.sessionID) {
            request.confirm(p.reply === "once")
          }
        }
      }
    },
    tool: {
      consulta_cloud: {
        description: "Uma consulta de leitura a um alvo local por alias. Exige Allow once a cada chamada. Nunca informe IDs reais, flags ou comandos.",
        args: {
          operacao: { type: "string", enum: Object.keys(operations) },
          alvo: alias,
        },
        execute: (args, ctx) => execute("consulta_cloud", args, ctx),
      },
      validar_emissao: {
        description: "Executa uma única vez o roteiro do par local revisado e grava o relatório Word. Exclusivo do validador após pedido explícito. Exige Allow once por consulta. Use a referencia de ler_emissao.",
        args: {
          parecer: { type: "string" }, versao: { type: "string" },
          referencia: { type: "string", pattern: "^[a-f0-9]{64}$" },
        },
        execute: (args, ctx) => runEmission(args, ctx),
      },
      retestar_emissao: {
        description: "Apenas após pedido explícito de reteste. Use os cinco campos devolvidos por ler_reteste. Repete apenas desvios e pendências, pede Allow once por consulta e grava um novo Word comparativo.",
        args: {
          parecer: { type: "string" }, versao: { type: "string" }, anterior: { type: "string" },
          referencia: { type: "string", pattern: "^[a-f0-9]{64}$" },
          referenciaAnterior: { type: "string", pattern: "^[a-f0-9]{64}$" },
        },
        execute: (args, ctx) => runEmission(args, ctx, true),
      },
      validar_roteiro: {
        description: "Executa um roteiro avulso revisado, sem Word. Para uma emissão local use validar_emissao. Cada etapa de CLI exige confirmação independente. Use apenas após pedido de validação. Veja docs/parecer.md.",
        args: {
          roteiro: {
            type: "object", required: ["parecer", "versao", "itens"],
            properties: {
              parecer: { type: "string" }, versao: { type: "string" },
              itens: { type: "array", items: { type: "object" }, minItems: 1, maxItems: 40 },
            },
          },
        },
        async execute(args, ctx) {
          try {
            if (Object.keys(args).length !== 1) throw new Error()
            const script = structuredClone(args.roteiro)
            return await runScript(script, ctx)
          } catch {
            return "Não foi possível validar o roteiro. Confira o formato, os alvos locais, as operações e os campos em docs/parecer.md."
          }
        },
      },
      consulta_cli: {
        description: "Uma leitura por chamada com Allow once. Passe o alias e o vetor completo, por exemplo [\"aws\",\"ec2\",\"describe-instances\"] ou [\"oc\",\"get\",\"pods\"]. Consulte docs/consultas.md. Sem shell, IDs reais ou flags de contexto.",
        args: {
          alvo: alias,
          argumentos: { type: "array", items: { type: "string" }, minItems: 2, maxItems: 48 },
        },
        execute: (args, ctx) => execute("consulta_cli", args, ctx),
      },
    },
  }
}

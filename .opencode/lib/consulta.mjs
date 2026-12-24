import { randomUUID } from "node:crypto"
import { readFile } from "node:fs/promises"
import { homedir } from "node:os"
import { join } from "node:path"
import { operations, prepare, run } from "./provedores.mjs"

async function targets() {
  return JSON.parse(await readFile(join(homedir(), ".config/cloud-security-opencode/alvos.json"), "utf8"))
}

const aliasPattern = /^[a-z][a-z0-9-]{0,39}$/
const blocked = "Consulta não executada. É necessária uma autorização individual (Allow once)."

// A resolução de ask() sozinha também pode indicar uma regra preexistente de allow.
// Vincule a resposta explícita à sessão e à solicitação única desta execução.
export function createPlugin(load = targets, executePlan = run) {
  const pending = new Map()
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
          alvo: { type: "string", pattern: aliasPattern.source, description: "Alias cadastrado localmente pelo operador" },
        },
        async execute(args, ctx) {
          if (!args || typeof args.alvo !== "string" || !aliasPattern.test(args.alvo)
              || typeof args.operacao !== "string" || !Object.hasOwn(operations, args.operacao)
              || Object.keys(args).length !== 2) {
            return "Operação ou argumentos inválidos. Nenhum comando executado."
          }
          if (ctx.abort.aborted || process.argv.some(arg => /^--(auto|yolo|dangerously-skip-permissions)(=|$)/.test(arg))) {
            return blocked
          }
          let plan
          try {
            const config = await load()
            if (!Object.hasOwn(config, args.alvo)) throw new Error()
            plan = prepare(args.operacao, config[args.alvo])
          } catch {
            return "Alvo local ausente ou incompatível. Confira alvos.json e docs/consultas.md fora do chat."
          }

          const consultaID = randomUUID()
          // A TUI 1.x exibe o nome da permissão para ferramentas personalizadas.
          const permission = "consulta_cloud " + args.alvo + " | " + plan.label + " | Allow once"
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
        },
      },
    },
  }
}

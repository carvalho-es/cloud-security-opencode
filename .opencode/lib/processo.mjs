import { execFile } from "node:child_process"
import { existsSync } from "node:fs"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import { promisify } from "node:util"

const invoke = promisify(execFile)
const root = fileURLToPath(new URL("../../", import.meta.url))
const venv = join(root, "local/venv-parecer", process.platform === "win32" ? "Scripts/python.exe" : "bin/python")
const worker = join(root, "scripts/documentos/main.py")

export async function processDocument(op, args, signal) {
  const payload = JSON.stringify({ op, args })
  if (Buffer.byteLength(payload) > 512 * 1024) return { erro: "Reduza a emissão para até 512 KiB." }
  const python = existsSync(venv) ? venv : "python3"
  const call = invoke(python, ["-I", "-B", worker], {
    cwd: root, signal, timeout: 45000, maxBuffer: 24 * 1024 * 1024,
    env: { PATH: process.env.PATH, LANG: "C.UTF-8", SystemRoot: process.env.SystemRoot },
  })
  call.child.stdin.on("error", () => {}) // O erro do processo também encerra a promessa.
  call.child.stdin.end(payload)
  return JSON.parse((await call).stdout)
}

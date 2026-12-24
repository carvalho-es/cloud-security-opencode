"""Servidor MCP mínimo por stdio (JSON-RPC 2.0, uma mensagem por linha). Usa só a biblioteca padrão."""
import json
import signal
import sys
from threading import Event, Lock, Thread

from processo import Recusa, dumps, loads

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
PROGRESS = 10  # Segundos. O cliente renova o prazo da chamada a cada aviso.


def tool(description, properties, function):
    """Descreve uma ferramenta em que todos os parâmetros são obrigatórios."""
    schema = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    return {"description": description, "inputSchema": schema, "function": function}


class Server:
    def __init__(self, name, tools, source=None, sink=None):
        self.name, self.tools = name, tools
        self.source = source or sys.stdin.buffer
        self.sink = sink or sys.stdout.buffer
        self.lock = Lock()
        self.calls = {}

    def instructions(self):
        # O OpenCode não corrige um nome sem prefixo. A chamada falha antes de chegar ao servidor.
        example = next(iter(self.tools))
        return (f"O nome de toda ferramenta deste servidor começa com {self.name}_. Use {self.name}_{example}, nunca "
                f"{example}. Use somente as que aparecem na sua lista de ferramentas. Um erro de ferramenta indisponível "
                "por falta do prefixo não executou nada: corrija o nome e chame de novo.")

    def send(self, **message):
        line = json.dumps({"jsonrpc": "2.0", **message}, separators=(",", ":")).encode() + b"\n"
        with self.lock:
            try:
                self.sink.write(line)
                self.sink.flush()
            except (OSError, ValueError):
                pass  # O cliente encerrou a conexão.

    def error(self, key, code, message):
        self.send(id=key, error={"code": code, "message": message})

    def call(self, key, function, args, token, cancel):
        finished = Event()

        def progress():
            step = 0
            while not finished.wait(PROGRESS):
                step += 1
                self.send(method="notifications/progress", params={"progressToken": token, "progress": step})

        if token is not None:
            Thread(target=progress, daemon=True).start()
        image, failed = None, False
        try:
            result = function(args, cancel)
            if isinstance(result, tuple):
                result, image = result
            text = dumps(result)
        except Recusa as exc:
            text, failed = str(exc), True
        except Exception:  # Detalhes internos podem conter dados privados.
            text, failed = "Falha interna da ferramenta. Nenhum detalhe foi repassado.", True
        finally:
            finished.set()
            with self.lock:
                self.calls.pop(key, None)
        if cancel.is_set():
            return
        content = [{"type": "text", "text": text}]
        if image:
            content.append({"type": "image", "data": image, "mimeType": "image/png"})
        self.send(id=key, result={"content": content, "isError": failed})

    def handle(self, message):
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return self.error(None, -32600, "Mensagem inválida")
        method, key = message.get("method"), message.get("id")
        params = message.get("params")
        params = params if isinstance(params, dict) else {}
        if not isinstance(method, str):
            return  # Este servidor não faz solicitações, portanto não espera respostas.
        if "id" not in message:
            if method == "notifications/cancelled":
                target = params.get("requestId")
                if type(target) in (str, int):
                    with self.lock:
                        cancel = self.calls.get(target)
                    if cancel:
                        cancel.set()
            return
        if type(key) not in (str, int):
            return self.error(None, -32600, "Identificador inválido")
        if method == "initialize":
            version = params.get("protocolVersion")
            self.send(id=key, result={
                "protocolVersion": version if version in VERSIONS else VERSIONS[0],
                "capabilities": {"tools": {}}, "serverInfo": {"name": self.name, "version": "1.0.0"},
                "instructions": self.instructions()})
        elif method == "ping":
            self.send(id=key, result={})
        elif method == "tools/list":
            self.send(id=key, result={"tools": [
                {"name": name, "description": t["description"], "inputSchema": t["inputSchema"]}
                for name, t in self.tools.items()]})
        elif method == "tools/call":
            name, args, meta = params.get("name"), params.get("arguments", {}), params.get("_meta")
            if not isinstance(name, str) or name not in self.tools or not isinstance(args, dict):
                return self.error(key, -32602, "Ferramenta ou argumentos inválidos")
            token = meta.get("progressToken") if isinstance(meta, dict) else None
            cancel = Event()
            with self.lock:
                duplicate = key in self.calls
                if not duplicate:
                    self.calls[key] = cancel
            if duplicate:
                return self.error(key, -32600, "Identificador em uso")
            Thread(target=self.call, args=(key, self.tools[name]["function"], args, token, cancel)).start()
        else:
            self.error(key, -32601, "Método não disponível")

    def serve(self):
        # Ao encerrar, as threads em curso param as CLIs e ainda gravam o relatório parcial.
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        try:
            for line in self.source:
                if not line.strip():
                    continue
                try:
                    message = loads(line)
                except (ValueError, RecursionError):
                    self.error(None, -32700, "JSON inválido")
                    continue
                self.handle(message)
        except KeyboardInterrupt:
            pass
        finally:
            with self.lock:
                for cancel in self.calls.values():
                    cancel.set()

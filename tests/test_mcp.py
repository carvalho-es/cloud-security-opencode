"""Protocolo, processos reais dos servidores e confirmador em terminal simulado."""
import json
import os
from pathlib import Path
import select
import stat
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch

from apoio import MCP, ROOT, sample
import autorizacao
from processo import Recusa

CONFIG = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8"))
INIT = {"protocolVersion": "2025-11-25", "capabilities": {"roots": {}}, "clientInfo": {"name": "teste", "version": "1"}}


class Client:
    def __init__(self, name, home, path=None):
        _, *args = CONFIG["mcp"][name]["command"]
        env = {**os.environ, "HOME": str(home), "PATH": f"{path or home}:{os.environ['PATH']}"}
        self.proc = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.count = 0

    def send(self, method, params=None, key=None):
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        self.raw(json.dumps(message if key is None else {**message, "id": key}).encode())

    def raw(self, line):
        self.proc.stdin.write(line + b"\n")
        self.proc.stdin.flush()

    def receive(self, timeout=20):
        if not select.select([self.proc.stdout], [], [], timeout)[0]:
            raise TimeoutError
        return json.loads(self.proc.stdout.readline())

    def request(self, method, params=None):
        self.count += 1
        self.send(method, params, self.count)
        reply = self.receive()
        assert reply["id"] == self.count, reply
        return reply

    def call(self, name, **args):
        result = self.request("tools/call", {"name": name, "arguments": args})["result"]
        return result["isError"], result["content"]

    def close(self):
        self.proc.stdin.close()
        code = self.proc.wait(10)
        self.proc.stdout.close()
        return code


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        folder = self.home / ".config/cloud-security-opencode"
        folder.mkdir(parents=True)
        (folder / "alvos.json").write_text(json.dumps(sample("alvos.exemplo")))

    def client(self, name):
        client = Client(name, self.home)
        self.addCleanup(lambda: client.proc.poll() is None and client.close())
        return client


class Protocolo(Base):
    def test_configuracao_declara_servidores_python_sem_dependencias(self):
        self.assertEqual(CONFIG["mcp"].keys(), {"consulta", "documentos"})
        for name, server in CONFIG["mcp"].items():
            self.assertEqual((server["type"], server["enabled"]), ("local", True))
            self.assertEqual(server["command"], ["python3", "-I", "-B", f".opencode/mcp/{name}.py"])
        self.assertEqual(list(ROOT.glob(".opencode/plugins/*")) + list(ROOT.glob(".opencode/lib/*")), [])

    def test_negociacao_e_catalogo(self):
        expected = {"consulta": {"cloud", "cli", "validar_emissao", "retestar_emissao", "validar_roteiro"},
                    "documentos": {"ler_anexo", "emitir_parecer", "ler_reteste", "ler_emissao"}}
        for name, names in expected.items():
            client = self.client(name)
            result = client.request("initialize", INIT)["result"]
            self.assertEqual((result["protocolVersion"], result["serverInfo"]["name"]), ("2025-11-25", name))
            self.assertIn(f"começa com {name}_.", result["instructions"])
            client.send("notifications/initialized")
            self.assertEqual(client.request("ping")["result"], {})
            tools = client.request("tools/list")["result"]["tools"]
            self.assertEqual({t["name"] for t in tools}, names)
            for item in tools:
                schema = item["inputSchema"]
                self.assertEqual(set(schema["required"]), schema["properties"].keys())
                self.assertIs(schema["additionalProperties"], False)
            self.assertEqual(client.close(), 0)
        client = self.client("consulta")
        self.assertEqual(client.request("initialize", {"protocolVersion": "1900-01-01"})["result"]["protocolVersion"], "2025-11-25")

    def test_mensagens_invalidas_nao_derrubam_o_servidor(self):
        client = self.client("consulta")
        for line, code in ((b"{", -32700), (b'{"a":NaN}', -32700), (b"[" * 200000, -32700), (b"\xff", -32700),
                           (b"[]", -32600), (b"1", -32600), (b'{"jsonrpc":"2.0","id":null,"method":"ping"}', -32600),
                           (b'{"jsonrpc":"2.0","id":9,"method":"resources/list"}', -32601),
                           (b'{"jsonrpc":"2.0","id":9,"method":"tools/call","params":{"name":"shell"}}', -32602),
                           (b'{"jsonrpc":"2.0","id":9,"method":"tools/call","params":{"name":"cli","arguments":[]}}', -32602)):
            client.raw(line)
            self.assertEqual(client.receive()["error"]["code"], code, line[:60])
        client.raw(b'{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":[]}}')
        self.assertEqual(client.request("ping")["result"], {})

    def test_sem_confirmador_nenhuma_cli_inicia(self):
        marker = self.home / "executou"
        (self.home / "aws").write_text(f"#!/bin/sh\ntouch {marker}\n")
        (self.home / "aws").chmod(stat.S_IRWXU)
        client = self.client("consulta")
        for name, args in (("cloud", {"alvo": "auditoria", "operacao": "aws-identidade"}),
                           ("cli", {"alvo": "auditoria", "argumentos": ["aws", "iam", "list-roles"]}),
                           ("validar_roteiro", {"roteiro": sample("roteiro")})):
            failed, content = client.call(name, **args)
            self.assertTrue(failed)
            self.assertIn("aprovar.py", content[0]["text"])
        self.assertFalse(marker.exists())


@unittest.skipIf(os.name == "nt", "requer soquete Unix e pseudoterminal")
class Confirmador(Base):
    def setUp(self):
        super().setUp()
        self.log = self.home / "chamadas"
        (self.home / "aws").write_text(
            f"#!/bin/sh\necho \"$*\" >> {self.log}\necho '{{\"Account\":\"000000000000\",\"Arn\":\"privado\"}}'\n")
        (self.home / "aws").chmod(stat.S_IRWXU)

    def operator(self):
        import pty
        master, slave = pty.openpty()
        proc = subprocess.Popen([sys.executable, "-B", str(MCP / "aprovar.py")], stdin=slave, stdout=slave, stderr=slave,
                                env={**os.environ, "HOME": str(self.home)}, start_new_session=True)
        os.close(slave)
        self.addCleanup(os.close, master)
        self.addCleanup(lambda: (proc.kill(), proc.wait()))
        self.proc, self.terminal = proc, master
        self.expect("Confirmador aberto")

    def expect(self, text):
        shown, deadline = "", time.monotonic() + 15
        while text not in shown:
            if not select.select([self.terminal], [], [], max(0, deadline - time.monotonic()))[0]:
                raise TimeoutError(shown)
            shown += os.read(self.terminal, 4096).decode()
        return shown

    def test_aprovacao_vale_para_uma_consulta(self):
        self.operator()
        client = self.client("consulta")
        call = {"name": "cloud", "arguments": {"alvo": "auditoria", "operacao": "aws-identidade"}}
        for key, reply in enumerate((b"s\n", b"n\n", b"\n", b"always\n", b"\x04", b"S\n"), 1):
            os.write(self.terminal, b"s\ns\n")  # Digitação antecipada é descartada.
            time.sleep(0.1)
            client.send("tools/call", call, key)
            shown = self.expect("[s/N]")
            self.assertIn("auditoria", shown)
            self.assertIn("aws sts get-caller-identity", shown)
            time.sleep(0.1)
            os.write(self.terminal, reply)
            result = client.receive()["result"]
            approved = reply.strip().lower() == b"s"
            self.assertEqual(result["isError"], not approved, (reply, result))
            self.assertNotIn("privado", json.dumps(result))
            if approved:
                self.assertIs(json.loads(result["content"][0]["text"])["resumo"]["contaConfere"], True)
        self.assertEqual(len(self.log.read_text().splitlines()), 2)

    def test_cancelamento_no_cliente_retira_o_pedido(self):
        self.operator()
        client = self.client("consulta")
        client.send("tools/call", {"name": "cloud", "arguments": {"alvo": "auditoria", "operacao": "aws-identidade"}}, 7)
        self.expect("[s/N]")
        client.send("notifications/cancelled", {"requestId": 7})
        self.expect("cancelado ou expirado")
        os.write(self.terminal, b"s\n")
        self.assertEqual(client.request("ping")["result"], {})  # Sem resposta para a chamada cancelada.
        self.assertFalse(self.log.exists())

    def test_encerrar_o_servidor_com_pedido_pendente(self):
        self.operator()
        client = self.client("consulta")
        client.send("tools/call", {"name": "cloud", "arguments": {"alvo": "auditoria", "operacao": "aws-identidade"}}, 7)
        self.expect("[s/N]")
        self.assertEqual(client.close(), 0)
        self.expect("cancelado ou expirado")
        self.assertFalse(self.log.exists())

    def test_exige_terminal_pasta_privada_e_instancia_unica(self):
        def start(**options):
            return subprocess.run([sys.executable, "-B", str(MCP / "aprovar.py")], capture_output=True, text=True, timeout=20,
                                  env={**os.environ, "HOME": str(self.home)}, **options)
        self.assertIn("terminal interativo", start(input="s\n" * 5).stderr)
        self.operator()
        folder = self.home / ".config/cloud-security-opencode/aprovacao"
        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
        with patch.object(autorizacao, "FOLDER", folder), patch.object(autorizacao, "SOCKET", folder / "soquete"):
            autorizacao.available()
            folder.chmod(0o755)
            with self.assertRaises(Recusa):
                autorizacao.available()

    def test_resposta_de_outro_pedido_nao_autoriza(self):
        import socket
        folder = self.home / "a"
        folder.mkdir(mode=0o700)
        for reply, expected in ((lambda k: f"aprovado {k}\n", True), (lambda k: "aprovado " + "0" * 32 + "\n", False),
                                (lambda k: f"aprovado {k}", False), (lambda k: "x" * 300, False), (lambda k: "", False)):
            path = folder / "soquete"
            path.unlink(missing_ok=True)
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(str(path))
                listener.listen()

                def respond():
                    channel, _ = listener.accept()
                    with channel:
                        channel.sendall(reply(json.loads(channel.recv(4096))["id"]).encode())
                thread = Thread(target=respond)
                thread.start()
                with patch.object(autorizacao, "FOLDER", folder), patch.object(autorizacao, "SOCKET", path):
                    self.assertIs(autorizacao.authorize({"alvo": "x"}, Event()), expected)
                thread.join()


if __name__ == "__main__":
    unittest.main()

"""Execução de processos locais com limites. Nada do que os filhos escrevem chega ao stdio do MCP."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Thread
import time

ROOT = Path(__file__).resolve().parents[2]
VENV = ROOT / "local/venv-parecer" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WORKER = ROOT / "scripts/documentos/main.py"


class Recusa(Exception):
    """Falha cuja mensagem pode ser mostrada ao modelo."""


def dumps(value, **options):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False, **options)


def loads(text):
    def invalid(_):
        raise ValueError("JSON inválido")
    return json.loads(text, parse_constant=invalid)


def kill(proc):
    # As CLIs costumam ser scripts que abrem outro processo. Encerre o grupo inteiro.
    try:
        if hasattr(os, "killpg"):
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except (ProcessLookupError, PermissionError):
        pass


def execute(command, cancel, timeout, limit, data=b"", env=None, cwd=None):
    """Devolve o stdout. Encerra em cancelamento, prazo ou excesso e nunca repassa o stderr."""
    proc = subprocess.Popen(command, env=env, cwd=cwd, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    output = bytearray()
    exceeded = []

    def feed():
        try:
            with proc.stdin:
                proc.stdin.write(data)
        except OSError:
            pass  # O código de saída do processo também indica o erro.

    def drain(stream, keep):
        total = 0
        with stream:
            while block := stream.read1(65536):
                total += len(block)
                if total > limit:
                    exceeded.append(True)
                    return
                if keep:
                    output.extend(block)

    threads = [Thread(target=feed, daemon=True), Thread(target=drain, args=(proc.stdout, True), daemon=True),
               Thread(target=drain, args=(proc.stderr, False), daemon=True)]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + timeout
    try:
        while any(t.is_alive() for t in threads) or proc.poll() is None:
            if exceeded or cancel.is_set() or time.monotonic() > deadline:
                raise RuntimeError("Processo interrompido")
            time.sleep(0.02)
        if exceeded or cancel.is_set() or proc.returncode:
            raise RuntimeError("Processo sem resultado")
        return bytes(output)
    except BaseException:
        kill(proc)
        raise
    finally:
        proc.wait()


def process_document(op, args, cancel):
    payload = dumps({"op": op, "args": args}).encode()
    if len(payload) > 512 * 1024:
        return {"erro": "Reduza a emissão para até 512 KiB."}
    python = str(VENV) if VENV.exists() else sys.executable
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
    output = execute([python, "-I", "-B", str(WORKER)], cancel, timeout=45, limit=24 * 1024 * 1024,
                     data=payload, cwd=ROOT, env={**env, "LANG": "C.UTF-8"})
    return loads(output)

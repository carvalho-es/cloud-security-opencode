"""Autorização individual fora do alcance do modelo.

O cliente MCP do OpenCode 1.x não informa ao servidor se a resposta foi Allow once ou
Allow always nem mostra os argumentos no pedido. Por isso, cada consulta depende também de
uma confirmação no terminal do operador, em aprovar.py, por um soquete local privado.
"""
import os
from pathlib import Path
import select
import socket
import stat
import time
from uuid import uuid4

from processo import Recusa, dumps

FOLDER = Path.home() / ".config/cloud-security-opencode/aprovacao"
SOCKET = FOLDER / "soquete"
WAIT = 300  # Segundos para o operador responder.
UNAVAILABLE = ("Nenhum comando executado. O confirmador local não está aberto. Peça ao operador que execute "
               "python3 .opencode/mcp/aprovar.py em outro terminal. Não tente novamente sem novo pedido.")


class SemAprovacao(Recusa):
    def __init__(self):
        super().__init__("Consulta não executada. É necessária uma aprovação individual no confirmador local.")


def private(folder):
    info = folder.lstat()
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077


def connect():
    try:
        if not private(FOLDER):
            raise OSError
        channel = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            channel.settimeout(2)
            channel.connect(str(SOCKET))
        except BaseException:
            channel.close()
            raise
        return channel
    except (OSError, AttributeError):  # AttributeError: plataforma sem soquetes Unix.
        raise Recusa(UNAVAILABLE) from None


def available():
    connect().close()


def authorize(request, cancel):
    """Só devolve True para uma aprovação explícita deste pedido, dentro do prazo."""
    key = uuid4().hex
    with connect() as channel:
        try:
            channel.sendall(dumps({"id": key, **request}).encode() + b"\n")
            deadline = time.monotonic() + WAIT
            answer = b""
            while not cancel.is_set() and time.monotonic() < deadline:
                if not select.select([channel], [], [], 0.1)[0]:
                    continue
                block = channel.recv(256)
                answer += block
                if not block or b"\n" in answer or len(answer) > 256:
                    return answer == f"aprovado {key}\n".encode() and not cancel.is_set()
        except OSError:
            pass
    return False

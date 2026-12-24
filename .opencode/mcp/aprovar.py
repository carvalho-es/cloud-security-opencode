"""Confirmador local. O operador mantém este programa aberto em um terminal separado do OpenCode."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import select
import socket
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from autorizacao import FOLDER, SOCKET, WAIT, private
from processo import loads


def clean(value):
    # Sem sequências de escape: o pedido exibido deve ser o pedido executado.
    return re.sub(r"[^ -~]", "?", str(value))


def receive(channel):
    channel.settimeout(5)
    data = b""
    while b"\n" not in data and len(data) < 8192:
        block = channel.recv(4096)
        if not block:
            return None  # Apenas uma verificação de disponibilidade.
        data += block
    return loads(data)


def ask(channel, request):
    import termios
    print(f"\nPedido recebido às {datetime.now(timezone.utc):%H:%M:%S} UTC")
    for label, field in (("Ferramenta", "ferramenta"), ("Etapa", "etapa"), ("Alvo", "alvo"), ("Comando", "comando")):
        if request.get(field):
            print(f"  {label + ':':<12}{clean(request[field])}")
    print("Executar esta consulta uma única vez? [s/N] ", end="", flush=True)
    stdin = sys.stdin.fileno()
    termios.tcflush(stdin, termios.TCIFLUSH)  # Teclas digitadas antes do pedido não contam.
    ready, _, _ = select.select([channel, stdin], [], [], WAIT)
    if not ready or channel in ready:
        print("\nPedido cancelado ou expirado. Nada foi executado.")
        return
    if os.read(stdin, 1024).strip().lower() == b"s":
        channel.sendall(f"aprovado {request['id']}\n".encode())
        print("Aprovada somente esta consulta.")
    else:
        print("Recusada.")


def main():
    if not hasattr(socket, "AF_UNIX"):
        sys.exit("Este sistema não oferece soquetes Unix ao Python. Use Linux, macOS ou WSL.")
    if not sys.stdin.isatty():
        sys.exit("Execute em um terminal interativo. Respostas automáticas não são aceitas.")
    os.umask(0o077)
    FOLDER.mkdir(parents=True, exist_ok=True)
    if not private(FOLDER):
        sys.exit(f"A pasta {FOLDER} deve ser sua e ter permissão 700.")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
        try:
            probe.connect(str(SOCKET))
        except (FileNotFoundError, ConnectionRefusedError):
            SOCKET.unlink(missing_ok=True)
        else:
            sys.exit("Já existe um confirmador aberto.")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(SOCKET))
        listener.listen(8)
        print("Confirmador aberto. Os pedidos de consulta aparecem aqui. Ctrl+C encerra.", flush=True)
        try:
            while True:
                channel, _ = listener.accept()
                with channel:
                    try:
                        request = receive(channel)
                        if request:
                            ask(channel, request)
                    except (OSError, ValueError, KeyError, AttributeError):
                        print("\nPedido inválido ou interrompido. Nada foi executado.")
        except KeyboardInterrupt:
            print("\nConfirmador encerrado.")
        finally:
            SOCKET.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

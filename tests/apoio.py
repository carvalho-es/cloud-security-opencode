"""Recursos comuns aos testes dos servidores MCP."""
import json
from pathlib import Path
import sys
from threading import Event

ROOT = Path(__file__).resolve().parents[1]
MCP = ROOT / ".opencode/mcp"
sys.path.insert(0, str(MCP))
NOW = "2026-01-01T00:00:00Z"


def sample(name):
    return json.loads((ROOT / "exemplos" / (name + ".json")).read_text(encoding="utf-8"))


TARGETS = sample("alvos.exemplo")
AWS, AZURE, GCP, ONPREM, OCI = TARGETS.values()


def answer(plan, summary):
    return {"consulta": plan["label"], "fimUTC": NOW, "resumo": summary}


class Operator:
    """Responde aos pedidos na ordem dada e registra o que foi mostrado."""
    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, request, cancel):
        self.requests.append(request)
        reply = self.answers.pop(0)
        if reply == "cancela":
            cancel.set()
            return True
        return reply


def never():
    return Event()

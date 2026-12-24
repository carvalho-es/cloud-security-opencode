from fnmatch import fnmatchcase
import json
import os
import re
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / ".opencode"
CONFIG = json.loads((RAIZ / "opencode.json").read_text())
AGENTES = {p.stem: p for p in (PASTA / "agents").glob("*.md")}
COMANDOS = {p.stem: p for p in (PASTA / "commands").glob("*.md")}
SKILLS = {p.parent.name: p for p in (PASTA / "skills").glob("*/SKILL.md")}


class TestProjeto(unittest.TestCase):
    def test_permissoes(self):
        self.assertEqual(CONFIG["default_agent"], "cloud-soc")
        self.assertEqual(CONFIG["share"], "disabled")
        self.assertNotIn("model", CONFIG)
        self.assertTrue({"oci", "onprem", "aws", "gcp", "azure"} <= AGENTES.keys())
        self.assertTrue({"oci", "onprem", "parecer", "validar-projeto"} <= COMANDOS.keys())
        self.assertNotIn("ocp", AGENTES)
        self.assertNotIn("ocp", COMANDOS)
        regras = CONFIG["permission"]
        self.assertEqual(next(iter(regras)), "*")
        self.assertEqual(regras["*"], "deny")
        self.assertEqual(set(regras), {"*", "read", "question", "skill", "task", "consulta_cloud", "consulta_cli", "consulta_validar_roteiro"})
        for consulta in ("consulta_cloud", "consulta_cli", "consulta_validar_roteiro"):
            self.assertEqual(regras[consulta], "ask")
        self.assertEqual(regras["read"]["*"], "deny")
        self.assertEqual(regras["skill"], {"*": "deny", **dict.fromkeys(SKILLS, "allow")})
        subs = AGENTES.keys() - {"cloud-soc"}
        self.assertEqual(regras["task"], {"*": "deny", **dict.fromkeys(subs, "allow")})

    def test_definicoes(self):
        for path in [*AGENTES.values(), *COMANDOS.values(), *SKILLS.values()]:
            with self.subTest(path=path):
                inicio, meta, corpo = path.read_text().split("---\n", 2)
                self.assertFalse(inicio)
                self.assertRegex(meta, r"(?m)^description: \S")
                self.assertNotRegex(meta, r"(?m)^model:")
                self.assertTrue(corpo.strip())
                if path.name == "SKILL.md":
                    self.assertIn(f"name: {path.parent.name}\n", meta)
                elif path.parent.name == "commands":
                    self.assertIn("agent: cloud-soc", meta)
                    self.assertNotIn("!" + chr(96), corpo)
                    skill = re.search(r"skill ([a-z0-9-]+)", corpo)
                    self.assertIsNotNone(skill)
                    self.assertIn(skill[1], SKILLS)

    def test_ferramentas_citadas_com_prefixo(self):
        curtos = r"(?:ler_(?:anexo|emissao|reteste)|emitir_parecer|(?:validar|retestar)_emissao|validar_roteiro)"
        arquivos = [*AGENTES.values(), *COMANDOS.values(), *SKILLS.values(), RAIZ / "AGENTS.md", RAIZ / "README.md",
                    *(p for pasta in ("docs", "modelos", "exemplos") for p in (RAIZ / pasta).glob("*.md"))]
        for path in arquivos:
            with self.subTest(path=path):
                texto = path.read_text().replace("nunca ler_anexo", "")
                self.assertEqual(re.findall(rf"\b{curtos}\b", texto), [])

    def test_catalogo_readme(self):
        guia = (RAIZ / "README.md").read_text()
        for nome in COMANDOS:
            self.assertIn("`/" + nome + "`", guia)
        for arquivo in [*AGENTES.values(), *SKILLS.values()]:
            self.assertIn("(" + arquivo.relative_to(RAIZ).as_posix() + ")", guia)

    def test_links_locais(self):
        for origem in [RAIZ / "README.md", *(RAIZ / "docs").glob("*.md")]:
            for link in re.findall(r"\]\(([^)]+)\)", origem.read_text()):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((origem.parent / link.split("#")[0]).exists(), link)

    def test_laboratorio_usa_mesma_agregacao(self):
        pasta = RAIZ / "consultas/kql"
        def logica(nome):
            return (pasta / nome).read_text().split("| where isnotempty", 1)[1]
        self.assertEqual(logica("entradas-entra.kql"), logica("laboratorio.kql"))

    @unittest.skipUnless(os.getenv("TESTAR_OPENCODE") == "1", "teste opcional do OpenCode 1.x")
    def test_opencode(self):
        def debug(*args):
            saida = subprocess.check_output(["opencode", "debug", *args], cwd=RAIZ, timeout=45)
            return json.loads(saida)

        config = debug("config")
        self.assertEqual(config["default_agent"], "cloud-soc")
        self.assertEqual(config["mcp"], CONFIG["mcp"])
        self.assertTrue(COMANDOS.keys() <= config["command"].keys())
        self.assertTrue(SKILLS.keys() <= {s["name"] for s in debug("skill")})
        for nome in AGENTES:
            agente = debug("agent", nome)
            principal = nome == "cloud-soc"
            self.assertEqual(agente["mode"], "primary" if principal else "subagent")
            ferramentas = agente["tools"]
            self.assertTrue(ferramentas["skill"] and ferramentas["read"])
            # O comando de depuração não lista ferramentas MCP. Avalie as regras efetivas: a última que casa decide.
            def acao(ferramenta):
                return [r["action"] for r in agente["permission"]
                        if fnmatchcase(ferramenta, r["permission"]) and r["pattern"] == "*"][-1]
            for consulta in ("consulta_cloud", "consulta_cli", "consulta_validar_roteiro"):
                self.assertEqual(acao(consulta), "deny" if nome == "parecer" else "ask", (nome, consulta))
            for exclusivo, permitidas in {
                "parecer": ("documentos_ler_anexo", "documentos_emitir_parecer"),
                "validador": ("documentos_ler_emissao", "documentos_ler_reteste",
                              "consulta_validar_emissao", "consulta_retestar_emissao"),
            }.items():
                for ferramenta in permitidas:
                    self.assertEqual(acao(ferramenta), "allow" if nome == exclusivo else "deny", (nome, ferramenta))
            self.assertEqual(ferramentas["task"], principal)
            for bloqueada in ["edit", "write", "bash", "webfetch", "websearch"]:
                self.assertFalse(ferramentas.get(bloqueada), (nome, bloqueada))

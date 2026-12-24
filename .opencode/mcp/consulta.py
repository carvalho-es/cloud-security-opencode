"""Servidor MCP das consultas de leitura e da validação de roteiros."""
from hashlib import sha256
from pathlib import Path
import sys
from threading import Event

sys.path.insert(0, str(Path(__file__).resolve().parent))
from autorizacao import SemAprovacao, authorize, available
from cli import prepare_cli
from processo import Recusa, dumps, loads, process_document
from provedores import OPERATIONS, matches, prepare, run, utc
from roteiro import ALIAS, validate
from servidor import Server, tool

HASH = r"[a-f0-9]{64}"
TEXT = {"type": "string"}
STAMP = {"type": "string", "pattern": f"^{HASH}$"}
TARGET = {"type": "string", "pattern": f"^{ALIAS}$", "description": "Alias cadastrado localmente pelo operador"}


def load_targets():
    return loads((Path.home() / ".config/cloud-security-opencode/alvos.json").read_text(encoding="utf-8"))


class Queries:
    def __init__(self, load=load_targets, execute=run, document=process_document, approve=authorize, ready=available):
        self.load, self.execute, self.document, self.approve, self.ready = load, execute, document, approve, ready

    def query(self, method, args, cancel, prepare_plan, key):
        if args.keys() != {"alvo", key} or not matches(ALIAS, args["alvo"]):
            raise Recusa("Operação ou argumentos inválidos. Nenhum comando executado.")
        try:
            plan = prepare_plan(args[key], self.load()[args["alvo"]])
        except Exception:
            raise Recusa("Alvo, comando ou parâmetros sem validação de leitura. "
                         "Confira alvos.json e docs/consultas.md fora do chat.") from None
        return self.perform(method, args["alvo"], plan, cancel)

    def cloud(self, args, cancel):
        return self.query("consulta_cloud", args, cancel, prepare, "operacao")

    def cli(self, args, cancel):
        return self.query("consulta_cli", args, cancel, prepare_cli, "argumentos")

    def perform(self, method, target, plan, cancel, step=""):
        # O plano aprovado é o mesmo objeto executado. Cada chamada pede uma nova confirmação.
        request = {"ferramenta": method, "etapa": step, "alvo": target, "comando": plan["label"]}
        if cancel.is_set() or self.approve(request, cancel) is not True or cancel.is_set():
            raise SemAprovacao()
        return self.execute(plan, cancel)

    def run_script(self, script, cancel, selected=None, previous=None):
        items = script["itens"]
        config = {} if all(i["metodo"] == "manual" for i in items) else self.load()
        # Vincule os aliases à configuração efetiva sem enviar seus valores ao modelo.
        aliases = dict.fromkeys(i["alvo"] for i in items if i.get("alvo"))
        scope = sha256(dumps([[a, config.get(a)] for a in aliases], sort_keys=True).encode()).hexdigest()
        if previous and scope != previous:
            raise ValueError("Alvos alterados")

        def perform(method, record, plan):
            step = f"{script['parecer']}/{script['versao']}/{record['id']}"
            return self.perform(method, record["alvo"], plan, cancel, step)

        if any(i["metodo"] != "manual" and (selected is None or i["id"] in selected) for i in items):
            self.ready()  # Sem confirmador, não gere um relatório de consultas recusadas.
        return validate(script, config, perform, selected), scope

    def script(self, args, cancel):
        try:
            if args.keys() != {"roteiro"}:
                raise ValueError
            return self.run_script(args["roteiro"], cancel)[0]
        except Recusa:
            raise
        except Exception:
            raise Recusa("Não foi possível validar o roteiro. Confira o formato, os alvos locais, as operações "
                         "e os campos em docs/parecer.md.") from None

    def emission(self, args, cancel):
        return self.run_emission(args, cancel, False)

    def retest(self, args, cancel):
        return self.run_emission(args, cancel, True)

    def run_emission(self, args, cancel, retest):
        """O modelo identifica a versão revisada. Somente o executor produz os resultados."""
        keys = {"parecer", "versao", "referencia"} | ({"anterior", "referenciaAnterior"} if retest else set())
        if (cancel.is_set() or args.keys() != keys or not all(isinstance(v, str) for v in args.values())
                or not matches(HASH, args["referencia"]) or retest and not matches(HASH, args["referenciaAnterior"])):
            raise Recusa("Emissão sem autorização ou referência inválida.")
        pair_id = {"parecer": args["parecer"], "versao": args["versao"]}
        selected = previous = None
        try:
            pair = (self.document("ler_reteste", {**pair_id, "anterior": args["anterior"]}, cancel) if retest
                    else self.document("ler_emissao", {**pair_id, "parte": 1}, cancel))
            if (pair.get("erro") or pair["referencia"] != args["referencia"]
                    or any(pair["roteiro"][k] != v for k, v in pair_id.items())):
                raise Recusa("Emissão alterada ou indisponível. Revise o par antes de executar.")
            if retest:
                if any(pair[k] != args[k] for k in ("anterior", "referenciaAnterior")):
                    raise Recusa("Confira o relatório anterior. Nenhum reteste iniciado.")
                selected, previous = set(pair["selecionados"]), pair.get("escopo")
            start = utc()
            result, scope = self.run_script(pair["roteiro"], cancel, selected, previous)
            evaluation = {**result, "inicioUTC": start, "fimUTC": utc()}
        except Recusa:
            raise
        except Exception:
            raise Recusa("Validação interrompida. Confira a emissão, os aliases e o roteiro. "
                         "Não tente novamente sem novo pedido.") from None
        # Uma recusa ou cancelamento interrompe as CLIs, mas não a gravação do resultado parcial local.
        try:
            saved = self.document("salvar_reteste" if retest else "salvar_validacao",
                                  {**args, "escopo": scope, "avaliacao": evaluation}, Event())
            extra = {"evolucao": saved["evolucao"]} if retest else {}
            return {**evaluation, "relatorio": saved["word"], "contagens": saved.get("contagens"), **extra}
        except Exception:  # Preserve as evidências sanitizadas se o Word falhar.
            return {**evaluation, "erro": "Não foi possível gravar o Word. Confira a versão e a pasta local. "
                                          "Não repita as consultas."}


def tools(queries):
    pair = {"parecer": TEXT, "versao": TEXT, "referencia": STAMP}
    return {
        "cloud": tool(
            "Uma consulta de leitura a um alvo local por alias. O operador confirma cada chamada em um terminal "
            "separado. Nunca informe IDs reais, flags ou comandos.",
            {"operacao": {"type": "string", "enum": list(OPERATIONS)}, "alvo": TARGET}, queries.cloud),
        "cli": tool(
            'Uma leitura por chamada, com confirmação do operador. Passe o alias e o vetor completo, por exemplo '
            '["aws","ec2","describe-instances"] ou ["oc","get","pods"]. Consulte docs/consultas.md. '
            "Sem shell, IDs reais ou flags de contexto.",
            {"alvo": TARGET, "argumentos": {"type": "array", "items": TEXT, "minItems": 2, "maxItems": 48}}, queries.cli),
        "validar_emissao": tool(
            "Executa uma única vez o roteiro do par local revisado e grava o relatório Word. Exclusivo do validador "
            "após pedido explícito. O operador confirma cada consulta. Use a referencia de documentos_ler_emissao.",
            pair, queries.emission),
        "retestar_emissao": tool(
            "Apenas após pedido explícito de reteste. Use os cinco campos devolvidos por documentos_ler_reteste. "
            "Repete apenas desvios e pendências, com confirmação do operador por consulta, e grava um novo Word "
            "comparativo.", {**pair, "anterior": TEXT, "referenciaAnterior": STAMP}, queries.retest),
        "validar_roteiro": tool(
            "Executa um roteiro avulso revisado, sem Word. Para uma emissão local use consulta_validar_emissao. "
            "Cada etapa de CLI exige confirmação independente. Use apenas após pedido de validação. "
            "Veja docs/parecer.md.",
            {"roteiro": {"type": "object", "required": ["parecer", "versao", "itens"], "properties": {
                "parecer": TEXT, "versao": TEXT,
                "itens": {"type": "array", "items": {"type": "object"}, "minItems": 1, "maxItems": 40}}}},
            queries.script),
    }


if __name__ == "__main__":
    Server("consulta", tools(Queries())).serve()

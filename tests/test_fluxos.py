from copy import deepcopy
import json
import unittest

from apoio import NOW, ROOT, TARGETS, Operator, answer, never, sample
from autorizacao import SemAprovacao
from consulta import Queries
from documentos import Documents
from processo import Recusa, dumps
from roteiro import compile_script, validate

SCRIPT = sample("roteiro")
SIMULATED = {
    "T01": {"contaConfere": True}, "T02": SCRIPT["itens"][1]["esperado"], "T03": {"PolicyStatus.IsPublic": False},
    "T05": {"ativa": False, "erroEntrega": False}, "T07": {"Status": "Enabled"},
}
EMISSION = {"parecer": SCRIPT["parecer"], "versao": SCRIPT["versao"], "referencia": "b" * 64}
RETEST = {**EMISSION, "anterior": "validacao-20261224T104317Z-6f181b68e1.docx", "referenciaAnterior": "c" * 64}


class Session:
    def __init__(self, *answers, document=None, ready=lambda: None):
        self.operator, self.calls = Operator(*answers), []
        self.queries = Queries(lambda: TARGETS, self.execute, document, self.operator, ready)

    def execute(self, plan, cancel):
        self.calls.append(plan["bin"])
        return answer(plan, SIMULATED[self.steps[-1]])

    @property
    def steps(self):
        return [r["etapa"].split("/")[-1] for r in self.operator.requests]


def states(result):
    return [r["estado"] for r in result["resultados"]]


class Roteiro(unittest.TestCase):
    def test_oito_itens_pedem_cinco_confirmacoes(self):
        s = Session(*[True] * 5)
        result = s.queries.script({"roteiro": SCRIPT}, never())
        self.assertEqual(states(result), ["ATENDIDO", "ATENDIDO", "ATENDIDO", "PENDENTE_MANUAL", "DESVIO",
                                          "PENDENTE_MANUAL", "ATENDIDO", "PENDENTE_MANUAL"])
        self.assertEqual(s.steps, ["T01", "T02", "T03", "T05", "T07"])
        self.assertEqual(len(s.calls), 5)
        self.assertEqual(s.operator.requests[2]["etapa"], "PC-EXEMPLO/1.0/T03")
        self.assertIn("get-bucket-policy-status", s.operator.requests[2]["comando"])
        self.assertIs(result["interrompido"], False)

    def test_recusa_ou_identidade_divergente_interrompe(self):
        s = Session(True, False)
        result = s.queries.script({"roteiro": SCRIPT}, never())
        self.assertIs(result["interrompido"], True)
        self.assertEqual(result["resultados"][1]["motivo"], "Sem aprovação individual")
        self.assertEqual(states(result)[1:3], ["INCONCLUSIVO", "NAO_EXECUTADO"])
        self.assertEqual((len(s.calls), len(s.steps)), (1, 2))
        for summary in ({"contaConfere": False}, {}, {"contaConfere": None}, {"contaConfere": 1}):
            result = validate(SCRIPT, TARGETS, lambda method, item, plan: answer(plan, summary))
            self.assertIs(result["interrompido"], True)
            self.assertEqual(states(result)[1], "NAO_EXECUTADO")
        self.assertEqual(states(result)[0], "INCONCLUSIVO")

    def test_roteiro_malformado_e_rejeitado_por_inteiro(self):
        for patch in ({"id": "T01"}, {"metodo": "shell"}, {"argumentos": ["aws", "s3", "rm"]}, {"esperado": {}},
                      {"esperado": {"Status": "arbitrario"}}, {"esperado": {"IsLogging": 1}}, {"alvo": "outro"},
                      {"extra": True}, {"id": "T07\n"}):
            with self.subTest(patch):
                bad = deepcopy(SCRIPT)
                bad["itens"][6].update(patch)
                with self.assertRaises(ValueError):
                    compile_script(bad, TARGETS)
                s = Session(True)
                with self.assertRaises(Recusa):
                    s.queries.script({"roteiro": bad}, never())
                self.assertEqual(s.steps, [])

    def test_falha_de_coleta_nao_produz_conformidade(self):
        def failure(*_):
            raise Recusa("erro interno confidencial")
        result = validate(SCRIPT, TARGETS, failure)
        self.assertEqual(result["resultados"][0]["motivo"], "Consulta sem resultado válido")
        self.assertEqual(states(result)[1], "NAO_EXECUTADO")
        self.assertNotIn("confidencial", dumps(result))
        result = validate(SCRIPT, TARGETS, lambda method, item, plan: answer(
            plan, {} if item["id"] == "T03" else SIMULATED[item["id"]]))
        self.assertEqual(states(result)[2], "INCONCLUSIVO")
        self.assertIsNone(result["resultados"][2]["evidencia"]["PolicyStatus.IsPublic"]["observado"])

    def test_exemplos_documentados_de_azure_e_gcp(self):
        doc = (ROOT / "docs/parecer.md").read_text(encoding="utf-8")
        script = {"parecer": "PC", "versao": "1.0", "itens": json.loads(doc.split("```json")[1].split("```")[0])}
        plans = [s["plan"] for s in compile_script(script, TARGETS)]
        self.assertIn("exemplo", plans[0]["args"])
        self.assertIn("gs://bucket-exemplo", plans[1]["args"])
        responses = {"T-AZ": {"enableHttpsTrafficOnly": True, "allowBlobPublicAccess": False}}
        result = validate(script, TARGETS, lambda method, item, plan: answer(
            plan, plan["summarize"](responses.get(item["id"], {"public_access_prevention": "inherited"}))))
        self.assertEqual(states(result), ["ATENDIDO", "DESVIO"])

    def test_atalho_de_pod_no_roteiro(self):
        def script(**item):
            return {"parecer": "PC", "versao": "1.0", "itens": [{
                "id": "T01", "risco": "R01", "controle": "C01", "alvo": "cluster-lab", **item}]}
        cloud = {"metodo": "consulta_cloud", "esperado": {"hostNetwork": False}}
        for operation in ("onprem-pod", "ocp-pod"):
            for output, state in (("restricted-v2|false", "ATENDIDO"), ("privileged|true", "DESVIO"),
                                  ("restricted-v2|", "ATENDIDO"),
                                  ("|", "ATENDIDO"), ("", "INCONCLUSIVO"), ("restricted-v2", "INCONCLUSIVO"),
                                  ("a|b|", "INCONCLUSIVO"), ("restricted-v2|outro", "INCONCLUSIVO")):
                with self.subTest(operation=operation, output=output):
                    result = validate(script(**cloud, operacao=operation), TARGETS,
                                      lambda method, item, plan: answer(plan, plan["summarize"](output)))
                    self.assertEqual(states(result), [state])
        for invalid in ({**cloud, "operacao": "onprem-pod", "esperado": {"scc": "restricted-v2"}},
                        {**cloud, "operacao": "onprem-rota", "esperado": {"tls": "edge"}},
                        {**cloud, "operacao": "onprem-rede", "esperado": {"politicas": 1}},
                        {"metodo": "consulta_cli", "argumentos": ["oc", "describe", "pod", ":pod"],
                         "esperado": {"spec.hostNetwork": False}}):
            with self.subTest(invalid), self.assertRaises(ValueError):
                compile_script(script(**invalid), TARGETS)

    def test_confirmador_ausente_nao_inicia_nem_gera_relatorio(self):
        def absent():
            raise Recusa("confirmador")
        saves = []
        s = Session(document=emission(saves), ready=absent)
        with self.assertRaisesRegex(Recusa, "confirmador"):
            s.queries.emission(EMISSION, never())
        self.assertEqual((saves, s.steps), ([], []))
        manual = {**SCRIPT, "itens": [SCRIPT["itens"][3]]}
        self.assertEqual(states(s.queries.script({"roteiro": manual}, never())), ["PENDENTE_MANUAL"])


def emission(saves, fail=False):
    def document(op, args, cancel):
        if op == "ler_emissao":
            assert args == {"parecer": EMISSION["parecer"], "versao": EMISSION["versao"], "parte": 1}
            return {"referencia": EMISSION["referencia"], "roteiro": deepcopy(SCRIPT)}
        assert op == "salvar_validacao" and args["referencia"] == EMISSION["referencia"] and not cancel.is_set()
        saves.append(args)
        if fail:
            raise ValueError("motivo privado")
        return {"word": "validacao.docx", "contagens": {}}
    return document


def history(saves, selected, scope=None):
    def document(op, args, cancel):
        if op == "ler_reteste":
            assert args["anterior"] == RETEST["anterior"]
            return {**RETEST, "roteiro": deepcopy(SCRIPT), "selecionados": selected, "escopo": scope}
        assert op == "salvar_reteste"
        saves.append(args)
        return {"word": "evolucao.docx", "contagens": {}, "evolucao": {"anterior": args["anterior"]}}
    return document


class Emissao(unittest.TestCase):
    def test_resultados_vem_do_executor(self):
        saves = []
        s = Session(*[True] * 5, document=emission(saves))
        result = s.queries.emission(EMISSION, never())
        self.assertEqual((result["relatorio"], len(s.calls), len(saves)), ("validacao.docx", 5, 1))
        self.assertEqual(saves[0]["avaliacao"]["resultados"], result["resultados"])
        self.assertEqual(result["resultados"][4]["evidencia"]["ativa"], {"esperado": True, "observado": False})
        self.assertNotRegex(dumps(saves), "bucket-exemplo|privado")

    def test_escopo_igual_ao_dos_relatorios_anteriores_a_migracao(self):
        # Valor calculado pelo plugin JavaScript original. Mudá-lo impede retestes de relatórios existentes.
        saves = []
        Session(False, document=emission(saves)).queries.emission(EMISSION, never())
        self.assertEqual(saves[0]["escopo"], "9fc65caceabf6af7692d35af72a79a5e43cd4e6d121e8b66c3227db8d9480b19")

    def test_versao_trocada_ou_evidencia_injetada_nao_inicia(self):
        for args in ({**EMISSION, "referencia": "a" * 64}, {**EMISSION, "referencia": "b" * 64 + "\n"},
                     {**EMISSION, "resultados": []}, {**EMISSION, "roteiro": SCRIPT}, {**EMISSION, "versao": 1}):
            saves = []
            s = Session(True, document=emission(saves))
            with self.subTest(args), self.assertRaises(Recusa):
                s.queries.emission(args, never())
            self.assertEqual((s.steps, saves), ([], []))

    def test_recusa_ou_cancelamento_registra_relatorio_parcial(self):
        for reply in (False, "always", "cancela"):
            saves = []
            s = Session(True, reply, document=emission(saves))
            result = s.queries.emission(EMISSION, never())
            self.assertEqual((result["relatorio"], len(s.calls), len(s.steps)), ("validacao.docx", 1, 2))
            self.assertIs(saves[0]["avaliacao"]["interrompido"], True)
            self.assertEqual(saves[0]["avaliacao"]["resultados"][1]["motivo"], "Sem aprovação individual")
            self.assertEqual(states(result)[2], "NAO_EXECUTADO")

    def test_falha_do_word_mantem_avaliacao(self):
        saves = []
        s = Session(*[True] * 5, document=emission(saves, fail=True))
        result = s.queries.emission(EMISSION, never())
        self.assertRegex(result["erro"], "Não repita")
        self.assertNotIn("relatorio", result)
        self.assertNotIn("privado", dumps(result))
        self.assertEqual((len(s.calls), result["resultados"]), (5, saves[0]["avaliacao"]["resultados"]))


class Reteste(unittest.TestCase):
    def test_somente_ids_em_aberto_na_ordem_do_roteiro(self):
        saves = []
        s = Session(True, True, document=history(saves, ["T07", "T05"]))
        result = s.queries.retest(RETEST, never())
        self.assertEqual([r["id"] for r in result["resultados"]], ["T05", "T07"])
        self.assertEqual((s.steps, len(s.calls)), (["T05", "T07"], 2))
        self.assertEqual((result["relatorio"], result["evolucao"]["anterior"]), ("evolucao.docx", RETEST["anterior"]))
        self.assertEqual(saves[0]["referenciaAnterior"], RETEST["referenciaAnterior"])
        self.assertNotRegex(dumps(result), "bucket-exemplo|escopo")

    def test_sem_pendencias_automaticas_nao_consulta(self):
        def absent():
            raise AssertionError("não deveria exigir o confirmador")
        saves = []
        s = Session(document=history(saves, []), ready=absent)
        self.assertEqual(s.queries.retest(RETEST, never())["resultados"], [])
        self.assertEqual((s.steps, s.calls, len(saves)), ([], [], 1))

    def test_recusa_interrompe(self):
        saves = []
        s = Session(False, document=history(saves, ["T02", "T05", "T07"]))
        result = s.queries.retest(RETEST, never())
        self.assertEqual(states(result), ["INCONCLUSIVO", "NAO_EXECUTADO", "NAO_EXECUTADO"])
        self.assertEqual((len(s.steps), s.calls), (1, []))

    def test_troca_de_base_alvos_ou_selecao_e_recusada(self):
        for args, selected, scope in (
            ({**RETEST, "referenciaAnterior": "d" * 64}, ["T05"], None),
            ({**RETEST, "selecionados": ["T01"]}, ["T05"], None),
            (RETEST, ["T05"], "a" * 64), (RETEST, ["T99"], None),
        ):
            saves = []
            s = Session(True, document=history(saves, selected, scope))
            with self.subTest(args), self.assertRaises(Recusa):
                s.queries.retest(args, never())
            self.assertEqual((s.steps, saves), ([], []))


class Documental(unittest.TestCase):
    def request(self):
        return {"relatorio": sample("emissao"), "roteiro": sample("roteiro")}

    def run_tool(self, op, args, result, load=lambda: TARGETS):
        calls = []
        def process(*call):
            calls.append(call)
            return deepcopy(result)
        return Documents(load, process).operation(op, args)(args, never()), calls

    def test_parecer_confere_o_roteiro_sem_consultar(self):
        result, calls = self.run_tool("emitir_parecer", self.request(), {"testes": 8})
        self.assertEqual((result, len(calls)), ({"testes": 8}, 1))
        bad = self.request()
        bad["roteiro"]["itens"][2]["argumentos"][2] = "delete-bucket"
        with self.assertRaisesRegex(Recusa, "Falha"):
            self.run_tool("emitir_parecer", bad, {})

    def test_roteiro_manual_dispensa_alvos(self):
        def load():
            raise AssertionError
        request = self.request()
        request["roteiro"]["itens"] = [request["roteiro"]["itens"][3]]
        self.assertEqual(self.run_tool("emitir_parecer", request, {"testes": 1}, load)[0], {"testes": 1})

    def test_figura_segue_separada_do_texto(self):
        args = {"arquivo": "rede.png", "parte": 1, "modo": "visual"}
        self.assertEqual(self.run_tool("ler_anexo", args, {"imagem": "AAAA", "texto": "diagrama"})[0],
                         ({"texto": "diagrama"}, "AAAA"))

    def test_previa_omite_roteiro_e_escopo(self):
        args = {"parecer": "PC", "versao": "1.0", "anterior": "ultima"}
        result, _ = self.run_tool("ler_reteste", args, {"roteiro": SCRIPT, "escopo": "x", "selecionados": ["T05"]})
        self.assertEqual(result, {"selecionados": ["T05"]})


if __name__ == "__main__":
    unittest.main()

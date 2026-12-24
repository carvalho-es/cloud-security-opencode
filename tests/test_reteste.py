from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_documentos import Document, Refused, dispatch, sample


class Retest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.plan = sample("roteiro")
        self.call("emitir_parecer", roteiro=self.plan, relatorio=sample("emissao"))
        self.pair = {"parecer": self.plan["parecer"], "versao": self.plan["versao"]}
        self.stamp = self.call("ler_emissao", **self.pair, parte=1)["referencia"]
        self.now = "2026-12-24T10:00:00Z"

    def call(self, op, **args):
        return dispatch({"op": op, "args": args}, self.root)

    def result(self, index, state="ATENDIDO"):
        item = self.plan["itens"][index - 1]
        row = {k: item[k] for k in ("id", "risco", "controle", "alvo") if k in item}
        if item["metodo"] == "manual":
            row["estado"] = "PENDENTE_MANUAL"
            return row
        row["estado"] = state
        if state == "INCONCLUSIVO":
            row["motivo"] = "Sem aprovação individual"
        elif state != "NAO_EXECUTADO":
            evidence = {k: {"esperado": v, "observado": v} for k, v in item["esperado"].items()}
            if state == "DESVIO":
                first = next(iter(evidence.values()))
                first["observado"] = not first["esperado"]
            row.update(fimUTC=self.now, evidencia=evidence)
        return row

    def save(self, rows, base=None):
        evaluation = dict(self.pair, inicioUTC=self.now, fimUTC=self.now, resultados=rows,
                          interrompido=any(r["estado"] == "INCONCLUSIVO" for r in rows))
        refs = {k: base[k] for k in ("anterior", "referenciaAnterior")} if base else {}
        return self.call("salvar_reteste" if base else "salvar_validacao", **self.pair,
                         referencia=self.stamp, escopo="a" * 64, avaliacao=evaluation, **refs)

    def full(self):
        return self.save([self.result(i, "DESVIO" if i == 5 else "ATENDIDO") for i in range(1, 9)])

    def preview(self, previous="ultima"):
        return self.call("ler_reteste", **self.pair, anterior=previous)

    def test_correction_and_next_round(self):
        original = self.root / self.full()["word"]
        data = original.read_bytes()
        base = self.preview()
        self.assertEqual(base["selecionados"], ["T05"])
        self.assertEqual(base["manuais"], ["T04", "T06", "T08"])
        self.now = "2026-12-25T11:00:00Z"
        saved = self.save([self.result(5)], base)
        self.assertEqual(saved["evolucao"]["corrigidos"], ["T05"])
        self.assertEqual(saved["contagens"]["ATENDIDO"], 5)
        self.assertEqual(data, original.read_bytes())
        doc = Document(self.root / saved["word"])
        self.assertIn("não → sim", doc.tables[1].cell(1, 3).text)
        self.assertIn("24/12/2026", doc.tables[2].cell(1, 2).text)
        latest = self.preview()
        self.assertEqual(latest["anterior"], Path(saved["word"]).name)
        self.assertEqual(latest["selecionados"], [])
        next_report = self.save([], latest)
        self.assertNotEqual(next_report["word"], saved["word"])
        self.assertEqual(next_report["contagens"], saved["contagens"])
        self.assertEqual(self.preview(original.name)["selecionados"], ["T05"])

    def test_refusal_does_not_close_a_finding(self):
        self.full()
        refusal = self.save([self.result(5, "INCONCLUSIVO")], self.preview())
        self.assertEqual(refusal["evolucao"]["desviosAbertos"], ["T05"])
        self.assertFalse(refusal["evolucao"]["corrigidos"])
        again = self.save([self.result(5)], self.preview())
        self.assertEqual(again["evolucao"]["corrigidos"], ["T05"])

    def test_missing_and_skipped_can_be_retested(self):
        rows = [self.result(i) for i in range(1, 9)]
        rows[4], rows[6] = self.result(5, "INCONCLUSIVO"), self.result(7, "NAO_EXECUTADO")
        self.save(rows)
        base = self.preview()
        self.assertEqual(base["selecionados"], ["T05", "T07"])
        saved = self.save([self.result(5, "DESVIO"), self.result(7)], base)
        self.assertEqual(saved["evolucao"]["novosDesvios"], ["T05"])
        self.assertEqual(saved["evolucao"]["pendenciasResolvidas"], ["T07"])
        self.assertEqual(self.preview()["selecionados"], ["T05"])

    def test_legacy_table(self):
        with patch("main.embed", side_effect=lambda data, *_: data):
            self.full()
        base = self.preview()
        self.assertTrue(base["legado"])
        self.assertEqual(base["selecionados"], ["T05"])
        self.save([self.result(5)], base)
        self.assertFalse(self.preview()["legado"])

    def test_invalid_reports(self):
        path = self.root / self.full()["word"]
        base = self.preview()
        for name in ("../" + path.name, "outro.docx"):
            with self.assertRaises(Refused):
                self.preview(name)
        with self.assertRaises(Refused):
            self.save([self.result(5)], dict(base, referenciaAnterior="b" * 64))
        with self.assertRaises(ValueError):
            self.save([self.result(1)], base)
        doc = Document(path)
        doc.tables[1].cell(5, 2).text = "Conforme"
        doc.save(path)
        with self.assertRaises(Refused):
            self.preview()

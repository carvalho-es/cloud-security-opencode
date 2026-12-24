import json
import unittest
from datetime import date
from pathlib import Path

from scripts.painel import calcular, data

CORTE = date(2026, 1, 12)
BASE = {"ativo": "A", "controle": "IAM", "estado": "desvio"}


class TestPainel(unittest.TestCase):
    def test_exemplo(self):
        exemplo = Path(__file__).resolve().parents[1] / "exemplos/painel.json"
        resultado = calcular(json.loads(exemplo.read_text()), CORTE)
        self.assertEqual(resultado["cobertura_pct"], 80)
        self.assertEqual(resultado["atendimento_entre_avaliados_pct"], 50)
        self.assertEqual(resultado["excecoes_expiradas"], 1)
        self.assertEqual(resultado["excecoes_vigentes"], 1)
        self.assertEqual(resultado["desvios_vencidos"], 1)

    def test_sem_universo(self):
        for amostra in [[], [dict(BASE, estado="nao_aplicavel")]]:
            resultado = calcular(amostra, CORTE)
            self.assertIsNone(resultado["cobertura_pct"])
            self.assertIsNone(resultado["atendimento_entre_avaliados_pct"])

    def test_desconhecido_nao_e_aprovacao(self):
        resultado = calcular([dict(BASE, estado="desconhecido")], CORTE)
        self.assertEqual(resultado["cobertura_pct"], 0)
        self.assertIsNone(resultado["atendimento_entre_avaliados_pct"])

    def test_limites(self):
        linha = dict(BASE, prazo=CORTE.isoformat(), excecao_ate=CORTE.isoformat())
        atual = calcular([linha], CORTE)
        self.assertEqual(atual["desvios_vencidos"], 0)
        self.assertEqual(atual["excecoes_vigentes"], 1)
        depois = calcular([linha], date(2026, 1, 13))
        self.assertEqual(depois["excecoes_expiradas"], 1)
        self.assertEqual(depois["desvios_vencidos"], 1)
        self.assertEqual(calcular([BASE], CORTE)["desvios_sem_prazo"], 1)

    def test_rejeita_entradas_inconsistentes(self):
        for linhas in [
            [BASE, dict(BASE, ativo=" a ")], [dict(BASE, estado="ok")],
            [dict(BASE, estado="atendido", prazo="2026-01-01")],
            [dict(BASE, extra=True)], [dict(BASE, prazo="2026-02-30")],
            [dict(BASE, controle=" ")], [{}], {}, [None],
        ]:
            with self.subTest(linhas=linhas), self.assertRaises(ValueError):
                calcular(linhas, CORTE)
        with self.assertRaises(ValueError):
            data("20260101")

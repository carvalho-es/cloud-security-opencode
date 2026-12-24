import base64
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.parse
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/documentos"))
try:
    import pypdfium2
    from PIL import Image
    from lxml import etree
    from docx import Document
except ImportError:
    raise unittest.SkipTest("Instale requirements-parecer.txt para testar os documentos")
from leitura import extract
from main import dispatch, Refused


def sample(name):
    return json.loads((ROOT / "exemplos" / (name + ".json")).read_text(encoding="utf-8"))


def package(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def picture(fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", (120, 80), "white").save(buf, fmt)
    return buf.getvalue()


class Documents(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.inbox = self.root / "local/iniciativas"
        self.inbox.mkdir(parents=True)
        self.emit = {"relatorio": sample("emissao"), "roteiro": sample("roteiro")}
        self.open = {"parecer": "PC-EXEMPLO", "versao": "1.0", "parte": 1}

    def call(self, op, **args):
        return dispatch({"op": op, "args": args}, self.root)

    def test_pair(self):
        result = self.call("emitir_parecer", **self.emit)
        doc = Document(self.root / result["word"])
        self.assertEqual([len(t.rows) for t in doc.tables], [5, 6, 9])
        self.assertEqual(doc.tables[2].cell(8, 0).text, "T08 / C05\nManual")
        found = self.call("ler_emissao", **self.open)
        self.assertIn("Desfavorável", found["texto"])
        self.assertEqual(found["roteiro"], self.emit["roteiro"])
        with self.assertRaises(Refused):
            self.call("emitir_parecer", **self.emit)
        changed = found["roteiro"]
        changed["itens"][0]["alvo"] = "outro"
        (self.root / result["json"]).write_text(json.dumps(changed))
        with self.assertRaises(Refused):
            self.call("ler_emissao", **self.open)

    def test_no_partial_emission(self):
        for field in ("regras", "riscos", "testes"):
            with self.subTest(field=field), self.assertRaises(Refused):
                report = sample("emissao")
                report[field].pop()
                self.call("emitir_parecer", relatorio=report, roteiro=self.emit["roteiro"])
        self.assertFalse(list(self.root.rglob("parecer.docx")))
        self.assertFalse(list(self.root.rglob("roteiro.json")))

    def test_containment(self):
        (self.root / "outro.mmd").write_text("não ler")
        (self.inbox / "link.mmd").symlink_to(self.root / "outro.mmd")
        for filename in ("../../outro.mmd", "link.mmd", "/tmp/teste.pdf"):
            with self.assertRaises(Refused):
                self.call("ler_anexo", arquivo=filename, parte=1, modo="texto")
        (self.root / "local/pareceres").symlink_to(self.inbox)
        with self.assertRaises(Refused):
            self.call("emitir_parecer", **self.emit)
        self.assertFalse((self.inbox / "PC-EXEMPLO").exists())

    def test_docx(self):
        doc = Document()
        doc.add_paragraph("Iniciativa de teste")
        doc.add_table(1, 2).cell(0, 1).text = "Acesso privado"
        doc.add_picture(io.BytesIO(picture()))
        doc.save(self.inbox / "Plano 1.docx")
        first = self.call("ler_anexo", arquivo="Plano 1.docx", parte=1, modo="texto")
        self.assertIn("[linha 1, célula 2] Acesso privado", first["texto"])
        self.assertEqual(first["total"], 2)
        self.assertIn("[Figura word/media/image1.png]", first["texto"])
        last = self.call("ler_anexo", arquivo="Plano 1.docx", parte=2, modo="visual")
        self.assertTrue(base64.b64decode(last["imagem"]).startswith(b"\x89PNG"))

    def test_pdf(self):
        buf = io.BytesIO()
        doc = pypdfium2.PdfDocument.new()
        for _ in range(2):
            doc.new_page(300, 250).close()
        doc.save(buf)
        doc.close()
        page = extract("fluxo.pdf", buf.getvalue(), 2, "visual")
        self.assertEqual(page["total"], 2)
        self.assertIn("imagem", page)

    def test_architecture(self):
        model = b'<mxGraphModel><root><mxCell id="1" value="Rede" vertex="1"/><mxCell id="3" edge="1" source="1" target="2" value="TLS"/></root></mxGraphModel>'
        zipped = zlib.compress(urllib.parse.quote(model).encode())[2:-4]
        for content in (model, base64.b64encode(zipped)):
            diagram = b'<mxfile><diagram name="Rede">' + content + b'</diagram></mxfile>'
            result = extract("rede.drawio", diagram, 1, "texto")
            self.assertIn("Nó 1", result["texto"])
            self.assertIn("[1 -> 2] TLS", result["texto"])
        visio = package({"visio/pages/page1.xml": '<Page><Shape ID="1"><Text>Banco</Text></Shape><Connect FromSheet="2" ToSheet="1"/></Page>'})
        self.assertIn("ligado a 1", extract("rede.vsdx", visio, 1, "texto")["texto"])
        for ext in ("png", "jpeg", "webp"):
            self.assertIn("imagem", extract("rede." + ext, picture(ext.upper()), 1, "visual"))
        for ext in ("mmd", "puml"):
            self.assertEqual(extract("rede." + ext, b"A --> B", 1, "texto")["texto"], "A --> B")

    def test_unlinked_media(self):
        doc = package({"word/document.xml": '<w:document xmlns:w="urn:word"><w:p/></w:document>',
                       "word/media/hidden.png": picture()})
        self.assertEqual(extract("d.docx", doc, 1, "texto")["total"], 1)

    def test_untrusted(self):
        with self.assertRaises(ValueError):
            extract("d.svg", b'<!DOCTYPE svg><svg/>', 1, "texto")
        with self.assertRaises(ValueError):
            extract("d.docx", package({"word/vbaProject.bin": b""}), 1, "texto")
        with self.assertRaises(zipfile.BadZipFile):
            extract("d.docx", b"x", 1, "texto")

    def test_validation_report(self):
        self.call("emitir_parecer", **self.emit)
        pair = self.call("ler_emissao", **self.open)
        data = {"parecer": "PC-EXEMPLO", "versao": "1.0"}
        dt = "2026-01-01T00:00:00Z"
        results = []
        for item in pair["roteiro"]["itens"]:
            record = {k: item[k] for k in ("id", "risco", "controle", "alvo") if k in item}
            if item["metodo"] == "manual":
                record["estado"] = "PENDENTE_MANUAL"
            else:
                record.update(estado="ATENDIDO", fimUTC=dt, evidencia={
                    k: {"esperado": v, "observado": v} for k, v in item["esperado"].items()})
            results.append(record)
        results[4]["estado"] = "DESVIO"
        results[4]["evidencia"]["ativa"]["observado"] = False
        evaluation = dict(data, resultados=results, inicioUTC=dt, fimUTC=dt, interrompido=False)
        def save(stamp):
            return self.call("salvar_validacao", **data, referencia=stamp, avaliacao=evaluation)
        with self.assertRaises(Refused):
            save("0" * 64)
        first = save(pair["referencia"])
        self.assertEqual(first["contagens"]["ATENDIDO"], 4)
        self.assertEqual(first["contagens"]["PENDENTE_MANUAL"], 3)
        doc = Document(self.root / first["word"])
        self.assertIn("sim → não", doc.tables[1].cell(5, 1).text)
        self.assertIn("Reativar o registro", doc.tables[2].cell(1, 1).text)
        self.assertIn("Detecção", doc.tables[2].cell(1, 2).text)
        evaluation["interrompido"] = True
        for i, record in enumerate(results):
            if record["estado"] != "PENDENTE_MANUAL":
                record.pop("fimUTC")
                record.pop("evidencia")
                record["estado"] = "NAO_EXECUTADO" if i else "INCONCLUSIVO"
        results[0]["motivo"] = "Sem aprovação individual"
        second = save(pair["referencia"])
        self.assertNotEqual(first["word"], second["word"])
        self.assertTrue((self.root / first["word"]).is_file())
        self.assertEqual(second["contagens"]["NAO_EXECUTADO"], 4)
        doc = Document(self.root / second["word"])
        self.assertIn("Sem aprovação individual", doc.tables[1].cell(1, 2).text)
        self.assertIn("sem evidência", doc.tables[1].cell(2, 1).text)

    def test_report_folder_is_not_a_link(self):
        self.call("emitir_parecer", **self.emit)
        pair = self.call("ler_emissao", **self.open)
        version = self.root / "local/pareceres/PC-EXEMPLO/v1.0"
        (version / "validacoes").symlink_to(self.inbox)
        from unittest.mock import patch
        with patch("main.build_validation", return_value=(b"data", {})), self.assertRaises(Refused):
            self.call("salvar_validacao", parecer="PC-EXEMPLO", versao="1.0",
                      referencia=pair["referencia"], avaliacao={})
        self.assertFalse(list(self.inbox.iterdir()))

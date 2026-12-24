"""Monta o documento editável a partir do mesmo roteiro usado pelo validador."""
from datetime import datetime, timezone
from io import BytesIO
import re
import hashlib
import json

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT


def fields(obj, keys):
    if type(obj) is not dict or set(obj) != set(keys.split()):
        raise ValueError("Campos inválidos")
    for key, v in obj.items():
        if key in ("riscos", "regras", "testes"):
            if type(v) is not list or not 1 <= len(v) <= 40:
                raise ValueError("Quantidade inválida")
        elif type(v) is not str or not v.strip() or len(v) > 3000:
            raise ValueError("Texto inválido")


def indexed(items, keys):
    result = {}
    for item in items:
        fields(item, keys)
        key = item["id"]
        if key in result or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}", key):
            raise ValueError("ID inválido")
        result[key] = item
    return result


def check(report, plan):
    fields(report, "iniciativa decisao recomendacao escopo arquitetura fontes lacunas autoridade validade riscos regras testes")
    if report["decisao"] not in ("Favorável", "Favorável com condições", "Desfavorável", "Inconclusivo"):
        raise ValueError("Recomendação inválida")
    risks = indexed(report["riscos"], "id cenario nivel residual")
    rules = indexed(report["regras"], "id risco tipo criterio origem responsavel")
    tests = indexed(report["testes"], "id verificacao reteste")
    if (set(risks) != {r["risco"] for r in rules.values()}
            or any(r["tipo"] not in ("Permitido", "Condicionado", "Vedado") for r in rules.values())
            or set(rules) != {t["controle"] for t in plan["itens"]}
            or set(tests) != {t["id"] for t in plan["itens"]}
            or any(rules[t["controle"]]["risco"] != t["risco"] for t in plan["itens"])):
        raise ValueError("Rastreabilidade incompleta")
    return tests


def style(doc, name, size, color="192E41", bold=False):
    s = doc.styles[name]
    s.font.name = "Times New Roman"
    s.font.size = Pt(size)
    s.font.bold = bold
    s.font.color.rgb = RGBColor.from_string(color)
    # Remover as fontes e bordas do tema para manter o mesmo estilo no Word.
    for key in list(s.element.rPr.rFonts.attrib):
        if "theme" in key.lower():
            del s.element.rPr.rFonts.attrib[key]
    pf = s.paragraph_format
    pf.space_before = Pt(0 if name in ("Normal", "Title") else 9)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.1
    for b in s.element.pPr.findall(qn("w:pBdr")):
        s.element.pPr.remove(b)


def element(parent, tag, **attrs):
    node = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        node.set(qn("w:" + key), str(value))
    parent.append(node)
    return node


def table(doc, widths, headers, rows):
    t = doc.add_table(rows=0, cols=len(widths))
    t.autofit = False
    for col, width in zip(t.columns, widths):
        col.width = Inches(width)
    borders = element(t._tbl.tblPr, "tblBorders")
    for side in ("bottom", "insideH", "insideV"):
        element(borders, side, val="single", sz=4, color="C7D5DD")
    margins = element(t._tbl.tblPr, "tblCellMar")
    for side, pad in (("top", 85), ("bottom", 85), ("left", 95), ("right", 95)):
        element(margins, side, w=pad, type="dxa")
    for i, values in enumerate([headers, *rows]):
        row = t.add_row()
        props = row._tr.get_or_add_trPr()
        element(props, "cantSplit")
        if not i:
            element(props, "tblHeader")
        for j, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = Inches(widths[j])
            if not i or not j:
                element(cell._tc.get_or_add_tcPr(), "shd", fill="DCE9F0" if not i else "F1F6F8")
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(value)
            r.bold = not i or not j
            r.font.size = Pt(11)


def reference(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def new_document(plan, title, subject):
    doc = Document()
    date = datetime.now(timezone.utc).strftime("%d/%m/%Y UTC")
    code = f"{plan['parecer']}    v{plan['versao']}"
    props = doc.core_properties
    props.title = title
    props.subject = subject[:200]
    props.author = "Segurança em nuvem"
    props.comments = ""
    props.identifier = reference(plan)
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    style(doc, "Normal", 12, "111C24")
    style(doc, "Title", 18, "000000", True)
    style(doc, "Heading 1", 15, "173D57", True)
    style(doc, "Heading 2", 13, "125D62", True)
    for p, left, right in ((section.header.paragraphs[0], "SEGURANÇA EM NUVEM", date),
                           (section.footer.paragraphs[0], code, "Página ")):
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.style = "Normal"
        p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT)
        run = p.add_run(left + "\t" + right)
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor.from_string("325469")
    element(p._p, "fldSimple", instr="PAGE")
    doc.add_heading(props.title, 0)
    return doc


def build(report, plan):
    tests = check(report, plan)
    doc = new_document(plan, "Parecer de segurança em nuvem", report["iniciativa"])
    doc.add_heading(report["iniciativa"], 1)
    doc.add_heading("Recomendação técnica", 2)
    p = doc.add_paragraph()
    p.add_run(report["decisao"] + ". ").bold = True
    p.add_run(report["recomendacao"])
    for key, label in (("escopo", "Escopo da análise"), ("arquitetura", "Fluxo de dados e fronteiras de confiança"),
                       ("fontes", "Evidências consideradas"), ("lacunas", "Pendências e responsáveis"),
                       ("autoridade", "Decisão formal"), ("validade", "Validade e revisão")):
        doc.add_heading(label, 2)
        doc.add_paragraph(report[key])

    doc.add_heading("Riscos e tratamento", 1).paragraph_format.page_break_before = True
    table(doc, [0.68, 2.65, 1.55, 1.62], ["Risco", "Cenário e impacto", "Risco atual", "Residual previsto"],
          [(r["id"], r["cenario"], r["nivel"], r["residual"]) for r in report["riscos"]])
    doc.add_heading("Regras para a iniciativa", 1)
    table(doc, [1.17, 3.54, 1.79], ["Controle", "Critério e mitigação", "Dono e marco"],
          [(r["id"] + " / " + r["risco"] + "\n" + r["tipo"], r["criterio"] + "\n" + r["origem"], r["responsavel"])
           for r in report["regras"]])

    doc.add_heading("Roteiro de validação", 1).paragraph_format.page_break_before = True
    doc.add_paragraph("Use o arquivo roteiro.json da mesma versão após a revisão do responsável. "
                      "Cada consulta exige autorização individual. Uma etapa sem evidência permanece pendente.")
    rows = []
    for item in plan["itens"]:
        t = tests[item["id"]]
        method = "Manual" if item["metodo"] == "manual" else "CLI"
        rows.append((t["id"] + " / " + item["controle"] + "\n" + method, t["verificacao"], t["reteste"]))
    table(doc, [1.04, 3.12, 2.34], ["Teste", "Escopo e resultado exigido", "Em caso de falha"], rows)
    doc.add_heading("Registro da validação", 2)
    doc.add_paragraph("Registre a data, o ambiente, o responsável e a referência da evidência por teste. "
                      "Encaminhe desvios e pendências à autoridade indicada antes de liberar a etapa.")
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    if Document(buf).core_properties.title != doc.core_properties.title:
        raise ValueError("Falha ao verificar Word")
    return buf.getvalue()

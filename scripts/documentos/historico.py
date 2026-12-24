"""Histórico de validações no próprio Word. Nenhum comando é extraído do relatório."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import re

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from lxml import etree

from emissao import reference
from leitura import archive, xml
from validacao import STATES, show, source_label

PART = "customXml/cloud-validation.xml"
NAME = re.compile(r"(validacao|evolucao)-(\d{8}T\d{6}Z)-[0-9a-f]{10}\.docx")
OPEN = {"DESVIO", "NAO_EXECUTADO", "INCONCLUSIVO"}


def require(value):
    if not value:
        raise ValueError("Relatório incompatível com a emissão")


def embed(data, stamp, scope, results):
    """Vincula resultados mínimos, emissão, aliases e corpo do Word para detectar trocas."""
    doc = Document(BytesIO(data))
    history = {"formato": 1, "referencia": stamp, "escopo": scope, "resultados": results,
               "corpo": sha256(doc.part.blob).hexdigest()}
    root = etree.Element("validacao")
    root.text = json.dumps(history, ensure_ascii=False, separators=(",", ":"))
    part = Part(PackURI("/" + PART), "application/xml", etree.tostring(root, encoding="utf-8"), doc.part.package)
    doc.part.relate_to(part, RT.CUSTOM_XML)
    doc.core_properties.keywords = "validacao-v1-" + reference(history)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def legacy(doc, plan):
    """Importa somente o quadro de evidências e os totais do modelo de validação original."""
    require(doc.core_properties.title == "Relatório de validação de segurança")
    rows = doc.tables[1].rows[1:]
    require(len(rows) == len(plan["itens"]))
    states = {v: k for k, v in STATES.items()}
    counts = dict.fromkeys(STATES, 0)
    records = []
    for item, row in zip(plan["itens"], rows):
        origin, details, status = (cell.text for cell in row.cells)
        require(origin == f"{item['id']}  {item['controle']}  {item['risco']}\n" + source_label(item))
        label, _, end = status.partition("\n")
        state = states[label]
        counts[state] += 1
        record = {k: item[k] for k in ("id", "controle", "risco", "alvo") if k in item}
        record["estado"] = state
        if state == "PENDENTE_MANUAL":
            require(item["metodo"] == "manual")
        elif state == "NAO_EXECUTADO":
            require(end == "Sequência interrompida")
        elif end in ("Sem aprovação individual", "Consulta sem resultado válido"):
            require(state == "INCONCLUSIVO")
            record["motivo"] = end
        else:
            dt = datetime.strptime(end, "%d/%m/%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            record["fimUTC"] = dt.isoformat()
            fields = {}
            for line in details.splitlines():
                name, _, values = line.partition("    ")
                expected, _, observed = values.partition(" → ")
                require(name not in fields and expected == show(item["esperado"][name]))
                require(re.fullmatch(r"[a-zA-Z0-9_]+|não|sem evidência", observed))
                value = {"sim": True, "não": False, "sem evidência": None}.get(observed, observed)
                fields[name] = {"esperado": item["esperado"][name], "observado": value}
            record["evidencia"] = fields
        records.append(record)
    require([c.text for c in doc.tables[0].rows[1].cells] == [str(v) for v in counts.values()])
    return records


def verify(plan, results):
    require(len(results) == len(plan["itens"]))
    for item, record in zip(plan["itens"], results):
        require(all(item.get(k) == record.get(k) for k in ("id", "risco", "controle", "alvo")))
        state = record["estado"]
        require(state in STATES)
        require((item["metodo"] == "manual") == (state == "PENDENTE_MANUAL"))
        if "evidencia" not in record:
            require(state in ("INCONCLUSIVO", "NAO_EXECUTADO", "PENDENTE_MANUAL"))
            continue
        evidence = record["evidencia"]
        require(evidence.keys() == item["esperado"].keys() and record.get("fimUTC"))
        mismatch, missing = False, False
        for field, expected in item["esperado"].items():
            pair = evidence[field]
            actual = pair["observado"]
            require(expected == pair["esperado"] and (actual is None or type(actual) is type(expected)))
            missing |= actual is None
            mismatch |= actual is not None and actual != expected
        require(state == ("DESVIO" if mismatch else "INCONCLUSIVO" if missing else "ATENDIDO"))


def previous(folder, name, read, plan, stamp, subject):
    if name == "ultima":
        files = [p for p in folder.iterdir() if NAME.fullmatch(p.name)]
        # A data UTC do nome prevalece sobre a data de cópia do arquivo.
        newest = max(files, key=lambda p: (NAME.fullmatch(p.name)[2], p.lstat().st_mtime_ns, p.name))
        name = newest.name
    require(NAME.fullmatch(name))
    data = read(folder / name)
    with archive(data) as z:
        body = z.read("word/document.xml")
        metadata = xml(z.read(PART)).text if PART in z.namelist() else None
    doc = Document(BytesIO(data))
    props = doc.core_properties
    require(props.identifier == reference(plan) and props.subject == subject)
    if metadata:
        history = json.loads(metadata)
        require(props.keywords == "validacao-v1-" + reference(history))
        require(history["formato"] == 1 and history["referencia"] == stamp)
        require(history["corpo"] == sha256(body).hexdigest())
        results, scope = history["resultados"], history["escopo"]
    else:
        require(name.startswith("validacao-") and not props.keywords)
        results, scope = legacy(doc, plan), None
    verify(plan, results)
    return {"anterior": name, "referenciaAnterior": sha256(data).hexdigest(), "escopo": scope,
            "resultados": results, "legado": not metadata}


def preview(base, plan, stamp):
    def ids(states):
        return [r["id"] for r in base["resultados"] if r["estado"] in states]
    return {**{k: v for k, v in base.items() if k != "resultados"},
            "parecer": plan["parecer"], "versao": plan["versao"], "referencia": stamp, "roteiro": plan,
            "selecionados": ids(OPEN), "manuais": ids({"PENDENTE_MANUAL"}), "preservados": ids({"ATENDIDO"})}


def compare(base, plan, evaluation):
    """Mescla por ID, sem transformar evidência antiga em coleta da rodada atual."""
    records = evaluation["resultados"]
    require(all(evaluation[k] == plan[k] for k in ("parecer", "versao")))
    require([r["id"] for r in records] == [r["id"] for r in base["resultados"] if r["estado"] in OPEN])
    current = {r["id"]: r for r in records}
    summary = {k: [] for k in ("corrigidos", "pendenciasResolvidas", "novosDesvios", "desviosAbertos",
                                "preservados", "manuais", "inconclusivos", "naoExecutados")}
    summary["anterior"] = base["anterior"]
    merged = []
    for old in base["resultados"]:
        key = old["id"]
        now = dict(current.get(key, old))
        before, after = old["estado"], now["estado"]
        was_open = before == "DESVIO" or old.get("desvioAberto", False)
        if before == "ATENDIDO":
            summary["preservados"].append(key)
        elif after == "ATENDIDO":
            summary["corrigidos" if was_open else "pendenciasResolvidas"].append(key)
        else:
            if after == "DESVIO" or was_open:
                now["desvioAberto"] = True
                summary["desviosAbertos"].append(key)
                if not was_open:
                    summary["novosDesvios"].append(key)
            if after != "DESVIO":
                category = {"PENDENTE_MANUAL": "manuais", "INCONCLUSIVO": "inconclusivos",
                            "NAO_EXECUTADO": "naoExecutados"}[after]
                summary[category].append(key)
        merged.append(now)
    verify(plan, merged)
    return merged, summary

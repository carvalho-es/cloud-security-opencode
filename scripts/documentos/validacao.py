"""Relatório do executor com evidência mínima e tratamento do parecer revisado."""
from datetime import datetime, timezone
from io import BytesIO

from docx import Document
from emissao import new_document, table


STATES = {
    "ATENDIDO": "Conforme",
    "DESVIO": "Desvio",
    "INCONCLUSIVO": "Inconclusivo",
    "PENDENTE_MANUAL": "Revisão manual",
    "NAO_EXECUTADO": "Não executado",
}


def timestamp(iso):
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc).strftime("%d/%m/%Y %H:%M:%S")


def show(value):
    if value is None:
        return "sem evidência"
    if type(value) is bool:
        return "sim" if value else "não"
    return str(value)


def context(source, plan):
    # As tabelas da emissão original contêm a condição, o dono e o reteste.
    rules, checks = {}, {}
    for row in source.tables[1].rows[1:]:
        key, criterion, owner = (c.text.strip() for c in row.cells)
        rules[key.splitlines()[0]] = (criterion, owner)
    for row in source.tables[2].rows[1:]:
        key, check, retry = (c.text.strip() for c in row.cells)
        checks[key.splitlines()[0]] = (check, retry)
    for item in plan["itens"]:
        if (item["controle"] + " / " + item["risco"] not in rules
                or item["id"] + " / " + item["controle"] not in checks):
            raise ValueError("O Word não identifica os controles e testes do roteiro")
    return rules, checks


def evidence(item, result):
    if item["metodo"] == "manual":
        return "Evidência a obter com o responsável."
    lines = []
    for key, expected in item["esperado"].items():
        observed = result.get("evidencia", {}).get(key, {}).get("observado")
        lines.append(f"{key}    {show(expected)} → {show(observed)}")
    return "\n".join(lines)


def source_label(item):
    if item["metodo"] == "manual":
        return "Manual"
    name = item.get("operacao") or item["argumentos"][0] + " CLI"
    return name + "\n" + item["alvo"]


def action(item, result, criterion, retry):
    state = result["estado"]
    if state == "PENDENTE_MANUAL":
        return item["evidencia"]
    if state == "NAO_EXECUTADO":
        return "Revisar a causa da interrupção e solicitar nova execução antes de concluir este teste."
    if state == "INCONCLUSIVO":
        if result.get("motivo") == "Sem aprovação individual":
            return "Consulta sem autorização individual. Aguardar novo pedido e nova autorização."
        return "Conferir escopo, permissão de leitura e disponibilidade do campo. Obter nova evidência antes de concluir."
    if item.get("operacao") in ("aws-identidade", "azure-conta"):
        return "Suspender a avaliação. Conferir o vínculo entre alias e ambiente com o responsável. " + retry
    changes = []
    for field, pair in result["evidencia"].items():
        value, expected = pair["observado"], pair["esperado"]
        if value is None:
            changes.append(f"Obter evidência para {field}.")
        elif value != expected:
            if field in ("ativa", "IsLogging") and expected is True:
                changes.append("Reativar o registro da trilha após aprovação da mudança.")
            elif field == "erroEntrega" and not expected:
                changes.append("Revisar as permissões e o destino da trilha para restabelecer a entrega.")
            elif field == "PolicyStatus.IsPublic" and not expected:
                changes.append("Restringir a política do bucket aos destinatários autorizados.")
            else:
                changes.append(f"Adequar {field} ao valor exigido ({show(expected)}).")
    return " ".join(changes) + "\n" + criterion + "\n" + retry


def build_validation(source, plan, evaluation, tables):
    results = evaluation["resultados"]
    if (any(plan[k] != evaluation[k] for k in ("parecer", "versao"))
            or len(results) != len(plan["itens"])):
        raise ValueError("Execução incompatível com a emissão")
    rules, checks = tables
    counts = dict.fromkeys(STATES, 0)
    evidence_rows, corrections, pending, deviations = [], [], [], []
    for item, result in zip(plan["itens"], results):
        if any(item.get(k) != result.get(k) for k in ("id", "risco", "controle", "alvo")):
            raise ValueError("Identificação do teste divergente")
        state = result["estado"]
        counts[state] += 1
        if state == "DESVIO":
            deviations.append(item["id"])
        test = item["id"] + " / " + item["controle"]
        key = item["controle"] + " / " + item["risco"]
        criterion, owner = rules[key]
        check, retry = checks[test]
        status = STATES[state]
        if result.get("fimUTC"):
            status += "\n" + timestamp(result["fimUTC"])
        elif result.get("motivo"):
            status += "\n" + result["motivo"]
        elif state == "NAO_EXECUTADO":
            status += "\nSequência interrompida"
        origin = f"{item['id']}  {item['controle']}  {item['risco']}\n" + source_label(item)
        evidence_rows.append((origin, evidence(item, result), status))
        if state != "ATENDIDO":
            detail = action(item, result, criterion, retry)
            group = corrections if state == "DESVIO" else pending
            group.append((test + "\n" + item["risco"], detail, owner + "\n" + check))

    actions = corrections + pending
    doc = new_document(plan, "Relatório de validação de segurança", source.core_properties.subject)
    doc.add_heading(source.core_properties.subject, 1)
    conclusion = doc.add_paragraph()
    if counts["DESVIO"]:
        label = "Desvio em " if len(deviations) == 1 else "Desvios em "
        conclusion.add_run(label + ", ".join(deviations) + ". ").bold = True
        conclusion.add_run("Corrigir os itens divergentes e repetir os testes antes de recomendar a liberação.")
    elif actions:
        conclusion.add_run("Validação incompleta. ").bold = True
        conclusion.add_run("Resolver as pendências antes de concluir a avaliação.")
    else:
        conclusion.add_run("Todos os critérios testados foram atendidos. ").bold = True
        conclusion.add_run("O resultado se limita ao escopo e à janela avaliados.")
    if evaluation["interrompido"]:
        conclusion.add_run(" A sequência foi interrompida.").bold = True
    start, end = timestamp(evaluation["inicioUTC"]), timestamp(evaluation["fimUTC"])
    if start[:10] == end[:10]:
        end = end[11:]
    doc.add_paragraph(f"{plan['parecer']}, versão {plan['versao']}. Período UTC de {start} a {end}.")
    doc.add_heading(f"Resultado dos testes ({len(results)})", 2)
    table(doc, [1.08, 0.94, 1.32, 1.51, 1.65],
          ["Conformes", "Desvios", "Inconclusivos", "Revisão manual", "Não executados"],
          [[str(n) for n in counts.values()]])
    doc.add_heading("Evidências por teste", 1)
    doc.add_paragraph("Consulte a operação pelo ID em roteiro.json. Os horários indicam o fim das consultas.")
    table(doc, [1.35, 3.48, 1.67], ["Teste, controle e risco", "Campo e valores (exigido → observado)", "Estado e hora UTC"], evidence_rows)
    if actions:
        doc.add_heading("Correções e evidências pendentes", 1)
        doc.add_paragraph("Submeter as mudanças à aprovação e registrar a evidência do reteste. Uma pendência de coleta não comprova falha de configuração.")
        table(doc, [1.05, 2.94, 2.51], ["Teste e risco", "Tratamento proposto", "Dono, marco e critério de aceite"], actions)
    doc.add_heading("Decisão do responsável", 2)
    doc.add_paragraph("O responsável pelo risco deve conferir o escopo, as exceções e as evidências antes de decidir "
                      "sobre a liberação. Esta validação não altera recursos nem aprova a entrada em produção.")
    buf = BytesIO()
    doc.save(buf)
    data = buf.getvalue()
    if len(Document(BytesIO(data)).tables[1].rows) != len(results) + 1:
        raise ValueError("Falha ao verificar o relatório")
    return data, counts

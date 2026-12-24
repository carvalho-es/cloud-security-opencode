"""Comparativo de reteste. Evidência anterior nunca recebe o horário da nova rodada."""
from io import BytesIO

from docx import Document
from docx.shared import Pt
from emissao import new_document, table
from validacao import STATES, action, evidence, show, timestamp


def label(record):
    state = STATES[record["estado"]]
    if record.get("fimUTC"):
        state += "\n" + timestamp(record["fimUTC"])
    elif record.get("motivo"):
        state += "\n" + record["motivo"]
    return state


def observations(item, before, after):
    fields = []
    for field, expected in item["esperado"].items():
        values = [r.get("evidencia", {}).get(field, {}).get("observado") for r in (before, after)]
        fields.append(f"{field} (exigido {show(expected)})\n{show(values[0])} → {show(values[1])}")
    return "\n".join(fields)


def ids(group):
    return ", ".join(group) or "nenhum"


def build_evolution(source, plan, evaluation, tables, base, results, summary):
    rules, checks = tables
    counts = dict.fromkeys(STATES, 0)
    previous = dict.fromkeys(STATES, 0)
    comparisons, actions, preserved = [], [], []
    for item, old, now in zip(plan["itens"], base["resultados"], results):
        key = item["id"]
        control = item["controle"]
        risk = item["risco"]
        state = now["estado"]
        counts[state] += 1
        previous[old["estado"]] += 1
        if old["estado"] == "ATENDIDO":
            preserved.append((f"{key}  {control}  {risk}\n{item['alvo']}", evidence(item, old), timestamp(old["fimUTC"])))
            continue
        if state != "PENDENTE_MANUAL":
            origin = f"{key}  {control}  {risk}\n{item['alvo']}"
            comparisons.append((origin, label(old), label(now), observations(item, old, now)))
        if state != "ATENDIDO":
            criterion, owner = rules[control + " / " + risk]
            check, retry = checks[key + " / " + control]
            detail = action(item, now, criterion, retry)
            if now.get("desvioAberto") and state != "DESVIO":
                detail = "O desvio anterior continua em aberto. " + detail
            actions.append((f"{key}  {control}  {risk}\n{STATES[state]}", detail, owner + "\n" + check))

    doc = new_document(plan, "Evolução das correções de segurança", source.core_properties.subject)
    doc.add_heading(source.core_properties.subject, 1)
    intro = doc.add_paragraph()
    if summary["corrigidos"]:
        label_text = "Correção confirmada em " if len(summary["corrigidos"]) == 1 else "Correções confirmadas em "
        intro.add_run(label_text + ids(summary["corrigidos"]) + ". ").bold = True
    elif not comparisons:
        intro.add_run("Nenhuma consulta automática pendente. ").bold = True
    else:
        intro.add_run("Nenhum desvio anterior teve correção confirmada. ").bold = True
    if summary["pendenciasResolvidas"]:
        intro.add_run("Conformidade comprovada em " + ids(summary["pendenciasResolvidas"]) + ". ")
    if summary["desviosAbertos"]:
        intro.add_run("Desvios ainda abertos nos testes " + ids(summary["desviosAbertos"]) + ". ")
    if summary["novosDesvios"]:
        intro.add_run("Desvios identificados nesta rodada em " + ids(summary["novosDesvios"]) + ". ")
    if evaluation["interrompido"]:
        intro.add_run("Reteste interrompido. Confira os itens sem evidência.").bold = True
    if summary["manuais"]:
        intro.add_run("A revisão humana continua pendente em " + ids(summary["manuais"]) + ".")
    start, end = timestamp(evaluation["inicioUTC"]), timestamp(evaluation["fimUTC"])
    if start[:10] == end[:10]:
        end = end[11:]
    doc.add_paragraph(f"{plan['parecer']}, versão {plan['versao']}. Reteste UTC de {start} a {end}.\n"
                      f"Relatório anterior  {base['anterior']}")
    doc.add_heading("Situação dos testes", 1)
    table(doc, [1.06, 0.98, 0.81, 1.19, 1.12, 1.34],
          ["Rodada", "Conformes", "Desvios", "Inconclusivos", "Manuais", "Sem execução"],
          [[name] + [str(v) for v in values.values()] for name, values in
           (("Anterior", previous), ("Atual", counts))])
    note = doc.add_paragraph("Os totais incluem os testes conformes preservados. Um desvio sem nova evidência "
                             "continua em aberto mesmo quando o reteste é inconclusivo ou não executado.")
    note.paragraph_format.space_before = Pt(6)
    if comparisons:
        doc.add_heading("Comparação dos testes selecionados", 1)
        table(doc, [1.23, 1.38, 1.38, 2.51],
              ["Teste e alvo", "Antes (UTC)", "Agora (UTC)", "Observado antes → agora"], comparisons)
    if preserved:
        doc.add_heading("Conformidades anteriores sem nova consulta", 2)
        table(doc, [1.45, 3.35, 1.70], ["Teste e alvo", "Exigido → observado na coleta original", "Coleta original UTC"], preserved)
    if actions:
        section = doc.add_heading("Pendências e próximos passos", 1)
        if comparisons and len(actions) >= 3 and len(preserved) >= 3:
            section.paragraph_format.page_break_before = True
        table(doc, [1.30, 2.65, 2.55], ["Teste e estado", "Tratamento ou coleta", "Responsável e critério de aceite"], actions)
    doc.add_heading("Limites da conclusão", 2)
    doc.add_paragraph("O reteste cobre apenas os itens em aberto. Verifique mudanças de escopo e a validade das "
                      "evidências anteriores antes de decidir sobre a liberação.")
    buf = BytesIO()
    doc.save(buf)
    data = buf.getvalue()
    if len(Document(BytesIO(data)).tables[0].rows) != 3:
        raise ValueError("Falha ao verificar o comparativo")
    return data, counts

"""Compilação e avaliação de roteiros. Um roteiro nunca carrega código."""
from cli import PROPERTIES, included, prepare_cli
from autorizacao import SemAprovacao
from provedores import matches, prepare

ID = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}"
ALIAS = r"[a-z][a-z0-9-]{0,39}"
FIXED = {
    "aws-identidade": ["contaConfere"],
    "aws-bucket": ["bloquearACL", "ignorarACL", "bloquearPolitica", "restringirBucket"],
    "aws-trilha": ["ativa", "erroEntrega"],
    "azure-conta": ["assinaturaConfere"],
    "gcp-sink": ["desativado", "possuiFiltro"],
    "onprem-pod": ["hostNetwork"],
    "ocp-pod": ["hostNetwork"],
}


def check(ok):
    if not ok:
        raise ValueError("Roteiro inválido")


def exact(value, keys):
    check(isinstance(value, dict) and value.keys() == set(keys))


def compile_script(script, targets):
    """Verifica todos os itens antes da primeira permissão."""
    exact(script, ["parecer", "versao", "itens"])
    check(matches(ID, script["parecer"]) and matches(ID, script["versao"]))
    check(isinstance(script["itens"], list) and 0 < len(script["itens"]) <= 40)
    common = ["id", "risco", "controle", "metodo"]
    used, steps = set(), []
    for item in script["itens"]:
        check(isinstance(item, dict) and all(matches(ID, item.get(k)) for k in ("id", "risco", "controle")))
        check(item["id"] not in used)
        used.add(item["id"])
        record = {k: item[k] for k in ("id", "risco", "controle")}
        method = item.get("metodo")
        if method == "manual":
            exact(item, [*common, "evidencia"])
            evidence = item["evidencia"]
            check(isinstance(evidence, str) and evidence.strip() and len(evidence) <= 500)
            steps.append({"record": record, "plan": None})
            continue
        cli = method == "consulta_cli"
        check(cli or method == "consulta_cloud")
        exact(item, [*common, "alvo", "esperado", "argumentos" if cli else "operacao"])
        check(matches(ALIAS, item["alvo"]) and item["alvo"] in targets)
        target, expected = targets[item["alvo"]], item["esperado"]
        check(cli or isinstance(item["operacao"], str))
        plan = prepare_cli(item["argumentos"], target) if cli else prepare(item["operacao"], target)
        # Texto livre de consulta_cli não traz campos comparáveis. Os atalhos só aceitam os campos de FIXED.
        check(not (cli and plan.get("text")))
        check(isinstance(expected, dict) and 0 < len(expected) <= 12)
        for field, value in expected.items():
            if field in ("contaConfere", "assinaturaConfere"):
                check(value is True)
            if cli:
                check(included(value, PROPERTIES.get(field, ())))
            else:
                check(field in FIXED.get(item["operacao"], ()) and isinstance(value, bool))
        steps.append({"record": {**record, "alvo": item["alvo"]}, "plan": plan, "expected": expected,
                      "method": method, "operation": item.get("operacao")})
    return steps


def validate(script, targets, perform, selected=None):
    """perform(método, registro, plano) devolve o resultado da consulta ou levanta uma exceção."""
    steps = compile_script(script, targets)
    if selected is not None:
        check(sum(s["record"]["id"] in selected for s in steps) == len(selected))
    results, stopped = [], False
    for step in steps:
        record, plan = step["record"], step["plan"]
        if selected is not None and record["id"] not in selected:
            continue
        if not plan or stopped:
            results.append({**record, "estado": "NAO_EXECUTADO" if plan else "PENDENTE_MANUAL"})
            continue
        try:
            result = perform(step["method"], record, plan)
            check(result["consulta"] == plan["label"] and isinstance(result["resumo"], dict)
                  and isinstance(result["fimUTC"], str))
        except Exception as exc:
            reason = "Sem aprovação individual" if isinstance(exc, SemAprovacao) else "Consulta sem resultado válido"
            results.append({**record, "estado": "INCONCLUSIVO", "motivo": reason})
            stopped = True
            continue
        evidence, different, missing = {}, False, False
        for field, expected in step["expected"].items():
            value = result["resumo"].get(field)
            known = type(value) is type(expected) and (
                step["method"] != "consulta_cli" or included(value, PROPERTIES[field]))
            evidence[field] = {"esperado": expected, "observado": value if known else None}
            missing |= not known
            different |= known and value != expected
        state = "DESVIO" if different else "INCONCLUSIVO" if missing else "ATENDIDO"
        results.append({**record, "estado": state, "fimUTC": result["fimUTC"], "evidencia": evidence})
        if step["operation"] in ("aws-identidade", "azure-conta") and state != "ATENDIDO":
            stopped = True
    return {"parecer": script["parecer"], "versao": script["versao"], "interrompido": stopped, "resultados": results}

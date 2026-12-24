"""Catálogo de consultas fixas e execução das CLIs."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re

from processo import Recusa, execute, loads

NAME = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}"
DNS = r"[a-z0-9][a-z0-9.-]{0,251}[a-z0-9]"
UUID = r"(?i:[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})"
AWS_ACCOUNT = r"[0-9]{12}"
GCP_PROJECT = r"[a-z][a-z0-9-]{4,28}[a-z0-9]"
GCP_ACCOUNT = r"(?i:[a-z0-9][a-z0-9_.+-]*@[a-z0-9.-]+)"
OC_CONTEXT = r"[a-zA-Z0-9][a-zA-Z0-9.:_/@-]{0,252}"
AZURE_RESOURCE = (r"(?i:/subscriptions/[a-f0-9-]+/resourceGroups/[a-z0-9_.()-]+/providers/[a-z0-9_.-]+"
                  r"(?:/[a-z0-9_.-]+/[a-z0-9_.-]+)+)")


def matches(pattern, value):
    # fullmatch não aceita quebra de linha final. re.ASCII impede equivalências Unicode com (?i).
    return isinstance(value, str) and re.fullmatch(pattern, value, re.ASCII) is not None


def field(value, pattern=NAME):
    if not matches(pattern, value) or len(value) > 1024:
        raise ValueError("Campo inválido")
    return value


def array(value):
    if not isinstance(value, list):
        raise ValueError("Lista ausente")
    return value


def boolean(value):
    return value if isinstance(value, bool) else None


def choice(value, allowed):
    return value if value in allowed else "outro ou ausente"


def coalesce(value, default):
    return default if value is None else value


def utc(value=None):
    value = value or datetime.now(timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def moment(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return utc(parsed) if parsed.tzinfo else None
    except (AttributeError, ValueError, OverflowError):
        return None


# Cada entrada fixa o executável, os argumentos e o subconjunto retornado ao modelo.
def aws(target, command, args, summarize):
    flags = ["--profile", field(target["perfil"]), "--region", field(target["regiao"]),
             "--no-cli-pager", "--no-cli-auto-prompt", "--output", "json"]
    return {"label": "aws " + command, "bin": "aws", "args": [*command.split(" "), *args, *flags],
            "summarize": summarize}


def azure(target, command, summarize):
    subscription = field(target["assinatura"], UUID)
    args = [*command.split(" "), "--subscription", subscription, "--only-show-errors", "--output", "json"]
    activity = command == "monitor activity-log list"
    if command != "account show":
        resource = field(target["recurso"], AZURE_RESOURCE)
        if resource.split("/")[2].lower() != subscription.lower():
            raise ValueError("Escopo incompatível")
        args += ["--resource-id" if activity else "--resource", resource]
    if activity:
        args += ["--offset", "1h", "--max-events", "50"]
    return {"label": "az " + command + (" (1h, 50)" if activity else ""), "bin": "az", "args": args,
            "summarize": summarize}


def gcp(target, command, args, summarize):
    project, account = field(target["projeto"], GCP_PROJECT), field(target["conta"], GCP_ACCOUNT)
    return {"label": "gcloud " + command + (" (IAM, 1h, 50)" if command == "logging read" else ""), "bin": "gcloud",
            "args": [*command.split(" "), *args, "--project=" + project, "--account=" + account, "--no-quiet"],
            "summarize": summarize}


def oc(target, kind, resource, template, summarize):
    args = ["--context", field(target["contexto"], OC_CONTEXT), "--namespace", field(target["projeto"], DNS), "get", kind]
    if resource:
        args.append(field(target[resource], DNS))
    args += ["-o", "jsonpath=" + template, "--request-timeout=15s"]
    return {"label": "oc get " + kind, "bin": "oc", "args": args, "text": True, "summarize": summarize}


def aws_identity(t):
    expected = field(t["conta"], AWS_ACCOUNT)
    return aws(t, "sts get-caller-identity", [], lambda x: {"contaConfere": x.get("Account") == expected})


def aws_trail(t):
    return aws(t, "cloudtrail get-trail-status", ["--name", field(t["trilha"])], lambda x: {
        "ativa": boolean(x.get("IsLogging")), "erroEntrega": bool(x.get("LatestDeliveryError")),
        "ultimaEntrega": moment(x.get("LatestDeliveryTime"))})


def aws_selectors(t):
    def summarize(x):
        basic = array(coalesce(x.get("EventSelectors"), []))
        return {"basicos": len(basic), "avancados": len(array(coalesce(x.get("AdvancedEventSelectors"), []))),
                "basicosComEventosDeDados": sum(bool(s.get("DataResources")) for s in basic)}
    return aws(t, "cloudtrail get-event-selectors", ["--trail-name", field(t["trilha"])], summarize)


def aws_bucket(t):
    def summarize(x):
        p = x["PublicAccessBlockConfiguration"]
        return {"bloquearACL": boolean(p.get("BlockPublicAcls")), "ignorarACL": boolean(p.get("IgnorePublicAcls")),
                "bloquearPolitica": boolean(p.get("BlockPublicPolicy")),
                "restringirBucket": boolean(p.get("RestrictPublicBuckets"))}
    return aws(t, "s3api get-public-access-block",
               ["--bucket", field(t["bucket"], DNS), "--expected-bucket-owner", field(t["conta"], AWS_ACCOUNT)], summarize)


def azure_account(t):
    return azure(t, "account show", lambda x: {
        "assinaturaConfere": x["id"].lower() == t["assinatura"].lower(),
        "estado": choice(x.get("state"), ["Enabled", "Disabled", "Warned", "PastDue"])})


def azure_diagnostics(t):
    def summarize(x):
        settings = array(coalesce(x.get("value"), x) if isinstance(x, dict) else x)
        return {"configuracoes": len(settings), "comWorkspace": sum(bool(s.get("workspaceId")) for s in settings),
                "comLogsAtivos": sum(any(log.get("enabled") is True for log in s.get("logs") or []) for s in settings)}
    return azure(t, "monitor diagnostic-settings list", summarize)


def azure_activity(t):
    return azure(t, "monitor activity-log list", lambda x: {
        "eventos": len(array(x)), "limiteAtingido": len(x) >= 50,
        "falhas": sum((e.get("status") or {}).get("value") == "Failed" for e in x)})


def gcp_sink(t):
    return gcp(t, "logging sinks describe", [field(t["sink"]), "--format=json(disabled,exclusions,filter)"], lambda x: {
        "desativado": boolean(coalesce(x.get("disabled"), False)),
        "exclusoes": len(array(coalesce(x.get("exclusions"), []))), "possuiFiltro": bool(x.get("filter"))})


def gcp_iam(t):
    def failed(event):
        code = ((event.get("protoPayload") or {}).get("status") or {}).get("code")
        return type(code) in (int, float) and code > 0
    return gcp(t, "logging read", [
        'log_id("cloudaudit.googleapis.com/activity") AND protoPayload.methodName:"SetIamPolicy"',
        "--freshness=1h", "--order=desc", "--limit=50", "--format=json(protoPayload.status.code,timestamp)",
    ], lambda x: {"eventos": len(array(x)), "limiteAtingido": len(x) >= 50, "erros": sum(map(failed, x))})


def onprem_pod(t):
    def summarize(text):
        # A API omite hostNetwork quando é false. O separador comprova que o oc leu o pod e aplicou o modelo.
        scc, *rest = text.split("|")
        host = rest[0] if len(rest) == 1 else None
        return {"scc": choice(scc, ["privileged", "anyuid", "restricted", "restricted-v2", "nonroot", "nonroot-v2",
                                    "hostnetwork", "hostnetwork-v2"]),
                "hostNetwork": {"true": True, "false": False, "": False}.get(host)}
    return oc(t, "pod", "pod", r'{.metadata.annotations.openshift\.io/scc}{"|"}{.spec.hostNetwork}', summarize)


def onprem_route(t):
    def summarize(text):
        tls, http = (text.split("|") + [""])[:2]
        return {"tls": choice(tls, ["edge", "passthrough", "reencrypt"]),
                "http": choice(http, ["Allow", "Redirect", "None"])}
    return oc(t, "route", "rota",
              '{.spec.tls.termination}{"|"}{.spec.tls.insecureEdgeTerminationPolicy}', summarize)


def onprem_network(t):
    def summarize(text):
        if not matches("x*", text):
            raise ValueError("Formato inválido")
        return {"politicas": len(text)}
    return oc(t, "networkpolicy", None, '{range .items[*]}{"x"}{end}', summarize)


OPERATIONS = {
    "aws-identidade": aws_identity, "aws-trilha": aws_trail, "aws-seletores": aws_selectors, "aws-bucket": aws_bucket,
    "azure-conta": azure_account, "azure-diagnostico": azure_diagnostics, "azure-atividade": azure_activity,
    "gcp-sink": gcp_sink, "gcp-iam": gcp_iam,
    "onprem-pod": onprem_pod, "onprem-rota": onprem_route, "onprem-rede": onprem_network,
}


def prepare(operation, target):
    # A configuração antiga usava ocp para OpenShift. Nunca encaminhe esses alvos à Oracle.
    operation = re.sub(r"\Aocp-", "onprem-", operation)
    provider = "onprem" if target["provedor"] == "ocp" else target["provedor"]
    if operation not in OPERATIONS or provider != operation.split("-")[0]:
        raise ValueError("Operação incompatível")
    return OPERATIONS[operation](target)


def run(plan, cancel):
    try:
        output = execute([plan["bin"], *plan["args"]], cancel, timeout=30, limit=1024 * 1024, cwd=Path.home(), env={
            **os.environ, "AZURE_EXTENSION_USE_DYNAMIC_INSTALL": "no", "AZURE_CORE_COLLECT_TELEMETRY": "no",
            "CLOUDSDK_CORE_DISABLE_PROMPTS": "0", "CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK": "1",
            "AWS_CLI_AUTO_PROMPT": "off", "AWS_PAGER": ""}).decode("utf-8", "replace")
        summary = plan["summarize"](output.strip() if plan.get("text") else loads(output))
        return {"consulta": plan["label"], "fimUTC": utc(), "resumo": summary}
    except FileNotFoundError:
        raise Recusa("CLI ausente. Verifique a instalação local.") from None
    except Exception:
        raise Recusa("Consulta sem resultado validado. Confira sessão, permissões, alvo e limites localmente. "
                     "Não repita sem nova autorização.") from None

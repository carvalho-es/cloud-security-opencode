"""Validação de argumentos de CLI e redução das respostas. Nenhum comando passa por shell."""
import json
from pathlib import Path
import re

from processo import dumps
from provedores import DNS, GCP_ACCOUNT, GCP_PROJECT, OC_CONTEXT, UUID, field, matches

REFERENCE = Path(__file__).resolve().parents[1] / "referencia"
INDEX = {name: json.loads((REFERENCE / (name + ".json")).read_text(encoding="utf-8"))
         for name in ("aws", "az", "gcloud", "oci")}
BINARIES = {"aws": "aws", "azure": "az", "gcp": "gcloud", "onprem": "oc", "ocp": "oc", "oci": "oci"}
OCID = r"(?i:ocid1\.[a-z0-9_-]+\.[a-z0-9.-]+)"
OPTIONS = {k: frozenset(v.split()) for k, v in {
    "oci": """
        compartment-id display-name name namespace-name bucket-name availability-domain lifecycle-state
        risk-level status sort-by sort-order start-time end-time time-start time-end limit page-size""",
    "aws": """
        name names bucket prefix delimiter path-prefix role-name user-name group-name policy-arn
        policy-scope scope path trail-name log-group-name log-group-name-prefix log-stream-name
        log-stream-name-prefix filter-pattern start-time end-time lookup-attributes event-category attribute
        attribute-names filters filter sort-criteria finding-criteria resource-type resource-type-filters
        resource-id resource-arn resource-arns arn type status state severity limit max-items page-size
        max-results max-records order-by detector-id standards-subscription-arn security-hub-arn key-id
        key-spec cluster service family table-name index-name stack-name config-rule-names compliance-types
        compliance-type namespace metric-name dimensions period statistics parameter-filters tag-filters
        tag-keys account-id account-ids resource-owner owner-ids owners partition-key version-id
        version-id-marker""",
    "az": """
        name resource-group resource-type namespace resource resource-id location workspace workspace-name
        app start-time end-time offset max-events timespan interval aggregation dimension metric metrics
        metadata filters filter status type top max-results max-items skip first orderby order-by
        graph-query analytics-query assignee assignee-object-id role scope id display-name identifier
        cluster-name server-name storage-account account-name vault-name policy-name nsg-name vnet-name
        nic-name workspace-id category severity publisher sku tag tags""",
    "gcloud": """
        region regions zone zones location locations filter limit page-size sort-by flatten order freshness
        query asset-types content-type resource-types read-mask scope permissions parent source service
        cluster instance name network start-time end-time""",
    "oc": """
        selector field-selector limit chunk-size tail since since-time container limit-bytes
        resource-version sort-by api-group verbs""",
}.items()}
SWITCHES = {k: frozenset(v.split()) for k, v in {
    "oci": "all",
    "aws": """
        no-paginate include-shadow-trails no-include-shadow-trails only-attached include-linked-accounts
        descending include-all-instances""",
    "az": "all include-inherited include-groups show-details show-all include-classic-administrators",
    "gcloud": "show-deleted show-all",
    "oc": """
        show-labels show-kind show-events no-headers previous timestamps all-containers containers
        namespaced""",
}.items()}
PRIVATE = {"compartimento", "projeto", "bucket", "trilha", "recurso", "sink", "pod", "rota", "conta"}
NUMERIC = {"limit", "page-size", "max-results", "max-items", "top", "tail", "first", "max-events"}


def require(condition):
    if not condition:
        raise ValueError("Consulta não reconhecida como leitura")


def search(pattern, value):
    return re.search(pattern, value, re.ASCII | re.IGNORECASE) is not None


def resolve(raw, target):
    # Os valores privados são resolvidos uma única vez, antes da confirmação.
    if not matches(r":[a-z][a-z0-9_]{0,39}", raw):
        return raw
    key = raw[1:]
    source = target if key in PRIVATE else target.get("valores")
    require(isinstance(source, dict) and key in source)
    return field(source[key], r"[a-zA-Z0-9/][a-zA-Z0-9_.:/-]{0,511}")


def checked(raw, target, option=""):
    v = resolve(raw, target)
    require(v and not v.startswith("-") and v == v.strip())
    if target["provedor"] == "oci" and raw.startswith(":") and option.endswith("-id"):
        return field(v, OCID)
    if target["provedor"] == "azure" and raw.startswith(":") and v.startswith("/subscriptions/"):
        require(".." not in v and "//" not in v)
        require(option in ("scope", "resource", "resource-id", "id"))
        return v
    require(not search(r"(://|@|\\|[;&$`<>]|\.\.|\A[~/]|(?:\A|[=,])\s*fileb?:)", v))
    if option in ("analytics-query", "graph-query"):
        # Kusto tabular apenas. Nada de comandos de controle ou fontes externas.
        require(search(r"\A[a-z][a-z0-9_]*(\s*\||\Z)", v))
        require(not search(r"\b(externaldata|external_data|evaluate|invoke|cluster|database|workspace|app|union|join|plugin)\b", v))
        for clause in v.split("|")[1:]:
            require(search(r"\A\s*(where|project|summarize|count|take|limit|sort|order|top|extend|distinct)\b", clause))
    else:
        require("|" not in v)
    return v


def flags(binary, tokens, target, path):
    seen, result = set(), []
    queue = iter(tokens)
    for token in queue:
        m = re.fullmatch(r"--([a-z][a-z0-9-]*)(?:=(.*))?", token, re.ASCII)
        require(m and m[1] not in seen)
        key, inline = m.groups()
        seen.add(key)
        if key in SWITCHES[binary]:
            require(inline is None)
            result.append("--" + key)
            continue
        # IDs e nomes de recursos AWS variam por serviço. Opções globais nunca vêm do agente.
        aws_selector = (binary == "aws" and matches(r"[a-z][a-z0-9-]*-(ids?|names?|arns?)", key)
                        and not search(r"(profile|endpoint|credential|token|secret|password|session|cli-|signing)", key))
        oracle_id = (binary == "oci" and matches(r"[a-z][a-z0-9-]*-id", key) and not search(
            r"(auth|config|profile|endpoint|credential|token|secret|password|session|proxy|request|signing)", key))
        require(key in OPTIONS[binary] or aws_selector or oracle_id)
        raw = next(queue, None) if inline is None else inline
        require(raw is not None)
        v = checked(raw, target, key)
        if binary == "oci" and key.endswith("-id"):
            require(matches(r":[a-z][a-z0-9_]*", raw) and matches(OCID, v))
            if key == "compartment-id":
                require(raw == ":compartimento" and v == target["compartimento"])
        if key == "analytics-query":
            require(path in ("monitor log-analytics query", "monitor app-insights query"))
        if key == "graph-query":
            require(path == "graph query")
        if key in NUMERIC:
            require(matches(r"[1-9][0-9]{0,3}", v))
        if binary == "az" and key in ("scope", "resource", "resource-id", "id"):
            require(v.lower().startswith("/subscriptions/" + target["assinatura"].lower() + "/"))
        if binary == "gcloud" and key in ("scope", "parent"):
            require(v == "projects/" + target["projeto"])
        if binary == "aws" and key in ("account-id", "account-ids"):
            require(v == target["conta"])
        result += ["--" + key, v]
    return result


def cloud(binary, words, target):
    end = len(words)
    if binary == "aws":
        end = 2
    if binary == "gcloud":
        end = next((i + 1 for i in range(1, len(words)) if words[i] in INDEX[binary].get(" ".join(words[:i]), ())), 0)
    path, positional = words[:end], words[end:]
    group = " ".join(path[:-1])
    require(len(path) >= 2 and all(matches(r"[a-z0-9][a-z0-9-]*", w) for w in path)
            and path[-1] in INDEX[binary].get(group, ()))
    require(not positional or binary == "gcloud" and len(positional) == 1)
    if positional:
        v = checked(positional[0], target)
        if group == "storage buckets":
            require(matches(r"[a-z0-9][a-z0-9.-]{2,62}", v))
            return path, ["gs://" + v]
        if path != ["logging", "read"]:
            require(matches(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]*", v))
        if group.startswith("storage "):
            require(matches(r"[a-z0-9][a-z0-9.-]+", v))
        if group == "projects":
            require(v == target["projeto"])
        if v.startswith("projects/"):
            require(v.split("/")[1] == target["projeto"])
        positional = [v]
    return path, positional


def openshift(words, target):
    require(words)
    verb, rest = words[0], words[1:]
    path = [verb]
    if verb in ("get", "describe", "explain", "logs"):
        require(1 <= len(rest) <= 2)
    elif verb == "adm":
        require(2 <= len(rest) <= 3 and rest[0] == "top" and rest[1] in ("pod", "pods", "node", "nodes"))
        path, rest = path + rest[:2], rest[2:]
    elif verb == "auth":
        require(len(rest) == 3 and rest[0] == "can-i" and rest[1] in ("get", "list", "watch"))
        path, rest = path + rest[:2], rest[2:]
    else:
        require(verb in ("api-resources", "api-versions", "version", "whoami", "status", "events") and not rest)
    positional = []
    for raw in rest:
        v = checked(raw, target)
        require(matches(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(/[a-zA-Z0-9][a-zA-Z0-9_.-]*)?", v))
        require(not search(r"secret|token|credential|password|kubeconfig|configmap|\Acm(?:[./]|\Z)|oauth|privatekey", v))
        positional.append(v)
    return path, positional, verb not in ("get", "version")


# Somente contagens e valores categóricos conhecidos podem sair do processo.
STATES = frozenset("""
    active inactive available unavailable running stopped stopping starting terminated pending ready succeeded
    failed success failure error healthy unhealthy unknown critical high medium low informational enabled disabled
    allowed denied allow deny compliant non_compliant passed warning open closed resolved public private audit
    enforce restricted privileged true false creating updating deleting bound unbound encrypted unencrypted
    attached detached edge passthrough reencrypt redirect
""".split())
ATTRIBUTES = frozenset("""
    lifecycle-state risk-level public-access-type state status phase level severity compliance compliancestatus
    provisioningstate healthstate powerstate statuscode effect action access direction enabled encrypted public
    publicnetworkaccess ispublic islogging loggingenabled blocked disabled version type outcome result
    allowblobpublicaccess multiregiontrail ismultiregiontrail logfilevalidationenabled hostnetwork privileged
    readonly ready
""".split())
PROPERTIES = {
    "public-access-type": ["NoPublicAccess", "ObjectRead", "ObjectReadWithoutList"],
    "prohibit-public-ip-on-vnic": [True, False],
    "is-public-ip-enabled": [True, False],
    "is-encryption-in-transit-enabled": [True, False],
    "versioning": ["Enabled", "Suspended", "Disabled"],
    "publicNetworkAccess": ["Enabled", "Disabled", "SecuredByPerimeter"],
    "allowBlobPublicAccess": [True, False],
    "enableHttpsTrafficOnly": [True, False],
    "minimumTlsVersion": ["TLS1_0", "TLS1_1", "TLS1_2", "TLS1_3"],
    "allowSharedKeyAccess": [True, False],
    "public_access_prevention": ["enforced", "inherited"],
    "uniform_bucket_level_access": [True, False],
    "iamConfiguration.publicAccessPrevention": ["enforced", "inherited"],
    "iamConfiguration.uniformBucketLevelAccess.enabled": [True, False],
    "PolicyStatus.IsPublic": [True, False],
    "Status": ["Enabled", "Suspended", "Disabled"],
    "IsMultiRegionTrail": [True, False],
    "LogFileValidationEnabled": [True, False],
    "IsLogging": [True, False],
    "spec.hostNetwork": [True, False],
    "spec.hostPID": [True, False],
    "spec.automountServiceAccountToken": [True, False],
}


def included(value, allowed):
    # Em Python, 1 == True. Os critérios exigem o mesmo tipo.
    return any(type(value) is type(option) and value == option for option in allowed)


def summarize(data):
    counts, lists = {}, []
    visited, partial = 0, False

    def visit(node, depth, key):
        nonlocal visited, partial
        visited += 1
        if visited > 25000 or depth > 12:
            partial = True
        elif isinstance(node, list):
            if depth < 2:
                lists.append(len(node))
            for item in node:
                visit(item, depth + 1, key)
        elif isinstance(node, dict):
            for k, item in node.items():
                name = k.lower()
                if re.search(r"secret|token|password|credential|annotation|userdata|environment|^env$|^data$|^tags$|^labels$", name):
                    continue
                visit(item, depth + 1, key if name == "name" and key == "state" else name)
        elif key in ATTRIBUTES and isinstance(node, (str, bool)):
            category = str(node).lower()
            if category in STATES:
                pair = key + "=" + category
                counts[pair] = counts.get(pair, 0) + 1

    visit(data, 0, "")
    summary = {"tamanhosListas": lists[:20], "ocorrencias": counts, "parcial": partial or len(lists) > 20}
    # Contagem agregada do Log Analytics. Não repasse colunas livres nem identificadores.
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict) and len(data[0]) == 1:
        count = data[0].get("Count", data[0].get("count_"))
        if type(count) is int and 0 <= count < 2**53:
            summary["contagem"] = count
    # Para validação, preserve atributos escalares do recurso individual. Não procure chaves em listas ou tags.
    for key, allowed in PROPERTIES.items():
        actual = data
        for part in key.split("."):
            actual = actual.get(part) if isinstance(actual, dict) else None
        if included(actual, allowed):
            summary[key] = actual
    return summary


def summarize_oci(response):
    require(isinstance(response, dict) and response.get("data") is not None)
    return summarize(response["data"])


def summarize_text(text):
    lines = re.split(r"\r?\n", text) if text else []
    return {"linhas": len(lines), "resposta": text if text in ("yes", "no") else None,
            "linhasComErro": sum(search(r"\b(error|failed|critical|denied)\b", line) for line in lines)}


def prepare_cli(argv, target):
    require(isinstance(argv, list) and 2 <= len(argv) <= 48 and all(matches(r"[ -~]{1,640}", s) for s in argv))
    binary, tokens = argv[0], argv[1:]
    require(binary == BINARIES.get(target["provedor"]))
    label = dumps(argv)
    require(len(label) <= 1024)
    aws_flags = ["--no-cli-pager", "--no-cli-auto-prompt"]
    if binary == "aws" and tokens == ["s3", "ls"]:
        return {"bin": binary, "label": label, "text": True, "summarize": summarize_text, "args": [
            *tokens, "--profile", field(target["perfil"]), "--region", field(target["regiao"]), *aws_flags]}
    start = next((i for i, t in enumerate(tokens) if t.startswith("-")), len(tokens))
    text = False
    if binary == "oc":
        path, positional, text = openshift(tokens[:start], target)
    else:
        path, positional = cloud(binary, tokens[:start], target)
    supplied = flags(binary, tokens[start:], target, " ".join(path))
    args = [*path, *positional, *supplied]
    reduce = summarize_text if text else summarize
    if binary == "aws":
        args += ["--profile", field(target["perfil"]), "--region", field(target["regiao"]), *aws_flags, "--output", "json"]
    elif binary == "oci":
        if path[-1] == "list" and path[0] in ("compute", "network", "iam", "cloud-guard", "audit", "os"):
            require(any(a.endswith("-id") and b.startswith("ocid1.") for a, b in zip(supplied, supplied[1:])))
        args += ["--profile", field(target["perfil"]), "--region", field(target["regiao"]), "--output", "json"]
        reduce = summarize_oci
    elif binary == "az":
        args += ["--subscription", field(target["assinatura"], UUID), "--only-show-errors", "--output", "json"]
    elif binary == "gcloud":
        args += ["--account=" + field(target["conta"], GCP_ACCOUNT), "--project=" + field(target["projeto"], GCP_PROJECT),
                 "--no-quiet", "--format=json"]
    else:
        args = ["--context", field(target["contexto"], OC_CONTEXT), "--namespace", field(target["projeto"], DNS),
                *args, "--request-timeout=15s"]
        if not text:
            args += ["-o", "json"]
    return {"bin": binary, "label": label, "args": args, "text": text, "summarize": reduce}

"""Compila metadados de leitura em índices locais. Não chama as CLIs nem acessa contas."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import tarfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
AWS = "https://servicereference.us-east-1.amazonaws.com/"
AZURE = "https://codeload.github.com/MicrosoftDocs/azure-docs-cli/tar.gz/59786577ad03245112ba52cd9dd7378b9b4bdc56"
OCI = "https://files.pythonhosted.org/packages/f0/aa/981b320d039ebf612a7233c372dd0d71a1603007127b7824b8691e58ae3d/oci_cli-3.99.1-py3-none-any.whl"
GCLOUD = "https://dl.google.com/dl/cloudsdk/channels/rapid/components/google-cloud-sdk-core-20261223164614.tar.gz"


def download(url, dest, digest=None):
    if not dest.exists():
        for retry in range(3):
            try:
                with urllib.request.urlopen(url, timeout=45) as response:
                    data = response.read()
                break
            except OSError:
                if retry == 2:
                    raise
                time.sleep(2 ** retry)
        dest.write_bytes(data)
    if digest and hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Soma SHA-256 inesperada para {dest.name}")
    return dest


def aws(folder):
    (folder / "aws").mkdir(exist_ok=True)
    index = json.loads(download(AWS, folder / "index.json").read_bytes())

    def fetch(entry):
        service = entry["service"]
        if not re.fullmatch("[a-z0-9-]+", service) or not entry["url"].startswith(AWS):
            raise ValueError(service)
        path = download(entry["url"], folder / "aws" / (service + ".json"))
        return json.loads(path.read_bytes())

    actions, operations = {}, []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for doc in pool.map(fetch, index):
            for action in doc.get("Actions", []):
                attrs = action.get("Annotations", {}).get("Properties", {})
                actions[doc["Name"], action["Name"]] = (
                    attrs.get("IsWrite") is False and attrs.get("IsPermissionManagement") is False
                    and attrs.get("IsTaggingOnly") is False
                )
            operations.extend(doc.get("Operations", []))

    accepted, rejected = set(), set()
    for entry in operations:
        required = entry.get("AuthorizedActions", [])
        safe = required and all(actions.get((a["Service"], a["Name"])) for a in required)
        for sdk in entry.get("SDK", []):
            if sdk.get("Package") != "Boto3":
                continue
            service = {"s3": "s3api"}.get(sdk["Name"], sdk["Name"])
            method = sdk["Method"].replace("_", "-")
            if re.match(r"^(?:batch-)?(?:get|list|describe|search|lookup|head|filter|select|query|scan|count|simulate|check|is)(?:-|$)", method):
                (accepted if safe else rejected).add(f"{service} {method}")
    return accepted - rejected


def azure(folder):
    path = download(AZURE, folder / "azdocs", "f7958e6117c28b09387c647653b122b82ae9ae7020ea628a46fb128f58cc5b06")
    commands = set()
    with tarfile.open(path) as archive:
        for member in archive:
            if not member.isfile() or "/docs-ref-autogen/Latest-version/latest/" not in member.name or not member.name.endswith(".yml"):
                continue
            content = archive.extractfile(member).read().decode()
            for cmd in re.findall(r"^  name: az ([a-z0-9- ]+)$", content, re.M):
                if re.match(r"^(list|show|get|query|search|find|count|exists)(-|$)", cmd.split()[-1]):
                    commands.add(cmd)
    return commands


def gcloud(folder):
    path = download(GCLOUD, folder / "gcloud", "e641ec00208b65a5772273f9d3e3f26d63b4718a01e25dd5d581813c6df1693d")
    commands = set()
    with tarfile.open(path) as archive:
        for member in archive:
            if not member.isfile() or not member.name.startswith("lib/surface/") or not member.name.endswith(".yaml"):
                continue
            content = archive.extractfile(member).read().decode()
            if set(re.findall(r"read_only: (true|false)", content)) != {"true"}:
                continue
            name = member.name[len("lib/surface/"):-5]
            name = re.sub(r"/_partials/_([a-z0-9_]+)_(?:alpha|beta|ga)$", r"/\1", name)
            cmd = name.replace("/", " ").replace("_", "-")
            if re.match(r"^(list|describe|get|read|search|lookup|query|group|count|test-iam-permissions|find)(-|$)", cmd.split()[-1]):
                commands.add(cmd)
    return commands


def oracle(folder):
    # Inspecione os nomes dos decoradores gerados sem importar ou executar o wheel.
    path = download(OCI, folder / "oracle", "3a1821bcfaf644b01a5dbac22c6bcafccaa76846059bf160bc6c6a9e40a93861")
    commands = set()
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if "/generated/" not in name or not name.endswith("_cli.py"):
                continue
            text = archive.read(name).decode()
            groups = dict(re.findall(r"^@(?:cli|click)\.command\(cli_util.override\('[^.]+\.(\w+)\.command_name', '([a-z0-9-]+)'", text, re.M))
            roots = [v for k, v in groups.items() if k.endswith("_root_group")]
            if len(roots) != 1:
                continue
            service = {"virtual-network": "network", "blockstorage": "bv"}.get(roots[0], roots[0])
            for group, verb in re.findall(r"^@(\w+)\.command\(name=cli_util.override\('[^.]+\.(?:get|list|summarize)_\w+\.command_name', '([a-z0-9-]+)'", text, re.M):
                if group in groups and re.match(r"^(get|list|summarize)(-|$)", verb):
                    commands.add(f"{service} {groups[group]} {verb}")
    # O módulo de extensões da CLI Oracle renomeia esses grupos gerados.
    commands.discard("audit audit-event list-events")
    commands.discard("audit configuration get")
    commands.update(["audit event list", "audit config get"])
    return commands


# Leitura de metadados não deve autorizar emissão de credenciais, arquivos ou dados brutos.
DENY = re.compile(
    r"(?:^|[- ])(?:secrets?-values?|credentials?|tokens?|passwords?|private-keys?|"
    r"publish(?:ing)?-profiles?|connection-strings?|kubeconfig|auth-code|authorization-code|"
    r"access-keys?|sas|signin|screenshot|serial-port-output|login|downloads?|exports?|"
    r"auth-string|bootstrap-data|kube-config|remote-desktop|file-content|code-interpreter|data-plane-access|"
    r"decrypted|signed-url|signing-key|master-key|activation-key|appsettings|chap|"
    r"keys|apikey|api-key|secretvalues?|secret|logins?|access-config|session-key)(?:[- ]|$)"
)
EXCLUDE = {
    "oci": r"^(?:os (?!bucket |namespace )|secrets |vault secret |session |raw-request |.*(?:content|connection|bundle|configuration-file|console-history|console-connection|device-config|enrollment|wallet|encryption-key|preauth|pre-auth|recovery-code|sensitive-data))",
    "aws": r"^(?:configure |sso |sso-oidc |s3api (?:select-object-content|get-object$)|ssm get-parameter|ssm get-command-invocation|ssm get-document|secretsmanager (?:batch-)?get-secret-value|lambda get-function$|lightsail get-instance-access-details|iam get-login-profile|codeartifact get-authorization-token)",
    "az": r"^(?:config |extension |alias |devops |local-context |cloud |aksarc get-logs|storage (?!account )|appconfig (?:kv|revision) |storage (?:entity|blob query|message)|acr repository show-manifests|keyvault certificate download|.*(?:list-keys|show-connection-string))",
    "gcloud": r"^(?:auth |components |config |meta |source |local |artifacts settings |storage (?!buckets |insights |batch-operations )|secrets versions access|.*get-value$)",
}


def compile_index(provider, commands):
    result = {}
    for command in sorted(commands):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*( [a-z0-9][a-z0-9-]*)+", command):
            continue
        if re.search(EXCLUDE[provider], command) or re.search(
            r"[ -](?:key|url|file|secrets|connection-info|auth-string|config-credentials|logs-file)$", command
        ):
            continue
        if DENY.search(command) and command not in {
            "iam get-account-password-policy", "iam list-access-keys", "iam get-access-key-last-used",
            "kms list-keys", "keyvault secret list", "keyvault secret list-versions",
        }:
            continue
        group, verb = command.rsplit(" ", 1)
        result.setdefault(group, []).append(verb)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Diretório privado para referências oficiais")
    folder = parser.parse_args().cache
    folder.mkdir(exist_ok=True, parents=True)
    out = ROOT / ".opencode" / "referencia"
    out.mkdir(exist_ok=True)
    for provider, source in [("aws", aws), ("az", azure), ("gcloud", gcloud), ("oci", oracle)]:
        groups = compile_index(provider, source(folder))
        lines = [json.dumps(key) + ": " + json.dumps(values) for key, values in sorted(groups.items())]
        (out / (provider + ".json")).write_text("{\n" + ",\n".join(lines) + "\n}\n")
        print(provider, sum(map(len, groups.values())))

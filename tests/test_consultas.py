import os
from pathlib import Path
import stat
import tempfile
import time
import unittest
from unittest.mock import patch

from apoio import AWS, AZURE, GCP, OCI, ONPREM, TARGETS, Operator, never
from autorizacao import SemAprovacao
from cli import prepare_cli, summarize
from consulta import Queries
from processo import Recusa, dumps, execute
from provedores import OPERATIONS, prepare, run

REQUEST = {"operacao": "aws-identidade", "alvo": "auditoria"}


def fixture(*answers):
    calls, operator = [], Operator(*answers)
    queries = Queries(lambda: TARGETS, lambda plan, cancel: calls.append(plan) or {"ok": True}, None, operator, lambda: None)
    return queries, operator, calls


class Autorizacao(unittest.TestCase):
    def test_cada_confirmacao_serve_para_uma_chamada(self):
        queries, operator, calls = fixture(True, False, "always", None, 1, True)
        for accepted in (True, False, False, False, False, True):
            if accepted:
                queries.cloud(REQUEST, never())
            else:
                with self.assertRaises(SemAprovacao):
                    queries.cloud(REQUEST, never())
        self.assertEqual((len(operator.requests), len(calls)), (6, 2))
        self.assertEqual(operator.requests[0], {"ferramenta": "consulta_cloud", "etapa": "", "alvo": "auditoria",
                                                "comando": "aws sts get-caller-identity"})

    def test_cancelamento_impede_execucao(self):
        queries, operator, calls = fixture("cancela")
        with self.assertRaises(SemAprovacao):
            queries.cloud(REQUEST, never())
        cancelled = never()
        cancelled.set()
        with self.assertRaises(SemAprovacao):
            queries.cloud(REQUEST, cancelled)
        self.assertEqual((len(operator.requests), calls), (1, []))

    def test_rejeita_entradas_invalidas_antes_da_autorizacao(self):
        queries, operator, calls = fixture()
        for patched in ({"operacao": "aws-delete-bucket"}, {"operacao": "onprem-pod"}, {"operacao": "__proto__"},
                        {"operacao": None}, {"operacao": ["aws-trilha"]}, {"operacao": "aws-trilha && echo teste"},
                        {"alvo": "inexistente"}, {"alvo": "auditoria; echo teste"}, {"alvo": "auditoria\n"},
                        {"alvo": "../auditoria"}, {"alvo": 1}, {"flags": "--debug"}):
            with self.subTest(patched), self.assertRaises(Recusa):
                queries.cloud({**REQUEST, **patched}, never())
        with self.assertRaises(Recusa):
            queries.cli({"alvo": "auditoria", "argumentos": ["aws", "ec2", "stop-instances"]}, never())
        self.assertEqual((operator.requests, calls), ([], []))
        for target in ({**AWS, "trilha": "--debug"}, {**AWS, "trilha": "file:///teste"}, {**AWS, "trilha": "nome\n"}):
            with self.assertRaises(ValueError):
                prepare("aws-trilha", target)
        with self.assertRaises(ValueError):
            prepare("azure-atividade", {**AZURE, "assinatura": "11111111-1111-1111-1111-111111111111"})


class Catalogo(unittest.TestCase):
    def test_atalhos_e_projecoes(self):
        trail = {"IsLogging": True, "LatestDeliveryError": "privado", "LatestDeliveryTime": "2026-01-01T03:00:00+03:00"}
        known = {
            "aws-identidade": ("aws sts get-caller-identity", {"Account": "000000000000", "Arn": "privado"}, {"contaConfere": True}),
            "aws-trilha": ("aws cloudtrail get-trail-status", trail,
                           {"ativa": True, "erroEntrega": True, "ultimaEntrega": "2026-01-01T00:00:00.000Z"}),
            "aws-seletores": ("aws cloudtrail get-event-selectors", {"EventSelectors": [{"DataResources": ["privado"]}]},
                              {"basicos": 1, "avancados": 0, "basicosComEventosDeDados": 1}),
            "aws-bucket": ("aws s3api get-public-access-block", {"PublicAccessBlockConfiguration": {"BlockPublicAcls": True}},
                           {"bloquearACL": True, "ignorarACL": None, "bloquearPolitica": None, "restringirBucket": None}),
            "azure-conta": ("az account show", {"id": AZURE["assinatura"], "state": "Enabled"},
                            {"assinaturaConfere": True, "estado": "Enabled"}),
            "azure-diagnostico": ("az monitor diagnostic-settings list", {"value": [{"workspaceId": "privado"}]},
                                  {"configuracoes": 1, "comWorkspace": 1, "comLogsAtivos": 0}),
            "azure-atividade": ("az monitor activity-log list", [{"status": {"value": "Failed"}}],
                                {"eventos": 1, "limiteAtingido": False, "falhas": 1}),
            "gcp-sink": ("gcloud logging sinks describe", {"filter": "privado"},
                         {"desativado": False, "exclusoes": 0, "possuiFiltro": True}),
            "gcp-iam": ("gcloud logging read", [{"protoPayload": {"status": {"code": 7}}}],
                        {"eventos": 1, "limiteAtingido": False, "erros": 1}),
            "onprem-pod": ("oc get pod", "privado|false", {"scc": "outro ou ausente", "hostNetwork": False}),
            "onprem-rota": ("oc get route", "edge|Redirect", {"tls": "edge", "http": "Redirect"}),
            "onprem-rede": ("oc get networkpolicy", "xxx", {"politicas": 3}),
        }
        self.assertEqual(OPERATIONS.keys(), known.keys())
        for operation, (command, response, summary) in known.items():
            with self.subTest(operation):
                target = next(t for t in TARGETS.values() if operation.startswith(t["provedor"] + "-"))
                plan = prepare(operation, target)
                binary, *words = command.split()
                start = 4 if binary == "oc" else 0
                self.assertEqual((plan["bin"], plan["args"][start:start + len(words)]), (binary, words))
                self.assertEqual(plan["summarize"](response), summary)

    def test_reconhece_leituras(self):
        for target, command in (
            (AWS, "aws ec2 describe-instances --filters Name=instance-state-name,Values=running"),
            (AWS, "aws iam list-roles --max-items=50"), (AWS, "aws iam list-policies --policy-scope Local"),
            (AWS, "aws logs describe-log-streams --log-stream-name-prefix a"),
            (AWS, "aws s3 ls"), (AWS, "aws s3api get-bucket-encryption --bucket :bucket"),
            (AWS, "aws cloudtrail lookup-events"), (AWS, "aws guardduty list-detectors"),
            (AZURE, "az vm list --show-details"), (AZURE, "az network nsg list"),
            (AZURE, "az monitor activity-log list --resource-id :recurso"),
            (GCP, "gcloud projects get-iam-policy :projeto"), (GCP, "gcloud logging read severity=ERROR --limit 10"),
            (GCP, "gcloud compute firewall-rules list"), (GCP, "gcloud container clusters list"),
            (ONPREM, "oc get rotinas.exemplo.invalid --selector app=teste"), (ONPREM, "oc describe deployment app"),
            (ONPREM, "oc logs :pod --tail=50"), (ONPREM, "oc auth can-i get pods"), (ONPREM, "oc adm top pods"),
        ):
            with self.subTest(command):
                argv = command.split(" ")
                plan = prepare_cli(argv, target)
                self.assertEqual((plan["bin"], plan["label"]), (argv[0], dumps(argv)))
                self.assertNotRegex(plan["label"], "bucket-exemplo|pod-exemplo|projeto-exemplo")
        plan = prepare_cli(["az", "monitor", "log-analytics", "query", "--workspace", ":lab", "--analytics-query",
                            "AzureActivity | count"], {**AZURE, "valores": {"lab": "privado"}})
        self.assertIn("privado", plan["args"])
        self.assertNotIn("privado", plan["label"])

    def test_bloqueia_mutacoes_credenciais_contexto_e_arquivos(self):
        blocked = (
            (AWS, ["aws s3 rm", "aws iam create-user", "aws iam list-users --endpoint-url x", "aws sts get-session-token",
                   "aws secretsmanager get-secret-value", "aws ec2 describe-instances --profile x", "aws s3api get-object",
                   "aws ec2 describe-instances --filters file://local", "aws ec2 describe-instances --filters=abc;echo",
                   "aws ec2 describe-instances --max-items -1", "aws ec2 describe-instances --debug",
                   "aws iam list-users --output text", "aws ec2 describe-instances --filters --profile",
                   "aws ec2 describe-instances --filters", "aws unknown get-thing", "az vm list"]),
            (AZURE, ["az vm delete list", "az rest", "az aks get-credentials", "az account get-access-token",
                     "az storage account keys list", "az vm list --subscription x", "az vm show --name @local",
                     "az keyvault secret show"]),
            (GCP, ["gcloud projects delete list", "gcloud compute instances list --flags-file doc",
                   "gcloud projects describe outro", "gcloud container clusters get-credentials",
                   "gcloud logging read --account=x", "gcloud auth print-access-token",
                   "gcloud compute instances list --impersonate-service-account x", "gcloud secrets versions access latest"]),
            (ONPREM, ["oc get secret", "oc get secrets.v1", "oc get pods --raw /", "oc exec pod", "oc get pods -o yaml",
                      "oc apply -f local", "oc get pods --context x", "oc whoami --show-token", "oc describe cm",
                      "oc get pods --as admin"]))
        for target, commands in blocked:
            for command in commands:
                with self.subTest(command), self.assertRaises(ValueError):
                    prepare_cli(command.split(" "), target)
        for value in ("x\ny", "x\n", "$(id)", "abc|cat", "a&&b", "fileb://x", "--", "x\u202e", None, 1):
            with self.subTest(value), self.assertRaises(ValueError):
                prepare_cli(["aws", "ec2", "describe-instances", "--filters", value], AWS)

    def test_oracle_e_openshift_nao_se_misturam(self):
        for command in ("compute instance list", "iam policy list", "network security-list list",
                        "cloud-guard problem list", "audit event list"):
            argv = ["oci", *command.split(), "--compartment-id", ":compartimento"]
            plan = prepare_cli(argv, OCI)
            self.assertEqual(plan["bin"], "oci")
            self.assertIn(OCI["compartimento"], plan["args"])
            self.assertNotIn(OCI["compartimento"], plan["label"])
            with self.assertRaises(ValueError):
                prepare_cli(argv, ONPREM)
        bucket = prepare_cli(["oci", "os", "bucket", "get", "--namespace-name", ":namespace", "--bucket-name", ":bucket"], OCI)
        result = bucket["summarize"]({"data": {"public-access-type": "NoPublicAccess", "name": "privado"}})
        self.assertEqual(result["public-access-type"], "NoPublicAccess")
        self.assertNotIn("privado", dumps(result))
        for command in ("oc get pods", "oci raw-request", "oci compute instance terminate", "oci os object get",
                        "oci secrets secret-bundle get", "oci network vcn list --compartment-id :vcn",
                        "oci iam policy list --profile outro",
                        "oci compute instance list --compartment-id ocid1.compartment.oc1..exemplo"):
            with self.subTest(command), self.assertRaises(ValueError):
                prepare_cli(command.split(" "), OCI)
        old = {**ONPREM, "provedor": "ocp"}
        self.assertEqual(prepare_cli(["oc", "get", "pods"], old)["bin"], "oc")
        self.assertEqual(prepare("ocp-pod", old)["bin"], "oc")
        with self.assertRaises(ValueError):
            prepare("ocp-pod", OCI)
        with self.assertRaises(ValueError):
            prepare_cli(["oci", "os", "bucket", "get"], old)

    def test_resumo_descarta_texto_e_identificadores(self):
        result = summarize({"items": [{"name": "privado", "status": "Running", "env": {"enabled": True}}],
                            "Secret": "privado", "publicNetworkAccess": "texto privado", "allowBlobPublicAccess": False})
        self.assertEqual(result["ocorrencias"], {"status=running": 1, "allowblobpublicaccess=false": 1})
        self.assertIs(result["allowBlobPublicAccess"], False)
        self.assertNotRegex(dumps(result), "privado|Secret|env")
        self.assertNotIn("allowBlobPublicAccess", summarize({"allowBlobPublicAccess": 0}))
        self.assertEqual(summarize([{"Count": 8}])["contagem"], 8)


@unittest.skipIf(os.name == "nt", "usa scripts de shell simulados")
class Processos(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        mocked = patch.dict(os.environ, {"PATH": f"{temp.name}:/usr/bin:/bin"})
        mocked.start()
        self.addCleanup(mocked.stop)
        self.plan = prepare("aws-identidade", AWS)

    def script(self, body):
        path = self.folder / "aws"
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(stat.S_IRWXU)

    def test_cli_simulada_descarta_saida_bruta_e_erros(self):
        self.script("""echo '{"Account":"000000000000","Arn":"privado"}'""")
        result = run(self.plan, never())
        self.assertIs(result["resumo"]["contaConfere"], True)
        self.assertRegex(result["fimUTC"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        self.assertNotRegex(dumps(result), "privado|000000000000")
        for body in ("echo privado >&2; exit 1", "echo privado", "echo NaN"):
            self.script(body)
            with self.assertRaisesRegex(Recusa, "sem resultado") as raised:
                run(self.plan, never())
            self.assertNotIn("privado", str(raised.exception))
        (self.folder / "aws").unlink()
        with self.assertRaisesRegex(Recusa, "CLI ausente"):
            run(self.plan, never())

    def test_prazo_excesso_e_cancelamento_encerram_os_processos_filhos(self):
        marker = self.folder / "continuou"
        self.script(f"(sleep 1; touch {marker}) & cat /dev/zero" )
        with self.assertRaises(RuntimeError):
            execute(["aws"], never(), timeout=10, limit=1024, env=dict(os.environ))
        self.script(f"(sleep 1; touch {marker}) & wait")
        with self.assertRaises(RuntimeError):
            execute(["aws"], never(), timeout=0.2, limit=1024, env=dict(os.environ))
        cancelled = never()
        cancelled.set()
        with self.assertRaises(RuntimeError):
            execute(["aws"], cancelled, timeout=10, limit=1024, env=dict(os.environ))
        time.sleep(1.3)
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()

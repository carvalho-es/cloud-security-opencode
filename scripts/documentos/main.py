"""Processo local de uma única operação. Recebe JSON por stdin."""
from io import BytesIO
from datetime import datetime, timezone
import hashlib
from uuid import uuid4
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from emissao import build, reference
from leitura import archive, extract, word
from validacao import build_validation, context
from historico import compare, embed, previous, preview
from evolucao import build_evolution
from docx import Document

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 25 * 1024 * 1024


class Refused(Exception):
    pass


def directory(parent, name, create=False):
    path = parent / name
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    if path.is_symlink() or not path.is_dir() or path.resolve() != path:
        raise Refused("Diretório ausente ou inseguro. Confira a pasta local.")
    return path


def read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
        raise Refused("Use arquivo regular de até 25 MiB, sem links.")
    with open(path, "rb", opener=lambda name, flags: os.open(name, flags | getattr(os, "O_NOFOLLOW", 0))) as f:
        if not os.path.samestat(info, os.fstat(f.fileno())):
            raise Refused("Arquivo alterado durante a leitura.")
        data = f.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise Refused("Arquivo excede 25 MiB.")
        return data


def destination(root, plan, create=False):
    for k in ("parecer", "versao"):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}", plan[k]) or plan[k].endswith("."):
            raise Refused("ID ou versão inválida.")
    case = directory(directory(root, "pareceres", create), plan["parecer"], create)
    return case, "v" + plan["versao"]


def dispatch(req, root=ROOT):
    op, args = req["op"], req["args"]
    local = directory(root, "local", op == "emitir_parecer")
    if op == "ler_anexo":
        name = args["arquivo"]
        if not re.fullmatch(r"[\w][\w .()-]{0,149}\.[a-zA-Z0-9]{2,10}", name):
            raise Refused("Informe somente o nome do arquivo em local/iniciativas, sem caminho.")
        data = read(directory(local, "iniciativas") / name)
        return extract(name, data, args["parte"], args["modo"])
    if op in ("ler_emissao", "ler_reteste", "salvar_validacao", "salvar_reteste"):
        case, version = destination(local, args)
        target = directory(case, version)
        plan = json.loads(read(target / "roteiro.json"))
        data = read(target / "parecer.docx")
        with archive(data) as z:
            parts, _ = word(z)
        doc = Document(BytesIO(data))
        if (plan["parecer"] != args["parecer"] or plan["versao"] != args["versao"]
                or doc.core_properties.identifier != reference(plan)):
            raise Refused("Word e roteiro não correspondem à versão solicitada. Revise o par.")
        tables = context(doc, plan)
        stamp = hashlib.sha256(data + reference(plan).encode("ascii")).hexdigest()
        if op == "ler_emissao":
            n = args["parte"]
            if type(n) is not int or not 1 <= n <= len(parts):
                raise Refused("Parte inválida.")
            return {"texto": parts[n - 1], "parte": n, "total": len(parts), "roteiro": plan, "referencia": stamp}
        retest = op in ("ler_reteste", "salvar_reteste")
        folder = directory(target, "validacoes", not retest)
        if retest:
            try:
                base = previous(folder, args["anterior"], read, plan, stamp, doc.core_properties.subject)
            except Exception:
                raise Refused("Relatório anterior ausente, inválido ou incompatível com a emissão.")
            if op == "ler_reteste":
                return preview(base, plan, stamp)
            if (base["anterior"] != args["anterior"] or base["referenciaAnterior"] != args["referenciaAnterior"]
                    or base["escopo"] and base["escopo"] != args["escopo"]):
                raise Refused("A base ou os alvos mudaram durante o reteste.")
        if args["referencia"] != stamp:
            raise Refused("A emissão mudou durante a validação.")
        evaluation = args["avaliacao"]
        if retest:
            results, summary = compare(base, plan, evaluation)
            output, counts = build_evolution(doc, plan, evaluation, tables, base, results, summary)
        else:
            output, counts = build_validation(doc, plan, evaluation, tables)
            results = evaluation["resultados"]
        output = embed(output, stamp, args.get("escopo"), results)
        date = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        prefix = "evolucao" if retest else "validacao"
        path = folder / f"{prefix}-{date}-{uuid4().hex[:10]}.docx"
        with tempfile.TemporaryDirectory(dir=folder) as staging:
            tmp = Path(staging) / "relatorio.docx"
            tmp.write_bytes(output)
            if path.exists() or path.is_symlink():
                raise Refused("O relatório já existe.")
            tmp.rename(path)
        response = {"word": str(path.relative_to(root)), "contagens": counts}
        if retest:
            response["evolucao"] = summary
        return response
    if op != "emitir_parecer":
        raise Refused("Operação inválida.")
    plan = args["roteiro"]
    case, version = destination(local, plan, True)
    target = case / version
    if target.exists() or target.is_symlink():
        raise Refused("Versão já existente. Preserve a emissão e escolha outra versão.")
    try:
        data = build(args["relatorio"], plan)
    except (KeyError, TypeError, ValueError):
        raise Refused("Confira os campos do relatório e os vínculos entre riscos, controles e testes em docs/documentos.md.")
    stage = Path(tempfile.mkdtemp(dir=case))
    try:
        (stage / "parecer.docx").write_bytes(data)
        script = stage / "roteiro.json"
        script.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json.loads(read(script)) != plan:
            raise Refused("Falha na verificação do JSON.")
        stage.rename(target)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return {"word": str((target / "parecer.docx").relative_to(root)),
            "json": str((target / "roteiro.json").relative_to(root)), "testes": len(plan["itens"])}


if __name__ == "__main__":
    os.umask(0o077)
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (25, 25))
        resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2,) * 2)
    try:
        response = dispatch(json.loads(sys.stdin.buffer.read(512 * 1024)))
    except Refused as exc:
        response = {"erro": str(exc)}
    except FileNotFoundError:
        response = {"erro": "Arquivo ausente. Confira o nome ou a versão em local/."}
    except Exception:
        response = {"erro": "Não foi possível processar a parte ou o arquivo. Verifique formato, limites, senha e dependências."}
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode())

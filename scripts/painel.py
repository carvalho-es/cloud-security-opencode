"""Resumo de postura em uma data de corte. Recebe somente um inventário local."""
import argparse
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path


def data(valor):
    if not isinstance(valor, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", valor):
        raise ValueError("esperada data AAAA-MM-DD")
    return date.fromisoformat(valor)


def taxa(n, total):
    return None if total == 0 else round(100 * n / total, 1)


def calcular(registros, corte):
    if not isinstance(registros, list):
        raise ValueError("esperada lista de avaliações")
    vistos = set()
    contagem = Counter()
    limites = {"prazo", "excecao_ate"}
    for i, linha in enumerate(registros, 1):
        erro = f"linha {i}"
        campos = {"ativo", "controle", "estado"}
        if not isinstance(linha, dict) or not campos <= linha.keys() <= campos | limites:
            raise ValueError(f"{erro} com campos ausentes ou inesperados")
        par = (linha["ativo"], linha["controle"])
        if any(not isinstance(v, str) or not v.strip() for v in par):
            raise ValueError(f"{erro} com identificador inválido")
        chave = tuple(v.strip().casefold() for v in par)
        if chave in vistos:
            raise ValueError(f"{erro} repete um par ativo/controle")
        vistos.add(chave)
        estado = linha["estado"]
        if estado not in ("atendido", "desvio", "desconhecido", "nao_aplicavel"):
            raise ValueError(f"{erro} com estado inválido")
        contagem[estado] += 1
        if estado != "desvio":
            if limites.intersection(linha):
                raise ValueError(f"{erro} com prazo ou exceção sem desvio")
            continue
        if "prazo" not in linha:
            contagem["sem_prazo"] += 1
        elif data(linha["prazo"]) < corte:
            contagem["vencidos"] += 1
        if "excecao_ate" in linha:
            expirada = data(linha["excecao_ate"]) < corte
            contagem["expiradas" if expirada else "vigentes"] += 1

    aplicaveis = len(vistos) - contagem["nao_aplicavel"]
    avaliados = contagem["atendido"] + contagem["desvio"]
    return {
        "corte_utc": corte.isoformat(),
        "aplicaveis": aplicaveis,
        "nao_aplicaveis": contagem["nao_aplicavel"],
        "avaliados": avaliados,
        "desconhecidos": contagem["desconhecido"],
        "atendidos": contagem["atendido"],
        "desvios": contagem["desvio"],
        "cobertura_pct": taxa(avaliados, aplicaveis),
        "atendimento_entre_avaliados_pct": taxa(contagem["atendido"], avaliados),
        "desvios_vencidos": contagem["vencidos"],
        "desvios_sem_prazo": contagem["sem_prazo"],
        "excecoes_vigentes": contagem["vigentes"],
        "excecoes_expiradas": contagem["expiradas"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", type=Path)
    parser.add_argument("--corte", required=True, type=data, metavar="AAAA-MM-DD")
    args = parser.parse_args()
    try:
        registros = json.loads(args.arquivo.read_text(encoding="utf-8"))
        print(json.dumps(calcular(registros, args.corte), indent=2))
    except (OSError, ValueError) as erro:
        parser.error(str(erro))


if __name__ == "__main__":
    main()

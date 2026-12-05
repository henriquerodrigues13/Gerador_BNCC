"""Relatório de uma execução: `resumo.json` e `relatorio.md` (RF14).

Lê só os arquivos da pasta (plano, tentativas e aceitas), então pode ser refeito a qualquer hora.
"""

import json
import statistics
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from gerador.armazenamento import ler_aceitas, ler_tentativas
from gerador.dados import Habilidade
from gerador.execucao import NOME_CONFIG, NOME_PLANO, carregar_plano

DIFICULDADE_POR_ID = {
    "facil": "Fácil", "moderado": "Moderado", "dificil": "Difícil",
    "easy": "Fácil", "medium": "Moderado", "hard": "Difícil",
}
ORDEM_DIFICULDADE = ["Fácil", "Moderado", "Difícil"]
LETRAS = "ABCDE"


@dataclass(frozen=True)
class ItemInfo:
    item_id: str
    codigo: str
    ano: int | None
    dificuldade: str | None


def _itens(pasta: Path, habilidades: list[Habilidade]) -> list[ItemInfo]:
    """Itens da execução. Com plano.json, usa o plano (inclui os pendentes).
    Sem ele (ex.: teste rápido), deduz os itens dos IDs já registrados."""
    por_codigo = {h.codigo: h for h in habilidades}
    if (pasta / NOME_PLANO).is_file():
        _, itens = carregar_plano(pasta, habilidades)
        return [ItemInfo(i.item_id, i.habilidade.codigo, i.habilidade.ano, i.dificuldade) for i in itens]

    ids: dict[str, None] = {}
    for registro in [*ler_tentativas(pasta), *ler_aceitas(pasta)]:
        ids.setdefault(registro["item_id"], None)
    itens = []
    for item_id in ids:
        partes = item_id.split("-")
        codigo = partes[0]
        dificuldade = DIFICULDADE_POR_ID.get(partes[1].lower()) if len(partes) > 1 else None
        h = por_codigo.get(codigo)
        itens.append(ItemInfo(item_id, codigo, h.ano if h else None, dificuldade))
    return itens


def _chave_grupo(par: tuple) -> tuple:
    (ano, codigo, dif), _ = par
    ordem_dif = ORDEM_DIFICULDADE.index(dif) if dif in ORDEM_DIFICULDADE else len(ORDEM_DIFICULDADE)
    return (ano or 0, codigo, ordem_dif)


def _taxa(parte: int, todo: int) -> float | None:
    return round(parte / todo, 3) if todo else None


def _estatisticas_de_tempo(tempos: list[float]) -> dict[str, float | None]:
    if not tempos:
        return {"media_s": None, "mediana_s": None, "maximo_s": None}
    return {
        "media_s": round(statistics.fmean(tempos), 2),
        "mediana_s": round(statistics.median(tempos), 2),
        "maximo_s": round(max(tempos), 2),
    }


def _conferencia(valores: list[bool | None]) -> dict[str, int]:
    return {
        "concordam": sum(v is True for v in valores),
        "divergem": sum(v is False for v in valores),
        "sem_dado": sum(v is None for v in valores),
    }


def calcular(pasta: Path, habilidades: list[Habilidade]) -> dict[str, Any]:
    itens = _itens(pasta, habilidades)
    tentativas = ler_tentativas(pasta)
    aceitas = ler_aceitas(pasta)
    max_tentativas = _max_tentativas(pasta)

    aceita_por_id = {a["item_id"]: a for a in aceitas}
    feitas = Counter(t["item_id"] for t in tentativas)
    esgotadas = pendentes = 0
    grupos: dict[tuple, dict[str, int]] = {}
    for item in itens:
        g = grupos.setdefault((item.ano, item.codigo, item.dificuldade), {"pedidos": 0, "aceitas": 0})
        g["pedidos"] += 1
        if item.item_id in aceita_por_id:
            g["aceitas"] += 1
        elif feitas[item.item_id] >= max_tentativas:
            esgotadas += 1
        else:
            pendentes += 1

    tempos = [t["tempo_resposta_s"] for t in tentativas]
    tokens_s = [t["tokens_por_s"] for t in tentativas if t["tokens_por_s"] is not None]
    rams = [t["ram_pico_mb"] for t in tentativas]

    # registros anteriores à T11 não têm letra_original: lá a questão não era embaralhada
    letras = Counter(a.get("letra_original", a["questao"]["resposta_correta"]) for a in aceitas)
    por_ano: dict[int, dict[str, int]] = {}
    for item in itens:
        if item.ano is None:
            continue
        p = por_ano.setdefault(item.ano, {"pedidos": 0, "aceitas": 0})
        p["pedidos"] += 1
        p["aceitas"] += int(item.item_id in aceita_por_id)

    por_grupo = [
        {"ano": ano, "habilidade": codigo, "dificuldade": dif, **g}
        for (ano, codigo, dif), g in sorted(grupos.items(), key=_chave_grupo)
    ]

    return {
        "execucao": pasta.name,
        "totais": {
            "pedidos": len(itens),
            "aceitas": len(aceitas),
            "esgotadas": esgotadas,
            "pendentes": pendentes,
            "taxa_aceitacao": _taxa(len(aceitas), len(itens)),
        },
        "aceitacao_por_tentativa": {
            "primeira": sum(a["tentativas"] == 1 for a in aceitas),
            "segunda": sum(a["tentativas"] == 2 for a in aceitas),
        },
        "json": {
            "tentativas": len(tentativas),
            "taxa_json_puro": _taxa(sum(t["json_puro"] for t in tentativas), len(tentativas)),
            "taxa_json_extraido": _taxa(sum(t["json_extraido"] for t in tentativas), len(tentativas)),
        },
        "tempo_resposta": _estatisticas_de_tempo(tempos),
        "tokens_por_s_medio": round(statistics.fmean(tokens_s), 2) if tokens_s else None,
        "ram_pico_mb": max(rams) if rams else None,
        "conferencias": {
            "dificuldade": _conferencia([a.get("dificuldade_conferida") for a in aceitas]),
            "gabarito": _conferencia([a.get("gabarito_conferido") for a in aceitas]),
            "repetidas": sum(bool(a.get("repetida")) for a in aceitas),
        },
        "letras_originais": {letra: letras.get(letra, 0) for letra in LETRAS},
        "por_ano": {str(ano): v | {"taxa": _taxa(v["aceitas"], v["pedidos"])} for ano, v in sorted(por_ano.items())},
        "por_grupo": [g | {"taxa": _taxa(g["aceitas"], g["pedidos"])} for g in por_grupo],
    }


def _max_tentativas(pasta: Path) -> int:
    caminho = pasta / NOME_CONFIG
    if caminho.is_file():
        cfg = yaml.safe_load(caminho.read_text(encoding="utf-8"))
        return cfg["geracao"]["max_tentativas"]
    return 2


def _pct(valor: float | None) -> str:
    return "—" if valor is None else f"{valor * 100:.1f}%".replace(".", ",")


def _num(valor: float | None, unidade: str = "") -> str:
    if valor is None:
        return "—"
    return f"{str(valor).replace('.', ',')}{unidade}"


def markdown(r: dict[str, Any]) -> str:
    t, a, j, tr = r["totais"], r["aceitacao_por_tentativa"], r["json"], r["tempo_resposta"]
    c = r["conferencias"]
    linhas = [
        f"# Relatório da execução `{r['execucao']}`",
        "",
        "## Resumo",
        "",
        "| Medida | Valor |",
        "|---|---|",
        f"| Itens pedidos | {t['pedidos']} |",
        f"| Aceitos | {t['aceitas']} ({_pct(t['taxa_aceitacao'])}) |",
        f"| Esgotados (2 falhas) | {t['esgotadas']} |",
        f"| Pendentes | {t['pendentes']} |",
        f"| Aceitos na 1ª tentativa | {a['primeira']} |",
        f"| Aceitos na 2ª tentativa | {a['segunda']} |",
        f"| JSON puro | {_pct(j['taxa_json_puro'])} das {j['tentativas']} tentativas |",
        f"| JSON extraído | {_pct(j['taxa_json_extraido'])} das {j['tentativas']} tentativas |",
        f"| Tempo de resposta, média | {_num(tr['media_s'], ' s')} |",
        f"| Tempo de resposta, mediana | {_num(tr['mediana_s'], ' s')} |",
        f"| Tempo de resposta, máximo | {_num(tr['maximo_s'], ' s')} |",
        f"| Tokens por segundo, média | {_num(r['tokens_por_s_medio'])} |",
        f"| Pico de RAM | {_num(r['ram_pico_mb'], ' MB')} |",
        "",
        "## Por ano",
        "",
        "| Ano | Pedidos | Aceitos | Taxa |",
        "|---|---|---|---|",
    ]
    for ano, v in r["por_ano"].items():
        linhas.append(f"| {ano}º | {v['pedidos']} | {v['aceitas']} | {_pct(v['taxa'])} |")
    linhas += [
        "",
        "## Por habilidade e dificuldade",
        "",
        "| Ano | Habilidade | Dificuldade | Pedidos | Aceitos |",
        "|---|---|---|---|---|",
    ]
    for g in r["por_grupo"]:
        linhas.append(f"| {g['ano']}º | {g['habilidade']} | {g['dificuldade'] or '—'} | "
                      f"{g['pedidos']} | {g['aceitas']} |")
    linhas += [
        "",
        "## Conferências (só informativas)",
        "",
        "| Conferência | Concordam | Divergem | Sem dado |",
        "|---|---|---|---|",
        f"| Dificuldade estimada | {c['dificuldade']['concordam']} | {c['dificuldade']['divergem']} | "
        f"{c['dificuldade']['sem_dado']} |",
        f"| Gabarito pelas contas | {c['gabarito']['concordam']} | {c['gabarito']['divergem']} | "
        f"{c['gabarito']['sem_dado']} |",
        "",
        f"Enunciados repetidos entre as aceitas: {c['repetidas']}.",
        "",
        "## Letras originais das aceitas",
        "",
        "| " + " | ".join(LETRAS) + " |",
        "|" + "---|" * len(LETRAS),
        "| " + " | ".join(str(v) for v in r["letras_originais"].values()) + " |",
        "",
    ]
    return "\n".join(linhas)


def gerar_relatorio(pasta: Path, habilidades: list[Habilidade]) -> dict[str, Any]:
    """Grava `resumo.json` e `relatorio.md` na pasta da execução."""
    r = calcular(pasta, habilidades)
    (pasta / "resumo.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    (pasta / "relatorio.md").write_text(markdown(r), encoding="utf-8")
    return r

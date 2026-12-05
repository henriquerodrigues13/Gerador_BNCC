"""Execução de um plano com retomada (RF03, RF09).

Uma pasta de execução guarda `plano.json` (os itens, na ordem) e `config_usada.yaml`.
Ao retomar, o plano é lido da pasta, não recalculado, e os itens já concluídos são pulados.
"""

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from gerador.armazenamento import ler_aceitas, ler_tentativas
from gerador.conferencias import Repeticoes
from gerador.dados import Habilidade
from gerador.modelo import Modelo
from gerador.pipeline import ConfigPipeline, executar_item
from gerador.planejador import Item

NOME_PLANO = "plano.json"
NOME_CONFIG = "config_usada.yaml"


@dataclass(frozen=True)
class Situacao:
    total: int
    aceitas: int
    esgotadas: int  # falharam nas duas tentativas
    pendentes: int  # ainda sem resultado (interrupção)

    @property
    def concluida(self) -> bool:
        return self.pendentes == 0


def salvar_plano(pasta: Path, itens: list[Item], meta: dict[str, Any], cfg: dict[str, Any]) -> None:
    dados = {
        **meta,
        "itens": [
            {"item_id": i.item_id, "codigo": i.habilidade.codigo, "dificuldade": i.dificuldade}
            for i in itens
        ],
    }
    (pasta / NOME_PLANO).write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    (pasta / NOME_CONFIG).write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
                                     encoding="utf-8")


def carregar_plano(pasta: Path, habilidades: list[Habilidade]) -> tuple[dict[str, Any], list[Item]]:
    dados = json.loads((pasta / NOME_PLANO).read_text(encoding="utf-8"))
    por_codigo = {h.codigo: h for h in habilidades}
    itens = [
        Item(item_id=d["item_id"], habilidade=por_codigo[d["codigo"]], dificuldade=d["dificuldade"])
        for d in dados["itens"]
    ]
    meta = {k: v for k, v in dados.items() if k != "itens"}
    return meta, itens


def situacao(pasta: Path, itens: list[Item], max_tentativas: int) -> Situacao:
    aceitos = {a["item_id"] for a in ler_aceitas(pasta)}
    feitas = Counter(t["item_id"] for t in ler_tentativas(pasta))
    aceitas = esgotadas = pendentes = 0
    for item in itens:
        if item.item_id in aceitos:
            aceitas += 1
        elif feitas[item.item_id] >= max_tentativas:
            esgotadas += 1
        else:
            pendentes += 1
    return Situacao(total=len(itens), aceitas=aceitas, esgotadas=esgotadas, pendentes=pendentes)


def executar_plano(
    pasta: Path,
    itens: list[Item],
    modelo: Modelo,
    config: ConfigPipeline,
    progresso=print,
) -> Situacao:
    """Roda os itens que ainda não têm resultado. Itens aceitos ou já esgotados são pulados.

    Uma interrupção (Ctrl+C) propaga. Tudo o que já foi gravado fica no disco e a
    execução pode ser retomada depois.
    """
    aceitos_arquivo = ler_aceitas(pasta)
    feitas = Counter(t["item_id"] for t in ler_tentativas(pasta))
    aceitos_ids = {a["item_id"] for a in aceitos_arquivo}
    repeticoes = Repeticoes([a["questao"]["enunciado"] for a in aceitos_arquivo])

    for ordem, item in enumerate(itens, 1):
        if item.item_id in aceitos_ids or feitas[item.item_id] >= config.max_tentativas:
            continue
        r = executar_item(item, modelo, pasta, config, ordem=ordem,
                          ja_feitas=feitas[item.item_id], repeticoes=repeticoes)
        situacao_item = "aceita" if r.aceita else "não aceita"
        progresso(f"[{ordem}/{len(itens)}] {item.item_id}: {situacao_item} "
                  f"({r.tentativas_feitas} tentativa(s))")

    return situacao(pasta, itens, config.max_tentativas)

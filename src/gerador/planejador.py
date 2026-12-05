"""Monta a lista de itens a gerar: teste rápido (RF16) e geração por filtros (RF03)."""

import random
from dataclasses import dataclass

from gerador.dados import Habilidade, filtrar
from gerador.prompt import DIFICULDADES

CODIGO_DIFICULDADE = {"Fácil": "EASY", "Moderado": "MEDIUM", "Difícil": "HARD"}
SLUG_DIFICULDADE = {"Fácil": "facil", "Moderado": "moderado", "Difícil": "dificil"}
DIFICULDADE_POR_SLUG = {slug: dif for dif, slug in SLUG_DIFICULDADE.items()}
ANO_TESTE_RAPIDO = 5


@dataclass(frozen=True)
class Item:
    item_id: str
    habilidade: Habilidade
    dificuldade: str  # Fácil, Moderado ou Difícil


def plano_teste_rapido(habilidades: list[Habilidade], semente: int) -> list[Item]:
    """Três itens do 5º ano, um por dificuldade, cada um em uma habilidade diferente."""
    candidatas = [h for h in filtrar(habilidades) if h.ano == ANO_TESTE_RAPIDO]
    if len(candidatas) < len(DIFICULDADES):
        raise ValueError("habilidades insuficientes para o teste rápido")
    sorteadas = random.Random(semente).sample(candidatas, len(DIFICULDADES))
    return [
        Item(
            item_id=f"{h.codigo}-{CODIGO_DIFICULDADE[dif]}-teste",
            habilidade=h,
            dificuldade=dif,
        )
        for h, dif in zip(sorteadas, DIFICULDADES)
    ]


def plano_gerar(
    habilidades: list[Habilidade],
    ano: int,
    dificuldades: list[str],
    quantidade: int = 1,
    codigo: str | None = None,
    incluir_revisar: bool = False,
) -> list[Item]:
    """Itens para `gerar` (RF03). `quantidade` vale para cada habilidade e dificuldade.

    Sem `codigo`, usa todas as habilidades do ano (só `direta`, salvo `incluir_revisar`).
    A ordem é fixa, para que a retomada use os mesmos IDs e as mesmas sementes.
    """
    if quantidade < 1:
        raise ValueError("a quantidade deve ser pelo menos 1")
    if codigo is None:
        candidatas = [h for h in filtrar(habilidades, incluir_revisar) if h.ano == ano]
    else:
        encontradas = [h for h in habilidades if h.codigo == codigo]
        if not encontradas:
            raise ValueError(f"habilidade desconhecida: {codigo}")
        h = encontradas[0]
        if h.ano != ano:
            raise ValueError(f"{codigo} é do {h.ano}º ano, não do {ano}º")
        if h.geracao_texto == "revisar" and not incluir_revisar:
            raise ValueError(f"{codigo} está marcada como 'revisar'; use --incluir-revisar")
        candidatas = [h]
    if not candidatas:
        raise ValueError(f"nenhuma habilidade disponível para o {ano}º ano")

    itens: list[Item] = []
    for h in candidatas:
        for dif in dificuldades:
            for _ in range(quantidade):
                n = len(itens) + 1
                itens.append(Item(
                    item_id=f"{h.codigo}-{SLUG_DIFICULDADE[dif]}-{n:04d}",
                    habilidade=h,
                    dificuldade=dif,
                ))
    return itens

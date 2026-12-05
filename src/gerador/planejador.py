"""Monta a lista de itens a gerar. Por enquanto, só o plano do teste rápido (RF16)."""

import random
from dataclasses import dataclass

from gerador.dados import Habilidade, filtrar
from gerador.prompt import DIFICULDADES

CODIGO_DIFICULDADE = {"Fácil": "EASY", "Moderado": "MEDIUM", "Difícil": "HARD"}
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

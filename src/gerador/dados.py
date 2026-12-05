"""Carrega e valida as habilidades da BNCC (RF01) e filtra as que entram na geração (RF02)."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TOTAL_ESPERADO = 71
CAMINHO_PADRAO = Path(__file__).resolve().parents[2] / "dados" / "habilidades.json"


class Habilidade(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    codigo: str = Field(min_length=1)
    ano: Literal[2, 5, 9]
    componente: str = Field(min_length=1)
    unidade_tematica: str = Field(min_length=1)
    objetos_conhecimento: list[str]
    texto: str = Field(min_length=1)
    vigencia_status: str = Field(min_length=1)
    geracao_texto: Literal["direta", "revisar"]


def carregar(caminho: Path = CAMINHO_PADRAO) -> list[Habilidade]:
    """Lê o JSON e valida cada habilidade. Falha se o total ou os códigos estiverem errados."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    habilidades = [Habilidade.model_validate(d) for d in dados]
    if len(habilidades) != TOTAL_ESPERADO:
        raise ValueError(f"esperadas {TOTAL_ESPERADO} habilidades, encontradas {len(habilidades)}")
    codigos = [h.codigo for h in habilidades]
    repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
    if repetidos:
        raise ValueError(f"códigos repetidos: {', '.join(repetidos)}")
    return habilidades


def filtrar(habilidades: list[Habilidade], incluir_revisar: bool = False) -> list[Habilidade]:
    """Por padrão, mantém só as `direta` (RF02). Com incluir_revisar, mantém todas."""
    if incluir_revisar:
        return list(habilidades)
    return [h for h in habilidades if h.geracao_texto == "direta"]

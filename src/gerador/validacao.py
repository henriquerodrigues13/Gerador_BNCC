"""Interpreta a resposta do modelo: extrai o JSON e aplica o schema (RF04, RF05)."""

import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from gerador.schemas import Questao, Resposta


@dataclass(frozen=True)
class ResultadoJson:
    dados: dict[str, Any] | None
    puro: bool      # a resposta inteira é JSON
    extraido: bool  # o JSON foi recuperado de dentro de um texto maior


@dataclass(frozen=True)
class ResultadoValidacao:
    questao: Questao | None
    json_puro: bool
    json_extraido: bool
    erro: str | None  # None quando a questão é aceita no formato


def extrair_json(texto: str) -> ResultadoJson:
    """Procura um objeto JSON com a chave `questoes`, inteiro ou dentro do texto."""
    try:
        return ResultadoJson(json.loads(texto.strip()), puro=True, extraido=False)
    except json.JSONDecodeError:
        pass
    leitor = json.JSONDecoder()
    for m in _inicios_de_objeto(texto):
        try:
            dados, _ = leitor.raw_decode(texto[m:])
        except json.JSONDecodeError:
            continue
        if isinstance(dados, dict) and "questoes" in dados:
            return ResultadoJson(dados, puro=False, extraido=True)
    return ResultadoJson(None, puro=False, extraido=False)


def _inicios_de_objeto(texto: str):
    return [i for i, c in enumerate(texto) if c == "{"]


def validar_resposta(texto: str) -> ResultadoValidacao:
    """Aplica extração e schema. Uma resposta só é aceita com exatamente 1 questão válida."""
    extraido = extrair_json(texto)
    base = {"json_puro": extraido.puro, "json_extraido": extraido.extraido}
    if extraido.dados is None:
        return ResultadoValidacao(questao=None, erro="JSON inválido", **base)
    try:
        questao = Resposta.model_validate(extraido.dados).questoes[0]
    except ValidationError as e:
        primeiro = e.errors()[0]
        loc = ".".join(str(p) for p in primeiro["loc"])
        return ResultadoValidacao(questao=None, erro=f"schema: {loc} {primeiro['msg']}", **base)
    return ResultadoValidacao(questao=questao, erro=None, **base)

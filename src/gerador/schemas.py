"""Schema estrito da resposta do modelo (RF04)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Alternativas(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    A: str = Field(min_length=1)
    B: str = Field(min_length=1)
    C: str = Field(min_length=1)
    D: str = Field(min_length=1)
    E: str = Field(min_length=1)


class Questao(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enunciado: str = Field(min_length=10)
    alternativas: Alternativas
    resolucao_passo_a_passo: str = Field(min_length=10)
    resposta_correta: Literal["A", "B", "C", "D", "E"]
    difficulty: Literal["EASY", "MEDIUM", "HARD"]

    @field_validator("alternativas")
    @classmethod
    def alternativas_distintas(cls, v: Alternativas) -> Alternativas:
        if len(set(v.model_dump().values())) != 5:
            raise ValueError("alternativas repetidas")
        return v


class Resposta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questoes: list[Questao] = Field(min_length=1, max_length=1)

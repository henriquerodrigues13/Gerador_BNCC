"""Conferências sobre questões aceitas (RF10 a RF13).

Nenhuma delas reprova a questão: o resultado é registrado para a revisão feita fora do código.
"""

import hashlib
import random
import re
import unicodedata
from dataclasses import dataclass

from gerador.schemas import Alternativas, Questao

LETRAS = "ABCDE"
NUM = r"\d+(?:\.\d{3})*(?:,\d+)?"
DIFICULDADE_POR_OPERACOES = {1: "Fácil", 2: "Moderado"}


def numero(texto: str) -> float:
    """Converte número no formato brasileiro (1.234,5) para float."""
    return float(texto.replace(".", "").replace(",", "."))


def conferir_dificuldade(questao: Questao, pedida: str) -> bool | None:
    """RF10: a quantidade de operações da resolução corresponde à dificuldade pedida?

    1 operação = Fácil, 2 = Moderado, 3 ou mais = Difícil. Sem operações, None.
    """
    operacoes = len(re.findall(r"(?<=\d)\s*[-+x÷]\s*(?=\d)", questao.resolucao_passo_a_passo))
    if operacoes == 0:
        return None
    estimada = DIFICULDADE_POR_OPERACOES.get(operacoes, "Difícil")
    return estimada == pedida


def conferir_gabarito(questao: Questao) -> bool | None:
    """RF11: as contas simples batem e o resultado final é a alternativa marcada?

    Confere só operações do tipo `a op b = c`. Expressões maiores ficam para a revisão.
    Devolve None quando não há como conferir.
    """
    texto = questao.resolucao_passo_a_passo
    certas: list[bool] = []
    padrao = rf"(?<![\d.,])(?<![-+x÷] )({NUM}) ([-+x÷]) ({NUM}) = ({NUM})"
    for a, op, b, c in re.findall(padrao, texto):
        a, b, c = numero(a), numero(b), numero(c)
        if op == "÷" and b == 0:
            certas.append(False)
            continue
        r = a + b if op == "+" else a - b if op == "-" else a * b if op == "x" else a / b
        certas.append(abs(r - c) < 0.01)

    finais = re.findall(rf"= (?:R\$ ?)?({NUM})", texto)
    marcada = re.findall(NUM, getattr(questao.alternativas, questao.resposta_correta))
    if not finais or len(marcada) != 1:
        return False if False in certas else None
    return all(certas) and abs(numero(finais[-1]) - numero(marcada[0])) < 0.01


def assinatura(enunciado: str) -> str:
    """Impressão digital do enunciado, sem acento, caixa ou espaços extras."""
    s = unicodedata.normalize("NFKD", enunciado.lower()).encode("ascii", "ignore").decode()
    return hashlib.sha256(" ".join(s.split()).encode("utf-8")).hexdigest()


class Repeticoes:
    """RF12: lembra os enunciados já aceitos e aponta os repetidos."""

    def __init__(self, enunciados_anteriores: list[str] | None = None):
        self._vistas = {assinatura(e) for e in enunciados_anteriores or []}

    def registrar(self, enunciado: str) -> bool:
        """Devolve True se o enunciado já tinha aparecido. Sempre registra o enunciado."""
        marca = assinatura(enunciado)
        repetida = marca in self._vistas
        self._vistas.add(marca)
        return repetida


@dataclass(frozen=True)
class Embaralhamento:
    questao: Questao
    letra_original: str


def embaralhar(questao: Questao, semente: int) -> Embaralhamento:
    """RF13: reordena as alternativas. O texto da resposta correta continua correto,
    e a letra original fica guardada."""
    textos = questao.alternativas.model_dump()
    ordem = random.Random(semente).sample(LETRAS, len(LETRAS))
    novas = Alternativas(**{nova: textos[antiga] for nova, antiga in zip(LETRAS, ordem)})
    nova_correta = LETRAS[ordem.index(questao.resposta_correta)]
    embaralhada = questao.model_copy(update={"alternativas": novas, "resposta_correta": nova_correta})
    return Embaralhamento(questao=embaralhada, letra_original=questao.resposta_correta)


@dataclass(frozen=True)
class Conferencias:
    dificuldade_conferida: bool | None
    gabarito_conferido: bool | None
    repetida: bool


def conferir_questao(questao: Questao, dificuldade_pedida: str, repeticoes: Repeticoes) -> Conferencias:
    return Conferencias(
        dificuldade_conferida=conferir_dificuldade(questao, dificuldade_pedida),
        gabarito_conferido=conferir_gabarito(questao),
        repetida=repeticoes.registrar(questao.enunciado),
    )

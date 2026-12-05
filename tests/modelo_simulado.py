"""Modelo falso para os testes: devolve respostas prontas, na ordem em que foram dadas."""

from gerador.modelo import Geracao, ParamsGeracao


class ModeloSimulado:
    def __init__(self, respostas: list[str]):
        self._respostas = list(respostas)
        self.chamadas: list[tuple[list[dict[str, str]], ParamsGeracao]] = []

    def gerar(self, mensagens: list[dict[str, str]], params: ParamsGeracao) -> Geracao:
        self.chamadas.append((mensagens, params))
        if not self._respostas:
            raise RuntimeError("modelo simulado sem respostas restantes")
        texto = self._respostas.pop(0)
        return Geracao(texto=texto, tokens_saida=len(texto.split()))

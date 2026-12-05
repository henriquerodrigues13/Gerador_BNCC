"""Teste rápido (RF16): 3 questões do 5º ano, uma por dificuldade, em uma pasta nova."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from gerador.armazenamento import criar_execucao
from gerador.conferencias import Repeticoes
from gerador.configuracao import config_pipeline
from gerador.dados import Habilidade
from gerador.modelo import Modelo
from gerador.pipeline import executar_item
from gerador.planejador import plano_teste_rapido
from gerador.relatorio import gerar_relatorio


@dataclass(frozen=True)
class ResultadoTeste:
    aceitas: int
    total: int
    pasta: Path

    @property
    def aprovado(self) -> bool:
        return self.aceitas == self.total

    @property
    def veredito(self) -> str:
        return "APROVADO" if self.aprovado else "REPROVADO"


def rodar_teste_rapido(
    cfg: dict,
    modelo: Modelo,
    habilidades: list[Habilidade],
    pasta_saidas: Path,
    tempo_carga_s: float = 0.0,
    agora: datetime | None = None,
    progresso: Callable[[str], None] = print,
) -> ResultadoTeste:
    plano = plano_teste_rapido(habilidades, semente=cfg["geracao"]["semente"])
    pasta = criar_execucao(pasta_saidas, "teste-rapido", agora=agora)
    config = config_pipeline(cfg, tempo_carga_s=tempo_carga_s)
    repeticoes = Repeticoes()

    aceitas = 0
    for ordem, item in enumerate(plano, 1):
        resultado = executar_item(item, modelo, pasta, config, ordem=ordem, repeticoes=repeticoes)
        aceitas += resultado.aceita
        situacao = "aceita" if resultado.aceita else "não aceita"
        progresso(f"[{ordem}/{len(plano)}] {item.item_id}: {situacao} "
                  f"({resultado.tentativas_feitas} tentativa(s))")

    gerar_relatorio(pasta, habilidades)
    return ResultadoTeste(aceitas=aceitas, total=len(plano), pasta=pasta)

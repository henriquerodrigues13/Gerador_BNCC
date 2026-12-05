"""Lê o config.yaml e monta a configuração do pipeline (RNF02: troca de modelo pela configuração)."""

from pathlib import Path
from typing import Any

import yaml

from gerador.modelo import RAIZ, ParamsGeracao
from gerador.pipeline import ConfigPipeline
from gerador.prompt import carregar_system

CONFIG_PADRAO = RAIZ / "config.yaml"


def carregar(caminho: Path = CONFIG_PADRAO) -> dict[str, Any]:
    return yaml.safe_load(caminho.read_text(encoding="utf-8"))


def config_pipeline(cfg: dict[str, Any], tempo_carga_s: float = 0.0) -> ConfigPipeline:
    g = cfg["geracao"]
    m = cfg["modelo"]
    arquivo_system = RAIZ / cfg["prompt"]["system"]
    return ConfigPipeline(
        system=carregar_system(arquivo_system),
        versao_prompt=arquivo_system.stem,
        nome_modelo=Path(m["caminho"]).name,
        threads=m.get("n_threads", 6),
        params=ParamsGeracao(
            temperatura=g["temperatura"],
            top_p=g["top_p"],
            repeat_penalty=g["repeat_penalty"],
            max_tokens=g["max_tokens"],
            semente=g["semente"],
        ),
        max_tentativas=g["max_tentativas"],
        tempo_limite_s=g["tempo_limite_s"],
        tempo_carga_s=tempo_carga_s,
    )

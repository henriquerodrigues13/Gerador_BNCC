"""Linha de comando: `python -m gerador <comando>`."""

import argparse
import sys
from pathlib import Path

from gerador import configuracao
from gerador.dados import carregar as carregar_habilidades
from gerador.metricas import medir
from gerador.modelo import RAIZ, criar_modelo
from gerador.teste_rapido import rodar_teste_rapido


def montar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="gerador", description="Gerador de questões BNCC")
    sub = p.add_subparsers(dest="comando", required=True)
    t = sub.add_parser("teste-rapido", help="3 questões do 5º ano; informa APROVADO ou REPROVADO")
    t.add_argument("--config", type=Path, default=configuracao.CONFIG_PADRAO,
                   help="arquivo de configuração (padrão: config.yaml)")
    return p


def teste_rapido(caminho_config: Path) -> int:
    cfg = configuracao.carregar(caminho_config)
    try:
        carga = medir(lambda: criar_modelo(cfg["modelo"]))
    except FileNotFoundError as e:
        print(f"Erro: {e}")
        return 2
    print(f"Modelo carregado em {carga.tempo_s} s (RAM {carga.ram_pico_mb} MB)")

    resultado = rodar_teste_rapido(
        cfg,
        carga.valor,
        carregar_habilidades(),
        RAIZ / cfg["saida"]["pasta"],
        tempo_carga_s=carga.tempo_s,
    )
    print(f"{resultado.aceitas}/{resultado.total} questões aceitas. Pasta: {resultado.pasta}")
    print(resultado.veredito)
    return 0 if resultado.aprovado else 1


def main(argv: list[str] | None = None) -> int:
    args = montar_parser().parse_args(argv)
    if args.comando == "teste-rapido":
        return teste_rapido(args.config)
    return 2


if __name__ == "__main__":
    sys.exit(main())

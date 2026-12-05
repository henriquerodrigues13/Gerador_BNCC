"""Linha de comando: `python -m gerador <comando>`."""

import argparse
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from gerador import configuracao
from gerador.armazenamento import criar_execucao
from gerador.configuracao import config_pipeline
from gerador.dados import Habilidade
from gerador.dados import carregar as carregar_habilidades
from gerador.execucao import carregar_plano, executar_plano, salvar_plano, situacao
from gerador.metricas import medir
from gerador.modelo import RAIZ, criar_modelo
from gerador.planejador import DIFICULDADE_POR_SLUG, Item, plano_amostra, plano_gerar
from gerador.relatorio import gerar_relatorio
from gerador.revisao import exportar_revisao
from gerador.teste_rapido import rodar_teste_rapido


def montar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="gerador", description="Gerador de questões BNCC")
    sub = p.add_subparsers(dest="comando", required=True)

    t = sub.add_parser("teste-rapido", help="3 questões do 5º ano; informa APROVADO ou REPROVADO")
    t.add_argument("--config", type=Path, default=configuracao.CONFIG_PADRAO,
                   help="arquivo de configuração (padrão: config.yaml)")

    g = sub.add_parser("gerar", help="gera questões por ano, habilidade e dificuldade")
    g.add_argument("--ano", type=int, choices=[2, 5, 9], required=True)
    g.add_argument("--habilidade", help="código BNCC, ex.: EF05MA08 (padrão: todas do ano)")
    g.add_argument("--dificuldade", choices=[*DIFICULDADE_POR_SLUG, "todas"], default="todas")
    g.add_argument("--quantidade", type=int, default=1,
                   help="por combinação de habilidade e dificuldade")
    g.add_argument("--incluir-revisar", action="store_true",
                   help="inclui as habilidades marcadas como 'revisar'")
    g.add_argument("--config", type=Path, default=configuracao.CONFIG_PADRAO)

    a = sub.add_parser("amostra", help="amostra de 150 questões: 10 por ano e unidade, 50 por dificuldade")
    a.add_argument("--config", type=Path, default=configuracao.CONFIG_PADRAO)

    r = sub.add_parser("retomar", help="continua uma execução interrompida")
    r.add_argument("--execucao", required=True,
                   help="nome da pasta em saidas/ (ex.: gerar-20261205-101500)")

    rel = sub.add_parser("relatorio", help="gera resumo.json e relatorio.md de uma execução")
    rel.add_argument("--execucao", required=True, help="nome da pasta em saidas/")

    rev = sub.add_parser("exportar-revisao", help="gera blocos de 25 questões em texto para revisão")
    rev.add_argument("--execucao", required=True, help="nome da pasta em saidas/")
    return p


def _pasta_execucao(nome: str) -> Path:
    caminho = Path(nome)
    if caminho.is_absolute():
        return caminho
    return RAIZ / configuracao.carregar()["saida"]["pasta"] / caminho


def _carregar_modelo(cfg: dict):
    carga = medir(lambda: criar_modelo(cfg["modelo"]))
    print(f"Modelo carregado em {carga.tempo_s} s (RAM {carga.ram_pico_mb} MB)")
    return carga


def _imprimir_situacao(pasta: Path, sit) -> None:
    print(f"{sit.aceitas}/{sit.total} questões aceitas, {sit.esgotadas} esgotadas, "
          f"{sit.pendentes} pendentes. Pasta: {pasta}")
    if not sit.concluida:
        print(f"Para continuar: python -m gerador retomar --execucao {pasta.name}")


def _finalizar(pasta: Path, habilidades: list[Habilidade], sit) -> None:
    gerar_relatorio(pasta, habilidades)
    _imprimir_situacao(pasta, sit)
    print(f"Relatório: {pasta / 'relatorio.md'}")


def _executar_nova(cfg: dict, itens: list[Item], meta: dict, prefixo: str,
                   habilidades: list[Habilidade], carga) -> int:
    """Cria a pasta, grava o plano e executa. Interrupção grava o relatório parcial e sai com 130."""
    pasta = criar_execucao(RAIZ / cfg["saida"]["pasta"], prefixo)
    salvar_plano(pasta, itens, {
        "comando": prefixo,
        "criado_em": datetime.now().isoformat(timespec="seconds"),
        **meta,
    }, cfg)
    print(f"{len(itens)} itens planejados.")

    config = config_pipeline(cfg, tempo_carga_s=carga.tempo_s)
    try:
        sit = executar_plano(pasta, itens, carga.valor, config)
    except KeyboardInterrupt:
        print("\nInterrompido.")
        _finalizar(pasta, habilidades, situacao(pasta, itens, config.max_tentativas))
        return 130
    _finalizar(pasta, habilidades, sit)
    return 0


def teste_rapido(caminho_config: Path) -> int:
    cfg = configuracao.carregar(caminho_config)
    try:
        carga = _carregar_modelo(cfg)
    except FileNotFoundError as e:
        print(f"Erro: {e}")
        return 2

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


def gerar(a: argparse.Namespace) -> int:
    cfg = configuracao.carregar(a.config)
    habilidades = carregar_habilidades()
    if a.dificuldade == "todas":
        dificuldades = list(DIFICULDADE_POR_SLUG.values())
    else:
        dificuldades = [DIFICULDADE_POR_SLUG[a.dificuldade]]
    try:
        itens = plano_gerar(habilidades, a.ano, dificuldades, a.quantidade,
                            a.habilidade, a.incluir_revisar)
    except ValueError as e:
        print(f"Erro: {e}")
        return 2
    try:
        carga = _carregar_modelo(cfg)
    except FileNotFoundError as e:
        print(f"Erro: {e}")
        return 2
    meta = {
        "semente": cfg["geracao"]["semente"],
        "ano": a.ano,
        "habilidade": a.habilidade,
        "dificuldades": dificuldades,
        "quantidade": a.quantidade,
        "incluir_revisar": a.incluir_revisar,
    }
    return _executar_nova(cfg, itens, meta, "gerar", habilidades, carga)


def amostra(a: argparse.Namespace) -> int:
    cfg = configuracao.carregar(a.config)
    habilidades = carregar_habilidades()
    semente = cfg["geracao"]["semente"]
    itens = plano_amostra(habilidades, semente)
    try:
        carga = _carregar_modelo(cfg)
    except FileNotFoundError as e:
        print(f"Erro: {e}")
        return 2
    meta = {"semente": semente, "por_grupo": 10, "dificuldades_por_nivel": 50}
    return _executar_nova(cfg, itens, meta, "amostra", habilidades, carga)


def retomar(a: argparse.Namespace) -> int:
    pasta = _pasta_execucao(a.execucao)
    if not (pasta / "plano.json").is_file():
        print(f"Erro: execução não encontrada: {pasta}")
        return 2

    habilidades = carregar_habilidades()
    cfg = configuracao.carregar(pasta / "config_usada.yaml")
    meta, itens = carregar_plano(pasta, habilidades)
    try:
        carga = _carregar_modelo(cfg)
    except FileNotFoundError as e:
        print(f"Erro: {e}")
        return 2

    config = config_pipeline(cfg, tempo_carga_s=carga.tempo_s)
    # a semente da execução original vale para os itens que faltam
    config = replace(config, params=replace(config.params, semente=meta["semente"]))
    try:
        sit = executar_plano(pasta, itens, carga.valor, config)
    except KeyboardInterrupt:
        print("\nInterrompido.")
        _finalizar(pasta, habilidades, situacao(pasta, itens, config.max_tentativas))
        return 130
    _finalizar(pasta, habilidades, sit)
    return 0


def relatorio(a: argparse.Namespace) -> int:
    pasta = _pasta_execucao(a.execucao)
    if not pasta.is_dir():
        print(f"Erro: execução não encontrada: {pasta}")
        return 2
    r = gerar_relatorio(pasta, carregar_habilidades())
    t = r["totais"]
    print(f"{t['aceitas']}/{t['pedidos']} questões aceitas, {t['esgotadas']} esgotadas, "
          f"{t['pendentes']} pendentes.")
    print(f"Gravados: {pasta / 'resumo.json'} e {pasta / 'relatorio.md'}")
    return 0


def exportar_revisao_cmd(a: argparse.Namespace) -> int:
    pasta = _pasta_execucao(a.execucao)
    if not pasta.is_dir():
        print(f"Erro: execução não encontrada: {pasta}")
        return 2
    arquivos = exportar_revisao(pasta)
    if not arquivos:
        print("Nenhuma questão aceita nesta execução; nada foi exportado.")
        return 0
    for arquivo in arquivos:
        print(arquivo)
    print(f"{len(arquivos)} bloco(s) para colar no chat de revisão.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = montar_parser().parse_args(argv)
    if args.comando == "teste-rapido":
        return teste_rapido(args.config)
    if args.comando == "gerar":
        return gerar(args)
    if args.comando == "amostra":
        return amostra(args)
    if args.comando == "retomar":
        return retomar(args)
    if args.comando == "relatorio":
        return relatorio(args)
    if args.comando == "exportar-revisao":
        return exportar_revisao_cmd(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())

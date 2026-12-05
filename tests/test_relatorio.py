import json
import shutil

import pytest

from gerador import configuracao
from gerador.armazenamento import criar_execucao
from gerador.dados import carregar
from gerador.execucao import executar_plano, salvar_plano
from gerador.modelo import Geracao
from gerador.planejador import plano_gerar
from gerador.relatorio import calcular, gerar_relatorio
from modelo_simulado import ModeloSimulado

QUESTAO = {
    "questoes": [{
        "enunciado": "Ana organizou 24 livros igualmente em 4 prateleiras. Quantos livros ficaram em cada uma?",
        "alternativas": {"A": "4", "B": "6", "C": "8", "D": "20", "E": "28"},
        "resolucao_passo_a_passo": "Dividimos o total pelo número de prateleiras: 24 ÷ 4 = 6.",
        "resposta_correta": "B",
        "difficulty": "EASY",
    }]
}
VALIDA = json.dumps(QUESTAO, ensure_ascii=False)
INVALIDA = "não é json"
DIFS = ["Fácil", "Moderado", "Difícil"]


class ModeloInterrompido:
    def gerar(self, mensagens, params):
        raise KeyboardInterrupt


@pytest.fixture(scope="module")
def habilidades():
    return carregar()


@pytest.fixture
def cfg():
    return configuracao.carregar()


@pytest.fixture
def itens(habilidades):
    return plano_gerar(habilidades, 5, DIFS, quantidade=1, codigo="EF05MA08")


@pytest.fixture
def execucao(tmp_path, itens, cfg, habilidades):
    """Item 1 aceito na 1ª; item 2 aceito na 2ª; item 3 esgotado."""
    pasta = criar_execucao(tmp_path, "gerar")
    salvar_plano(pasta, itens, {"comando": "gerar", "semente": 42}, cfg)
    respostas = [VALIDA, INVALIDA, VALIDA, INVALIDA, INVALIDA]
    executar_plano(pasta, itens, ModeloSimulado(respostas), configuracao.config_pipeline(cfg),
                   progresso=lambda _: None)
    return pasta


def test_totais_e_aceitacao_por_tentativa(execucao, habilidades):
    r = calcular(execucao, habilidades)
    assert r["totais"] == {"pedidos": 3, "aceitas": 2, "esgotadas": 1, "pendentes": 0,
                           "taxa_aceitacao": 0.667}
    assert r["aceitacao_por_tentativa"] == {"primeira": 1, "segunda": 1}


def test_json_puro_e_extraido(execucao, habilidades):
    # 5 tentativas: item 1 (VALIDA), item 2 (INVALIDA, VALIDA), item 3 (INVALIDA x2)
    # JSON puro só nas duas VALIDA -> 2 de 5
    r = calcular(execucao, habilidades)
    assert r["json"]["tentativas"] == 5
    assert r["json"]["taxa_json_puro"] == 0.4
    assert r["json"]["taxa_json_extraido"] == 0.0


def test_tempos_ram_e_tokens(execucao, habilidades):
    r = calcular(execucao, habilidades)
    tr = r["tempo_resposta"]
    assert tr["maximo_s"] >= tr["mediana_s"] >= 0
    assert tr["media_s"] is not None
    assert r["ram_pico_mb"] > 0


def test_conferencias_e_letras(execucao, habilidades):
    r = calcular(execucao, habilidades)
    # item 1 é Fácil (1 operação, confere); item 2 é Moderado (1 operação: diverge)
    assert r["conferencias"]["dificuldade"] == {"concordam": 1, "divergem": 1, "sem_dado": 0}
    assert r["conferencias"]["gabarito"] == {"concordam": 2, "divergem": 0, "sem_dado": 0}
    assert r["conferencias"]["repetidas"] == 1
    assert sum(r["letras_originais"].values()) == 2
    assert r["letras_originais"]["B"] == 2


def test_por_ano_e_por_grupo(execucao, habilidades):
    r = calcular(execucao, habilidades)
    assert r["por_ano"]["5"] == {"pedidos": 3, "aceitas": 2, "taxa": 0.667}
    grupos = r["por_grupo"]
    assert [g["dificuldade"] for g in grupos] == DIFS
    assert [g["aceitas"] for g in grupos] == [1, 1, 0]


def test_gera_resumo_json_e_relatorio_md(execucao, habilidades):
    gerar_relatorio(execucao, habilidades)
    resumo = json.loads((execucao / "resumo.json").read_text(encoding="utf-8"))
    assert resumo["totais"]["pedidos"] == 3
    md = (execucao / "relatorio.md").read_text(encoding="utf-8")
    for titulo in ["## Resumo", "## Por ano", "## Por habilidade e dificuldade",
                   "## Conferências", "## Letras originais"]:
        assert titulo in md
    assert "66,7%" in md


def test_execucao_interrompida_conta_pendentes(tmp_path, itens, cfg, habilidades):
    pasta = criar_execucao(tmp_path, "gerar")
    salvar_plano(pasta, itens, {"comando": "gerar", "semente": 42}, cfg)
    with pytest.raises(KeyboardInterrupt):
        executar_plano(pasta, itens, ModeloInterrompido(), configuracao.config_pipeline(cfg),
                       progresso=lambda _: None)
    r = calcular(pasta, habilidades)
    assert (r["totais"]["pendentes"], r["totais"]["aceitas"]) == (3, 0)
    assert r["totais"]["taxa_aceitacao"] == 0.0


def test_pasta_sem_plano_deduz_itens_dos_registros(execucao, habilidades):
    # pastas do teste rápido não têm plano.json: os itens vêm dos IDs gravados
    sem_plano = execucao.parent / "sem-plano"
    shutil.copytree(execucao, sem_plano)
    (sem_plano / "plano.json").unlink()
    (sem_plano / "config_usada.yaml").unlink()
    r = calcular(sem_plano, habilidades)
    assert r["totais"]["pedidos"] == 3
    assert r["totais"]["esgotadas"] == 1
    assert [g["dificuldade"] for g in r["por_grupo"]] == DIFS


def test_relatorio_sem_nenhuma_tentativa_nao_quebra(tmp_path, habilidades):
    vazia = criar_execucao(tmp_path, "vazia")
    r = gerar_relatorio(vazia, habilidades)
    assert r["totais"]["pedidos"] == 0
    assert r["tempo_resposta"]["media_s"] is None
    assert "—" in (vazia / "relatorio.md").read_text(encoding="utf-8")

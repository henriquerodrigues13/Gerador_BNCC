import json

import pytest

from gerador import configuracao
from gerador.armazenamento import ler_aceitas, ler_tentativas
from gerador.dados import carregar
from gerador.execucao import carregar_plano, executar_plano, salvar_plano, situacao
from gerador.modelo import Geracao
from gerador.pipeline import semente_da_tentativa
from gerador.planejador import plano_gerar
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
    """Responde algumas vezes e depois simula Ctrl+C, como se a máquina fosse desligada."""

    def __init__(self, respostas):
        self._respostas = list(respostas)
        self.chamadas = 0

    def gerar(self, mensagens, params):
        self.chamadas += 1
        if not self._respostas:
            raise KeyboardInterrupt
        texto = self._respostas.pop(0)
        return Geracao(texto=texto, tokens_saida=len(texto.split()))


@pytest.fixture(scope="module")
def habilidades():
    return carregar()


@pytest.fixture
def cfg():
    return configuracao.carregar()


@pytest.fixture
def itens(habilidades):
    # 3 itens da mesma habilidade, uma por dificuldade
    return plano_gerar(habilidades, 5, DIFS, quantidade=1, codigo="EF05MA08")


@pytest.fixture
def pasta(tmp_path, itens, cfg):
    pasta = tmp_path / "gerar-teste"
    pasta.mkdir()
    salvar_plano(pasta, itens, {"semente": cfg["geracao"]["semente"], "comando": "gerar"}, cfg)
    return pasta


def config_pipeline_de(cfg):
    return configuracao.config_pipeline(cfg)


def test_plano_salvo_volta_igual(pasta, itens, habilidades):
    meta, lidos = carregar_plano(pasta, habilidades)
    assert meta["semente"] == 42
    assert [i.item_id for i in lidos] == [i.item_id for i in itens]
    assert [i.dificuldade for i in lidos] == DIFS
    assert all(i.habilidade.codigo == "EF05MA08" for i in lidos)


def test_config_da_execucao_fica_salva(pasta):
    assert (pasta / "config_usada.yaml").is_file()


def test_execucao_completa_sem_interrupcao(pasta, itens, cfg):
    sim = ModeloSimulado([VALIDA] * 3)
    sit = executar_plano(pasta, itens, sim, config_pipeline_de(cfg), progresso=lambda _: None)
    assert (sit.aceitas, sit.total, sit.concluida) == (3, 3, True)


def test_interrupcao_e_retomada_sem_repetir_concluidos(pasta, itens, cfg):
    # item 1 aceito; item 2 falha na 1ª tentativa e o modelo cai antes da 2ª
    primeira = ModeloInterrompido([VALIDA, INVALIDA])
    with pytest.raises(KeyboardInterrupt):
        executar_plano(pasta, itens, primeira, config_pipeline_de(cfg), progresso=lambda _: None)
    parcial = situacao(pasta, itens, 2)
    assert (parcial.aceitas, parcial.pendentes) == (1, 2)

    # retomada: só o item 2 (tentativa 2) e o item 3 (tentativa 1) são executados
    segunda = ModeloSimulado([VALIDA, VALIDA])
    sit = executar_plano(pasta, itens, segunda, config_pipeline_de(cfg), progresso=lambda _: None)

    assert len(segunda.chamadas) == 2
    assert sit.concluida and sit.aceitas == 3
    tentativas = ler_tentativas(pasta)
    assert sum(1 for t in tentativas if t["item_id"] == itens[0].item_id) == 1
    assert [t["tentativa"] for t in tentativas if t["item_id"] == itens[1].item_id] == [1, 2]
    ids_aceitos = [a["item_id"] for a in ler_aceitas(pasta)]
    assert sorted(ids_aceitos) == sorted(i.item_id for i in itens)


def test_retomada_mantem_a_semente_da_ordem_original(pasta, itens, cfg):
    primeira = ModeloInterrompido([INVALIDA, INVALIDA, VALIDA])  # item 1 esgota; item 2 cai
    with pytest.raises(KeyboardInterrupt):
        executar_plano(pasta, itens, primeira, config_pipeline_de(cfg), progresso=lambda _: None)
    executar_plano(pasta, itens, ModeloSimulado([VALIDA, VALIDA]), config_pipeline_de(cfg),
                   progresso=lambda _: None)
    t3 = [t for t in ler_tentativas(pasta) if t["item_id"] == itens[2].item_id][0]
    assert t3["semente"] == semente_da_tentativa(42, 3, 1)


def test_nada_a_fazer_quando_tudo_esta_concluido(pasta, itens, cfg):
    executar_plano(pasta, itens, ModeloSimulado([VALIDA] * 3), config_pipeline_de(cfg),
                   progresso=lambda _: None)
    sem_respostas = ModeloSimulado([])
    sit = executar_plano(pasta, itens, sem_respostas, config_pipeline_de(cfg), progresso=lambda _: None)
    assert sem_respostas.chamadas == []
    assert sit.concluida


def test_item_esgotado_nao_e_refeito(pasta, itens, cfg):
    executar_plano(pasta, itens, ModeloSimulado([INVALIDA, INVALIDA, VALIDA, VALIDA]),
                   config_pipeline_de(cfg), progresso=lambda _: None)
    sit = situacao(pasta, itens, 2)
    assert (sit.aceitas, sit.esgotadas, sit.pendentes) == (2, 1, 0)

    sem_respostas = ModeloSimulado([])
    executar_plano(pasta, itens, sem_respostas, config_pipeline_de(cfg), progresso=lambda _: None)
    assert sem_respostas.chamadas == []


def test_repeticao_considera_aceitas_de_antes_da_interrupcao(pasta, itens, cfg):
    primeira = ModeloInterrompido([VALIDA])  # item 1 aceito; item 2 pede a resposta e cai
    with pytest.raises(KeyboardInterrupt):
        executar_plano(pasta, itens, primeira, config_pipeline_de(cfg), progresso=lambda _: None)
    # o item 2 volta com o mesmo enunciado: deve ser marcado como repetido
    executar_plano(pasta, itens, ModeloSimulado([VALIDA, VALIDA]), config_pipeline_de(cfg),
                   progresso=lambda _: None)
    repetidas = [a["repetida"] for a in ler_aceitas(pasta) if a["item_id"] != itens[0].item_id]
    assert repetidas == [True, True]

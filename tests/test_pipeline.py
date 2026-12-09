import hashlib
import json
import time

import pytest

from gerador.armazenamento import ler_aceitas, ler_tentativas
from gerador.dados import carregar
from gerador.modelo import Geracao, ParamsGeracao
from gerador.pipeline import ConfigPipeline, executar_item, semente_da_tentativa
from gerador.planejador import plano_teste_rapido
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


@pytest.fixture(scope="module")
def item():
    return plano_teste_rapido(carregar(), semente=42)[0]


def config(**mudancas) -> ConfigPipeline:
    base = dict(
        system="sistema de teste",
        versao_prompt="system_v1",
        nome_modelo="simulado",
        threads=1,
        params=ParamsGeracao(semente=42),
    )
    base.update(mudancas)
    return ConfigPipeline(**base)


class ModeloLento:
    """Espera antes de responder, para estourar um tempo limite pequeno."""

    def gerar(self, mensagens, params):
        time.sleep(0.05)
        return Geracao(texto=VALIDA, tokens_saida=10)


class ModeloQueFalha:
    def gerar(self, mensagens, params):
        raise RuntimeError("falha de memória")


def test_aceita_na_primeira_tentativa(item, tmp_path):
    sim = ModeloSimulado([VALIDA])
    r = executar_item(item, sim, tmp_path, config(), ordem=1)

    assert r.aceita is True and r.tentativas_feitas == 1
    assert len(sim.chamadas) == 1
    tentativas = ler_tentativas(tmp_path)
    assert len(tentativas) == 1 and tentativas[0]["aceita"] is True
    aceitas = ler_aceitas(tmp_path)
    assert len(aceitas) == 1
    a = aceitas[0]
    assert a["letra_original"] == "B"
    assert a["questao"]["alternativas"][a["questao"]["resposta_correta"]] == "6"
    assert a["tentativas"] == 1
    assert a["dificuldade_conferida"] is True
    assert a["gabarito_conferido"] is True
    assert a["repetida"] is False


def test_divergencia_de_dificuldade_nao_reprova(item, tmp_path):
    # 3 operações, mas o item pede Fácil: vira registro, não rejeição
    resolucao = "Primeiro 2 + 3 = 5, depois 5 x 2 = 10 e 10 - 4 = 6."
    questao = json.loads(VALIDA)
    questao["questoes"][0]["resolucao_passo_a_passo"] = resolucao
    sim = ModeloSimulado([json.dumps(questao, ensure_ascii=False)])
    r = executar_item(item, sim, tmp_path, config(), ordem=1)
    assert r.aceita is True
    assert ler_aceitas(tmp_path)[0]["dificuldade_conferida"] is False


def test_segunda_tentativa_com_outra_semente(item, tmp_path):
    sim = ModeloSimulado([INVALIDA, VALIDA])
    r = executar_item(item, sim, tmp_path, config(), ordem=3)

    assert r.aceita is True and r.tentativas_feitas == 2
    t1, t2 = ler_tentativas(tmp_path)
    assert (t1["aceita"], t1["erro"]) == (False, "JSON inválido")
    assert t2["aceita"] is True and t2["tentativa"] == 2
    assert t1["semente"] != t2["semente"]
    assert t2["semente"] == semente_da_tentativa(42, 3, 2)
    assert ler_aceitas(tmp_path)[0]["tentativas"] == 2


def test_falha_dupla_registra_as_duas_e_nao_aceita(item, tmp_path):
    sim = ModeloSimulado([INVALIDA, "{}"])
    r = executar_item(item, sim, tmp_path, config(), ordem=1)

    assert r.aceita is False and r.tentativas_feitas == 2
    tentativas = ler_tentativas(tmp_path)
    assert [t["tentativa"] for t in tentativas] == [1, 2]
    assert all(t["aceita"] is False and t["erro"] for t in tentativas)
    assert ler_aceitas(tmp_path) == []


def test_nunca_passa_de_duas_chamadas(item, tmp_path):
    sim = ModeloSimulado([INVALIDA, INVALIDA, VALIDA])
    r = executar_item(item, sim, tmp_path, config(), ordem=1)
    assert r.aceita is False
    assert len(sim.chamadas) == 2


def test_erro_do_modelo_conta_como_tentativa_falha(item, tmp_path):
    r = executar_item(item, ModeloQueFalha(), tmp_path, config(), ordem=1)
    assert r.aceita is False and r.tentativas_feitas == 2
    tentativas = ler_tentativas(tmp_path)
    assert all(t["erro"].startswith("erro na geração") for t in tentativas)
    assert all(t["tokens_saida"] == 0 for t in tentativas)


def test_erro_do_modelo_seguido_de_sucesso(item, tmp_path):
    class FalhaUmaVez:
        def __init__(self):
            self.n = 0

        def gerar(self, mensagens, params):
            self.n += 1
            if self.n == 1:
                raise RuntimeError("boom")
            return Geracao(texto=VALIDA, tokens_saida=5)

    r = executar_item(item, FalhaUmaVez(), tmp_path, config(), ordem=1)
    assert r.aceita is True
    assert ler_tentativas(tmp_path)[0]["erro"].startswith("erro na geração")


def test_tempo_limite_estourado_conta_como_falha(item, tmp_path):
    r = executar_item(item, ModeloLento(), tmp_path, config(tempo_limite_s=0.01), ordem=1)
    assert r.aceita is False
    assert all(t["erro"] == "tempo limite excedido" for t in ler_tentativas(tmp_path))


def test_retomada_nao_refaz_tentativas_anteriores(item, tmp_path):
    sim = ModeloSimulado([VALIDA])
    r = executar_item(item, sim, tmp_path, config(), ordem=1, ja_feitas=1)
    assert r.aceita is True
    assert len(sim.chamadas) == 1
    assert ler_tentativas(tmp_path)[0]["tentativa"] == 2


def test_nada_a_fazer_quando_ja_esgotou(item, tmp_path):
    sim = ModeloSimulado([VALIDA])
    r = executar_item(item, sim, tmp_path, config(), ordem=1, ja_feitas=2)
    assert r.aceita is False and r.tentativas_feitas == 2
    assert sim.chamadas == []


def test_metricas_e_configuracao_vao_para_a_tentativa(item, tmp_path):
    cfg = config(nome_modelo="Qwen3.5-4B-Q4_K_M.gguf", threads=6, versao_prompt="system_v1",
                 tempo_carga_s=3.5)
    executar_item(item, ModeloSimulado([VALIDA]), tmp_path, cfg, ordem=1)
    t = ler_tentativas(tmp_path)[0]
    assert t["modelo"] == "Qwen3.5-4B-Q4_K_M.gguf"
    assert t["threads"] == 6
    assert t["versao_prompt"] == "system_v1"
    assert t["prompt_sha256"] == hashlib.sha256(config().system.encode("utf-8")).hexdigest()
    assert t["max_tokens"] == 2048
    assert t["repeat_penalty"] == 1.1
    assert t["tempo_carga_s"] == 3.5
    assert t["ram_pico_mb"] > 0 and t["tempo_resposta_s"] >= 0
    assert t["tokens_saida"] == len(VALIDA.split())
    assert t["json_puro"] is True and t["json_extraido"] is False

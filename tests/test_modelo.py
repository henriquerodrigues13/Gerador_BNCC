from pathlib import Path

import pytest
import yaml

import gerador.modelo as modelo_mod
from gerador.modelo import Geracao, ModeloLlama, ParamsGeracao, criar_modelo
from modelo_simulado import ModeloSimulado

RAIZ_PROJETO = Path(__file__).resolve().parents[1]


class FakeLlama:
    """Imita llama_cpp.Llama: guarda os argumentos e devolve uma resposta de chat."""

    instancias: list["FakeLlama"] = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.chamadas: list[dict] = []
        FakeLlama.instancias.append(self)

    def create_chat_completion(self, **kwargs):
        self.chamadas.append(kwargs)
        return {
            "choices": [{"message": {"content": '{"questoes": []}'}}],
            "usage": {"completion_tokens": 7},
        }


@pytest.fixture
def gguf(tmp_path):
    arquivo = tmp_path / "modelos" / "teste.gguf"
    arquivo.parent.mkdir()
    arquivo.write_bytes(b"GGUF")
    return arquivo


@pytest.fixture(autouse=True)
def limpar_instancias():
    FakeLlama.instancias.clear()


def test_carrega_com_parametros_da_configuracao(gguf):
    secao = {"caminho": str(gguf), "n_ctx": 2048, "n_threads": 4, "n_gpu_layers": 0}
    criar_modelo(secao, fabrica=FakeLlama)
    kw = FakeLlama.instancias[0].kwargs
    assert kw["model_path"] == str(gguf)
    assert kw["n_ctx"] == 2048
    assert kw["n_threads"] == 4
    assert kw["n_gpu_layers"] == 0


def test_caminho_relativo_resolve_na_raiz(tmp_path, monkeypatch):
    monkeypatch.setattr(modelo_mod, "RAIZ", tmp_path)
    arquivo = tmp_path / "modelos" / "outro.gguf"
    arquivo.parent.mkdir()
    arquivo.write_bytes(b"GGUF")
    criar_modelo({"caminho": "modelos/outro.gguf"}, fabrica=FakeLlama)
    assert FakeLlama.instancias[0].kwargs["model_path"] == str(arquivo)


def test_troca_de_modelo_so_muda_o_caminho(tmp_path, monkeypatch):
    monkeypatch.setattr(modelo_mod, "RAIZ", tmp_path)
    for nome in ("a.gguf", "b.gguf"):
        (tmp_path / nome).write_bytes(b"GGUF")
    criar_modelo({"caminho": "a.gguf"}, fabrica=FakeLlama)
    criar_modelo({"caminho": "b.gguf"}, fabrica=FakeLlama)
    caminhos = [i.kwargs["model_path"] for i in FakeLlama.instancias]
    assert caminhos == [str(tmp_path / "a.gguf"), str(tmp_path / "b.gguf")]


def test_modelo_inexistente_falha_com_caminho_na_mensagem(tmp_path):
    with pytest.raises(FileNotFoundError, match="inexistente.gguf"):
        ModeloLlama(tmp_path / "inexistente.gguf", fabrica=FakeLlama)


def test_gerar_passa_parametros_e_le_resposta(gguf):
    modelo = ModeloLlama(gguf, fabrica=FakeLlama)
    params = ParamsGeracao(temperatura=0.5, top_p=0.8, repeat_penalty=1.2, max_tokens=300, semente=9)
    mensagens = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    r = modelo.gerar(mensagens, params)

    chamada = FakeLlama.instancias[0].chamadas[0]
    assert chamada["messages"] == mensagens
    assert chamada["temperature"] == 0.5
    assert chamada["top_p"] == 0.8
    assert chamada["repeat_penalty"] == 1.2
    assert chamada["max_tokens"] == 300
    assert chamada["seed"] == 9
    assert chamada["stream"] is False
    assert r == Geracao(texto='{"questoes": []}', tokens_saida=7)


def test_parametros_padrao_seguem_a_especificacao():
    p = ParamsGeracao()
    assert (p.temperatura, p.top_p, p.repeat_penalty, p.max_tokens, p.semente) == (0.7, 0.9, 1.1, 2048, 42)


def test_configuracao_real_tem_caminho_de_modelo_gguf():
    dados = yaml.safe_load((RAIZ_PROJETO / "config.yaml").read_text(encoding="utf-8"))
    assert dados["modelo"]["caminho"].endswith(".gguf")


def test_modelo_simulado_responde_em_ordem_e_registra_chamadas():
    sim = ModeloSimulado(["um dois", "tres"])
    msgs = [{"role": "user", "content": "oi"}]
    p = ParamsGeracao()
    r1 = sim.gerar(msgs, p)
    r2 = sim.gerar(msgs, p)
    assert (r1.texto, r1.tokens_saida) == ("um dois", 2)
    assert r2.texto == "tres"
    assert len(sim.chamadas) == 2
    with pytest.raises(RuntimeError):
        sim.gerar(msgs, p)

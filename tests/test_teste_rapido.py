import json
from datetime import datetime

import pytest
import yaml

import gerador.__main__ as cli
from gerador import configuracao
from gerador.armazenamento import ler_aceitas, ler_tentativas
from gerador.dados import carregar
from gerador.teste_rapido import rodar_teste_rapido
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
def habilidades():
    return carregar()


@pytest.fixture
def cfg(tmp_path):
    base = configuracao.carregar()
    base["saida"]["pasta"] = str(tmp_path / "saidas")
    return base


def test_todas_aceitas_resulta_em_aprovado(cfg, habilidades, tmp_path):
    sim = ModeloSimulado([VALIDA, VALIDA, VALIDA])
    r = rodar_teste_rapido(cfg, sim, habilidades, tmp_path, agora=datetime(2026, 1, 1, 10))
    assert (r.aceitas, r.total, r.veredito) == (3, 3, "APROVADO")
    assert len(ler_aceitas(r.pasta)) == 3
    assert len(ler_tentativas(r.pasta)) == 3


def test_um_item_sem_resposta_valida_resulta_em_reprovado(cfg, habilidades, tmp_path):
    # item 1: duas falhas; itens 2 e 3: aceitos
    sim = ModeloSimulado([INVALIDA, INVALIDA, VALIDA, VALIDA])
    r = rodar_teste_rapido(cfg, sim, habilidades, tmp_path, agora=datetime(2026, 1, 1, 10))
    assert (r.aceitas, r.veredito, r.aprovado) == (2, "REPROVADO", False)


def test_cada_execucao_cria_pasta_nova(cfg, habilidades, tmp_path):
    r1 = rodar_teste_rapido(cfg, ModeloSimulado([VALIDA] * 3), habilidades, tmp_path,
                            agora=datetime(2026, 1, 1, 10))
    r2 = rodar_teste_rapido(cfg, ModeloSimulado([VALIDA] * 3), habilidades, tmp_path,
                            agora=datetime(2026, 1, 1, 11))
    assert r1.pasta != r2.pasta
    assert r1.pasta.name.startswith("teste-rapido-")


def test_progresso_informa_cada_item(cfg, habilidades, tmp_path):
    linhas = []
    rodar_teste_rapido(cfg, ModeloSimulado([VALIDA] * 3), habilidades, tmp_path,
                       agora=datetime(2026, 1, 1, 10), progresso=linhas.append)
    assert len(linhas) == 3
    assert linhas[0].startswith("[1/3]") and "aceita" in linhas[0]


def test_configuracao_real_monta_o_pipeline():
    cfg = configuracao.carregar()
    c = configuracao.config_pipeline(cfg, tempo_carga_s=2.5)
    assert c.params.max_tokens == 2048
    assert c.params.top_p == 0.8  # projeto de treino
    assert c.params.repeat_penalty == 1.1
    # o contexto tem de caber prompt + saída máxima
    assert cfg["modelo"]["n_ctx"] >= 2048 + 600
    assert c.max_tentativas == 2
    assert c.versao_prompt == "system_v1"
    assert c.nome_modelo == "Qwen3.5-4B-Q4_K_M.gguf"
    assert c.tempo_carga_s == 2.5
    assert "JSON" in c.system


def _config_em_arquivo(cfg, tmp_path):
    arquivo = tmp_path / "config.yaml"
    arquivo.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return arquivo


def test_comando_aprovado_sai_com_codigo_0(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "criar_modelo", lambda secao: ModeloSimulado([VALIDA] * 3))
    codigo = cli.main(["teste-rapido", "--config", str(_config_em_arquivo(cfg, tmp_path))])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "APROVADO" in saida and "REPROVADO" not in saida


def test_comando_reprovado_sai_com_codigo_1(cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "criar_modelo", lambda secao: ModeloSimulado([INVALIDA, INVALIDA, VALIDA, VALIDA]))
    codigo = cli.main(["teste-rapido", "--config", str(_config_em_arquivo(cfg, tmp_path))])
    assert codigo == 1
    assert "REPROVADO" in capsys.readouterr().out


def test_modelo_ausente_mostra_erro_e_sai_com_codigo_2(cfg, tmp_path, capsys):
    cfg["modelo"]["caminho"] = str(tmp_path / "nao_existe.gguf")
    codigo = cli.main(["teste-rapido", "--config", str(_config_em_arquivo(cfg, tmp_path))])
    assert codigo == 2
    assert "nao_existe.gguf" in capsys.readouterr().out


def test_comando_desconhecido_e_recusado():
    with pytest.raises(SystemExit):
        cli.main(["inexistente"])

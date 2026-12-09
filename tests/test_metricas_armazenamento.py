import time
from datetime import datetime

import pytest

from gerador.armazenamento import (
    Tentativa,
    criar_execucao,
    gravar_aceita,
    gravar_tentativa,
    ler_aceitas,
    ler_tentativas,
)
from gerador.metricas import medir, tokens_por_segundo


def tentativa(**mudancas) -> Tentativa:
    base = dict(
        item_id="EF05MA08-EASY-teste", tentativa=1, semente=42, versao_prompt="system_v1",
        prompt_sha256="a" * 64,
        modelo="Qwen3.5-4B-Q4_K_M.gguf", threads=6, repeat_penalty=1.1, max_tokens=2048,
        tempo_carga_s=3.2, ram_base_mb=900.0, tempo_resposta_s=150.5, ram_pico_mb=3400.0,
        tokens_saida=700, tokens_por_s=4.65, json_puro=True, json_extraido=False,
        aceita=True, erro=None, resposta_bruta='{"questoes": []}',
    )
    base.update(mudancas)
    return Tentativa(**base)


# --- metricas ---

def test_medir_devolve_valor_e_tempo():
    m = medir(lambda: (time.sleep(0.2), "ok")[1])
    assert m.valor == "ok"
    assert m.tempo_s >= 0.2
    assert m.ram_base_mb > 0 and m.ram_pico_mb > 0


def test_pico_de_ram_captura_alocacao_durante_a_chamada():
    def alocar():
        bloco = bytearray(80 * 1024**2)  # 80 MB, mantido vivo durante a espera
        bloco[::4096] = b"x" * len(bloco[::4096])
        time.sleep(0.4)
        return len(bloco)

    m = medir(alocar)
    assert m.ram_pico_mb >= m.ram_base_mb + 50


@pytest.mark.parametrize("tokens, tempo, esperado", [(10, 2.0, 5.0), (7, 3, 2.33), (5, 0, None)])
def test_tokens_por_segundo(tokens, tempo, esperado):
    assert tokens_por_segundo(tokens, tempo) == esperado


# --- armazenamento ---

def test_criar_execucao_usa_prefixo_e_data(tmp_path):
    pasta = criar_execucao(tmp_path, "teste-rapido", agora=datetime(2026, 12, 5, 14, 38, 49))
    assert pasta.name == "teste-rapido-20261205-143849"
    assert pasta.is_dir()


def test_criar_execucao_nao_reaproveita_pasta(tmp_path):
    agora = datetime(2026, 12, 5, 10, 0, 0)
    criar_execucao(tmp_path, "teste-rapido", agora=agora)
    with pytest.raises(FileExistsError):
        criar_execucao(tmp_path, "teste-rapido", agora=agora)


def test_tentativa_grava_todas_as_metricas(tmp_path):
    gravar_tentativa(tmp_path, tentativa())
    registro = ler_tentativas(tmp_path)[0]
    esperados = {
        "tempo_resposta_s", "ram_pico_mb", "tokens_saida", "json_puro",
        "json_extraido", "aceita", "resposta_bruta", "repeat_penalty", "max_tokens",
        "versao_prompt", "modelo", "tokens_por_s", "ram_base_mb", "tempo_carga_s",
    }
    assert esperados <= set(registro)
    assert registro["resposta_bruta"] == '{"questoes": []}'


def test_gravacao_em_utf8_sem_escapar_acentos(tmp_path):
    gravar_tentativa(tmp_path, tentativa(erro="schema: enunciado ausente — não", resposta_bruta="Questão ÷ 2"))
    bruto = (tmp_path / "tentativas.jsonl").read_bytes().decode("utf-8")
    assert "Questão ÷ 2" in bruto
    assert "não" in bruto


def test_tentativa_exige_todos_os_campos():
    with pytest.raises(TypeError):
        Tentativa(item_id="x")  # type: ignore[call-arg]


def test_aceita_e_lida_de_volta(tmp_path):
    gravar_aceita(tmp_path, {"item_id": "a", "enunciado": "Quanto é 2 + 2?"})
    assert ler_aceitas(tmp_path) == [{"item_id": "a", "enunciado": "Quanto é 2 + 2?"}]


def test_linha_final_incompleta_e_ignorada(tmp_path):
    gravar_tentativa(tmp_path, tentativa(item_id="um"))
    with (tmp_path / "tentativas.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"item_id": "dois", "tent')  # queda durante a escrita
    lidas = ler_tentativas(tmp_path)
    assert [r["item_id"] for r in lidas] == ["um"]


def test_linha_invalida_no_meio_gera_erro(tmp_path):
    arquivo = tmp_path / "tentativas.jsonl"
    arquivo.write_text('{"a": 1}\nisto não é json\n{"b": 2}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="linha 2"):
        ler_tentativas(tmp_path)


def test_sem_arquivo_le_lista_vazia(tmp_path):
    assert ler_tentativas(tmp_path) == []

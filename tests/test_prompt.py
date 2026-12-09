import pytest

from gerador.prompt import CAMINHO_SYSTEM, VERSAO_PROMPT, carregar_system, hash_prompt, montar_mensagens


def test_arquivo_de_versao_existe():
    assert CAMINHO_SYSTEM.is_file()
    assert CAMINHO_SYSTEM.name == f"{VERSAO_PROMPT}.txt"


SHA256_SYSTEM_TREINO = "7d8593f0cdff815a5126f10db09b4037a67f497d3c660488a1236281e18a54aa"


def test_system_e_identico_ao_do_projeto_de_treino():
    # PADROES_PROMPT_E_CONFIG_para_BNCC, seção 2.1: o prompt não pode mudar por acidente
    assert hash_prompt(carregar_system()) == SHA256_SYSTEM_TREINO


def test_system_vem_do_arquivo_sem_quebra_final():
    texto = carregar_system()
    assert texto == CAMINHO_SYSTEM.read_text(encoding="utf-8").strip()
    assert "JSON" in texto and "questoes" in texto


def test_mensagens_seguem_formato_do_dataset():
    msgs = montar_mensagens(5, "EF05MA08", "Resolver problemas de multiplicação", "Fácil")
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == carregar_system()
    assert msgs[1]["content"] == (
        "Gere 1 questão(ões) de matemática. Ano: 5º ano. "
        "Habilidade: EF05MA08 — Resolver problemas de multiplicação. Dificuldade: Fácil."
    )


@pytest.mark.parametrize("dif", ["Fácil", "Moderado", "Difícil"])
def test_aceita_as_tres_dificuldades(dif):
    msgs = montar_mensagens(9, "EF09MA10", "Texto.", dif)
    assert msgs[1]["content"].endswith(f"Dificuldade: {dif}.")


def test_rejeita_dificuldade_fora_do_padrao():
    with pytest.raises(ValueError, match="dificuldade"):
        montar_mensagens(5, "EF05MA08", "Texto.", "EASY")


def test_system_pode_ser_substituido():
    msgs = montar_mensagens(2, "EF02MA02", "Texto.", "Moderado", system="outro")
    assert msgs[0]["content"] == "outro"

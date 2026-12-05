import copy
import json

import pytest

from gerador.validacao import extrair_json, validar_resposta

QUESTAO_VALIDA = {
    "questoes": [
        {
            "enunciado": "Ana organizou 24 livros igualmente em 4 prateleiras. Quantos livros ficaram em cada uma?",
            "alternativas": {"A": "4", "B": "6", "C": "8", "D": "20", "E": "28"},
            "resolucao_passo_a_passo": "Dividimos o total pelo número de prateleiras: 24 ÷ 4 = 6.",
            "resposta_correta": "B",
            "difficulty": "EASY",
        }
    ]
}


def texto(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def com_alteracao(caminho: list, valor) -> str:
    """Copia a questão válida, troca um campo e devolve o JSON como texto."""
    obj = copy.deepcopy(QUESTAO_VALIDA)
    alvo = obj
    for chave in caminho[:-1]:
        alvo = alvo[chave]
    alvo[caminho[-1]] = valor
    return texto(obj)


# --- JSON puro ---

def test_json_puro_aceito():
    r = validar_resposta(texto(QUESTAO_VALIDA))
    assert r.erro is None
    assert r.questao is not None
    assert r.json_puro is True
    assert r.json_extraido is False


def test_json_puro_aceita_espacos_em_volta():
    r = validar_resposta("\n  " + texto(QUESTAO_VALIDA) + "  \n")
    assert r.json_puro is True and r.erro is None


# --- JSON extraído de texto maior ---

def test_json_extraido_de_texto_com_conversa():
    r = validar_resposta("Claro! Aqui está:\n" + texto(QUESTAO_VALIDA) + "\nEspero ajudar.")
    assert r.erro is None
    assert r.questao is not None
    assert r.json_puro is False
    assert r.json_extraido is True


def test_json_extraido_ignora_chaves_que_nao_sao_questoes():
    r = validar_resposta('Exemplo {"a": 1} e depois ' + texto(QUESTAO_VALIDA))
    assert r.json_extraido is True and r.erro is None


# --- JSON inválido ---

@pytest.mark.parametrize("bruto", [
    "",
    "não é json nenhum",
    '{"questoes": [',
])
def test_json_invalido(bruto):
    r = validar_resposta(bruto)
    assert r.questao is None
    assert r.erro == "JSON inválido"
    assert r.json_puro is False
    assert r.json_extraido is False


@pytest.mark.parametrize("bruto", [
    '{"outra_chave": 1}',
    "[1, 2, 3]",
])
def test_json_valido_mas_fora_do_formato_esperado(bruto):
    # É JSON (puro), então não é "JSON inválido": a falha é de schema.
    r = validar_resposta(bruto)
    assert r.questao is None
    assert r.erro.startswith("schema")
    assert r.json_puro is True
    assert r.json_extraido is False


def test_extrair_json_puro_sem_chave_questoes_nao_e_extraido():
    r = extrair_json('{"a": 1}')
    assert r.dados == {"a": 1}
    assert r.puro is True and r.extraido is False


# --- JSON fora do schema ---

def test_campo_extra_reprova():
    obj = copy.deepcopy(QUESTAO_VALIDA)
    obj["questoes"][0]["campo_novo"] = "x"
    r = validar_resposta(texto(obj))
    assert r.questao is None and r.erro.startswith("schema")


def test_letra_de_resposta_invalida_reprova():
    r = validar_resposta(com_alteracao(["questoes", 0, "resposta_correta"], "F"))
    assert r.questao is None and r.erro.startswith("schema")


def test_dificuldade_fora_do_padrao_reprova():
    r = validar_resposta(com_alteracao(["questoes", 0, "difficulty"], "Moderado"))
    assert r.questao is None and r.erro.startswith("schema")


def test_alternativa_faltando_reprova():
    obj = copy.deepcopy(QUESTAO_VALIDA)
    del obj["questoes"][0]["alternativas"]["E"]
    r = validar_resposta(texto(obj))
    assert r.questao is None and r.erro.startswith("schema")


def test_alternativas_repetidas_reprovam():
    obj = copy.deepcopy(QUESTAO_VALIDA)
    obj["questoes"][0]["alternativas"]["E"] = "6"  # igual à alternativa B
    r = validar_resposta(texto(obj))
    assert r.questao is None
    assert "alternativas repetidas" in r.erro


def test_enunciado_curto_reprova():
    r = validar_resposta(com_alteracao(["questoes", 0, "enunciado"], "curto"))
    assert r.questao is None and r.erro.startswith("schema")


def test_duas_questoes_reprovam():
    obj = {"questoes": QUESTAO_VALIDA["questoes"] * 2}
    r = validar_resposta(texto(obj))
    assert r.questao is None and r.erro.startswith("schema")


def test_lista_vazia_reprova():
    r = validar_resposta(texto({"questoes": []}))
    assert r.questao is None and r.erro.startswith("schema")


def test_fora_do_schema_mantem_json_puro_registrado():
    r = validar_resposta(com_alteracao(["questoes", 0, "difficulty"], "x"))
    assert r.json_puro is True
    assert r.json_extraido is False

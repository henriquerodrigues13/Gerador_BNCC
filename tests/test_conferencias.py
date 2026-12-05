import pytest

from gerador.conferencias import (
    Repeticoes,
    assinatura,
    conferir_dificuldade,
    conferir_gabarito,
    conferir_questao,
    embaralhar,
)
from gerador.schemas import Questao


def questao(resolucao: str, alternativas=None, correta="B", enunciado=None) -> Questao:
    alts = alternativas or {"A": "4", "B": "6", "C": "8", "D": "20", "E": "28"}
    return Questao.model_validate({
        "enunciado": enunciado or "Ana organizou 24 livros igualmente em 4 prateleiras. Quantos ficaram em cada uma?",
        "alternativas": alts,
        "resolucao_passo_a_passo": resolucao,
        "resposta_correta": correta,
        "difficulty": "EASY",
    })


# --- RF10: dificuldade ---

@pytest.mark.parametrize("resolucao, pedida, esperado", [
    ("24 ÷ 4 = 6.", "Fácil", True),
    ("24 ÷ 4 = 6.", "Moderado", False),
    ("2 + 3 = 5 e 5 x 2 = 10.", "Moderado", True),
    ("2 + 3 = 5, 5 x 2 = 10 e 10 - 4 = 6.", "Difícil", True),
    ("2 + 3 = 5, 5 x 2 = 10 e 10 - 4 = 6.", "Fácil", False),
])
def test_dificuldade_pelas_operacoes(resolucao, pedida, esperado):
    assert conferir_dificuldade(questao(resolucao), pedida) is esperado


def test_dificuldade_sem_operacao_nao_e_conferida():
    assert conferir_dificuldade(questao("Basta contar as figuras."), "Fácil") is None


# --- RF11: gabarito ---

def test_gabarito_confere_quando_contas_e_resposta_batem():
    assert conferir_gabarito(questao("24 ÷ 4 = 6.")) is True


def test_gabarito_reprovado_quando_a_conta_esta_errada():
    assert conferir_gabarito(questao("24 ÷ 4 = 7, logo a resposta é 6.")) is False


def test_gabarito_reprovado_quando_a_alternativa_nao_bate_com_o_final():
    assert conferir_gabarito(questao("3 + 4 = 7.", correta="A")) is False


def test_gabarito_none_sem_resultado_final():
    assert conferir_gabarito(questao("Basta contar os grupos.")) is None


def test_divisao_por_zero_e_marcada_como_errada():
    assert conferir_gabarito(questao("24 ÷ 0 = 6.")) is False


def test_numero_com_separador_de_milhar():
    alts = {"A": "1.200", "B": "1.250", "C": "900", "D": "10", "E": "5"}
    assert conferir_gabarito(questao("1.000 + 200 = 1.200.", alternativas=alts, correta="A")) is True


# --- RF12: repetição ---

def test_repeticao_ignora_caixa_acento_e_espacos():
    rep = Repeticoes()
    assert rep.registrar("Quantos livros  ficaram?") is False
    assert rep.registrar("QUANTOS LIVROS FICARAM?") is True


def test_enunciados_diferentes_nao_sao_repetidos():
    rep = Repeticoes()
    rep.registrar("Quanto é 2 + 2?")
    assert rep.registrar("Quanto é 3 + 3?") is False


def test_repeticoes_aceita_enunciados_de_execucao_anterior():
    rep = Repeticoes(["Quanto é 2 + 2?"])
    assert rep.registrar("quanto é 2 + 2?") is True


def test_assinatura_sem_acento():
    assert assinatura("Árvore") == assinatura("arvore")


# --- RF13: embaralhamento ---

def texto_correto(q: Questao) -> str:
    return getattr(q.alternativas, q.resposta_correta)


@pytest.mark.parametrize("semente", range(50))
def test_embaralhar_preserva_o_texto_da_resposta(semente):
    original = questao("24 ÷ 4 = 6.")
    emb = embaralhar(original, semente)
    assert texto_correto(emb.questao) == texto_correto(original) == "6"
    assert emb.letra_original == "B"
    assert sorted(emb.questao.alternativas.model_dump().values()) == sorted(
        original.alternativas.model_dump().values()
    )


def test_embaralhar_mesma_semente_mesmo_resultado():
    q = questao("24 ÷ 4 = 6.")
    assert embaralhar(q, 7).questao == embaralhar(q, 7).questao


def test_embaralhar_muda_a_ordem_com_alguma_semente():
    q = questao("24 ÷ 4 = 6.")
    letras = {embaralhar(q, s).questao.resposta_correta for s in range(20)}
    assert len(letras) > 1


def test_embaralhar_nao_altera_a_questao_original():
    q = questao("24 ÷ 4 = 6.")
    embaralhar(q, 3)
    assert q.resposta_correta == "B" and q.alternativas.B == "6"


def test_conferir_questao_junta_os_tres_resultados():
    rep = Repeticoes()
    c = conferir_questao(questao("24 ÷ 4 = 6."), "Fácil", rep)
    assert (c.dificuldade_conferida, c.gabarito_conferido, c.repetida) == (True, True, False)
    c2 = conferir_questao(questao("24 ÷ 4 = 6."), "Difícil", rep)
    assert (c2.dificuldade_conferida, c2.repetida) == (False, True)

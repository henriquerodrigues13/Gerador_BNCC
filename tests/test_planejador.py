import pytest

from gerador.dados import carregar
from gerador.planejador import plano_teste_rapido
from gerador.prompt import DIFICULDADES


@pytest.fixture(scope="module")
def habilidades():
    return carregar()


def test_gera_tres_itens(habilidades):
    assert len(plano_teste_rapido(habilidades, semente=42)) == 3


def test_itens_sao_do_quinto_ano_e_diretos(habilidades):
    for item in plano_teste_rapido(habilidades, semente=42):
        assert item.habilidade.ano == 5
        assert item.habilidade.geracao_texto == "direta"


def test_uma_questao_por_dificuldade(habilidades):
    plano = plano_teste_rapido(habilidades, semente=42)
    assert sorted(i.dificuldade for i in plano) == sorted(DIFICULDADES)


def test_habilidades_diferentes(habilidades):
    plano = plano_teste_rapido(habilidades, semente=42)
    codigos = [i.habilidade.codigo for i in plano]
    assert len(set(codigos)) == 3


def test_item_id_unico_e_com_dificuldade(habilidades):
    plano = plano_teste_rapido(habilidades, semente=42)
    ids = [i.item_id for i in plano]
    assert len(set(ids)) == 3
    for item in plano:
        assert item.item_id.startswith(item.habilidade.codigo)
        assert item.item_id.endswith("-teste")


def test_mesma_semente_mesmo_plano(habilidades):
    a = plano_teste_rapido(habilidades, semente=7)
    b = plano_teste_rapido(habilidades, semente=7)
    assert [i.item_id for i in a] == [i.item_id for i in b]


def test_sementes_diferentes_podem_mudar_o_plano(habilidades):
    planos = {
        tuple(i.item_id for i in plano_teste_rapido(habilidades, semente=s))
        for s in range(10)
    }
    assert len(planos) > 1

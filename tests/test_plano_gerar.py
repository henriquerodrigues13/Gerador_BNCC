import pytest

from gerador.dados import carregar, filtrar
from gerador.planejador import plano_gerar

DIFS = ["Fácil", "Moderado", "Difícil"]


@pytest.fixture(scope="module")
def habilidades():
    return carregar()


def test_habilidade_unica_uma_dificuldade_uma_quantidade(habilidades):
    itens = plano_gerar(habilidades, 5, ["Fácil"], quantidade=1, codigo="EF05MA08")
    assert len(itens) == 1
    assert itens[0].habilidade.codigo == "EF05MA08"
    assert itens[0].item_id == "EF05MA08-facil-0001"


def test_quantidade_vale_por_combinacao(habilidades):
    itens = plano_gerar(habilidades, 5, DIFS, quantidade=2, codigo="EF05MA08")
    assert len(itens) == 6


def test_todas_as_dificuldades_de_um_ano(habilidades):
    # 9º ano: 23 habilidades, 17 diretas
    itens = plano_gerar(habilidades, 9, DIFS, quantidade=1)
    diretas_9 = [h for h in filtrar(habilidades) if h.ano == 9]
    assert len(itens) == len(diretas_9) * 3


def test_incluir_revisar_entra_no_ano(habilidades):
    sem = plano_gerar(habilidades, 9, DIFS)
    com = plano_gerar(habilidades, 9, DIFS, incluir_revisar=True)
    assert len(com) == 23 * 3
    assert len(sem) < len(com)


def test_total_das_71_habilidades_com_os_3_niveis(habilidades):
    # o README diz 213 itens por unidade de quantidade, com as 71 habilidades
    total = sum(len(plano_gerar(habilidades, ano, DIFS, incluir_revisar=True)) for ano in (2, 5, 9))
    assert total == 213


def test_ids_unicos(habilidades):
    itens = plano_gerar(habilidades, 5, DIFS, quantidade=2, incluir_revisar=True)
    ids = [i.item_id for i in itens]
    assert len(set(ids)) == len(ids)


def test_ordem_e_estavel(habilidades):
    a = plano_gerar(habilidades, 2, DIFS, quantidade=1)
    b = plano_gerar(habilidades, 2, DIFS, quantidade=1)
    assert [i.item_id for i in a] == [i.item_id for i in b]


def test_habilidade_desconhecida_e_recusada(habilidades):
    with pytest.raises(ValueError, match="desconhecida"):
        plano_gerar(habilidades, 5, DIFS, codigo="EF05MA99")


def test_habilidade_de_outro_ano_e_recusada(habilidades):
    with pytest.raises(ValueError, match="do 2º ano"):
        plano_gerar(habilidades, 5, DIFS, codigo="EF02MA02")


def test_habilidade_revisar_exige_flag(habilidades):
    with pytest.raises(ValueError, match="incluir-revisar"):
        plano_gerar(habilidades, 5, DIFS, codigo="EF05MA17")
    itens = plano_gerar(habilidades, 5, DIFS, codigo="EF05MA17", incluir_revisar=True)
    assert len(itens) == 3


def test_quantidade_invalida_e_recusada(habilidades):
    with pytest.raises(ValueError, match="quantidade"):
        plano_gerar(habilidades, 5, DIFS, quantidade=0)

from collections import Counter

import pytest

from gerador.dados import carregar, filtrar
from gerador.planejador import plano_amostra


@pytest.fixture(scope="module")
def habilidades():
    return carregar()


@pytest.fixture(scope="module")
def amostra(habilidades):
    return plano_amostra(habilidades, semente=42)


def test_total_de_150_itens(amostra):
    assert len(amostra) == 150


def test_10_por_ano_e_unidade(amostra):
    contagem = Counter((i.habilidade.ano, i.habilidade.unidade_tematica) for i in amostra)
    assert len(contagem) == 15
    assert set(contagem.values()) == {10}


def test_50_por_dificuldade(amostra):
    contagem = Counter(i.dificuldade for i in amostra)
    assert contagem == {"Fácil": 50, "Moderado": 50, "Difícil": 50}


def test_50_por_ano(amostra):
    contagem = Counter(i.habilidade.ano for i in amostra)
    assert contagem == {2: 50, 5: 50, 9: 50}


def test_so_habilidades_diretas(amostra):
    assert all(i.habilidade.geracao_texto == "direta" for i in amostra)


def test_cada_grupo_tem_quatro_de_um_nivel_e_tres_dos_outros(amostra):
    grupos: dict[tuple, Counter] = {}
    for i in amostra:
        grupos.setdefault((i.habilidade.ano, i.habilidade.unidade_tematica), Counter())[i.dificuldade] += 1
    for contagem in grupos.values():
        assert sorted(contagem.values()) == [3, 3, 4]


def test_habilidades_do_grupo_sao_distintas_quando_ha_habilidades_suficientes(amostra, habilidades):
    grupos: dict[tuple, list] = {}
    for i in amostra:
        grupos.setdefault((i.habilidade.ano, i.habilidade.unidade_tematica), []).append(i.habilidade.codigo)
    for chave, codigos in grupos.items():
        disponiveis = {h.codigo for h in filtrar(habilidades) if (h.ano, h.unidade_tematica) == chave}
        if len(disponiveis) >= 10:
            assert len(set(codigos)) == 10, chave
        else:
            # todas as disponíveis aparecem antes de qualquer repetição
            assert set(codigos) == disponiveis, chave


def test_unidade_com_poucas_habilidades_repete_e_isso_e_esperado(amostra, habilidades):
    # ex.: Probabilidade e estatística do 2º ano tem 1 habilidade direta: as 10 questões são dela
    codigos = [i.habilidade.codigo for i in amostra
               if i.habilidade.ano == 2 and i.habilidade.unidade_tematica.startswith("Probabilidade")]
    assert len(codigos) == 10 and len(set(codigos)) == 1


def test_ids_unicos(amostra):
    ids = [i.item_id for i in amostra]
    assert len(set(ids)) == len(ids)


def test_mesma_semente_mesmo_plano(habilidades):
    a = plano_amostra(habilidades, semente=7)
    b = plano_amostra(habilidades, semente=7)
    assert [i.item_id for i in a] == [i.item_id for i in b]


def test_semente_diferente_muda_a_sequencia(habilidades):
    # o conjunto de códigos pode ser igual (unidades pequenas usam todas), mas a ordem muda
    a = [i.habilidade.codigo for i in plano_amostra(habilidades, semente=1)]
    b = [i.habilidade.codigo for i in plano_amostra(habilidades, semente=2)]
    assert a != b

import json

import pytest
from pydantic import ValidationError

from gerador.dados import CAMINHO_PADRAO, Habilidade, carregar, filtrar


@pytest.fixture(scope="module")
def habilidades():
    return carregar()


def test_carrega_71_habilidades(habilidades):
    assert len(habilidades) == 71


def test_quantidade_por_ano(habilidades):
    contagem = {ano: sum(h.ano == ano for h in habilidades) for ano in (2, 5, 9)}
    assert contagem == {2: 23, 5: 25, 9: 23}


def test_codigos_unicos(habilidades):
    codigos = [h.codigo for h in habilidades]
    assert len(set(codigos)) == len(codigos)


def test_filtro_padrao_mantem_so_direta(habilidades):
    diretas = filtrar(habilidades)
    assert len(diretas) == 56
    assert all(h.geracao_texto == "direta" for h in diretas)


def test_filtro_incluir_revisar_mantem_todas(habilidades):
    assert len(filtrar(habilidades, incluir_revisar=True)) == 71


def test_as_15_revisar_sao_as_listadas_no_readme(habilidades):
    revisar = {h.codigo for h in habilidades if h.geracao_texto == "revisar"}
    esperadas = {
        "EF02MA02", "EF02MA13", "EF02MA16", "EF02MA22", "EF02MA23",
        "EF05MA17", "EF05MA18", "EF05MA21", "EF05MA25",
        "EF09MA10", "EF09MA15", "EF09MA17", "EF09MA21", "EF09MA22", "EF09MA23",
    }
    assert revisar == esperadas


def test_arquivo_padrao_existe():
    assert CAMINHO_PADRAO.is_file()


def test_rejeita_total_errado(tmp_path):
    dados = json.loads(CAMINHO_PADRAO.read_text(encoding="utf-8"))
    arquivo = tmp_path / "h.json"
    arquivo.write_text(json.dumps(dados[:70], ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="esperadas 71"):
        carregar(arquivo)


def test_rejeita_codigo_repetido(tmp_path):
    dados = json.loads(CAMINHO_PADRAO.read_text(encoding="utf-8"))
    dados[1]["codigo"] = dados[0]["codigo"]
    arquivo = tmp_path / "h.json"
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="repetidos"):
        carregar(arquivo)


def test_rejeita_ano_invalido(tmp_path):
    dados = json.loads(CAMINHO_PADRAO.read_text(encoding="utf-8"))
    dados[0]["ano"] = 3
    arquivo = tmp_path / "h.json"
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValidationError):
        carregar(arquivo)


def test_modelo_rejeita_campo_extra():
    base = json.loads(CAMINHO_PADRAO.read_text(encoding="utf-8"))[0]
    with pytest.raises(ValidationError):
        Habilidade.model_validate({**base, "campo_novo": 1})

import re

from gerador.armazenamento import criar_execucao, gravar_aceita
from gerador.revisao import CRITERIOS, exportar_revisao, formatar_questao


def aceita(n: int) -> dict:
    return {
        "item_id": f"EF05MA08-facil-{n:04d}",
        "ano": 5,
        "unidade_tematica": "Números",
        "habilidade": "EF05MA08",
        "habilidade_texto": "Resolver problemas com divisão — ação de repartir",
        "dificuldade": "Fácil",
        "questao": {
            "enunciado": f"Questão número {n}: Ana repartiu {n * 4} livros em 4 prateleiras. Quantos em cada uma?",
            "alternativas": {"A": "3", "B": str(n), "C": "7", "D": "20", "E": "28"},
            "resolucao_passo_a_passo": f"{n * 4} ÷ 4 = {n}.",
            "resposta_correta": "B",
            "difficulty": "EASY",
        },
        "letra_original": "B",
        "tentativas": 1,
        "dificuldade_conferida": True,
        "gabarito_conferido": True,
        "repetida": False,
    }


def preencher(pasta, quantidade: int) -> None:
    for n in range(1, quantidade + 1):
        gravar_aceita(pasta, aceita(n))


def test_divide_em_blocos_de_25(tmp_path):
    pasta = criar_execucao(tmp_path, "gerar")
    preencher(pasta, 60)
    arquivos = exportar_revisao(pasta)
    assert [a.name for a in arquivos] == ["revisao_01.txt", "revisao_02.txt", "revisao_03.txt"]
    contagem = [len(re.findall(r"^Questão \d+$", a.read_text(encoding="utf-8"), re.M)) for a in arquivos]
    assert contagem == [25, 25, 10]


def test_numeracao_continua_entre_blocos(tmp_path):
    pasta = criar_execucao(tmp_path, "gerar")
    preencher(pasta, 30)
    _, segundo = exportar_revisao(pasta)
    texto = segundo.read_text(encoding="utf-8")
    assert "Revisão 02 de 02" in texto
    assert "Questões 26 a 30" in texto
    assert "Questão 26\n" in texto and "Questão 30\n" in texto


def test_bloco_traz_criterios_e_questao_completa(tmp_path):
    pasta = criar_execucao(tmp_path, "gerar")
    preencher(pasta, 1)
    texto = exportar_revisao(pasta)[0].read_text(encoding="utf-8")
    for criterio in CRITERIOS:
        assert criterio in texto
    assert "Enunciado: Questão número 1:" in texto
    assert "A) 3" in texto and "B) 1" in texto and "E) 28" in texto
    assert "Resolução: 4 ÷ 4 = 1." in texto
    assert "Gabarito: B" in texto
    assert "Dificuldade pedida: Fácil" in texto


def test_acentos_sao_gravados_em_utf8(tmp_path):
    pasta = criar_execucao(tmp_path, "gerar")
    preencher(pasta, 1)
    bruto = exportar_revisao(pasta)[0].read_bytes().decode("utf-8")
    assert "ação de repartir" in bruto and "Dificuldade pedida" in bruto


def test_sem_aceitas_nao_cria_arquivos(tmp_path):
    pasta = criar_execucao(tmp_path, "gerar")
    assert exportar_revisao(pasta) == []
    assert list(pasta.glob("revisao_*.txt")) == []


def test_reexportar_remove_blocos_que_sumiram(tmp_path):
    pasta = criar_execucao(tmp_path, "gerar")
    preencher(pasta, 60)
    assert len(exportar_revisao(pasta)) == 3
    (pasta / "aceitas.jsonl").write_text(
        "".join(l for l in (pasta / "aceitas.jsonl").read_text(encoding="utf-8").splitlines(True)[:30]),
        encoding="utf-8",
    )
    arquivos = exportar_revisao(pasta)
    assert [a.name for a in arquivos] == ["revisao_01.txt", "revisao_02.txt"]
    assert not (pasta / "revisao_03.txt").exists()


def test_formatar_questao_mostra_item_e_gabarito():
    texto = formatar_questao(7, aceita(7))
    assert texto.startswith("Questão 7\n")
    assert "Item: EF05MA08-facil-0007 | 5º ano" in texto

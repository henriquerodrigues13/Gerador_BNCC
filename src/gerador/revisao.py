"""Exporta as questões aceitas em blocos de texto para revisão fora do projeto (RF15, C6).

O código não registra pareceres: só gera os blocos, que são colados no chat de revisão.
"""

from pathlib import Path
from typing import Any

from gerador.armazenamento import ler_aceitas

TAMANHO_BLOCO = 25
LETRAS = "ABCDE"
CRITERIOS = [
    "A matemática e o gabarito estão corretos?",
    "Existe uma única alternativa correta?",
    "A questão atende à habilidade?",
    "A linguagem é adequada ao ano e está em bom português?",
    "A dificuldade corresponde ao pedido?",
    "A questão é autocontida?",
]
SEPARADOR_QUESTAO = "\n\n" + "-" * 60 + "\n\n"


def formatar_questao(numero: int, registro: dict[str, Any]) -> str:
    q = registro["questao"]
    alternativas = [f"{letra}) {q['alternativas'][letra]}" for letra in LETRAS]
    return "\n".join([
        f"Questão {numero}",
        f"Item: {registro['item_id']} | {registro['ano']}º ano | "
        f"habilidade {registro['habilidade']} — {registro['habilidade_texto']}",
        f"Dificuldade pedida: {registro['dificuldade']}",
        "",
        f"Enunciado: {q['enunciado']}",
        *alternativas,
        "",
        f"Resolução: {q['resolucao_passo_a_passo']}",
        f"Gabarito: {q['resposta_correta']}",
    ])


def formatar_bloco(numero: int, total_blocos: int, primeiro: int, registros: list[dict[str, Any]],
                   execucao: str) -> str:
    cabecalho = [
        f"Revisão {numero:02d} de {total_blocos:02d} — execução {execucao}",
        f"Questões {primeiro} a {primeiro + len(registros) - 1}",
        "",
        "Critérios para cada questão:",
        *[f"{i}. {criterio}" for i, criterio in enumerate(CRITERIOS, 1)],
        "",
        "=" * 60,
        "",
    ]
    corpo = SEPARADOR_QUESTAO.join(
        formatar_questao(primeiro + i, r) for i, r in enumerate(registros)
    )
    return "\n".join(cabecalho) + "\n" + corpo + "\n"


def exportar_revisao(pasta: Path, tamanho: int = TAMANHO_BLOCO) -> list[Path]:
    """Grava `revisao_NN.txt` com as aceitas, em blocos de `tamanho`, na ordem de aceitação.

    Reexecutar refaz os arquivos e remove os blocos que deixaram de existir.
    """
    aceitas = ler_aceitas(pasta)
    blocos = [aceitas[i:i + tamanho] for i in range(0, len(aceitas), tamanho)]
    criados: list[Path] = []
    for k, registros in enumerate(blocos, 1):
        caminho = pasta / f"revisao_{k:02d}.txt"
        caminho.write_text(
            formatar_bloco(k, len(blocos), (k - 1) * tamanho + 1, registros, pasta.name),
            encoding="utf-8",
        )
        criados.append(caminho)
    for antigo in pasta.glob("revisao_*.txt"):
        if antigo not in criados:
            antigo.unlink()
    return criados

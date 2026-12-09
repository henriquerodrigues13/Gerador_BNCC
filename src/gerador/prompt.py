"""Monta as mensagens enviadas ao modelo, no formato do dataset (RF03, RNF03)."""

import hashlib
from pathlib import Path

VERSAO_PROMPT = "system_v1"
CAMINHO_SYSTEM = Path(__file__).resolve().parents[2] / "prompts" / f"{VERSAO_PROMPT}.txt"
DIFICULDADES = ("Fácil", "Moderado", "Difícil")


def carregar_system(caminho: Path = CAMINHO_SYSTEM) -> str:
    """Lê o texto de sistema do arquivo de versão (sem a quebra de linha final)."""
    return caminho.read_text(encoding="utf-8").strip()


def montar_mensagens(
    ano: int,
    codigo: str,
    texto: str,
    dificuldade: str,
    system: str | None = None,
) -> list[dict[str, str]]:
    """Devolve as mensagens `system` e `user` para uma questão."""
    if dificuldade not in DIFICULDADES:
        raise ValueError(f"dificuldade desconhecida: {dificuldade!r}")
    if system is None:
        system = carregar_system()
    usuario = (
        f"Gere 1 questão(ões) de matemática. Ano: {ano}º ano. "
        f"Habilidade: {codigo} — {texto}. Dificuldade: {dificuldade}."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": usuario},
    ]


def hash_prompt(system: str) -> str:
    """SHA-256 do texto de sistema. Gravado em cada tentativa, para provar qual prompt gerou a saída
    (recomendação do projeto de treino, PADROES_PROMPT_E_CONFIG_para_BNCC, seção 9.5)."""
    return hashlib.sha256(system.encode("utf-8")).hexdigest()

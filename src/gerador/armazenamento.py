"""Gravação e leitura dos registros em JSONL, em UTF-8 (RF07, RF08, RNF04)."""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Tentativa:
    """Uma chamada ao modelo para um item. Todos os campos são obrigatórios (RF08)."""

    item_id: str
    tentativa: int
    semente: int
    versao_prompt: str
    prompt_sha256: str
    modelo: str
    threads: int
    repeat_penalty: float
    max_tokens: int
    tempo_carga_s: float
    ram_base_mb: float
    tempo_resposta_s: float
    ram_pico_mb: float
    tokens_saida: int
    tokens_por_s: float | None
    json_puro: bool
    json_extraido: bool
    aceita: bool
    erro: str | None
    resposta_bruta: str


def criar_execucao(raiz: Path, prefixo: str, agora: datetime | None = None) -> Path:
    """Cria uma pasta nova `<prefixo>-AAAAMMDD-HHMMSS` dentro de `raiz`."""
    momento = (agora or datetime.now()).strftime("%Y%m%d-%H%M%S")
    pasta = raiz / f"{prefixo}-{momento}"
    pasta.mkdir(parents=True, exist_ok=False)
    return pasta


def anexar(caminho: Path, registro: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def gravar_tentativa(pasta: Path, tentativa: Tentativa) -> None:
    anexar(pasta / "tentativas.jsonl", asdict(tentativa))


def gravar_aceita(pasta: Path, registro: dict) -> None:
    anexar(pasta / "aceitas.jsonl", registro)


def ler_jsonl(caminho: Path) -> list[dict]:
    """Lê um JSONL. Uma última linha incompleta (queda durante a escrita) é ignorada.
    Linha inválida no meio do arquivo gera erro, porque indica corrupção."""
    if not caminho.exists():
        return []
    linhas = [l for l in caminho.read_text(encoding="utf-8").split("\n") if l.strip()]
    registros = []
    for n, linha in enumerate(linhas, 1):
        try:
            registros.append(json.loads(linha))
        except json.JSONDecodeError as e:
            if n == len(linhas):
                break
            raise ValueError(f"{caminho}: linha {n} inválida") from e
    return registros


def ler_tentativas(pasta: Path) -> list[dict]:
    return ler_jsonl(pasta / "tentativas.jsonl")


def ler_aceitas(pasta: Path) -> list[dict]:
    return ler_jsonl(pasta / "aceitas.jsonl")

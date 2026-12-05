"""Acesso ao modelo local (RNF02). Trocar o modelo é trocar `modelo.caminho` na configuração."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol

RAIZ = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ParamsGeracao:
    temperatura: float = 0.7
    top_p: float = 0.9
    repeat_penalty: float = 1.1
    max_tokens: int = 2048
    semente: int = 42


@dataclass(frozen=True)
class Geracao:
    texto: str
    tokens_saida: int


class Modelo(Protocol):
    def gerar(self, mensagens: list[dict[str, str]], params: ParamsGeracao) -> Geracao: ...


class ModeloLlama:
    """Modelo GGUF carregado com llama-cpp-python."""

    def __init__(
        self,
        caminho: Path,
        n_ctx: int = 4096,
        n_threads: int = 6,
        n_gpu_layers: int = 0,
        fabrica: Callable[..., Any] | None = None,
    ):
        if not caminho.is_file():
            raise FileNotFoundError(f"modelo não encontrado: {caminho}")
        if fabrica is None:
            # import tardio: os testes e o modelo simulado não precisam da biblioteca
            from llama_cpp import Llama
            fabrica = Llama
        self._llm = fabrica(
            model_path=str(caminho),
            n_ctx=n_ctx,
            n_threads=n_threads,
            n_gpu_layers=n_gpu_layers,
            verbose=False,
        )

    def gerar(self, mensagens: list[dict[str, str]], params: ParamsGeracao) -> Geracao:
        saida = self._llm.create_chat_completion(
            messages=mensagens,
            temperature=params.temperatura,
            top_p=params.top_p,
            repeat_penalty=params.repeat_penalty,
            max_tokens=params.max_tokens,
            seed=params.semente,
            stream=False,
        )
        return Geracao(
            texto=saida["choices"][0]["message"]["content"] or "",
            tokens_saida=saida["usage"]["completion_tokens"],
        )


def criar_modelo(secao: dict[str, Any], fabrica: Callable[..., Any] | None = None) -> ModeloLlama:
    """Cria o modelo a partir da seção `modelo` do config.yaml.

    Caminho relativo é resolvido a partir da raiz do projeto.
    """
    caminho = Path(secao["caminho"])
    if not caminho.is_absolute():
        caminho = RAIZ / caminho
    return ModeloLlama(
        caminho,
        n_ctx=secao.get("n_ctx", 4096),
        n_threads=secao.get("n_threads", 6),
        n_gpu_layers=secao.get("n_gpu_layers", 0),
        fabrica=fabrica,
    )

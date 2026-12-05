"""Medição de tempo e RAM de uma chamada ao modelo (RF08)."""

import threading
import time
from dataclasses import dataclass
from typing import Callable, Generic, TypeVar

import psutil

T = TypeVar("T")
MB = 1024**2


class PicoRAM:
    """Amostra a memória residente do processo em outra thread e guarda o maior valor."""

    def __init__(self, intervalo_s: float = 0.1):
        self._intervalo = intervalo_s
        self._proc = psutil.Process()
        self._fim = threading.Event()
        self._pico = 0
        self.mb = 0.0

    def __enter__(self):
        self._pico = self._proc.memory_info().rss
        self._fim.clear()
        self._thread = threading.Thread(target=self._amostrar, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._fim.set()
        self._thread.join()
        self.mb = round(self._pico / MB, 1)

    def _amostrar(self):
        while True:
            self._pico = max(self._pico, self._proc.memory_info().rss)
            if self._fim.wait(self._intervalo):
                return


@dataclass(frozen=True)
class Medida(Generic[T]):
    valor: T
    tempo_s: float
    ram_base_mb: float
    ram_pico_mb: float


def ram_atual_mb() -> float:
    return round(psutil.Process().memory_info().rss / MB, 1)


def medir(chamada: Callable[[], T]) -> Medida[T]:
    """Executa `chamada` e devolve o resultado com tempo e RAM (base e pico)."""
    base = ram_atual_mb()
    with PicoRAM() as ram:
        inicio = time.perf_counter()
        valor = chamada()
        tempo = time.perf_counter() - inicio
    return Medida(valor=valor, tempo_s=round(tempo, 2), ram_base_mb=base, ram_pico_mb=ram.mb)


def tokens_por_segundo(tokens: int, tempo_s: float) -> float | None:
    if tempo_s <= 0:
        return None
    return round(tokens / tempo_s, 2)

"""Cache em memória com tempo de vida, usado para as respostas da API real."""

from __future__ import annotations

import time
from typing import Generic, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    def __init__(self, ttl_s: float, max_itens: int = 256) -> None:
        self.ttl_s = ttl_s
        self.max_itens = max_itens
        self._dados: dict[str, tuple[float, T]] = {}

    def get(self, chave: str) -> T | None:
        item = self._dados.get(chave)
        if item is None:
            return None
        criado, valor = item
        if time.monotonic() - criado > self.ttl_s:
            self._dados.pop(chave, None)
            return None
        return valor

    def set(self, chave: str, valor: T) -> None:
        if len(self._dados) >= self.max_itens:
            mais_antigo = min(self._dados, key=lambda k: self._dados[k][0])
            self._dados.pop(mais_antigo, None)
        self._dados[chave] = (time.monotonic(), valor)

    def clear(self) -> None:
        self._dados.clear()

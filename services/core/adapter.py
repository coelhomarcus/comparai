"""Contrato que cada supermercado implementa para falar com a sua API real."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from .models import Produto

# Os sites reais recusam requisições sem um User-Agent de navegador.
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class UpstreamError(Exception):
    """A API real do supermercado falhou ou respondeu algo inesperado."""


class MarketAdapter(ABC):
    """Traduz uma busca por termo para a API real de um supermercado.

    Cada supermercado tem um formato próprio (GraphQL, turbo-stream do Remix,
    Algolia/Meilisearch, REST). O adapter isola essa diferença e devolve
    sempre uma lista de :class:`Produto`.
    """

    id: str
    nome: str

    @abstractmethod
    async def buscar(self, client: httpx.AsyncClient, termo: str, limite: int) -> list[Produto]:
        """Consulta a API real e devolve os produtos normalizados."""

    @staticmethod
    def _preco(valor: object) -> float | None:
        try:
            preco = float(valor)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
        return round(preco, 2) if preco > 0 else None

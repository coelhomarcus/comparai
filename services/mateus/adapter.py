"""Mateus (Mateus Mais): busca no índice de catálogo via ``priority/queries``.

O corpo segue o formato de ``docs/matheus_example0*.md`` (estilo Algolia), mas
com ``query=<termo>`` em vez de filtrar por seção.
"""

from __future__ import annotations

import json
from urllib.parse import urlencode

import httpx

from services.core.adapter import MarketAdapter, UpstreamError
from services.core.models import Produto

URL = "https://app.mateusmais.com.br/api/products/internal/v1/service/priority/queries"
INDICE = "SHOWCASE_catalog_product_api_index_PROD"
# Loja usada nas consultas: Supermercado Mateus Cohama (primeiro market_id dos exemplos).
LOJA = "2857c51e-ffc9-4365-b39a-0156cfc032b9"


class MateusAdapter(MarketAdapter):
    id = "mateus"
    nome = "Mateus"

    def montar_corpo(self, termo: str, limite: int) -> dict:
        filtros = [[f"market_id:{LOJA}"], ["for_sale:true"]]
        params = urlencode(
            {"query": termo, "hitsPerPage": limite, "facetFilters": json.dumps(filtros, separators=(",", ":"))}
        )
        return {
            "requests": [{"title": "Busca", "params": params, "indexName": INDICE}],
            "market_priority": {"market_ids": [LOJA]},
            "service": "meilisearch",
        }

    async def buscar(self, client: httpx.AsyncClient, termo: str, limite: int) -> list[Produto]:
        resp = await client.post(URL, json=self.montar_corpo(termo, limite))
        resp.raise_for_status()
        resultados = resp.json().get("results")
        if not resultados:
            raise UpstreamError("resposta do Mateus sem resultados")
        hits = resultados[0].get("hits") or []
        return [p for p in (self.converter(h) for h in hits) if p is not None][:limite]

    def converter(self, hit: dict) -> Produto | None:
        cheio = self._preco(hit.get("price"))
        promocional = self._preco(hit.get("sale_price"))
        preco = promocional or cheio
        if preco is None:
            return None
        return Produto(
            id=str(hit.get("id") or hit.get("objectID")),
            nome=hit["name"],
            marca=(hit.get("brand") or "").title() or None,
            preco=preco,
            preco_original=cheio if cheio and cheio > preco else None,
            disponivel=bool(hit.get("for_sale")) and (hit.get("amount_in_stock") or 0) > 0,
            imagem=hit.get("small_image") or hit.get("image"),
            url=None,  # a API não expõe um link público do produto
        )

"""Carrefour Mercado: site em Remix, busca em ``/busca/<termo>.data`` (turbo-stream)."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from services.core.adapter import MarketAdapter, UpstreamError
from services.core.models import Produto

from .turbo_stream import decode

BASE = "https://mercado.carrefour.com.br"
ROTA_BUSCA = "routes/busca.$term"


class CarrefourAdapter(MarketAdapter):
    id = "carrefour"
    nome = "Carrefour"

    async def buscar(self, client: httpx.AsyncClient, termo: str, limite: int) -> list[Produto]:
        # A rota documentada (busca.data?term=...) responde com um redirect
        # para /busca/<termo>; consultamos o destino final diretamente.
        resp = await client.get(f"{BASE}/busca/{quote(termo)}.data")
        resp.raise_for_status()
        arvore = decode(resp.text)
        rota = arvore.get(ROTA_BUSCA) if isinstance(arvore, dict) else None
        if not rota or "data" not in rota:
            raise UpstreamError("resposta do Carrefour sem dados de busca")
        produtos = rota["data"].get("products") or []
        return [p for p in (self.converter(p) for p in produtos) if p is not None][:limite]

    def converter(self, item: dict) -> Produto | None:
        skus = item.get("items") or []
        if not skus:
            return None
        sku = skus[0]
        oferta = ((sku.get("bestSeller") or {}).get("commertialOffer")) or {}
        preco = self._preco(oferta.get("Price"))
        if preco is None:
            return None
        lista = self._preco(oferta.get("ListPrice"))
        extra: dict = {}
        if sku.get("measurementUnit") == "kg":
            # Vendido por peso: Price/ListPrice são por kg; calculatedPrice e
            # calculatedListPrice são o valor da unidade aproximada (ex.: banana
            # "Aprox. 600g": R$ 6,29/kg -> R$ 3,77). O site mostra os dois.
            por_kg = preco
            preco = self._preco(oferta.get("calculatedPrice")) or por_kg
            lista = self._preco(oferta.get("calculatedListPrice"))
            extra = {
                "quantidade": round(preco / por_kg, 3),
                "unidade_medida": "kg",
                "preco_unitario": por_kg,
                "peso_variavel": True,
            }
        imagens = sku.get("images") or []
        return Produto(
            id=str(item.get("productId")),
            nome=item.get("productName") or sku.get("name"),
            marca=item.get("brand"),
            preco=preco,
            preco_original=lista if lista and lista > preco else None,
            disponivel=(oferta.get("AvailableQuantity") or 0) > 0,
            imagem=imagens[0].get("imageUrl") if imagens else None,
            url=f"{BASE}{item['link']}" if item.get("link") else None,
            **extra,
        )

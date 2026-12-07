"""Pão de Açúcar (GPA): API de busca REST ``/pa/search/search``."""

from __future__ import annotations

import httpx

from services.core.adapter import MarketAdapter, UpstreamError
from services.core.models import Produto

URL = "https://api.vendas.gpa.digital/pa/search/search"
IMAGENS = "https://static.paodeacucar.com"
LOJA = 461  # loja de referência usada pelo site para visitantes sem CEP


class PaoDeAcucarAdapter(MarketAdapter):
    id = "paodeacucar"
    nome = "Pão de Açúcar"

    async def buscar(self, client: httpx.AsyncClient, termo: str, limite: int) -> list[Produto]:
        corpo = {
            "terms": termo,
            "page": 1,
            "sortBy": "relevance",
            "resultsPerPage": limite,
            "allowRedirect": True,
            "storeId": LOJA,
            "department": "ecom",
            "customerPlus": True,
            "partner": "linx",
        }
        resp = await client.post(URL, json=corpo)
        resp.raise_for_status()
        dados = resp.json()
        if "products" not in dados:
            raise UpstreamError("resposta do Pão de Açúcar sem produtos")
        return [p for p in (self.converter(p) for p in dados["products"]) if p is not None][:limite]

    def converter(self, item: dict) -> Produto | None:
        preco = self._preco(item.get("price"))
        if preco is None:
            return None
        de = self._preco(item.get("priceFrom") or item.get("listPrice"))
        imagens = item.get("productImages") or []
        imagem = imagens[0] if imagens else None
        if imagem and imagem.startswith("/"):
            imagem = IMAGENS + imagem
        return Produto(
            id=str(item.get("id")),
            nome=item["name"],
            marca=(item.get("brand") or "").title() or None,
            preco=preco,
            preco_original=de if de and de > preco else None,
            disponivel=bool(item.get("stock", True)),
            imagem=imagem,
            url=item.get("urlDetails"),
            # "Peso variável" no site: o preço é do pacote aproximado do nome (ex.: 800g).
            peso_variavel=bool(item.get("variableWeight")),
        )

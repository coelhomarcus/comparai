"""Atacadão: loja VTEX FastStore, busca via GraphQL (``ProductsQuery``)."""

from __future__ import annotations

import json

import httpx

from services.core.adapter import MarketAdapter, UpstreamError
from services.core.models import Produto

URL = "https://www.atacadao.com.br/api/graphql"
# Canal de vendas e região da loja usada nas consultas (vem da rota em docs/referencias/apis-reais/atacadao.md).
CANAL = {"salesChannel": "1", "seller": "atacadaobr60", "regionId": "U1cjYXRhY2FkYW9icjYw"}


class AtacadaoAdapter(MarketAdapter):
    id = "atacadao"
    nome = "Atacadão"

    async def buscar(self, client: httpx.AsyncClient, termo: str, limite: int) -> list[Produto]:
        variaveis = {
            "first": limite,
            "after": "0",
            "sort": "score_desc",
            "term": termo,
            "selectedFacets": [
                {"key": "channel", "value": json.dumps(CANAL, separators=(",", ":"))},
                {"key": "locale", "value": "pt-BR"},
            ],
        }
        resp = await client.get(
            URL,
            params={"operationName": "ProductsQuery", "variables": json.dumps(variaveis, separators=(",", ":"))},
        )
        resp.raise_for_status()
        corpo = resp.json()
        if corpo.get("errors"):
            raise UpstreamError(corpo["errors"][0].get("message", "erro GraphQL"))
        edges = corpo["data"]["search"]["products"]["edges"]
        return [p for p in (self.converter(e["node"]) for e in edges) if p is not None][:limite]

    def converter(self, node: dict) -> Produto | None:
        ofertas = (node.get("offers") or {}).get("offers") or []
        # O Atacadão tem preço de varejo (1 unidade) e de atacado (caixa).
        # Para comparar com os outros mercados usamos o preço de 1 unidade.
        varejo = min(ofertas, key=lambda o: o.get("minQuantity") or 1, default=None)
        preco = self._preco(varejo.get("price")) if varejo else None
        if preco is None:
            return None
        lista = self._preco(varejo.get("listPrice"))
        imagens = node.get("image") or []
        extra: dict = {}
        if node.get("measurementUnit") == "kg":
            # Vendido por peso: o preço da API é por kg e unitMultiplier é o peso
            # aproximado de uma unidade (ex.: banana, 1 un ≈ 0,15 kg). O site mostra
            # "R$ 6,98/kg" e "R$ 1,05 – 1un / Aprox. 150g".
            peso = float(node.get("unitMultiplier") or 1)
            extra = {"quantidade": peso, "unidade_medida": "kg", "preco_unitario": preco, "peso_variavel": True}
            preco = round(preco * peso, 2)
            lista = round(lista * peso, 2) if lista else None
        return Produto(
            id=str(node.get("id") or node.get("sku")),
            nome=node["name"],
            marca=(node.get("brand") or {}).get("brandName"),
            preco=preco,
            preco_original=lista if lista and lista > preco else None,
            disponivel=True,  # a busca só devolve produtos com oferta ativa
            imagem=imagens[0]["url"] if imagens else None,
            url=f"https://www.atacadao.com.br/{node['slug']}/p" if node.get("slug") else None,
            **extra,
        )

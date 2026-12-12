"""Mateus (Mateus Mais): busca no índice de catálogo via ``priority/queries``.

O corpo segue o formato de ``docs/referencias/apis-reais/mateus-exemplo-*.md`` (estilo Algolia), mas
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
SITE = "https://mateusmais.com.br"
# measure_type da API -> (unidade, fator para kg ou L)
MEDIDAS = {"G": ("kg", 0.001), "KG": ("kg", 1.0), "ML": ("L", 0.001), "L": ("L", 1.0)}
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
        id_produto = str(hit.get("objectID") or hit.get("id"))
        loja = hit.get("market_id") or LOJA
        quantidade, unidade, por_kg = self._medida(hit, preco)
        return Produto(
            id=id_produto,
            nome=hit["name"],
            marca=(hit.get("brand") or "").title() or None,
            preco=preco,
            preco_original=cheio if cheio and cheio > preco else None,
            disponivel=bool(hit.get("for_sale")) and (hit.get("amount_in_stock") or 0) > 0,
            imagem=hit.get("small_image") or hit.get("image"),
            # A API não traz o link; o site monta a rota /produtos/<loja>/<objectID>.
            url=f"{SITE}/produtos/{loja}/{id_produto}",
            quantidade=quantidade,
            unidade_medida=unidade,
            preco_unitario=por_kg,
            peso_variavel=bool(hit.get("is_bulk")),
        )

    @staticmethod
    def _medida(hit: dict, preco: float) -> tuple[float | None, str | None, float | None]:
        """Quanto o preço compra.

        * Granel (``is_bulk``): o preço é de uma porção de ``bulk_portion`` gramas
          (ex.: queijo, 220 g por R$ 16,48 = R$ 74,90/kg).
        * Embalado: ``measure`` + ``measure_type`` (500 G, 2 L...).
        """
        if hit.get("is_bulk"):
            porcao_g = hit.get("bulk_portion") or 0
            if porcao_g > 0:
                kg = porcao_g / 1000
                return kg, "kg", round(preco / kg, 2)
            return None, None, None
        unidade_fator = MEDIDAS.get(str(hit.get("measure_type") or "").upper())
        medida = hit.get("measure") or 0
        if unidade_fator and medida > 0:
            unidade, fator = unidade_fator
            return round(medida * fator, 6), unidade, None
        return None, None, None

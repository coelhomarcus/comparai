"""Consolidação das respostas dos supermercados em uma única lista comparável."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Literal

Ordem = Literal["preco", "preco_unitario", "mercado", "nome"]

# "5kg", "1 Kg", "500g", "900 ml", "2L", "1,5 litro" ...
_MEDIDA = re.compile(
    r"(?:(\d+)\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|quilos?|g|gr|gramas?|mg|l|lts?|litros?|ml)\b",
    re.IGNORECASE,
)
_UNIDADES = {
    "kg": ("kg", 1.0), "quilo": ("kg", 1.0), "quilos": ("kg", 1.0),
    "g": ("kg", 0.001), "gr": ("kg", 0.001), "grama": ("kg", 0.001), "gramas": ("kg", 0.001),
    "mg": ("kg", 0.000001),
    "l": ("L", 1.0), "lt": ("L", 1.0), "lts": ("L", 1.0), "litro": ("L", 1.0), "litros": ("L", 1.0),
    "ml": ("L", 0.001),
}


def extrair_medida(nome: str) -> tuple[float, str] | None:
    """Extrai a quantidade total do nome do produto, em kg ou L.

    >>> extrair_medida("Arroz Tipo 1 Prato Fino 5kg")
    (5.0, 'kg')
    >>> extrair_medida("Leite UHT 12 x 1L")
    (12.0, 'L')
    """
    achados = list(_MEDIDA.finditer(nome))
    if not achados:
        return None
    m = achados[-1]  # a última medida costuma ser a da embalagem
    multiplicador = int(m.group(1)) if m.group(1) else 1
    valor = float(m.group(2).replace(",", "."))
    unidade, fator = _UNIDADES[m.group(3).lower()]
    total = valor * fator * multiplicador
    return (round(total, 6), unidade) if total > 0 else None


def _preco_unitario(item: dict[str, Any]) -> tuple[float | None, str | None]:
    """Preço por kg ou L, na ordem de confiança:

    1. informado pela API (produtos vendidos por peso);
    2. calculado com a quantidade informada pela API (``quantidade`` + ``unidade_medida``);
    3. calculado com a medida escrita no nome ("Arroz 5kg").
    """
    unidade = item.get("unidade_medida")
    if item.get("preco_unitario") and unidade:
        return item["preco_unitario"], unidade
    if item.get("quantidade") and unidade:
        return round(item["preco"] / item["quantidade"], 2), unidade
    medida = extrair_medida(item.get("nome", ""))
    if medida:
        quantidade, unidade = medida
        return round(item["preco"] / quantidade, 2), unidade
    return None, None


def _chave_nome(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def consolidar(
    respostas: list[tuple[str, str, list[dict[str, Any]]]],
    ordenar: Ordem = "preco",
) -> dict[str, Any]:
    """Junta os produtos de todos os mercados, calcula preço por kg/L e ordena.

    ``respostas`` é uma lista de ``(servico_id, nome_do_mercado, produtos)``.
    """
    produtos: list[dict[str, Any]] = []
    por_mercado: dict[str, dict[str, Any]] = {}

    for servico_id, mercado, itens in respostas:
        precos = []
        for item in itens:
            preco_unitario, unidade = _preco_unitario(item)
            produtos.append(
                {**item, "servico_id": servico_id, "mercado": mercado,
                 "preco_unitario": preco_unitario, "unidade_medida": unidade}
            )
            if item.get("disponivel", True):
                precos.append(item["preco"])
        por_mercado[servico_id] = {
            "mercado": mercado,
            "quantidade": len(itens),
            "menor_preco": min(precos) if precos else None,
            "preco_medio": round(sum(precos) / len(precos), 2) if precos else None,
        }

    chaves = {
        "preco": lambda p: (not p.get("disponivel", True), p["preco"]),
        "preco_unitario": lambda p: (
            not p.get("disponivel", True), p["preco_unitario"] is None, p["preco_unitario"] or 0, p["preco"]
        ),
        "mercado": lambda p: (p["mercado"], p["preco"]),
        "nome": lambda p: _chave_nome(p.get("nome", "")),
    }
    produtos.sort(key=chaves[ordenar])

    disponiveis = [p for p in produtos if p.get("disponivel", True)]
    melhor = min(disponiveis, key=lambda p: p["preco"]) if disponiveis else None
    return {"produtos": produtos, "melhor_oferta": melhor, "por_mercado": por_mercado}

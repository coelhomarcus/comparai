"""Decodificador do formato *turbo-stream* usado pelo Remix (``*.data``).

O Carrefour devolve a página de busca como um vetor JSON "achatado": objetos
viram ``{"_<i>": <j>}``, onde ``i`` é o índice da chave e ``j`` o índice do
valor dentro do próprio vetor. Números negativos são valores especiais.
Este módulo reconstrói a árvore de objetos original.
"""

from __future__ import annotations

import json
from typing import Any

_ESPECIAIS: dict[int, Any] = {
    -1: None,  # undefined
    -2: None,  # null
    -3: None,  # hole
    -4: None,  # NaN
    -5: None,  # +Infinity
    -6: None,  # -Infinity
    -7: None,  # -0 / indefinido
}
# Marcadores de tipos especiais (Date, Promise, RegExp, Map, Set...). Não são
# usados nos campos que lemos, então são mantidos como estão.
_TIPOS = {"D", "P", "Y", "R", "E", "S", "M", "Z", "N"}


def decode(texto: str) -> Any:
    vetor = json.loads(texto)
    if not isinstance(vetor, list) or not vetor:
        raise ValueError("turbo-stream vazio ou inválido")
    memo: dict[int, Any] = {}

    def valor(i: int) -> Any:
        if i < 0:
            return _ESPECIAIS.get(i)
        if i in memo:
            return memo[i]
        bruto = vetor[i]
        if isinstance(bruto, dict):
            obj: dict[str, Any] = {}
            memo[i] = obj
            for chave, j in bruto.items():
                obj[vetor[int(chave[1:])]] = valor(j)
            return obj
        if isinstance(bruto, list):
            if bruto and isinstance(bruto[0], str) and bruto[0] in _TIPOS:
                return bruto
            lista: list[Any] = []
            memo[i] = lista
            lista.extend(valor(j) for j in bruto)
            return lista
        return bruto

    return valor(0)

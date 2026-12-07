"""Grava um snapshot local de produtos de cada supermercado a partir das APIs reais.

Uso: ``python -m tools.record_snapshots [--termos arroz feijão ...]``

O snapshot permite rodar os serviços sem internet (``--fonte snapshot``) e é a
reserva do modo ``auto`` quando a API real falha ou demora demais.
"""

from __future__ import annotations

import argparse
import asyncio

import httpx

from common import settings
from services import get_adapter
from services.core.adapter import BROWSER_HEADERS
from services.core.models import Produto
from services.core.snapshot import Snapshot

TERMOS_PADRAO = [
    "arroz", "feijão", "café", "leite", "açúcar", "macarrão", "óleo de soja",
    "farinha de trigo", "sabão em pó", "papel higiênico", "biscoito", "manteiga",
    "refrigerante", "sal", "detergente", "molho de tomate", "achocolatado", "ovos",
    "banana", "queijo mussarela", "carne moída",
]


async def gravar(servico_id: str, termos: list[str], por_termo: int) -> None:
    adapter = get_adapter(servico_id)
    produtos: list[Produto] = []
    async with httpx.AsyncClient(headers=BROWSER_HEADERS, timeout=15, follow_redirects=True) as client:
        for termo in termos:
            try:
                achados = await adapter.buscar(client, termo, por_termo)
                produtos.extend(achados)
                print(f"  {adapter.nome:<14} {termo:<18} {len(achados):>3} produtos")
            except Exception as exc:  # noqa: BLE001 - só registra e segue
                print(f"  {adapter.nome:<14} {termo:<18} FALHOU: {exc!r}")
            await asyncio.sleep(0.5)  # educado com o site real
    if produtos:
        caminho = Snapshot.salvar(servico_id, produtos)
        print(f"{adapter.nome}: {len({p.id for p in produtos})} produtos em {caminho}")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--termos", nargs="+", default=TERMOS_PADRAO)
    parser.add_argument("--por-termo", type=int, default=15)
    parser.add_argument("--servicos", nargs="+", default=list(settings.SERVICES))
    args = parser.parse_args()
    await asyncio.gather(*(gravar(s, args.termos, args.por_termo) for s in args.servicos))


if __name__ == "__main__":
    asyncio.run(main())

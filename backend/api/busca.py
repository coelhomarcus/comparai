"""API do cliente: busca de produtos e lista de mercados."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

router = APIRouter(prefix="/api", tags=["cliente"])


@router.get("/busca")
async def buscar(
    request: Request,
    termo: str = Query(..., min_length=1, max_length=80, description="Produto procurado, ex.: arroz 5kg"),
    limite: int = Query(10, ge=1, le=30, description="Produtos por supermercado"),
    ordenar: str = Query("preco", pattern="^(preco|preco_unitario|mercado|nome)$"),
    fallback: bool = Query(True, description="Usar o último resultado salvo quando um serviço falhar"),
    servicos: str | None = Query(None, description="Lista separada por vírgula (padrão: todos)"),
):
    alvo = [s.strip() for s in servicos.split(",") if s.strip()] if servicos else None
    return await request.app.state.aggregator.buscar(
        termo.strip(), limite=limite, ordenar=ordenar, usar_fallback=fallback, servicos=alvo  # type: ignore[arg-type]
    )


@router.get("/mercados")
async def mercados(request: Request) -> list[dict]:
    """Mercados comparados (nome e cor), para o site do cliente montar a tela."""
    return [{"id": c.info.id, "nome": c.info.nome, "cor": c.info.cor} for c in request.app.state.clientes.values()]

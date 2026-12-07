"""API administrativa: registro de eventos (falhas, tempos, retries, circuito) e métricas."""

from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Query, Request

router = APIRouter(prefix="/api/admin", tags=["painel: eventos"])


@router.get("/eventos")
async def listar(
    request: Request,
    desde: int = Query(0, ge=0, description="Só eventos com seq maior que este"),
    limite: int = Query(200, ge=1, le=1000),
    servico: str | None = None,
) -> list[dict[str, Any]]:
    return request.app.state.eventos.listar(desde=desde, limite=limite, servico=servico)


@router.delete("/eventos")
async def limpar(request: Request) -> dict:
    request.app.state.eventos.limpar()
    return {"eventos": "limpos"}


def _percentil(valores: list[float], p: float) -> float | None:
    if not valores:
        return None
    ordenados = sorted(valores)
    k = max(0, min(len(ordenados) - 1, round(p / 100 * (len(ordenados) - 1))))
    return round(ordenados[k], 1)


@router.get("/metricas")
async def metricas(request: Request) -> dict[str, Any]:
    """Resumo por serviço das tentativas registradas desde o último ``DELETE /api/admin/eventos``."""
    por_servico: dict[str, dict[str, Any]] = defaultdict(lambda: defaultdict(int))
    tempos: dict[str, list[float]] = defaultdict(list)
    for e in request.app.state.eventos.todos():
        if e["tipo"] == "chamada":
            m = por_servico[e["servico"]]
            m["tentativas"] += 1
            m[e["resultado"]] += 1
            if e["resultado"] == "sucesso":
                tempos[e["servico"]].append(e["tempo_ms"])
        elif e["tipo"] == "retry":
            por_servico[e["servico"]]["retries"] += 1
        elif e["tipo"] == "circuito" and e["para"] == "aberto":
            por_servico[e["servico"]]["circuito_abriu"] += 1

    saida = {}
    for sid, m in por_servico.items():
        t = tempos[sid]
        saida[sid] = {
            **m,
            "tempo_medio_ms": round(statistics.fmean(t), 1) if t else None,
            "tempo_p95_ms": _percentil(t, 95),
            "taxa_sucesso": round(m["sucesso"] / m["tentativas"], 3) if m["tentativas"] else None,
        }
    return saida

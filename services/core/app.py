"""Fábrica da aplicação FastAPI de um serviço de supermercado.

Todos os supermercados expõem exatamente a mesma interface REST:

* ``GET  /api/produtos?nome=arroz&limite=20`` – busca de produtos;
* ``GET  /health``                            – verificação de disponibilidade;
* ``GET  /admin/falhas``                      – configuração atual de falhas;
* ``PUT  /admin/falhas``                      – ativa uma falha simulada;
* ``DELETE /admin/falhas``                    – volta ao funcionamento normal.

O que muda entre eles é só o :class:`MarketAdapter` que fala com a API real.
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from common import settings

from .adapter import BROWSER_HEADERS, MarketAdapter, UpstreamError
from .faults import FalhaSimulada, FaultInjector
from .models import ConfigFalha, Produto, RespostaErro, RespostaProdutos
from .snapshot import Snapshot, normalizar
from .ttl_cache import TTLCache

Fonte = Literal["auto", "ao_vivo", "snapshot"]

log = logging.getLogger("servico")


def create_service_app(
    adapter: MarketAdapter,
    fonte: Fonte = "auto",
    falha_inicial: ConfigFalha | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    """Cria o app de um supermercado.

    ``fonte`` decide de onde vêm os produtos:

    * ``ao_vivo``  – sempre da API real do supermercado;
    * ``snapshot`` – sempre do snapshot local (modo offline);
    * ``auto``     – da API real, caindo para o snapshot se ela falhar.
    """

    faults = FaultInjector(falha_inicial)
    cache: TTLCache[list[Produto]] = TTLCache(settings.UPSTREAM_CACHE_TTL_S)
    snapshot = Snapshot.carregar(adapter.id) if fonte != "ao_vivo" else None
    if fonte == "snapshot" and snapshot is None:
        raise SystemExit(
            f"[{adapter.id}] sem snapshot local. Rode: python -m tools.record_snapshots"
        )
    estatisticas = {"requisicoes": 0, "falhas_simuladas": 0, "erros_upstream": 0}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        client = http_client or httpx.AsyncClient(
            headers=BROWSER_HEADERS,
            timeout=httpx.Timeout(settings.UPSTREAM_TIMEOUT_S),
            follow_redirects=True,
        )
        app.state.http = client
        yield
        if http_client is None:
            await client.aclose()

    app = FastAPI(
        title=f"Serviço {adapter.nome}",
        description=f"Serviço independente que consulta a API real do {adapter.nome}.",
        lifespan=lifespan,
    )

    def _erro(status_code: int, status: str, mensagem: str) -> JSONResponse:
        corpo = RespostaErro(
            servico=adapter.nome, servico_id=adapter.id, status=status, erro=mensagem  # type: ignore[arg-type]
        )
        return JSONResponse(corpo.model_dump(), status_code=status_code)

    async def _buscar(client: httpx.AsyncClient, termo: str, limite: int) -> tuple[list[Produto], str]:
        if fonte == "snapshot":
            return snapshot.buscar(termo, limite), "snapshot"  # type: ignore[union-attr]

        chave = f"{normalizar(termo)}|{limite}"
        guardado = cache.get(chave)
        if guardado is not None:
            return guardado, "cache"
        try:
            produtos = await adapter.buscar(client, termo, limite)
        except (httpx.HTTPError, UpstreamError, ValueError, KeyError, TypeError) as exc:
            estatisticas["erros_upstream"] += 1
            log.warning("[%s] API real falhou: %r", adapter.id, exc)
            if snapshot is not None:
                return snapshot.buscar(termo, limite), "snapshot"
            raise UpstreamError(f"API do {adapter.nome} falhou: {type(exc).__name__}") from exc
        cache.set(chave, produtos)
        return produtos, "ao_vivo"

    @app.get("/", include_in_schema=False)
    async def raiz() -> dict:
        return {
            "servico": adapter.nome,
            "servico_id": adapter.id,
            "fonte": fonte,
            "endpoints": ["/api/produtos?nome=arroz", "/health", "/admin/falhas"],
        }

    @app.get("/api/produtos", response_model=RespostaProdutos, responses={502: {"model": RespostaErro}, 503: {"model": RespostaErro}})
    async def produtos(
        request: Request,
        nome: str = Query(..., min_length=1, max_length=80, description="Termo de busca"),
        limite: int = Query(20, ge=1, le=50),
    ):
        inicio = time.perf_counter()
        estatisticas["requisicoes"] += 1
        try:
            await faults.aplicar()
            itens, origem = await _buscar(request.app.state.http, nome.strip(), limite)
        except FalhaSimulada as exc:
            estatisticas["falhas_simuladas"] += 1
            status = "indisponivel" if exc.status_code == 503 else "erro"
            return _erro(exc.status_code, status, exc.mensagem)
        except UpstreamError as exc:
            return _erro(502, "erro", str(exc))

        return RespostaProdutos(
            servico=adapter.nome,
            servico_id=adapter.id,
            termo=nome,
            origem=origem,  # type: ignore[arg-type]
            tempo_ms=round((time.perf_counter() - inicio) * 1000, 1),
            total=len(itens),
            produtos=itens,
        )

    @app.get("/health")
    async def health():
        try:
            await faults.aplicar()
        except FalhaSimulada as exc:
            return _erro(exc.status_code, "indisponivel", exc.mensagem)
        return {"servico_id": adapter.id, "status": "ok", "fonte": fonte}

    @app.get("/admin/falhas")
    async def ver_falhas() -> dict:
        return {"servico_id": adapter.id, "falha": faults.estado(), "estatisticas": estatisticas}

    @app.put("/admin/falhas")
    async def configurar_falhas(config: ConfigFalha) -> dict:
        faults.configurar(config)
        log.info("[%s] falha configurada: %s", adapter.id, config.model_dump())
        return {"servico_id": adapter.id, "falha": faults.estado()}

    @app.delete("/admin/falhas")
    async def resetar_falhas() -> dict:
        faults.resetar()
        log.info("[%s] voltou ao funcionamento normal", adapter.id)
        return {"servico_id": adapter.id, "falha": faults.estado()}

    @app.delete("/admin/cache")
    async def limpar_cache() -> dict:
        cache.clear()
        return {"servico_id": adapter.id, "cache": "limpo"}

    app.state.faults = faults
    if http_client is not None:  # permite usar o app sem lifespan (testes)
        app.state.http = http_client
    return app

"""Fábrica do backend (servidor da aplicação)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from common import settings
from common.settings import ServiceInfo

from .aggregator import Aggregator
from .api import routers
from .event_log import EventLog
from .resilience import CircuitBreaker, RetryPolicy
from .service_client import ServiceClient


@dataclass(frozen=True)
class BackendConfig:
    """Parâmetros de tolerância a falhas (padrões em ``common/settings.py``)."""

    timeout_s: float = settings.SERVICE_TIMEOUT_S
    connect_timeout_s: float = settings.SERVICE_CONNECT_TIMEOUT_S
    prazo_total_s: float = settings.SERVICE_DEADLINE_S
    retry_max_tentativas: int = settings.RETRY_MAX_ATTEMPTS
    retry_espera_base_s: float = settings.RETRY_BASE_DELAY_S
    retry_espera_maxima_s: float = settings.RETRY_MAX_DELAY_S
    cb_limite_falhas: int = settings.CB_FAILURE_THRESHOLD
    cb_tempo_aberto_s: float = settings.CB_OPEN_SECONDS
    fallback_ttl_s: float = settings.FALLBACK_CACHE_TTL_S
    arquivo_eventos: str | None = os.path.join(settings.LOG_DIR, "eventos.jsonl")


def create_app(
    config: BackendConfig | None = None,
    servicos: dict[str, ServiceInfo] | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    config = config or BackendConfig()
    servicos = servicos or settings.SERVICES
    eventos = EventLog(config.arquivo_eventos)
    retry = RetryPolicy(
        max_tentativas=config.retry_max_tentativas,
        espera_base_s=config.retry_espera_base_s,
        espera_maxima_s=config.retry_espera_maxima_s,
    )

    def ao_mudar_circuito(servico: str, de: str, para: str, motivo: str) -> None:
        eventos.registrar("circuito", servico, de=de, para=para, motivo=motivo)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Um único cliente HTTP com pool de conexões, compartilhado por todas as
        # buscas: reaproveita conexões keep-alive com os serviços.
        http = http_client or httpx.AsyncClient(
            limits=httpx.Limits(max_connections=200, max_keepalive_connections=40)
        )
        clientes = {
            info.id: ServiceClient(
                info=info,
                http=http,
                eventos=eventos,
                breaker=CircuitBreaker(
                    info.id, config.cb_limite_falhas, config.cb_tempo_aberto_s, ouvinte=ao_mudar_circuito
                ),
                retry=retry,
                timeout_s=config.timeout_s,
                connect_timeout_s=config.connect_timeout_s,
                prazo_total_s=config.prazo_total_s,
            )
            for info in servicos.values()
        }
        app.state.http = http
        app.state.clientes = clientes
        app.state.aggregator = Aggregator(clientes, eventos, config.fallback_ttl_s)
        yield
        if http_client is None:
            await http.aclose()
        eventos.fechar()

    app = FastAPI(
        title="Comparaí – Backend",
        description="Agregador de preços de supermercados com timeout, retry e circuit breaker.",
        version="2.0",
        lifespan=lifespan,
    )
    # O frontend roda em outro processo/porta: libera o acesso via CORS.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    for router in routers:
        app.include_router(router)

    app.state.config = config
    app.state.eventos = eventos

    @app.get("/health", tags=["status"])
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/admin/config", tags=["painel: eventos"])
    async def ver_config() -> dict:
        return {k: v for k, v in config.__dict__.items() if k != "arquivo_eventos"}

    return app

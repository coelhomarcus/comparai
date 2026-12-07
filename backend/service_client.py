"""Cliente de um serviço de supermercado com timeout, retry e circuit breaker.

Fluxo de uma chamada::

    circuito permite?  ── não ──▶ resultado "circuito_aberto" (nem toca na rede)
          │ sim
          ▼
    tentativa 1..N (cada uma com timeout, todas dentro do prazo total)
          │  sucesso ──▶ breaker.registrar_sucesso()  ──▶ resultado "sucesso"
          │  falha repetível e ainda há tentativas ──▶ espera (backoff) e repete
          ▼
    breaker.registrar_falha() ──▶ resultado "timeout" | "indisponivel" | "erro"

Cada tentativa é registrada no :class:`EventLog`.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from common.settings import ServiceInfo

from .event_log import EventLog
from .resilience import CircuitBreaker, RetryPolicy

StatusServico = Literal["sucesso", "timeout", "indisponivel", "erro", "circuito_aberto"]


@dataclass
class ResultadoServico:
    servico_id: str
    nome: str
    status: StatusServico
    tempo_ms: float
    tentativas: int
    circuito: str
    produtos: list[dict[str, Any]] = field(default_factory=list)
    origem: str | None = None  # ao_vivo | cache | snapshot (origem dos dados no serviço)
    mensagem: str | None = None
    http_status: int | None = None
    fallback: dict[str, Any] | None = None  # preenchido quando o backend usa o cache

    @property
    def ok(self) -> bool:
        return self.status == "sucesso"

    def para_json(self) -> dict[str, Any]:
        return {
            "id": self.servico_id,
            "nome": self.nome,
            "status": self.status,
            "tempo_ms": round(self.tempo_ms, 1),
            "tentativas": self.tentativas,
            "circuito": self.circuito,
            "origem": self.origem,
            "total": len(self.produtos),
            "mensagem": self.mensagem,
            "http_status": self.http_status,
            "fallback": self.fallback,
        }


@dataclass
class _Tentativa:
    tipo: str  # sucesso | timeout | erro_conexao | erro_http | resposta_invalida
    tempo_ms: float
    http_status: int | None = None
    corpo: dict[str, Any] | None = None
    erro: str | None = None


class ServiceClient:
    def __init__(
        self,
        info: ServiceInfo,
        http: httpx.AsyncClient,
        eventos: EventLog,
        breaker: CircuitBreaker,
        retry: RetryPolicy,
        timeout_s: float,
        connect_timeout_s: float,
        prazo_total_s: float,
    ) -> None:
        self.info = info
        self.http = http
        self.eventos = eventos
        self.breaker = breaker
        self.retry = retry
        self.timeout_s = timeout_s
        self.connect_timeout_s = connect_timeout_s
        self.prazo_total_s = prazo_total_s

    @property
    def url(self) -> str:
        return self.info.url

    async def buscar(self, termo: str, limite: int, id_requisicao: str) -> ResultadoServico:
        inicio = time.perf_counter()

        if not self.breaker.permite_chamada():
            espera = self.breaker.segundos_para_teste()
            self.eventos.registrar(
                "chamada", self.info.id, id_requisicao=id_requisicao, termo=termo, tentativa=0,
                resultado="circuito_aberto", tempo_ms=0.0, http_status=None,
                erro="chamada bloqueada pelo circuit breaker", circuito=self.breaker.estado,
                disponivel=False,
            )
            return ResultadoServico(
                self.info.id, self.info.nome, "circuito_aberto", 0.0, 0, self.breaker.estado,
                mensagem=(
                    f"circuito aberto: {self.info.nome} teve falhas seguidas; "
                    f"nova tentativa em {espera:.0f} s" if espera is not None
                    else "circuito aberto: teste de recuperação em andamento"
                ),
            )

        # No estado meio-aberto só existe UMA chamada de teste, sem repetições.
        max_tentativas = 1 if self.breaker.estado == "meio_aberto" else self.retry.max_tentativas
        prazo = inicio + self.prazo_total_s
        tentativa = 0
        ultima: _Tentativa | None = None

        while True:
            tentativa += 1
            restante = prazo - time.perf_counter()
            ultima = await self._tentar(termo, limite, min(self.timeout_s, max(restante, 0.05)))
            self._registrar(id_requisicao, termo, tentativa, ultima)
            if ultima.tipo == "sucesso":
                break
            if tentativa >= max_tentativas or not self.retry.deve_repetir(ultima.tipo, ultima.http_status, tentativa):
                break
            espera = self.retry.espera(tentativa)
            if time.perf_counter() + espera >= prazo:
                break
            self.eventos.registrar(
                "retry", self.info.id, id_requisicao=id_requisicao, termo=termo,
                proxima_tentativa=tentativa + 1, espera_ms=round(espera * 1000),
                motivo=ultima.erro or ultima.tipo,
            )
            await asyncio.sleep(espera)

        tempo_ms = (time.perf_counter() - inicio) * 1000
        if ultima.tipo == "sucesso":
            self.breaker.registrar_sucesso()
            corpo = ultima.corpo or {}
            return ResultadoServico(
                self.info.id, self.info.nome, "sucesso", tempo_ms, tentativa, self.breaker.estado,
                produtos=corpo.get("produtos", []), origem=corpo.get("origem"), http_status=200,
            )

        self.breaker.registrar_falha(ultima.erro or ultima.tipo)
        status: StatusServico
        if ultima.tipo == "timeout":
            status = "timeout"
        elif ultima.tipo == "erro_conexao" or ultima.http_status == 503:
            status = "indisponivel"
        else:
            status = "erro"
        return ResultadoServico(
            self.info.id, self.info.nome, status, tempo_ms, tentativa, self.breaker.estado,
            mensagem=ultima.erro, http_status=ultima.http_status,
        )

    async def _tentar(self, termo: str, limite: int, timeout_s: float) -> _Tentativa:
        inicio = time.perf_counter()

        def ms() -> float:
            return (time.perf_counter() - inicio) * 1000

        timeout = httpx.Timeout(timeout_s, connect=min(self.connect_timeout_s, timeout_s))
        try:
            # asyncio.timeout garante o limite TOTAL da tentativa (o timeout do
            # httpx é por operação de leitura/escrita).
            async with asyncio.timeout(timeout_s):
                resp = await self.http.get(
                    f"{self.url}/api/produtos", params={"nome": termo, "limite": limite}, timeout=timeout
                )
        except (TimeoutError, httpx.TimeoutException) as exc:
            if isinstance(exc, httpx.ConnectTimeout):
                return _Tentativa("erro_conexao", ms(), erro="tempo de conexão esgotado")
            return _Tentativa("timeout", ms(), erro=f"sem resposta em {timeout_s:.1f} s")
        except httpx.TransportError as exc:
            return _Tentativa("erro_conexao", ms(), erro=f"falha de conexão: {type(exc).__name__}")

        if resp.status_code != 200:
            try:
                detalhe = resp.json().get("erro")
            except ValueError:
                detalhe = None
            return _Tentativa("erro_http", ms(), resp.status_code, erro=detalhe or f"HTTP {resp.status_code}")
        try:
            corpo = resp.json()
            if not isinstance(corpo.get("produtos"), list):
                raise ValueError("campo 'produtos' ausente")
        except ValueError as exc:
            return _Tentativa("resposta_invalida", ms(), 200, erro=f"resposta inválida: {exc}")
        return _Tentativa("sucesso", ms(), 200, corpo=corpo)

    def _registrar(self, id_requisicao: str, termo: str, tentativa: int, t: _Tentativa) -> None:
        self.eventos.registrar(
            "chamada", self.info.id, id_requisicao=id_requisicao, termo=termo, tentativa=tentativa,
            resultado=t.tipo, tempo_ms=round(t.tempo_ms, 1), http_status=t.http_status, erro=t.erro,
            circuito=self.breaker.estado, disponivel=t.tipo == "sucesso",
        )

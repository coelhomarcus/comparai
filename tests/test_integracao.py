"""Integração backend + 4 serviços via REST, com falhas simuladas.

Os serviços usam um adapter falso (sem internet) e conversam com o backend
pelo protocolo HTTP de verdade, roteado em memória por um transporte httpx.
Um serviço "desligado" é simulado recusando a conexão (``httpx.ConnectError``).
"""

from __future__ import annotations

import asyncio

import httpx
import pytest

from backend.app import BackendConfig, create_app
from common.settings import ServiceInfo
from services.core.adapter import MarketAdapter
from services.core.app import create_service_app
from services.core.models import Produto

IDS = ["s1", "s2", "s3", "s4"]
INFOS = {sid: ServiceInfo(sid, f"Mercado {sid}", 6000 + i, "#000") for i, sid in enumerate(IDS)}


class AdapterFalso(MarketAdapter):
    def __init__(self, sid: str, preco: float) -> None:
        self.id, self.nome, self.preco = sid, f"Mercado {sid}", preco

    async def buscar(self, client, termo, limite):
        return [Produto(id=f"{self.id}-1", nome=f"{termo} 1kg", preco=self.preco)]


class Roteador(httpx.AsyncBaseTransport):
    """Encaminha cada porta para o app ASGI do serviço correspondente."""

    def __init__(self, apps: dict[int, object]) -> None:
        self.transportes = {porta: httpx.ASGITransport(app=app) for porta, app in apps.items()}
        self.desligados: set[int] = set()

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        porta = request.url.port
        if porta in self.desligados or porta not in self.transportes:
            raise httpx.ConnectError("conexão recusada", request=request)
        return await self.transportes[porta].handle_async_request(request)


@pytest.fixture
async def sistema():
    servicos = {sid: create_service_app(AdapterFalso(sid, 10.0 + i), fonte="ao_vivo", http_client=httpx.AsyncClient())
                for i, sid in enumerate(IDS)}
    roteador = Roteador({INFOS[sid].porta: app for sid, app in servicos.items()})
    http = httpx.AsyncClient(transport=roteador)
    config = BackendConfig(
        timeout_s=0.5, connect_timeout_s=0.2, prazo_total_s=1.0, retry_max_tentativas=3,
        retry_espera_base_s=0.01, retry_espera_maxima_s=0.02, cb_limite_falhas=3,
        cb_tempo_aberto_s=0.3, fallback_ttl_s=60, arquivo_eventos=None,
    )
    backend = create_app(config, servicos=INFOS, http_client=http)
    async with backend.router.lifespan_context(backend):
        cliente = httpx.AsyncClient(transport=httpx.ASGITransport(app=backend), base_url="http://backend")
        yield cliente, servicos, roteador
        await cliente.aclose()
    await http.aclose()


async def buscar(cliente, **params):
    resp = await cliente.get("/api/busca", params={"termo": "arroz", **params})
    assert resp.status_code == 200
    return resp.json()


def status_de(r, sid):
    return next(s for s in r["servicos"] if s["id"] == sid)


async def test_servico_expoe_contrato_rest(sistema):
    _, servicos, _ = sistema
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=servicos["s1"]), base_url="http://s") as c:
        r = (await c.get("/api/produtos", params={"nome": "arroz"})).json()
    assert r["servico"] == "Mercado s1" and r["status"] == "sucesso" and r["produtos"][0]["preco"] == 10.0


async def test_funcionamento_normal_consolida_os_quatro(sistema):
    cliente, _, _ = sistema
    r = await buscar(cliente)
    assert r["resumo"]["responderam"] == 4 and not r["resumo"]["parcial"]
    assert [p["servico_id"] for p in r["produtos"]] == IDS  # ordenado por preço
    assert r["melhor_oferta"]["servico_id"] == "s1"


async def test_servico_desligado_gera_resultado_parcial_com_retry(sistema):
    cliente, _, roteador = sistema
    roteador.desligados.add(INFOS["s2"].porta)
    r = await buscar(cliente, fallback="false")
    s2 = status_de(r, "s2")
    assert r["resumo"]["parcial"] and r["resumo"]["responderam"] == 3
    assert s2["status"] == "indisponivel" and s2["tentativas"] == 3


async def test_atraso_maior_que_timeout_vira_timeout_sem_retry(sistema):
    cliente, servicos, _ = sistema
    await_put = httpx.AsyncClient(transport=httpx.ASGITransport(app=servicos["s3"]), base_url="http://s")
    await await_put.put("/admin/falhas", json={"atraso_ms": 2000})
    r = await buscar(cliente, fallback="false")
    s3 = status_de(r, "s3")
    assert s3["status"] == "timeout" and s3["tentativas"] == 1
    assert r["tempo_total_ms"] < 1500  # não esperou os 2 s do serviço lento
    await await_put.aclose()


async def test_circuit_breaker_abre_bloqueia_e_recupera(sistema):
    cliente, servicos, _ = sistema
    admin = httpx.AsyncClient(transport=httpx.ASGITransport(app=servicos["s4"]), base_url="http://s")
    await admin.put("/admin/falhas", json={"modo": "indisponivel"})
    for _ in range(3):
        r = await buscar(cliente, fallback="false")
    assert status_de(r, "s4")["circuito"] == "aberto"

    r = await buscar(cliente, fallback="false")
    assert status_de(r, "s4")["status"] == "circuito_aberto"  # bloqueado sem chamar o serviço
    feitas = (await admin.get("/admin/falhas")).json()["estatisticas"]["requisicoes"]

    await admin.delete("/admin/falhas")  # serviço volta
    await asyncio.sleep(0.35)  # espera o tempo do circuito aberto
    r = await buscar(cliente, fallback="false")
    s4 = status_de(r, "s4")
    assert s4["status"] == "sucesso" and s4["circuito"] == "fechado"
    assert (await admin.get("/admin/falhas")).json()["estatisticas"]["requisicoes"] == feitas + 1

    eventos = (await cliente.get("/api/admin/eventos")).json()
    transicoes = [(e["de"], e["para"]) for e in eventos if e["tipo"] == "circuito"]
    assert transicoes == [("fechado", "aberto"), ("aberto", "meio_aberto"), ("meio_aberto", "fechado")]
    await admin.aclose()


async def test_fallback_usa_ultimo_resultado_bom(sistema):
    cliente, _, roteador = sistema
    await buscar(cliente)
    roteador.desligados.add(INFOS["s1"].porta)
    r = await buscar(cliente)
    s1 = status_de(r, "s1")
    assert s1["status"] == "indisponivel" and s1["fallback"]["origem"] == "cache_backend"
    assert any(p["servico_id"] == "s1" for p in r["produtos"])


async def test_recuperacao_sem_reiniciar_backend(sistema):
    cliente, _, roteador = sistema
    roteador.desligados.add(INFOS["s2"].porta)
    assert status_de(await buscar(cliente, fallback="false"), "s2")["status"] == "indisponivel"
    roteador.desligados.clear()
    assert status_de(await buscar(cliente, fallback="false"), "s2")["status"] == "sucesso"


async def test_painel_de_servicos_e_proxy_de_falhas(sistema):
    cliente, _, roteador = sistema
    resp = await cliente.put("/api/admin/servicos/s1/falhas", json={"modo": "intermitente", "taxa_erro": 1})
    assert resp.status_code == 200 and resp.json()["falha"]["modo"] == "intermitente"
    roteador.desligados.add(INFOS["s2"].porta)
    situacao = {s["id"]: s for s in (await cliente.get("/api/admin/servicos")).json()}
    assert situacao["s1"]["falha"]["modo"] == "intermitente"
    assert situacao["s2"]["processo"] == "fora_do_ar"
    assert (await cliente.put("/api/admin/servicos/s2/falhas", json={})).status_code == 502


async def test_buscas_simultaneas(sistema):
    cliente, _, _ = sistema
    respostas = await asyncio.gather(*(buscar(cliente) for _ in range(20)))
    assert all(r["resumo"]["responderam"] == 4 for r in respostas)


async def test_api_do_cliente_separada_da_administrativa(sistema):
    cliente, _, _ = sistema
    mercados = (await cliente.get("/api/mercados")).json()
    assert [m["id"] for m in mercados] == IDS and all("cor" in m for m in mercados)
    r = await buscar(cliente)
    assert all("cor" in s for s in r["servicos"])
    # rotas antigas não existem mais: o controle de falhas só está sob /api/admin
    assert (await cliente.get("/api/servicos")).status_code == 404
    assert (await cliente.put("/api/servicos/s1/falhas", json={})).status_code == 404


async def test_normalizar_tudo(sistema):
    cliente, servicos, _ = sistema
    await cliente.put("/api/admin/servicos/s1/falhas", json={"modo": "indisponivel"})
    for _ in range(3):
        await buscar(cliente, fallback="false")
    assert (await cliente.post("/api/admin/servicos/normalizar")).json() == {sid: "normal" for sid in IDS}
    situacao = {s["id"]: s for s in (await cliente.get("/api/admin/servicos")).json()}
    assert situacao["s1"]["falha"]["modo"] == "normal" and situacao["s1"]["circuito"]["estado"] == "fechado"
    assert status_de(await buscar(cliente), "s1")["status"] == "sucesso"

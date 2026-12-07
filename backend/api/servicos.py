"""API administrativa (painel de controle): situação dos serviços, circuit
breakers e controle das falhas simuladas. O site do cliente não usa estas rotas."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import APIRouter, Body, HTTPException, Request

router = APIRouter(prefix="/api/admin/servicos", tags=["painel: serviços"])

TIMEOUT_ADMIN = httpx.Timeout(1.0)


def _cliente(request: Request, servico_id: str):
    cliente = request.app.state.clientes.get(servico_id)
    if cliente is None:
        raise HTTPException(404, f"serviço '{servico_id}' não existe")
    return cliente


async def _situacao(cliente, http: httpx.AsyncClient) -> dict[str, Any]:
    """Pergunta ao serviço (pela rota de administração) se o processo está no ar."""
    try:
        resp = await http.get(f"{cliente.url}/admin/falhas", timeout=TIMEOUT_ADMIN)
        resp.raise_for_status()
        dados = resp.json()
        processo, falha, estatisticas = "no_ar", dados.get("falha"), dados.get("estatisticas")
    except httpx.HTTPError:
        processo, falha, estatisticas = "fora_do_ar", None, None
    return {
        "id": cliente.info.id,
        "nome": cliente.info.nome,
        "cor": cliente.info.cor,
        "url": cliente.url,
        "processo": processo,
        "falha": falha,
        "estatisticas_servico": estatisticas,
        "circuito": cliente.breaker.resumo(),
    }


@router.get("")
async def listar(request: Request) -> list[dict[str, Any]]:
    http = request.app.state.http
    return await asyncio.gather(*(_situacao(c, http) for c in request.app.state.clientes.values()))


@router.post("/normalizar")
async def normalizar_todos(request: Request) -> dict:
    """Remove as falhas simuladas de todos os serviços e fecha todos os circuitos."""
    http = request.app.state.http

    async def um(cliente) -> tuple[str, str]:
        cliente.breaker.resetar()
        try:
            await http.delete(f"{cliente.url}/admin/falhas", timeout=TIMEOUT_ADMIN)
            return cliente.info.id, "normal"
        except httpx.HTTPError:
            return cliente.info.id, "fora_do_ar"

    resultado = dict(await asyncio.gather(*(um(c) for c in request.app.state.clientes.values())))
    request.app.state.eventos.registrar("simulacao", None, acao="NORMALIZAR", config=resultado)
    return resultado


@router.get("/{servico_id}")
async def detalhar(request: Request, servico_id: str) -> dict[str, Any]:
    return await _situacao(_cliente(request, servico_id), request.app.state.http)


async def _repassar(request: Request, servico_id: str, metodo: str, corpo: dict | None = None) -> dict:
    cliente = _cliente(request, servico_id)
    try:
        resp = await request.app.state.http.request(
            metodo, f"{cliente.url}/admin/falhas", json=corpo, timeout=TIMEOUT_ADMIN
        )
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"{cliente.info.nome} não respondeu: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise HTTPException(resp.status_code, resp.json())
    request.app.state.eventos.registrar("simulacao", servico_id, acao=metodo, config=corpo)
    return resp.json()


@router.put("/{servico_id}/falhas")
async def configurar_falha(request: Request, servico_id: str, config: dict = Body(...)) -> dict:
    """Repassa a configuração de falha ao serviço (``PUT /admin/falhas`` dele)."""
    return await _repassar(request, servico_id, "PUT", config)


@router.delete("/{servico_id}/falhas")
async def remover_falha(request: Request, servico_id: str) -> dict:
    return await _repassar(request, servico_id, "DELETE")


@router.post("/{servico_id}/circuito/reset")
async def resetar_circuito(request: Request, servico_id: str) -> dict:
    cliente = _cliente(request, servico_id)
    cliente.breaker.resetar()
    return {"id": servico_id, "circuito": cliente.breaker.resumo()}

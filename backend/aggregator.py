"""Agregador: consulta os supermercados em paralelo e consolida o resultado.

As chamadas são feitas ao mesmo tempo (``asyncio.gather``), então o tempo total
da busca é próximo do serviço MAIS LENTO, não da soma. Uma falha em um serviço
nunca derruba a busca: cada serviço devolve um :class:`ResultadoServico` com o
seu próprio status, e o usuário recebe o que estiver disponível (resultado
parcial / degradação controlada).
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime
from typing import Any

from services.core.snapshot import normalizar
from services.core.ttl_cache import TTLCache

from .consolidation import Ordem, consolidar
from .event_log import EventLog
from .service_client import ResultadoServico, ServiceClient


class Aggregator:
    def __init__(self, clientes: dict[str, ServiceClient], eventos: EventLog, ttl_fallback_s: float) -> None:
        self.clientes = clientes
        self.eventos = eventos
        # Último resultado bom de cada (serviço, termo): reserva quando o serviço falha.
        self._ultimo_bom: TTLCache[tuple[float, ResultadoServico]] = TTLCache(ttl_fallback_s, max_itens=2000)

    async def buscar(
        self,
        termo: str,
        limite: int = 10,
        ordenar: Ordem = "preco",
        usar_fallback: bool = True,
        servicos: list[str] | None = None,
    ) -> dict[str, Any]:
        id_requisicao = uuid.uuid4().hex[:8]
        inicio = time.perf_counter()
        alvos = [c for sid, c in self.clientes.items() if servicos is None or sid in servicos]

        resultados: list[ResultadoServico] = await asyncio.gather(
            *(c.buscar(termo, limite, id_requisicao) for c in alvos)
        )

        for r in resultados:
            chave = f"{r.servico_id}|{normalizar(termo)}|{limite}"
            if r.ok:
                self._ultimo_bom.set(chave, (time.time(), r))
            elif usar_fallback and (guardado := self._ultimo_bom.get(chave)):
                quando, antigo = guardado
                r.produtos = antigo.produtos
                r.origem = antigo.origem
                r.fallback = {
                    "origem": "cache_backend",
                    "salvo_em": datetime.fromtimestamp(quando).astimezone().isoformat(timespec="seconds"),
                    "idade_s": round(time.time() - quando),
                }
                self.eventos.registrar(
                    "fallback", r.servico_id, id_requisicao=id_requisicao, termo=termo,
                    motivo=r.status, idade_s=r.fallback["idade_s"],
                )

        consolidado = consolidar(
            [(r.servico_id, r.nome, r.produtos) for r in resultados if r.ok or r.fallback], ordenar
        )
        responderam = [r for r in resultados if r.ok]
        falharam = [r for r in resultados if not r.ok]
        tempo_total = (time.perf_counter() - inicio) * 1000

        self.eventos.registrar(
            "busca", None, id_requisicao=id_requisicao, termo=termo, tempo_ms=round(tempo_total, 1),
            responderam=len(responderam), falharam=[r.servico_id for r in falharam],
            total_produtos=len(consolidado["produtos"]),
            servicos=[
                {"id": r.servico_id, "status": r.status, "tempo_ms": round(r.tempo_ms, 1),
                 "tentativas": r.tentativas, "fallback": bool(r.fallback)}
                for r in resultados
            ],
        )
        return {
            "id_requisicao": id_requisicao,
            "termo": termo,
            "data_hora": datetime.now().astimezone().isoformat(timespec="seconds"),
            "tempo_total_ms": round(tempo_total, 1),
            "resumo": {
                "servicos_consultados": len(resultados),
                "responderam": len(responderam),
                "falharam": len(falharam),
                "parcial": bool(falharam),
                "com_fallback": sum(1 for r in falharam if r.fallback),
                "total_produtos": len(consolidado["produtos"]),
            },
            "servicos": [{**r.para_json(), "cor": self.clientes[r.servico_id].info.cor} for r in resultados],
            **consolidado,
        }

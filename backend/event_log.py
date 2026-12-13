"""Registro de falhas e tempos de resposta – seção 6.6 do enunciado.

Cada tentativa de chamada a um serviço vira um evento com: serviço, data/hora,
tempo de resposta, resultado (sucesso, timeout, erro de conexão, erro HTTP,
circuito aberto), número da tentativa (retry), estado do circuito e se o
serviço estava disponível. Os eventos ficam:

* em memória (os últimos N), para o painel de controle (``GET /api/admin/eventos``);
* em ``logs/eventos.jsonl`` (uma linha JSON por evento), para análise dos experimentos.
"""

from __future__ import annotations

import itertools
import json
import logging
import os
import threading
from collections import deque
from datetime import datetime
from typing import Any

log = logging.getLogger("backend.eventos")


class EventLog:
    def __init__(self, arquivo: str | None, capacidade: int = 1000) -> None:
        self._eventos: deque[dict[str, Any]] = deque(maxlen=capacidade)
        self._seq = itertools.count(1)
        self._lock = threading.Lock()
        self._arquivo = None
        if arquivo:
            os.makedirs(os.path.dirname(arquivo), exist_ok=True)
            self._arquivo = open(arquivo, "a", encoding="utf-8", buffering=1)  # noqa: SIM115

    def registrar(self, tipo: str, servico: str | None, **dados: Any) -> dict[str, Any]:
        evento = {
            "seq": next(self._seq),
            "data_hora": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            "tipo": tipo,
            "servico": servico,
            **dados,
        }
        with self._lock:
            self._eventos.append(evento)
            if self._arquivo:
                self._arquivo.write(json.dumps(evento, ensure_ascii=False) + "\n")
        log.info(self._linha(evento))
        return evento

    def listar(self, desde: int = 0, limite: int = 200, servico: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if self._eventos and desde > self._eventos[-1]["seq"]:
                desde = 0  # o cliente veio de uma execução anterior do backend
            itens = [e for e in self._eventos if e["seq"] > desde and (servico is None or e["servico"] == servico)]
        return itens[-limite:]

    def todos(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._eventos)

    def limpar(self) -> None:
        with self._lock:
            self._eventos.clear()

    def fechar(self) -> None:
        if self._arquivo:
            self._arquivo.close()

    @staticmethod
    def _linha(e: dict[str, Any]) -> str:
        if e["tipo"] == "circuito":
            return f"[{e['servico']}] circuito {e['de']} -> {e['para']}: {e['motivo']}"
        if e["tipo"] == "chamada":
            extra = f" HTTP {e['http_status']}" if e.get("http_status") else ""
            erro = f" ({e['erro']})" if e.get("erro") else ""
            return (
                f"[{e['servico']}] tentativa {e['tentativa']} '{e['termo']}': "
                f"{e['resultado']}{extra} em {e['tempo_ms']:.0f} ms{erro}"
            )
        return f"[{e.get('servico') or '-'}] {e['tipo']}: " + json.dumps(
            {k: v for k, v in e.items() if k not in {'seq', 'data_hora', 'tipo', 'servico'}}, ensure_ascii=False
        )

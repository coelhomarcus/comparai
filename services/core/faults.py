"""Simulação controlada de falhas (seção 7 do enunciado).

Cada serviço tem um ``FaultInjector`` que pode ser reconfigurado em tempo de
execução por ``PUT /admin/falhas``. Os modos são:

* ``normal``        – responde normalmente;
* ``indisponivel``  – responde HTTP 503 na hora (serviço fora do ar);
* ``sem_resposta``  – aceita a conexão e nunca responde (o backend precisa de timeout);
* ``intermitente``  – falha (HTTP 500) com probabilidade ``taxa_erro``.

``atraso_ms`` soma um atraso artificial a qualquer modo, e ``duracao_s`` faz
a falha expirar sozinha (indisponibilidade temporária seguida de recuperação).
"""

from __future__ import annotations

import asyncio
import random
import time

from .models import ConfigFalha

SEM_RESPOSTA_SEGUNDOS = 300


class FalhaSimulada(Exception):
    def __init__(self, status_code: int, mensagem: str) -> None:
        super().__init__(mensagem)
        self.status_code = status_code
        self.mensagem = mensagem


class FaultInjector:
    def __init__(self, config: ConfigFalha | None = None) -> None:
        self._config = config or ConfigFalha()
        self._expira_em: float | None = None
        self._rng = random.Random()

    @property
    def config(self) -> ConfigFalha:
        self._expirar_se_necessario()
        return self._config

    def estado(self) -> dict:
        cfg = self.config
        restante = None
        if self._expira_em is not None:
            restante = round(max(0.0, self._expira_em - time.monotonic()), 1)
        return {**cfg.model_dump(), "restante_s": restante}

    def configurar(self, config: ConfigFalha) -> None:
        self._config = config
        self._expira_em = time.monotonic() + config.duracao_s if config.duracao_s else None

    def resetar(self) -> None:
        self.configurar(ConfigFalha())

    def _expirar_se_necessario(self) -> None:
        if self._expira_em is not None and time.monotonic() >= self._expira_em:
            self._config = ConfigFalha()
            self._expira_em = None

    async def aplicar(self) -> None:
        """Executada antes de atender uma requisição. Pode atrasar ou falhar."""
        cfg = self.config
        if cfg.atraso_ms:
            await asyncio.sleep(cfg.atraso_ms / 1000)

        if cfg.modo == "indisponivel":
            raise FalhaSimulada(503, "serviço indisponível (falha simulada)")
        if cfg.modo == "sem_resposta":
            # Segura a conexão aberta sem responder: só um timeout do lado do
            # backend consegue se livrar desta chamada.
            await asyncio.sleep(SEM_RESPOSTA_SEGUNDOS)
            raise FalhaSimulada(504, "serviço não respondeu (falha simulada)")
        if cfg.modo == "intermitente" and self._rng.random() < cfg.taxa_erro:
            raise FalhaSimulada(500, "erro interno intermitente (falha simulada)")

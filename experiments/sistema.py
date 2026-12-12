"""Controle do sistema durante os experimentos.

O script sobe os 4 serviços e o backend como processos separados (iguais ao
``start.py``), o que permite derrubar e religar um serviço de verdade nos
experimentos 3 e 6. Tudo é acessado pela mesma API REST usada pelo frontend.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from common import settings

RAIZ = Path(__file__).resolve().parent.parent
RELATORIO = RAIZ / "docs" / "relatorio"
DADOS = RELATORIO / "dados"
FIGURAS = RELATORIO / "figuras"
LOGS = RAIZ / "logs"
BACKEND = f"http://127.0.0.1:{settings.BACKEND_PORT}"

# Termos usados nos experimentos (todos existem nos 4 mercados).
TERMOS = ["arroz", "feijão", "café", "leite", "açúcar", "macarrão", "óleo de soja", "biscoito", "manteiga", "sal"]


def porta_ocupada(porta: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", porta)) == 0


class Sistema:
    def __init__(self, fonte: str = "auto") -> None:
        self.fonte = fonte
        self.processos: dict[str, subprocess.Popen] = {}
        self.http = httpx.Client(timeout=30)

    # ------------------------------------------------------------ processos
    def _subir(self, nome: str, modulo: str, *args: str) -> None:
        LOGS.mkdir(exist_ok=True)
        log = open(LOGS / f"experimento-{nome}.log", "a")  # noqa: SIM115
        self.processos[nome] = subprocess.Popen(
            [sys.executable, "-m", modulo, *args], cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )

    def _esperar_porta(self, porta: int, aberta: bool = True, limite_s: float = 15) -> None:
        fim = time.time() + limite_s
        while time.time() < fim:
            if porta_ocupada(porta) == aberta:
                return
            time.sleep(0.1)
        raise RuntimeError(f"porta {porta} não ficou {'aberta' if aberta else 'livre'}")

    def iniciar(self) -> None:
        portas = [s.porta for s in settings.SERVICES.values()] + [settings.BACKEND_PORT]
        ocupadas = [p for p in portas if porta_ocupada(p)]
        if ocupadas:
            raise SystemExit(
                f"Portas em uso: {ocupadas}. Encerre o start.py antes de rodar os experimentos "
                "(o script sobe o próprio sistema para poder derrubar serviços)."
            )
        for sid in settings.SERVICES:
            self.iniciar_servico(sid, esperar=False)
        self._subir("backend", "backend")
        for p in portas:
            self._esperar_porta(p)

    def iniciar_servico(self, sid: str, esperar: bool = True) -> None:
        self._subir(sid, f"services.{sid}", "--fonte", self.fonte)
        if esperar:
            self._esperar_porta(settings.SERVICES[sid].porta)

    def derrubar_servico(self, sid: str) -> None:
        """Mata o processo do serviço (a porta passa a recusar conexões)."""
        proc = self.processos.pop(sid)
        proc.terminate()
        proc.wait(timeout=5)
        self._esperar_porta(settings.SERVICES[sid].porta, aberta=False)

    def encerrar(self) -> None:
        for proc in self.processos.values():
            proc.terminate()
        for proc in self.processos.values():
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        self.http.close()

    def __enter__(self) -> "Sistema":
        self.iniciar()
        return self

    def __exit__(self, *_: object) -> None:
        self.encerrar()

    # ------------------------------------------------------------ API REST
    def buscar(self, termo: str, **params: Any) -> dict[str, Any]:
        params = {"termo": termo, "limite": 10, **params}
        return self.http.get(f"{BACKEND}/api/busca", params=params).json()

    def falha(self, sid: str, **config: Any) -> None:
        self.http.put(f"{BACKEND}/api/admin/servicos/{sid}/falhas", json=config).raise_for_status()

    def resetar_circuitos(self) -> None:
        for sid in settings.SERVICES:
            self.http.post(f"{BACKEND}/api/admin/servicos/{sid}/circuito/reset")

    def normalizar(self) -> None:
        """Remove falhas simuladas e fecha todos os circuitos."""
        for sid in settings.SERVICES:
            self.http.delete(f"{BACKEND}/api/admin/servicos/{sid}/falhas")
        self.resetar_circuitos()

    def limpar_cache_servicos(self) -> None:
        for info in settings.SERVICES.values():
            self.http.delete(f"{info.url}/admin/cache")

    def requisicoes_recebidas(self, sid: str) -> int:
        """Quantas requisições de busca o próprio serviço recebeu."""
        info = settings.SERVICES[sid]
        try:
            return self.http.get(f"{info.url}/admin/falhas", timeout=1).json()["estatisticas"]["requisicoes"]
        except httpx.HTTPError:
            return -1

    def eventos(self, desde: int = 0) -> list[dict[str, Any]]:
        return self.http.get(f"{BACKEND}/api/admin/eventos", params={"desde": desde, "limite": 1000}).json()

    def ultimo_seq(self) -> int:
        ev = self.http.get(f"{BACKEND}/api/admin/eventos", params={"limite": 1}).json()
        return ev[-1]["seq"] if ev else 0

    def aquecer(self) -> None:
        """Faz uma busca de cada termo para deixar a resposta da API real no cache dos serviços."""
        for termo in TERMOS:
            self.buscar(termo)

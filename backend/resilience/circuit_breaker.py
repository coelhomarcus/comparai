"""Circuit Breaker (disjuntor) por serviço – seção 6.4 do enunciado.

Máquina de estados::

            falhas seguidas >= limite
  FECHADO ─────────────────────────────▶ ABERTO
     ▲                                     │
     │ teste ok                            │ passou o tempo de espera
     │                                     ▼
     └──────────────────────────────── MEIO_ABERTO
                 teste falhou ──▶ volta para ABERTO (novo tempo de espera)

* **fechado**: chamadas passam normalmente; falhas seguidas são contadas.
* **aberto**: chamadas são bloqueadas na hora, sem tocar na rede.
* **meio_aberto**: depois de ``tempo_aberto_s``, deixa passar UMA chamada de
  teste. Se ela der certo o circuito fecha; se falhar, abre de novo.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

Estado = Literal["fechado", "aberto", "meio_aberto"]
OuvinteTransicao = Callable[[str, "Estado", "Estado", str], None]


@dataclass
class Transicao:
    instante: float  # time.time()
    de: Estado
    para: Estado
    motivo: str


@dataclass
class CircuitBreaker:
    nome: str
    limite_falhas: int = 3
    tempo_aberto_s: float = 15.0
    relogio: Callable[[], float] = time.monotonic
    ouvinte: OuvinteTransicao | None = None

    estado: Estado = "fechado"
    falhas_seguidas: int = 0
    aberto_em: float | None = None
    teste_em_andamento: bool = False
    chamadas_bloqueadas: int = 0
    vezes_aberto: int = 0
    historico: list[Transicao] = field(default_factory=list)

    # ------------------------------------------------------------------ consulta
    def permite_chamada(self) -> bool:
        """Decide se uma chamada pode ser feita agora (e reserva o teste)."""
        if self.estado == "aberto":
            if self.relogio() - (self.aberto_em or 0) >= self.tempo_aberto_s:
                self._mudar("meio_aberto", "tempo de espera terminou: liberando uma chamada de teste")
            else:
                self.chamadas_bloqueadas += 1
                return False
        if self.estado == "meio_aberto":
            if self.teste_em_andamento:
                self.chamadas_bloqueadas += 1
                return False
            self.teste_em_andamento = True
        return True

    def segundos_para_teste(self) -> float | None:
        if self.estado != "aberto" or self.aberto_em is None:
            return None
        return max(0.0, self.tempo_aberto_s - (self.relogio() - self.aberto_em))

    # ------------------------------------------------------------------ resultado
    def registrar_sucesso(self) -> None:
        self.falhas_seguidas = 0
        if self.estado == "meio_aberto":
            self.teste_em_andamento = False
            self._mudar("fechado", "chamada de teste respondeu: serviço recuperado")

    def registrar_falha(self, motivo: str = "falha") -> None:
        self.falhas_seguidas += 1
        if self.estado == "meio_aberto":
            self.teste_em_andamento = False
            self._abrir(f"chamada de teste falhou ({motivo})")
        elif self.estado == "fechado" and self.falhas_seguidas >= self.limite_falhas:
            self._abrir(f"{self.falhas_seguidas} falhas seguidas (última: {motivo})")

    def liberar_teste(self) -> None:
        """Desfaz a reserva do teste quando a chamada nem chegou a acontecer."""
        self.teste_em_andamento = False

    def resetar(self) -> None:
        self.falhas_seguidas = 0
        self.teste_em_andamento = False
        if self.estado != "fechado":
            self._mudar("fechado", "reset manual")

    # ------------------------------------------------------------------ interno
    def _abrir(self, motivo: str) -> None:
        self.aberto_em = self.relogio()
        self.vezes_aberto += 1
        self._mudar("aberto", motivo)

    def _mudar(self, para: Estado, motivo: str) -> None:
        de = self.estado
        if de == para:
            return
        self.estado = para
        if para == "fechado":
            self.aberto_em = None
        self.historico.append(Transicao(time.time(), de, para, motivo))
        del self.historico[:-50]
        if self.ouvinte:
            self.ouvinte(self.nome, de, para, motivo)

    def resumo(self) -> dict:
        espera = self.segundos_para_teste()
        return {
            "estado": self.estado,
            "falhas_seguidas": self.falhas_seguidas,
            "limite_falhas": self.limite_falhas,
            "tempo_aberto_s": self.tempo_aberto_s,
            "proximo_teste_em_s": round(espera, 1) if espera is not None else None,
            "chamadas_bloqueadas": self.chamadas_bloqueadas,
            "vezes_aberto": self.vezes_aberto,
            "historico": [
                {"instante": t.instante, "de": t.de, "para": t.para, "motivo": t.motivo}
                for t in self.historico[-10:]
            ],
        }

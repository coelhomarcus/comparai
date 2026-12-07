"""Política de nova tentativa (retry) – seção 6.3 do enunciado.

Quando repetir:
  * erro de conexão (serviço recusou/derrubou a conexão);
  * HTTP 500, 502, 503 ou 504 (falha transitória do lado do serviço).

Quando NÃO repetir:
  * timeout: o serviço está lento; repetir dobraria a espera do usuário e a
    carga sobre um serviço que já está sobrecarregado;
  * HTTP 4xx: erro da própria requisição, repetir daria o mesmo resultado;
  * circuito aberto: o disjuntor já decidiu não chamar.

Quantas vezes: no máximo ``max_tentativas`` (padrão 3 = 1 original + 2 repetições),
sempre limitadas ao prazo total do serviço. Intervalo: espera exponencial
(0,2 s, 0,4 s, ...) com jitter de ±25 % para que vários clientes não repitam
todos no mesmo instante.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

STATUS_REPETIVEIS = frozenset({500, 502, 503, 504})


@dataclass(frozen=True)
class RetryPolicy:
    max_tentativas: int = 3
    espera_base_s: float = 0.2
    espera_maxima_s: float = 1.0
    jitter: float = 0.25

    def deve_repetir(self, tipo_falha: str, http_status: int | None, tentativa: int) -> bool:
        if tentativa >= self.max_tentativas:
            return False
        if tipo_falha == "erro_conexao":
            return True
        return tipo_falha == "erro_http" and http_status in STATUS_REPETIVEIS

    def espera(self, tentativa: int, rng: random.Random | None = None) -> float:
        """Espera antes da tentativa ``tentativa + 1`` (tentativa começa em 1)."""
        base = min(self.espera_maxima_s, self.espera_base_s * (2 ** (tentativa - 1)))
        variacao = (rng or random).uniform(-self.jitter, self.jitter)
        return max(0.0, base * (1 + variacao))

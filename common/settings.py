"""Configuração compartilhada por todos os componentes.

Todos os valores podem ser sobrescritos por variáveis de ambiente, o que permite
rodar cada peça em uma máquina diferente (ex.: ``CARREFOUR_URL=http://10.0.0.5:5002``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


def _env_int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


@dataclass(frozen=True)
class ServiceInfo:
    """Identificação de um serviço de supermercado e onde ele escuta."""

    id: str
    nome: str
    porta: int
    cor: str  # usada pelo frontend para identificar o mercado

    @property
    def url(self) -> str:
        env = f"{self.id.upper()}_URL"
        return os.getenv(env, f"http://127.0.0.1:{self.porta}")


# ---------------------------------------------------------------------------
# Serviços independentes (um processo cada)
# ---------------------------------------------------------------------------
SERVICES: dict[str, ServiceInfo] = {
    s.id: s
    for s in (
        # Cores tiradas dos logos de cada site.
        ServiceInfo("atacadao", "Atacadão", 5001, "#f15a22"),
        ServiceInfo("carrefour", "Carrefour", 5002, "#1e5bc6"),
        ServiceInfo("mateus", "Mateus", 5003, "#ed1c24"),
        ServiceInfo("paodeacucar", "Pão de Açúcar", 5004, "#639b40"),
    )
}

# ---------------------------------------------------------------------------
# Backend (servidor da aplicação) e frontend
# ---------------------------------------------------------------------------
BACKEND_HOST = os.getenv("BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = _env_int("BACKEND_PORT", 8000)
FRONTEND_PORT = _env_int("FRONTEND_PORT", 8080)  # site do cliente
PAINEL_PORT = _env_int("PAINEL_PORT", 8081)  # painel de controle (falhas, circuitos, registro)

# ---------------------------------------------------------------------------
# Serviço -> API real do supermercado
# ---------------------------------------------------------------------------
# Tempo máximo que um serviço espera a API real do supermercado. Medimos as APIs
# reais entre 0,2 s e 2 s na maioria das buscas, com picos de ~6 s no Carrefour.
# Fica 1 s abaixo do timeout do backend para que o serviço ainda consiga
# responder (com o snapshot local) antes de o backend desistir dele.
UPSTREAM_TIMEOUT_S = _env_float("UPSTREAM_TIMEOUT_S", 4.0)
# Por quanto tempo o serviço reaproveita a resposta da API real para o mesmo
# termo (evita sobrecarregar os sites reais durante os experimentos).
UPSTREAM_CACHE_TTL_S = _env_float("UPSTREAM_CACHE_TTL_S", 300)

# ---------------------------------------------------------------------------
# Backend -> serviços: tolerância a falhas
# ---------------------------------------------------------------------------
# Timeout de cada tentativa. Cobre o timeout do serviço com a API real (4 s)
# mais a margem de rede/processamento; acima de 5 s o usuário já percebe a
# página "travada", então é melhor mostrar o resultado parcial.
SERVICE_TIMEOUT_S = _env_float("SERVICE_TIMEOUT_S", 5.0)
# Timeout só para abrir a conexão TCP: serviço fora do ar recusa na hora.
SERVICE_CONNECT_TIMEOUT_S = _env_float("SERVICE_CONNECT_TIMEOUT_S", 1.0)

# Retry: no máximo 3 tentativas (1 original + 2 repetições), com espera
# exponencial 0,2 s -> 0,4 s (+ jitter). Só repete falhas transitórias.
RETRY_MAX_ATTEMPTS = _env_int("RETRY_MAX_ATTEMPTS", 3)
RETRY_BASE_DELAY_S = _env_float("RETRY_BASE_DELAY_S", 0.2)
RETRY_MAX_DELAY_S = _env_float("RETRY_MAX_DELAY_S", 1.0)
# Prazo total por serviço somando todas as tentativas: nenhuma busca espera
# um mesmo serviço por mais que isso.
SERVICE_DEADLINE_S = _env_float("SERVICE_DEADLINE_S", 6.0)

# Circuit breaker: abre após 3 falhas seguidas e fica aberto 15 s antes de
# deixar passar uma requisição de teste (estado meio-aberto).
CB_FAILURE_THRESHOLD = _env_int("CB_FAILURE_THRESHOLD", 3)
CB_OPEN_SECONDS = _env_float("CB_OPEN_SECONDS", 15.0)

# Cache de último resultado bom (degradação controlada): se o serviço falhar,
# o backend pode devolver o último resultado conhecido, marcado como "cache".
FALLBACK_CACHE_TTL_S = _env_float("FALLBACK_CACHE_TTL_S", 600)

# Registro de eventos
LOG_DIR = os.getenv("LOG_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs"))

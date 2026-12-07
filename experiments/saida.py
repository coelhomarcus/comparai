"""Gravação dos resultados: CSV, tabelas em Markdown e estilo dos gráficos."""

from __future__ import annotations

import csv
import statistics
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from common import settings  # noqa: E402

from .sistema import DADOS, FIGURAS  # noqa: E402

CORES = {sid: info.cor for sid, info in settings.SERVICES.items()}
NOMES = {sid: info.nome for sid, info in settings.SERVICES.items()}
TINTA = "#17201c"
CINZA = "#8a948f"

plt.rcParams.update({
    "figure.dpi": 130,
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e3e7e4",
    "axes.axisbelow": True,
    "axes.titleweight": "bold",
    "axes.titlesize": 11,
})


def salvar_csv(nome: str, linhas: list[dict[str, Any]]) -> Path:
    DADOS.mkdir(parents=True, exist_ok=True)
    caminho = DADOS / nome
    with caminho.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        escritor.writeheader()
        escritor.writerows(linhas)
    return caminho


def ler_csv(nome: str) -> list[dict[str, str]]:
    with (DADOS / nome).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def salvar_figura(fig, nome: str) -> str:
    FIGURAS.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURAS / nome, bbox_inches="tight")
    plt.close(fig)
    return f"figuras/{nome}"


def tabela(cabecalho: Sequence[str], linhas: Iterable[Sequence[Any]]) -> str:
    def fmt(v: Any) -> str:
        if isinstance(v, float):
            return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return str(v)

    saida = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    saida += ["| " + " | ".join(fmt(v) for v in linha) + " |" for linha in linhas]
    return "\n".join(saida)


def dec(valor: float, casas: int = 1) -> str:
    """Número com vírgula decimal (padrão brasileiro)."""
    return f"{valor:.{casas}f}".replace(".", ",")


def media(valores: Iterable[float]) -> float:
    v = list(valores)
    return statistics.fmean(v) if v else float("nan")


def percentil(valores: Iterable[float], p: float) -> float:
    v = sorted(valores)
    if not v:
        return float("nan")
    k = max(0, min(len(v) - 1, round(p / 100 * (len(v) - 1))))
    return v[k]


def linhas_por_servico(r: dict[str, Any], **extra: Any) -> list[dict[str, Any]]:
    """Achata uma resposta de /api/busca em uma linha por serviço."""
    return [
        {
            **extra,
            "id_requisicao": r["id_requisicao"],
            "tempo_total_ms": r["tempo_total_ms"],
            "servico": s["id"],
            "status": s["status"],
            "tempo_servico_ms": s["tempo_ms"],
            "tentativas": s["tentativas"],
            "circuito": s["circuito"],
            "origem": s["origem"] or "",
            "produtos": s["total"],
        }
        for s in r["servicos"]
    ]

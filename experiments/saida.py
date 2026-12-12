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

# Tinta e cores dos gráficos (as mesmas do template dos slides).
TINTA = "#16142b"       # texto e marca principal
TINTA_2 = "#5b5872"     # texto secundário, eixos e legenda
CINZA = "#b9b6c8"       # marcas de contexto (o que não é o assunto do gráfico)
GRADE = "#ebe9f2"       # grade em linha fina
DESTAQUE = "#7c3aed"    # roxo do template: o assunto do gráfico
DESTAQUE_CLARO = "#c4b5fd"
CONTRASTE = "#f47230"   # segunda série, ao lado do roxo (validado para daltonismo)
FAIXA = "#f3effe"       # fundo da janela de falha
# Estados (sempre acompanhados de rótulo ou hachura, nunca só a cor).
OK = "#0aac23"
FALHA = "#dc3c3d"
ATENCAO = "#f2a600"

# Fontes do template (docs/apresentacao/fontes/); sem elas, a padrão do matplotlib.
_FONTES = Path(__file__).resolve().parent.parent / "docs" / "apresentacao" / "fontes"
_familia = "DejaVu Sans"
if _FONTES.exists():
    from matplotlib import font_manager

    for _arquivo in sorted(_FONTES.glob("Inter-*.ttf")):
        font_manager.fontManager.addfont(str(_arquivo))
    _familia = "Inter"

plt.rcParams.update({
    "figure.dpi": 200,
    "font.family": _familia,
    "font.size": 10,
    "text.color": TINTA,
    "axes.labelcolor": TINTA_2,
    "axes.edgecolor": "#cfccdc",
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": GRADE,
    "grid.linewidth": 0.8,
    "axes.axisbelow": True,
    "axes.titleweight": "bold",
    "axes.titlesize": 10.5,
    "axes.titlelocation": "left",
    "axes.titlepad": 8,
    "xtick.color": TINTA_2,
    "ytick.color": TINTA_2,
    "ytick.left": False,
    "legend.frameon": False,
    "legend.fontsize": 8.5,
})


def cabecalho(fig, titulo: str, subtitulo: str) -> None:
    """Título com a conclusão do gráfico e, abaixo, o subtítulo (o que foi medido)."""
    fig.tight_layout()
    topo = max(e.get_position().y1 for e in fig.axes)
    altura = fig.get_figheight()
    fig.text(0.01, topo + 0.5 / altura, titulo, ha="left", va="bottom", fontsize=13, fontweight="bold", color=TINTA)
    fig.text(0.01, topo + 0.3 / altura, subtitulo, ha="left", va="bottom", fontsize=9.5, color=TINTA_2)


def ms(valor: float) -> str:
    """Tempo legível: 4 ms, 650 ms, 1,5 s."""
    if valor >= 1000:
        return f"{valor / 1000:.1f} s".replace(".", ",")
    return f"{valor:.0f} ms"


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
    if not fig.texts:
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

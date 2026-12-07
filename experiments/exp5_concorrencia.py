"""Experimento 5 – Múltiplas requisições simultâneas.

N clientes (sessões HTTP independentes) disparam buscas ao mesmo tempo; cada
cliente faz 4 buscas seguidas. Dois cenários:

* ``normal``: os quatro serviços respondem do cache;
* ``um_lento``: o Atacadão responde com 1 s de atraso.

Medimos, do lado do cliente, a latência (mediana e p95) e a vazão (buscas/s).
"""

from __future__ import annotations

import asyncio
import time

import httpx
import matplotlib.pyplot as plt

from .saida import CORES, TINTA, ler_csv, media, percentil, salvar_csv, salvar_figura, tabela
from .sistema import BACKEND, TERMOS, Sistema

CSV = "exp5-concorrencia.csv"
CLIENTES = [1, 5, 10, 25, 50, 100]
BUSCAS_POR_CLIENTE = 4


async def _rodar(n_clientes: int, cenario: str) -> list[dict]:
    linhas: list[dict] = []
    limites = httpx.Limits(max_connections=n_clientes)

    async def cliente(i: int) -> None:
        async with httpx.AsyncClient(timeout=30, limits=limites) as http:  # uma sessão por cliente
            for j in range(BUSCAS_POR_CLIENTE):
                termo = TERMOS[(i + j) % len(TERMOS)]
                t0 = time.perf_counter()
                try:
                    r = (await http.get(f"{BACKEND}/api/busca", params={"termo": termo, "fallback": "false"})).json()
                    ok, responderam = True, r["resumo"]["responderam"]
                except httpx.HTTPError:
                    ok, responderam = False, 0
                linhas.append({
                    "cenario": cenario, "clientes": n_clientes, "cliente": i, "busca": j,
                    "latencia_ms": round((time.perf_counter() - t0) * 1000, 1), "ok": ok, "responderam": responderam,
                })

    inicio = time.perf_counter()
    await asyncio.gather(*(cliente(i) for i in range(n_clientes)))
    duracao = time.perf_counter() - inicio
    for l in linhas:
        l["duracao_rodada_s"] = round(duracao, 3)
    return linhas


def executar(sis: Sistema, rapido: bool = False) -> None:
    sis.normalizar()
    sis.aquecer()
    linhas = []
    for cenario in ("normal", "um_lento"):
        if cenario == "um_lento":
            sis.falha("atacadao", modo="normal", atraso_ms=1000)
        for n in CLIENTES[:3] if rapido else CLIENTES:
            sis.resetar_circuitos()
            rodada = asyncio.run(_rodar(n, cenario))
            linhas += rodada
            lat = [l["latencia_ms"] for l in rodada]
            print(f"  exp5 {cenario:<9} {n:>3} clientes: mediana {percentil(lat, 50):>6.0f} ms, "
                  f"p95 {percentil(lat, 95):>6.0f} ms, {len(rodada) / rodada[0]['duracao_rodada_s']:.1f} buscas/s")
        sis.normalizar()
    salvar_csv(CSV, linhas)


def analisar() -> str:
    linhas = ler_csv(CSV)
    res = {}
    for l in linhas:
        res.setdefault((l["cenario"], int(l["clientes"])), []).append(l)
    tab = []
    for (cenario, n), ls in sorted(res.items()):
        lat = [float(l["latencia_ms"]) for l in ls]
        vazao = len(ls) / float(ls[0]["duracao_rodada_s"])
        res[(cenario, n)] = {"p50": percentil(lat, 50), "p95": percentil(lat, 95), "media": media(lat), "vazao": vazao,
                             "erros": sum(l["ok"] != "True" for l in ls),
                             "completas": sum(int(l["responderam"]) == 4 for l in ls), "n": len(ls)}
        v = res[(cenario, n)]
        tab.append(["Normal" if cenario == "normal" else "Atacadão +1 s", n, v["n"], v["media"], v["p50"], v["p95"],
                    v["vazao"], f"{v['completas']}/{v['n']}", v["erros"]])

    fig, (esq, dir_) = plt.subplots(1, 2, figsize=(10, 3.8))
    for cenario, cor, rotulo in (("normal", TINTA, "normal"), ("um_lento", CORES["atacadao"], "Atacadão com +1 s")):
        xs = sorted(n for c, n in res if c == cenario)
        esq.plot(xs, [res[(cenario, n)]["p50"] for n in xs], "o-", color=cor, label=f"mediana ({rotulo})")
        esq.plot(xs, [res[(cenario, n)]["p95"] for n in xs], "o:", color=cor, alpha=0.7, label=f"p95 ({rotulo})")
        dir_.plot(xs, [res[(cenario, n)]["vazao"] for n in xs], "o-", color=cor, label=rotulo)
    esq.set_xscale("log")
    esq.set_xticks(CLIENTES, [str(c) for c in CLIENTES])
    esq.set_xlabel("clientes simultâneos")
    esq.set_ylabel("latência da busca (ms)")
    esq.set_title("Latência percebida pelo cliente")
    esq.legend(frameon=False, fontsize=7)
    dir_.set_xscale("log")
    dir_.set_xticks(CLIENTES, [str(c) for c in CLIENTES])
    dir_.set_xlabel("clientes simultâneos")
    dir_.set_ylabel("buscas por segundo")
    dir_.set_title("Vazão do backend")
    dir_.legend(frameon=False, fontsize=8)
    figura = salvar_figura(fig, "fig-exp5-concorrencia.png")

    return (
        "### Experimento 5 – Múltiplas requisições simultâneas\n\n"
        + tabela(["Cenário", "Clientes", "Buscas", "Média (ms)", "Mediana (ms)", "p95 (ms)", "Buscas/s",
                  "Com os 4 mercados", "Erros"], tab)
        + f"\n\n![Experimento 5]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

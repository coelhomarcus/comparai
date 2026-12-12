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

from . import graficos
from .saida import (CONTRASTE, DESTAQUE, TINTA, TINTA_2, cabecalho, ler_csv, media, ms, percentil, salvar_csv,
                    salvar_figura, tabela)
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
    principal = graficos.exp5()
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
        tab.append(["Normal" if cenario == "normal" else "Atacadão +1 s", n, v["n"], v["p50"], v["p95"], v["vazao"],
                    v["erros"]])

    from matplotlib.lines import Line2D
    fig, (esq, dir_) = plt.subplots(1, 2, figsize=(8.3, 3.9))
    pos = {n: k for k, n in enumerate(CLIENTES)}
    estilos = (("normal", DESTAQUE, "todos os serviços normais"), ("um_lento", CONTRASTE, "Atacadão com +1 s"))
    for cenario, cor, rotulo in estilos:
        xs = sorted(n for c, n in res if c == cenario)
        p95 = [res[(cenario, n)]["p95"] for n in xs]
        esq.plot([pos[n] for n in xs], p95, "o-", color=cor, lw=2, ms=6, mec="white", mew=1.2, label=rotulo)
        dir_.plot([pos[n] for n in xs], [res[(cenario, n)]["vazao"] for n in xs], "o-", color=cor, lw=2, ms=6,
                  mec="white", mew=1.2, label=rotulo)
        esq.annotate(ms(p95[-1]), (pos[xs[-1]], p95[-1]), xytext=(8, 6 if cenario == "um_lento" else -8),
                     textcoords="offset points", va="center", fontsize=8.5, color=TINTA)
        acima = cenario == "um_lento"
        esq.annotate(rotulo, (pos[xs[0]], p95[0]), xytext=(0, 9 if acima else -14), textcoords="offset points",
                     fontsize=8.5, color=TINTA, va="center")
        vz = [res[(cenario, n)]["vazao"] for n in xs]
        k = 1 if not acima else len(xs) - 1
        dir_.annotate(rotulo, (pos[xs[k]], vz[k]), xytext=(0, 10), textcoords="offset points", fontsize=8.5,
                      color=TINTA, ha="center" if not acima else "right")
    meta = 100
    esq.axhline(meta, color=TINTA_2, lw=0.8, ls=(0, (4, 3)))
    esq.text(-0.1, meta * 1.15, "meta RNF06: 100 ms", fontsize=8, color=TINTA_2)
    esq.set_yscale("log")
    esq.set_yticks([10, 100, 1000, 10000], ["10 ms", "100 ms", "1 s", "10 s"])
    esq.minorticks_off()
    esq.set_title("Tempo de resposta (95 % das buscas abaixo de)")
    dir_.set_title("Buscas atendidas por segundo")
    for eixo in (esq, dir_):
        eixo.set_xticks(range(len(CLIENTES)), [str(c) for c in CLIENTES])
        eixo.set_xlabel("usuários buscando ao mesmo tempo")
        eixo.set_xlim(-0.3, len(CLIENTES) - 0.35)
    dir_.set_ylim(0, max(v["vazao"] for v in res.values() if isinstance(v, dict)) * 1.15)
    erros = sum(v["erros"] for v in res.values() if isinstance(v, dict))
    total = sum(v["n"] for v in res.values() if isinstance(v, dict))
    cabecalho(fig, "Mais usuários aumentam o tempo de resposta, mas nenhuma busca falhou",
              f"{total} buscas com 1 a 100 usuários simultâneos e {erros} erros. "
              "Com cache, até 5 usuários ficam abaixo de 100 ms.")
    figura = salvar_figura(fig, "fig-exp5-detalhe.png")

    return (
        "### Experimento 5 – Múltiplas requisições simultâneas\n\n"
        + tabela(["Cenário", "Usuários simultâneos", "Buscas", "Metade das buscas abaixo de (ms)",
                  "95 % das buscas abaixo de (ms)", "Buscas por segundo", "Erros"], tab)
        + f"\n\n![Experimento 5]({principal})\n\nDetalhe:\n\n![Experimento 5, detalhe]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

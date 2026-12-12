"""Experimento 2 – Latência da rede.

Atrasos artificiais configurados pelos próprios serviços (``atraso_ms``):

* cenário ``um_servico``: só o Carrefour atrasa (0 a 6 s). Mostra que a busca
  passa a durar o tempo do serviço mais lento, até o limite do timeout (5 s);
* cenário ``todos``: os quatro atrasam o mesmo valor ao mesmo tempo.

Os serviços respondem do cache (aquecido antes), então a única latência
variável é a artificial.
"""

from __future__ import annotations

import matplotlib.pyplot as plt

from common import settings

from . import graficos
from .saida import (CINZA, DESTAQUE, FALHA, TINTA_2, cabecalho, ler_csv, linhas_por_servico, media,
                    salvar_csv, salvar_figura, tabela)
from .sistema import TERMOS, Sistema

CSV = "exp2-latencia.csv"
ALVO = "carrefour"
ATRASOS_UM = [0, 250, 500, 1000, 2000, 3000, 4000, 4500, 6000, 8000]
ATRASOS_TODOS = [0, 250, 500, 1000, 2000]


def executar(sis: Sistema, rapido: bool = False) -> None:
    repeticoes = 1 if rapido else 3
    sis.normalizar()
    sis.aquecer()
    linhas = []
    cenarios = [("um_servico", ATRASOS_UM, [ALVO]), ("todos", ATRASOS_TODOS, list(settings.SERVICES))]
    for cenario, atrasos, alvos in cenarios:
        for atraso in atrasos[:3] if rapido else atrasos:
            for sid in alvos:
                sis.falha(sid, modo="normal", atraso_ms=atraso)
            for rep in range(repeticoes):
                sis.resetar_circuitos()  # evita que timeouts seguidos abram o circuito
                r = sis.buscar(TERMOS[rep % len(TERMOS)], fallback="false")
                linhas += linhas_por_servico(r, cenario=cenario, atraso_ms=atraso, repeticao=rep)
                alvo = next(s for s in r["servicos"] if s["id"] == ALVO)
                print(f"  exp2 {cenario:<10} atraso {atraso:>5} ms -> busca {r['tempo_total_ms']:>7.0f} ms "
                      f"({ALVO}: {alvo['status']})")
        sis.normalizar()
    salvar_csv(CSV, linhas)


def analisar() -> str:
    principal = graficos.exp2()
    linhas = ler_csv(CSV)
    timeout_ms = settings.SERVICE_TIMEOUT_S * 1000
    resultado = {}
    for cenario in ("um_servico", "todos"):
        ls = [l for l in linhas if l["cenario"] == cenario]
        for atraso in sorted({int(l["atraso_ms"]) for l in ls}):
            la = [l for l in ls if int(l["atraso_ms"]) == atraso]
            totais = {l["id_requisicao"]: float(l["tempo_total_ms"]) for l in la}
            alvo = [l for l in la if l["servico"] == ALVO]
            outros = [float(l["tempo_servico_ms"]) for l in la if l["servico"] != ALVO]
            resultado[(cenario, atraso)] = {
                "total": media(totais.values()),
                "alvo": media(float(l["tempo_servico_ms"]) for l in alvo),
                "outros": media(outros) if outros else float("nan"),
                "timeouts": sum(l["status"] == "timeout" for l in alvo),
                "n": len(alvo),
                "responderam": media(
                    sum(1 for l in la if l["id_requisicao"] == rid and l["status"] == "sucesso") for rid in totais
                ),
            }

    fig, eixo = plt.subplots(figsize=(8.3, 4))
    um = sorted(a for c, a in resultado if c == "um_servico")
    xs = [a / 1000 for a in um]
    total = [resultado[("um_servico", a)]["total"] / 1000 for a in um]
    cortado = [resultado[("um_servico", a)]["timeouts"] > 0 for a in um]
    limite = timeout_ms / 1000
    eixo.axhline(limite, color=FALHA, lw=1)
    eixo.text(max(xs), limite + 0.1, f"timeout do backend: {limite:.0f} s", color=FALHA, fontsize=8.5, ha="right")
    eixo.plot(xs, total, color=DESTAQUE, lw=2, zorder=2)
    eixo.scatter([x for x, c in zip(xs, cortado) if not c], [t for t, c in zip(total, cortado) if not c],
                 s=40, color=DESTAQUE, edgecolors="white", linewidths=1.2, zorder=3, label="busca com os 4 mercados")
    eixo.scatter([x for x, c in zip(xs, cortado) if c], [t for t, c in zip(total, cortado) if c],
                 s=70, marker="X", color=FALHA, edgecolors="white", linewidths=1, zorder=3,
                 label="Carrefour cortado: busca volta com 3 mercados")
    outros = [resultado[("um_servico", a)]["outros"] / 1000 for a in um]
    eixo.plot(xs, outros, color=CINZA, lw=2, zorder=1)
    eixo.text(xs[-1], outros[-1] + 0.15, "outros 3 serviços: ~4 ms, não são afetados", ha="right", fontsize=8.5,
              color=TINTA_2)
    eixo.annotate("a busca espera o Carrefour...", (2, 2), xytext=(2.6, 1.2), fontsize=8.5, color=TINTA_2,
                  arrowprops={"arrowstyle": "-", "color": CINZA, "lw": 0.8})
    eixo.annotate("...só até 5 s", (6, limite), xytext=(6.3, 3.7), fontsize=8.5, color=TINTA_2,
                  arrowprops={"arrowstyle": "-", "color": CINZA, "lw": 0.8})
    eixo.set_xlabel("atraso artificial do Carrefour (s)")
    eixo.set_ylabel("tempo da busca (s)")
    eixo.set_ylim(-0.2, limite + 0.5)
    eixo.set_xlim(-0.2, max(xs) + 0.3)
    eixo.legend(loc="center right", bbox_to_anchor=(1, 0.42))
    todos = resultado.get(("todos", 2000))
    extra = (f" Com os 4 atrasando 2 s juntos, a busca leva {todos['total'] / 1000:.1f} s, não 8 s.".replace(".", ",", 1)
             if todos else "")
    cabecalho(fig, "Um serviço lento atrasa a busca só até o timeout",
              "Atraso artificial só no Carrefour; os pontos são a média de 3 buscas." + extra)
    figura = salvar_figura(fig, "fig-exp2-detalhe.png")
    tab = []
    for a in sorted({a for _, a in resultado}):
        um_, todos = resultado.get(("um_servico", a)), resultado.get(("todos", a))
        tab.append([
            a,
            um_["total"] if um_ else "–",
            um_["outros"] if um_ else "–",
            f"{um_['timeouts']} de {um_['n']}" if um_ else "–",
            f"{um_['responderam']:.0f}" if um_ else "–",
            todos["total"] if todos else "–",
        ])
    return (
        "### Experimento 2 – Latência da rede\n\n"
        + tabela(["Atraso (ms)", "Só o Carrefour atrasa: tempo da busca (ms)", "Tempo dos outros 3 (ms)",
                  "Carrefour cortado pelo timeout", "Mercados na resposta", "Os 4 atrasam: tempo da busca (ms)"], tab)
        + f"\n\n![Experimento 2]({principal})\n\nDetalhe:\n\n![Experimento 2, detalhe]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

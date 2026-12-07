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

from .saida import CINZA, dec, CORES, TINTA, ler_csv, linhas_por_servico, media, salvar_csv, salvar_figura, tabela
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

    fig, eixo = plt.subplots(figsize=(8, 4))
    for cenario, cor, rotulo in (("um_servico", CORES[ALVO], "só o Carrefour com atraso"),
                                 ("todos", TINTA, "os 4 serviços com atraso")):
        xs = sorted(a for c, a in resultado if c == cenario)
        eixo.plot(xs, [resultado[(cenario, a)]["total"] for a in xs], "o-", color=cor, label=rotulo)
    xs = sorted(a for c, a in resultado if c == "um_servico")
    eixo.plot(xs, [resultado[("um_servico", a)]["outros"] for a in xs], "s--", color=CINZA,
              label="demais serviços (com o Carrefour lento)")
    eixo.axhline(timeout_ms, color="#cf2338", lw=1, ls=":")
    eixo.text(xs[0], timeout_ms + 120, f"timeout do backend ({timeout_ms:.0f} ms)", color="#cf2338", fontsize=8)
    eixo.set_xlabel("atraso artificial (ms)")
    eixo.set_ylabel("tempo total da busca (ms)")
    eixo.set_title("Impacto da latência no tempo de resposta")
    eixo.legend(frameon=False, fontsize=8)
    figura = salvar_figura(fig, "fig-exp2-latencia.png")

    tab = [
        [("Só Carrefour" if c == "um_servico" else "Todos os 4"), a, v["total"], v["alvo"],
         v["outros"] if c == "um_servico" else "–", f"{v['timeouts']}/{v['n']}", dec(v["responderam"])]
        for (c, a), v in sorted(resultado.items())
    ]
    return (
        "### Experimento 2 – Latência da rede\n\n"
        + tabela(["Cenário", "Atraso (ms)", "Busca total (ms)", "Carrefour (ms)", "Demais (ms)",
                  "Timeouts Carrefour", "Serviços que responderam"], tab)
        + f"\n\n![Experimento 2]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

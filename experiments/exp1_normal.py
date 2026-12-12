"""Experimento 1 – Funcionamento normal.

Todos os serviços no ar. Cada termo é buscado duas vezes:

* ``ao_vivo``: com o cache dos serviços limpo, o serviço consulta a API real do
  supermercado (mede a latência da internet + site real);
* ``cache``: logo em seguida, o serviço responde com a cópia guardada (mede só
  o caminho frontend → backend → serviços dentro da nossa rede).
"""

from __future__ import annotations

import matplotlib.pyplot as plt

from . import graficos
from .saida import (CINZA, DESTAQUE, DESTAQUE_CLARO, NOMES, TINTA, TINTA_2, cabecalho, ler_csv,
                    linhas_por_servico, media, ms, salvar_csv, salvar_figura, tabela)
from .sistema import TERMOS, Sistema

CSV = "exp1-normal.csv"


def executar(sis: Sistema, rapido: bool = False) -> None:
    termos = TERMOS[:3] if rapido else TERMOS
    sis.normalizar()
    sis.limpar_cache_servicos()
    linhas = []
    for fase in ("ao_vivo", "cache"):
        for termo in termos:
            r = sis.buscar(termo, fallback="false")
            linhas += linhas_por_servico(r, fase=fase, termo=termo)
            print(f"  exp1 {fase:<8} {termo:<14} {r['tempo_total_ms']:>7.0f} ms  {r['resumo']['total_produtos']} produtos")
    salvar_csv(CSV, linhas)


def analisar() -> str:
    principal = graficos.exp1()
    linhas = ler_csv(CSV)
    servicos = list(dict.fromkeys(l["servico"] for l in linhas))
    fases = {"ao_vivo": "API real", "cache": "Com cache"}

    def sel(fase, servico=None):
        return [l for l in linhas if l["fase"] == fase and (servico is None or l["servico"] == servico)]

    tab = []
    for fase, nome_fase in fases.items():
        for s in servicos:
            ls = sel(fase, s)
            ok = [l for l in ls if l["status"] == "sucesso"]
            tab.append([nome_fase, NOMES[s], media(float(l["tempo_servico_ms"]) for l in ok),
                        max(float(l["tempo_servico_ms"]) for l in ok), f"{len(ok)} de {len(ls)}",
                        media(int(l["produtos"]) for l in ls)])
        totais = {l["id_requisicao"]: float(l["tempo_total_ms"]) for l in sel(fase)}
        tab.append([nome_fase, "**Busca completa**", media(totais.values()), max(totais.values()), "", ""])

    # Gráfico: cada busca com a API real é uma linha; a barra é o tempo da busca e os
    # pontos são os quatro serviços. O mais lento (que define a barra) fica em destaque.
    buscas: dict[str, dict] = {}
    for l in sel("ao_vivo"):
        b = buscas.setdefault(l["id_requisicao"], {"termo": l["termo"], "total": float(l["tempo_total_ms"]), "s": {}})
        b["s"][l["servico"]] = float(l["tempo_servico_ms"])
    ordem = list(buscas.values())[::-1]
    fig, (esq, dir_) = plt.subplots(1, 2, figsize=(8.3, 4.3), gridspec_kw={"width_ratios": [2.6, 1]})
    for y, b in enumerate(ordem):
        esq.barh(y, b["total"], height=0.62, color=DESTAQUE_CLARO, zorder=1)
        lento = max(b["s"], key=b["s"].get)
        outros = [v for k, v in b["s"].items() if k != lento]
        esq.scatter(outros, [y] * len(outros), s=26, color=CINZA, edgecolors="white", linewidths=1, zorder=2)
        esq.scatter([b["s"][lento]], [y], s=46, color=DESTAQUE, edgecolors="white", linewidths=1.2, zorder=3)
        esq.text(b["total"] + 60, y, NOMES[lento], va="center", fontsize=8, color=TINTA_2)
    esq.set_yticks(range(len(ordem)), [b["termo"] for b in ordem])
    esq.set_xlim(0, max(b["total"] for b in ordem) * 1.2)
    esq.grid(axis="x")
    esq.grid(axis="y", visible=False)
    esq.spines["left"].set_visible(False)
    esq.set_xlabel("tempo (ms)")
    esq.set_title("Cada busca (API real)")
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    esq.legend(handles=[Patch(color=DESTAQUE_CLARO, label="tempo da busca"),
                        Line2D([], [], marker="o", ls="", color=DESTAQUE, label="serviço mais lento (nome à direita)"),
                        Line2D([], [], marker="o", ls="", color=CINZA, label="outros serviços")],
               loc="lower right", fontsize=7.5)

    soma = media(sum(b["s"].values()) for b in buscas.values())
    paralela = media(b["total"] for b in buscas.values())
    barras = dir_.bar(["em paralelo\n(como é feito)", "em sequência\n(soma dos 4)"], [paralela, soma],
                      color=[DESTAQUE, CINZA], width=0.6)
    for barra, valor in zip(barras, [paralela, soma]):
        dir_.text(barra.get_x() + barra.get_width() / 2, valor + soma * 0.02, f"{valor:,.0f} ms".replace(",", "."),
                  ha="center", va="bottom", fontsize=9, fontweight="bold", color=TINTA)
    dir_.set_ylim(0, soma * 1.18)
    dir_.set_ylabel("tempo médio da busca (ms)")
    dir_.set_title("Média das 10 buscas")
    cache = media({l["id_requisicao"]: float(l["tempo_total_ms"]) for l in sel("cache")}.values())
    cabecalho(fig, "A busca termina quando o serviço mais lento responde",
              f"Os quatro serviços são consultados ao mesmo tempo. Com cache, a busca inteira leva {ms(cache)}.")
    figura = salvar_figura(fig, "fig-exp1-detalhe.png")
    return (
        "### Experimento 1 – Funcionamento normal\n\n"
        + tabela(["Fase", "Serviço", "Tempo médio (ms)", "Pior caso (ms)", "Respondeu", "Produtos por busca"], tab)
        + f"\n\n![Experimento 1]({principal})\n\nDetalhe:\n\n![Experimento 1, detalhe]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

"""Experimento 1 – Funcionamento normal.

Todos os serviços no ar. Cada termo é buscado duas vezes:

* ``ao_vivo``: com o cache dos serviços limpo, o serviço consulta a API real do
  supermercado (mede a latência da internet + site real);
* ``cache``: logo em seguida, o serviço responde com a cópia guardada (mede só
  o caminho frontend → backend → serviços dentro da nossa rede).
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

from .saida import CORES, NOMES, TINTA, ler_csv, linhas_por_servico, media, salvar_csv, salvar_figura, tabela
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
    linhas = ler_csv(CSV)
    servicos = list(dict.fromkeys(l["servico"] for l in linhas))
    fases = ["ao_vivo", "cache"]

    def sel(fase, servico=None):
        return [l for l in linhas if l["fase"] == fase and (servico is None or l["servico"] == servico)]

    tab = []
    for fase in fases:
        for s in servicos:
            ls = sel(fase, s)
            ok = [l for l in ls if l["status"] == "sucesso"]
            tab.append([fase, NOMES[s], media(float(l["tempo_servico_ms"]) for l in ok),
                        max(float(l["tempo_servico_ms"]) for l in ok), f"{len(ok)}/{len(ls)}",
                        media(int(l["produtos"]) for l in ls)])
        totais = {l["id_requisicao"]: float(l["tempo_total_ms"]) for l in sel(fase)}
        tab.append([fase, "**Total da busca**", media(totais.values()), max(totais.values()), "", ""])

    # Gráfico: tempo médio por serviço (ao vivo x cache) + total
    fig, eixos = plt.subplots(1, 2, figsize=(10, 3.8), gridspec_kw={"width_ratios": [3, 1.2]})
    x = np.arange(len(servicos))
    for i, fase in enumerate(fases):
        medias = [media(float(l["tempo_servico_ms"]) for l in sel(fase, s)) for s in servicos]
        barras = eixos[0].bar(x + (i - 0.5) * 0.38, medias, 0.38,
                              color=[CORES[s] for s in servicos], alpha=1 if i == 0 else 0.45,
                              label="API real (ao vivo)" if i == 0 else "cache do serviço")
        eixos[0].bar_label(barras, fmt="%.0f", fontsize=8)
    eixos[0].set_xticks(x, [NOMES[s] for s in servicos])
    eixos[0].set_ylabel("tempo médio de resposta (ms)")
    eixos[0].set_title("Tempo de resposta por serviço")
    eixos[0].legend(frameon=False)

    soma = [media(sum(float(l["tempo_servico_ms"]) for l in sel("ao_vivo") if l["id_requisicao"] == rid)
                  for rid in {l["id_requisicao"] for l in sel("ao_vivo")})]
    total = [media({l["id_requisicao"]: float(l["tempo_total_ms"]) for l in sel("ao_vivo")}.values())]
    b = eixos[1].bar(["soma dos\nserviços", "busca\n(paralela)"], soma + total, color=["#c9d1cb", TINTA])
    eixos[1].bar_label(b, fmt="%.0f", fontsize=8)
    eixos[1].set_title("Paralelismo (ao vivo)")
    eixos[1].set_ylabel("ms")
    figura = salvar_figura(fig, "fig-exp1-normal.png")

    return (
        "### Experimento 1 – Funcionamento normal\n\n"
        + tabela(["Fase", "Serviço", "Tempo médio (ms)", "Máximo (ms)", "Sucesso", "Produtos (média)"], tab)
        + f"\n\n![Experimento 1]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

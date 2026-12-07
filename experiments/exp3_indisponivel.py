"""Experimento 3 – Serviço indisponível.

O Pão de Açúcar sai do ar de duas formas:

* ``processo_derrubado``: o processo é encerrado (conexão recusada);
* ``http_503``: o processo continua no ar, mas responde 503 (falha simulada).

Em cada fase verificamos se os outros três continuam respondendo, se a busca
devolve resultado parcial e se as falhas ficam registradas no log do backend.
Na fase ``com_fallback`` o backend usa o último resultado bom do serviço.
"""

from __future__ import annotations

from collections import Counter

import matplotlib.pyplot as plt

from .saida import ler_csv, linhas_por_servico, media, salvar_csv, salvar_figura, tabela
from .sistema import TERMOS, Sistema

CSV = "exp3-indisponivel.csv"
ALVO = "paodeacucar"
CORES_STATUS = {"sucesso": "#158a4a", "indisponivel": "#cf2338", "circuito_aberto": "#17201c", "timeout": "#e29a00"}


def executar(sis: Sistema, rapido: bool = False) -> None:
    n = 3 if rapido else 8
    sis.normalizar()
    sis.aquecer()
    linhas = []
    indice = 0

    def rodada(fase: str, fallback: bool) -> None:
        nonlocal indice
        inicio_seq = sis.ultimo_seq()
        for i in range(n):
            r = sis.buscar(TERMOS[i % len(TERMOS)], fallback=str(fallback).lower())
            eventos = [e for e in sis.eventos(inicio_seq) if e.get("servico") == ALVO and e["tipo"] == "chamada"]
            alvo = next(s for s in r["servicos"] if s["id"] == ALVO)
            for l in linhas_por_servico(r, fase=fase, indice=indice):
                l["produtos_consolidados"] = r["resumo"]["total_produtos"]
                l["responderam"] = r["resumo"]["responderam"]
                l["fallback"] = bool(alvo["fallback"]) if l["servico"] == ALVO else ""
                l["falhas_registradas"] = sum(e["resultado"] != "sucesso" for e in eventos)
                linhas.append(l)
            print(f"  exp3 {fase:<18} busca {indice:>2}: {r['resumo']['responderam']}/4 responderam, "
                  f"{ALVO}={alvo['status']} em {r['tempo_total_ms']:.0f} ms")
            indice += 1

    rodada("normal", False)
    sis.derrubar_servico(ALVO)
    rodada("processo_derrubado", False)
    sis.resetar_circuitos()
    rodada("com_fallback", True)
    sis.iniciar_servico(ALVO)
    sis.normalizar()
    sis.falha(ALVO, modo="indisponivel")
    rodada("http_503", False)
    sis.normalizar()
    salvar_csv(CSV, linhas)


def analisar() -> str:
    linhas = ler_csv(CSV)
    fases = list(dict.fromkeys(l["fase"] for l in linhas))
    tab = []
    for fase in fases:
        ls = [l for l in linhas if l["fase"] == fase]
        alvo = [l for l in ls if l["servico"] == ALVO]
        status = Counter(l["status"] for l in alvo)
        totais = {l["id_requisicao"]: l for l in ls}
        outros_ok = sum(l["status"] == "sucesso" for l in ls if l["servico"] != ALVO)
        outros_n = sum(1 for l in ls if l["servico"] != ALVO)
        tab.append([
            fase, len(totais), media(float(l["tempo_total_ms"]) for l in totais.values()),
            ", ".join(f"{k} ({v})" for k, v in status.items()),
            f"{outros_ok}/{outros_n}",
            media(int(l["produtos_consolidados"]) for l in totais.values()),
            sum(l["fallback"] == "True" for l in alvo),
            max(int(l["falhas_registradas"]) for l in totais.values()),
        ])

    fig, eixo = plt.subplots(figsize=(9, 3.6))
    porbusca = {l["id_requisicao"]: l for l in linhas if l["servico"] == ALVO}
    xs = [int(l["indice"]) for l in porbusca.values()]
    eixo.bar(xs, [int(l["produtos_consolidados"]) for l in porbusca.values()],
             color=[CORES_STATUS.get(l["status"], "#999") for l in porbusca.values()])
    eixo.set_ylim(0, max(int(l["produtos_consolidados"]) for l in porbusca.values()) * 1.18)
    inicio = 0
    for fase in fases:
        qtd = sum(1 for l in porbusca.values() if l["fase"] == fase)
        eixo.axvspan(inicio - 0.5, inicio + qtd - 0.5, color="#f1f4f0" if fases.index(fase) % 2 else "white", zorder=0)
        eixo.text(inicio + qtd / 2 - 0.5, eixo.get_ylim()[1] * 0.98, fase.replace("_", " "), ha="center", va="top", fontsize=8)
        inicio += qtd
    from matplotlib.patches import Patch

    vistos = {l["status"] for l in porbusca.values()}
    eixo.legend(
        handles=[Patch(color=c, label=f"Pão de Açúcar: {st.replace('_', ' ')}") for st, c in CORES_STATUS.items() if st in vistos],
        frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4,
    )
    eixo.set_xlabel("busca")
    eixo.set_ylabel("produtos devolvidos ao usuário")
    eixo.set_title("Resultados parciais com o Pão de Açúcar fora do ar")
    figura = salvar_figura(fig, "fig-exp3-indisponivel.png")

    return (
        "### Experimento 3 – Serviço indisponível\n\n"
        + tabela(["Fase", "Buscas", "Tempo médio (ms)", "Status do Pão de Açúcar", "Demais serviços ok",
                  "Produtos por busca", "Buscas com fallback", "Falhas registradas no log"], tab)
        + f"\n\n![Experimento 3]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

"""Execução e gráfico em linha do tempo (experimentos 4 e 6).

Uma busca por segundo; a cada busca registramos o status do serviço-alvo, o
estado do circuito no backend e quantas requisições chegaram de fato ao
serviço (contador do próprio serviço).
"""

from __future__ import annotations

import time
from collections.abc import Callable

import matplotlib.pyplot as plt

from .saida import ATENCAO, FAIXA, FALHA, NOMES, OK, TINTA, TINTA_2, cabecalho, dec, ler_csv, salvar_figura
from .sistema import TERMOS, Sistema



def executar(sis: Sistema, alvo: str, duracao_s: int, acoes: dict[int, Callable[[], None]], rotulo: str) -> list[dict]:
    linhas = []
    inicio = time.time()
    proxima = 0
    feitas = set()
    base = max(0, sis.requisicoes_recebidas(alvo))
    deslocamento = 0  # o contador zera quando o processo é reiniciado
    ultimo_contador = 0
    while proxima < duracao_s:
        for t, acao in acoes.items():
            if t <= proxima and t not in feitas:
                acao()
                feitas.add(t)
        espera = inicio + proxima - time.time()
        if espera > 0:
            time.sleep(espera)
        r = sis.buscar(TERMOS[proxima % len(TERMOS)], fallback="false")
        s = next(x for x in r["servicos"] if x["id"] == alvo)
        contador = sis.requisicoes_recebidas(alvo)
        if contador >= 0:
            if contador < ultimo_contador:
                deslocamento += ultimo_contador
            ultimo_contador = contador
        linhas.append({
            "t_s": round(time.time() - inicio, 2),
            "segundo": proxima,
            "status": s["status"],
            "circuito": s["circuito"],
            "tempo_servico_ms": s["tempo_ms"],
            "tentativas": s["tentativas"],
            "requisicoes_no_servico": deslocamento + max(ultimo_contador, 0) - base,
            "responderam": r["resumo"]["responderam"],
        })
        print(f"  {rotulo} t={proxima:>2}s {alvo}: {s['status']:<16} circuito={s['circuito']:<11} "
              f"tentativas={s['tentativas']} chegaram ao serviço={linhas[-1]['requisicoes_no_servico']}")
        proxima += 1
    return linhas


def grafico(csv: str, alvo: str, faixa_falha: tuple[float, float], rotulo_falha: str, titulo: str,
            subtitulo: str, nome_fig: str) -> str:
    """Em cima, o estado do circuito ao longo do tempo; embaixo, as tentativas do backend em cada busca."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    linhas = ler_csv(csv)
    t = [float(l["t_s"]) for l in linhas]
    fim = t[-1] + 1
    fig, (cima, baixo) = plt.subplots(2, 1, figsize=(8.3, 4.2), sharex=True, gridspec_kw={"height_ratios": [0.75, 2]})

    # Faixa do estado do circuito (o estado depois de cada busca vale até a próxima).
    cor_estado = {"fechado": OK, "aberto": FALHA, "meio_aberto": ATENCAO}
    nome_estado = {"fechado": "fechado", "aberto": "aberto", "meio_aberto": "meio-aberto"}
    trechos = []
    for k, l in enumerate(linhas):
        x0, x1 = t[k], (t[k + 1] if k + 1 < len(t) else fim)
        if trechos and trechos[-1][2] == l["circuito"]:
            trechos[-1][1] = x1
        else:
            trechos.append([x0, x1, l["circuito"]])
    trechos[0][0] = 0
    for x0, x1, estado in trechos:
        cima.broken_barh([(x0, x1 - x0)], (0, 1), color=cor_estado[estado], alpha=0.9)
        if x1 - x0 > 4:
            cima.text((x0 + x1) / 2, 0.5, f"circuito {nome_estado[estado]}", ha="center", va="center",
                      fontsize=8.5, color="white", fontweight="bold")
    anterior = "fechado"
    for x, l in zip(t, linhas):
        if anterior == "aberto" and l["status"] != "circuito_aberto":
            ok = l["status"] == "sucesso"
            cima.scatter([x], [1.22], marker="v", s=40, color=ATENCAO, zorder=3, clip_on=False)
            cima.text(x, 1.42, "teste passou" if ok else "teste falhou", ha="center", fontsize=8, color=TINTA)
        anterior = l["circuito"]
    cima.set_ylim(0, 1.75)
    cima.set_yticks([])
    cima.grid(False)
    cima.spines["bottom"].set_visible(False)
    cima.tick_params(axis="x", length=0)
    cima.annotate("", xy=(faixa_falha[0], -0.25), xytext=(faixa_falha[1], -0.25),
                  arrowprops={"arrowstyle": "|-|", "color": TINTA_2, "lw": 0.8}, annotation_clip=False)

    # Tentativas do backend em cada busca.
    baixo.axvspan(*faixa_falha, color=FAIXA, zorder=0)
    baixo.text(faixa_falha[0] + 0.3, 3.35, rotulo_falha, fontsize=8.5, color=TINTA_2)
    for x, l in zip(t, linhas):
        n = int(l["tentativas"])
        if l["status"] == "circuito_aberto":
            baixo.scatter([x], [0.08], marker="x", s=22, color=TINTA_2, linewidths=1.2, zorder=3)
        elif l["status"] == "sucesso":
            baixo.bar(x, n, width=0.5, color=OK)
        else:
            baixo.bar(x, n, width=0.5, color=FALHA, hatch="////", edgecolor="white", linewidth=0)
    baixo.set_ylim(0, 3.7)
    baixo.set_yticks([0, 1, 2, 3])
    baixo.set_ylabel("tentativas na busca")
    baixo.set_xlabel("tempo (s), uma busca por segundo")
    baixo.set_xlim(-0.8, fim)
    baixo.legend(handles=[Patch(color=OK, label="respondeu"),
                          Patch(facecolor=FALHA, hatch="////", edgecolor="white", label=f"{NOMES[alvo]} falhou"),
                          Line2D([], [], marker="x", ls="", color=TINTA_2, label="bloqueada pelo circuito (0 tentativas)")],
                 loc="upper center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.3))
    cabecalho(fig, titulo, subtitulo)
    return salvar_figura(fig, nome_fig)


def resumo_transicoes(csv: str, chamadas: bool = True) -> list[list]:
    """Uma linha por mudança de comportamento, descrita em palavras."""
    linhas = ler_csv(csv)
    tab, anterior, estado = [], None, "fechado"
    for l in linhas:
        chave = (l["status"], l["circuito"])
        if chave == anterior:
            continue
        ok, circ = l["status"] == "sucesso", l["circuito"]
        if l["status"] == "circuito_aberto":
            evento = "buscas seguintes nem chamam o serviço"
        elif estado == "aberto":
            evento = "teste passou: circuito fecha" if ok else "teste falhou: circuito continua aberto"
        elif ok:
            evento = "responde normalmente"
        elif circ == "aberto":
            evento = "nova falha: circuito abre"
        else:
            evento = "primeira falha (retry tenta 3 vezes)"
        linha = [dec(float(l["t_s"])), evento, l["tentativas"], f"{float(l['tempo_servico_ms']):.0f}"]
        if chamadas:
            linha.append(l["requisicoes_no_servico"])
        tab.append(linha)
        anterior, estado = chave, circ
    return tab

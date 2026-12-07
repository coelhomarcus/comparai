"""Execução e gráfico em linha do tempo (experimentos 4 e 6).

Uma busca por segundo; a cada busca registramos o status do serviço-alvo, o
estado do circuito no backend e quantas requisições chegaram de fato ao
serviço (contador do próprio serviço).
"""

from __future__ import annotations

import time
from collections.abc import Callable

import matplotlib.pyplot as plt

from .saida import CORES, NOMES, dec, ler_csv, salvar_figura
from .sistema import TERMOS, Sistema

NIVEL = {"fechado": 0, "meio_aberto": 1, "aberto": 2}
CORES_STATUS = {"sucesso": "#158a4a", "indisponivel": "#cf2338", "timeout": "#e29a00",
                "erro": "#e29a00", "circuito_aberto": "#17201c"}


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


def grafico(csv: str, alvo: str, faixa_falha: tuple[float, float], rotulo_falha: str, titulo: str, nome_fig: str) -> str:
    linhas = ler_csv(csv)
    t = [float(l["t_s"]) for l in linhas]
    fig, (cima, baixo) = plt.subplots(2, 1, figsize=(9, 5), sharex=True, gridspec_kw={"height_ratios": [1, 1.3]})
    for eixo in (cima, baixo):
        eixo.axvspan(*faixa_falha, color="#fde5e8", zorder=0)
    # O estado meio-aberto dura só a chamada de teste: a busca que encontra o
    # circuito aberto com o tempo de espera vencido. Ela é desenhada passando
    # pelo nível "meio-aberto" antes do resultado do teste.
    xs, ys, testes = [], [], []
    anterior = "fechado"
    for x, l in zip(t, linhas):
        if anterior == "aberto" and l["status"] != "circuito_aberto":
            xs += [x - 0.35, x]
            ys += [NIVEL["meio_aberto"], NIVEL[l["circuito"]]]
            testes.append((x - 0.35, CORES_STATUS[l["status"]]))
        else:
            xs.append(x)
            ys.append(NIVEL[l["circuito"]])
        anterior = l["circuito"]
    cima.step(xs, ys, where="post", color="#17201c")
    cima.scatter(t, [NIVEL[l["circuito"]] for l in linhas], c=[CORES_STATUS[l["status"]] for l in linhas], s=18, zorder=3)
    for x, cor in testes:
        cima.scatter([x], [NIVEL["meio_aberto"]], s=60, facecolors="white", edgecolors=cor, linewidths=2, zorder=4)
        cima.annotate("teste", (x, NIVEL["meio_aberto"]), textcoords="offset points", xytext=(-26, 4), fontsize=7)
    cima.set_yticks([0, 1, 2], ["fechado", "meio-aberto", "aberto"])
    cima.set_ylim(-0.4, 2.4)
    cima.set_title(titulo)
    cima.text(faixa_falha[0] + 0.3, 2.15, rotulo_falha, fontsize=8, color="#cf2338")

    buscas = list(range(1, len(linhas) + 1))
    baixo.plot(t, buscas, color="#8a948f", ls="--", label="buscas feitas pelo usuário")
    baixo.plot(t, [int(l["requisicoes_no_servico"]) for l in linhas], color=CORES[alvo], lw=2,
               label=f"requisições que chegaram ao {NOMES[alvo]}")
    baixo.set_ylabel("acumulado")
    baixo.set_xlabel("tempo (s)")
    baixo.legend(frameon=False, fontsize=8, loc="upper left")
    return salvar_figura(fig, nome_fig)


def resumo_transicoes(csv: str) -> list[list]:
    linhas = ler_csv(csv)
    tab, anterior = [], None
    for l in linhas:
        chave = (l["status"], l["circuito"])
        if chave != anterior:
            tab.append([dec(float(l["t_s"])), l["status"], l["circuito"], l["tentativas"],
                        f"{float(l['tempo_servico_ms']):.0f}", l["requisicoes_no_servico"]])
            anterior = chave
    return tab

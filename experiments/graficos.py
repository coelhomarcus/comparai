"""Gráficos principais dos experimentos: uma mensagem por gráfico, lida de relance.

Padrão comum (seguindo práticas de chaos engineering e testes de carga):
- o título diz a conclusão;
- compara-se com uma referência (sem o mecanismo, ou a meta);
- uma cor de destaque para o assunto, cinza para o resto;
- valores escritos direto nas barras, sem legenda para decifrar.

Os gráficos detalhados (linha do tempo, cada busca etc.) continuam nos módulos
de cada experimento e vão para o apêndice do relatório.
"""

from __future__ import annotations

from .saida import (CINZA, DESTAQUE, FALHA, OK, TINTA, TINTA_2, cabecalho, dec, ler_csv, media, percentil, plt,
                    salvar_figura)

LARGURA = 8.3


def _barras_horizontais(rotulos, valores, cores, textos, titulo, subtitulo, nome, nota=None, xmax=None):
    fig, eixo = plt.subplots(figsize=(LARGURA, 0.62 * len(rotulos) + 1.15))
    ys = list(range(len(rotulos)))[::-1]
    eixo.barh(ys, valores, color=cores, height=0.58)
    topo = xmax or max(valores) * 1.32
    for y, v, t in zip(ys, valores, textos):
        eixo.text(v + topo * 0.012, y, t, va="center", fontsize=11, fontweight="bold", color=TINTA)
    eixo.set_yticks(ys, rotulos, fontsize=10.5)
    eixo.tick_params(axis="y", length=0, colors=TINTA)
    eixo.set_xlim(0, topo)
    eixo.set_xticks([])
    eixo.grid(False)
    for lado in ("bottom", "left"):
        eixo.spines[lado].set_visible(False)
    if nota:
        fig.text(0.01, -0.02, nota, fontsize=8.5, color=TINTA_2, va="top")
    cabecalho(fig, titulo, subtitulo)
    return salvar_figura(fig, nome)


def exp1() -> str:
    """Em paralelo × em sequência (soma calculada)."""
    vivo = [l for l in ler_csv("exp1-normal.csv") if l["fase"] == "ao_vivo"]
    buscas: dict[str, dict] = {}
    for l in vivo:
        b = buscas.setdefault(l["id_requisicao"], {"total": float(l["tempo_total_ms"]), "soma": 0.0})
        b["soma"] += float(l["tempo_servico_ms"])
    paralelo = media(b["total"] for b in buscas.values())
    sequencia = media(b["soma"] for b in buscas.values())
    fmt = lambda v: f"{v / 1000:.1f} s".replace(".", ",")
    return _barras_horizontais(
        ["Em paralelo\n(como o backend faz)", "Em sequência\n(um mercado de cada vez)"],
        [paralelo, sequencia], [DESTAQUE, CINZA], [fmt(paralelo), fmt(sequencia)],
        f"Consultar os 4 mercados ao mesmo tempo deixa a busca {sequencia / paralelo:.1f}× mais rápida".replace(".", ","),
        "Tempo médio de uma busca com as APIs reais (10 buscas).",
        "fig-exp1-normal.png",
        nota="Em sequência = soma dos tempos dos 4 serviços em cada busca (calculado). Com cache, a busca leva 4 ms.",
    )


def exp2() -> str:
    """Tempo da busca × atraso do Carrefour, com a referência 'sem timeout'."""
    linhas = [l for l in ler_csv("exp2-latencia.csv") if l["cenario"] == "um_servico"]
    pontos = []
    for a in sorted({int(l["atraso_ms"]) for l in linhas}):
        la = [l for l in linhas if int(l["atraso_ms"]) == a]
        pontos.append((a / 1000, media({l["id_requisicao"]: float(l["tempo_total_ms"]) for l in la}.values()) / 1000))
    xs, ys = zip(*pontos)
    fig, eixo = plt.subplots(figsize=(LARGURA, 3.9))
    eixo.plot([0, 8], [0, 8], color=CINZA, lw=1.6, ls=(0, (4, 3)))
    eixo.text(5.5, 7.7, "sem timeout (estimado):\na busca esperaria o atraso todo", ha="right", va="top", fontsize=9.5,
              color=TINTA_2)
    eixo.plot(xs, ys, color=DESTAQUE, lw=2.6, marker="o", ms=5.5, mec="white", mew=1)
    eixo.axhline(5, color=FALHA, lw=1)
    eixo.text(0.1, 5.15, "timeout: 5 s", fontsize=9.5, color=FALHA)
    eixo.text(xs[-1], ys[-1] - 0.35, "medido: para em 5 s e a busca\nvolta com os outros 3 mercados", ha="right", va="top",
              fontsize=9.5, color=TINTA)
    eixo.set_xlim(0, 8.2)
    eixo.set_ylim(0, 8.2)
    eixo.set_xticks(range(0, 9), [f"{x} s" for x in range(0, 9)])
    eixo.set_yticks(range(0, 9, 2), [f"{y} s" for y in range(0, 9, 2)])
    eixo.set_xlabel("atraso colocado no Carrefour")
    eixo.set_ylabel("tempo da busca")
    cabecalho(fig, "Um mercado lento atrasa a busca no máximo 5 s",
              "Tempo da busca (média de 3) conforme aumentamos o atraso de um só mercado.")
    return salvar_figura(fig, "fig-exp2-latencia.png")


def exp3() -> str:
    """Produtos que o usuário recebe: normal, com um mercado fora e com o preço salvo."""
    linhas = ler_csv("exp3-indisponivel.csv")
    fases = [("normal", "Todos no ar"), ("processo_derrubado", "Pão de Açúcar fora"),
             ("com_fallback", "Pão de Açúcar fora,\ncom preço salvo")]
    outros, pa = [], []
    for fase, _ in fases:
        bs: dict[str, dict] = {}
        for l in linhas:
            if l["fase"] != fase:
                continue
            b = bs.setdefault(l["id_requisicao"], {"outros": 0, "total": int(l["produtos_consolidados"])})
            if l["servico"] != "paodeacucar" and l["status"] == "sucesso":
                b["outros"] += int(l["produtos"])
        outros.append(media(b["outros"] for b in bs.values()))
        pa.append(media(b["total"] - b["outros"] for b in bs.values()))
    fig, eixo = plt.subplots(figsize=(LARGURA, 3.1))
    ys = [2, 1, 0]
    eixo.barh(ys, outros, color=CINZA, height=0.58)
    eixo.barh(ys, pa, left=outros, color=DESTAQUE, height=0.58)
    for y, o, p in zip(ys, outros, pa):
        eixo.text(o / 2, y, f"{o:.0f} dos outros 3 mercados", ha="center", va="center", fontsize=9.5, color=TINTA)
        if p > 0.5:
            eixo.text(o + p / 2, y, f"{p:.0f}", ha="center", va="center", fontsize=9.5, color="white", fontweight="bold")
        eixo.text(o + p + 0.6, y, f"{o + p:.0f} produtos", va="center", fontsize=11, fontweight="bold")
    eixo.set_yticks(ys, [r for _, r in fases], fontsize=10.5)
    eixo.tick_params(axis="y", length=0, colors=TINTA)
    eixo.set_xlim(0, 52)
    eixo.set_xticks([])
    eixo.grid(False)
    for lado in ("bottom", "left"):
        eixo.spines[lado].set_visible(False)
    fig.text(0.01, -0.02, "Roxo = produtos do Pão de Açúcar. Com o serviço respondendo HTTP 503, o resultado é o mesmo de "
             "\"fora\". Média de 8 buscas por fase.", fontsize=8.5, color=TINTA_2, va="top")
    cabecalho(fig, "Com um mercado fora, o usuário continua recebendo os outros três",
              "Produtos que chegam ao usuário em cada busca.")
    return salvar_figura(fig, "fig-exp3-indisponivel.png")


def exp4(alvo: str, falha: tuple[int, int]) -> str:
    """Chamadas ao serviço durante a falha: com circuit breaker (medido) × sem (estimado)."""
    linhas = ler_csv("exp4-circuit-breaker.csv")
    antes = [int(l["requisicoes_no_servico"]) for l in linhas if float(l["t_s"]) < falha[0]]
    durante = [int(l["requisicoes_no_servico"]) for l in linhas if float(l["t_s"]) < falha[1]]
    buscas = sum(1 for l in linhas if falha[0] <= float(l["t_s"]) < falha[1])
    com = durante[-1] - (antes[-1] if antes else 0)
    sem = buscas * 3
    return _barras_horizontais(
        ["Sem circuit breaker\n(estimado)", "Com circuit breaker\n(medido)"],
        [sem, com], [CINZA, DESTAQUE], [f"{sem} chamadas", f"{com} chamadas"],
        f"O circuit breaker cortou {1 - com / sem:.0%} das chamadas ao serviço com falha".replace("%", " %"),
        f"Chamadas que chegaram ao Mateus nos {falha[1] - falha[0]} s em que ele respondia HTTP 503 "
        f"(uma busca por segundo).",
        "fig-exp4-circuit-breaker.png",
        nota=f"Sem circuit breaker = {buscas} buscas × 3 tentativas (retry). Com ele, o backend parou de chamar após "
             "3 falhas e só testou a volta a cada 15 s.",
    )


def exp5() -> str:
    """Tempo de 95 % das buscas por número de usuários, contra a meta do RNF06."""
    linhas = [l for l in ler_csv("exp5-concorrencia.csv") if l["cenario"] == "normal"]
    grupos: dict[int, list[float]] = {}
    for l in linhas:
        grupos.setdefault(int(l["clientes"]), []).append(float(l["latencia_ms"]))
    ns = sorted(grupos)
    p95 = [percentil(grupos[n], 95) for n in ns]
    meta = 100
    fig, eixo = plt.subplots(figsize=(LARGURA, 3.9))
    xs = range(len(ns))
    teto = 450  # eixo cortado: barras maiores passam do topo, com o valor escrito
    cores = [DESTAQUE if v <= meta else CINZA for v in p95]
    eixo.bar(xs, [min(v, teto) for v in p95], color=cores, width=0.6)
    for x, v in zip(xs, p95):
        rot = f"{v / 1000:.1f} s".replace(".", ",") if v >= 1000 else f"{v:.0f} ms"
        if v > teto:
            for dy in (0.80, 0.86):  # marca de corte
                eixo.plot([x - 0.34, x + 0.34], [teto * dy - 6, teto * dy + 6], color="white", lw=3)
            rot += " ↑"
        eixo.text(x, min(v, teto) + 8, rot, ha="center", va="bottom", fontsize=10.5, fontweight="bold")
    eixo.axhline(meta, color=OK, lw=1.4)
    eixo.text(-0.45, meta + 8, "meta: 100 ms", ha="left", fontsize=9.5, color=OK)
    eixo.set_xticks(list(xs), [str(n) for n in ns])
    eixo.set_xlabel("usuários buscando ao mesmo tempo")
    eixo.set_yticks([])
    eixo.grid(False)
    eixo.spines["left"].set_visible(False)
    eixo.set_ylim(0, teto * 1.12)
    erros = sum(l["ok"] != "True" for l in ler_csv("exp5-concorrencia.csv"))
    total = len(ler_csv("exp5-concorrencia.csv"))
    cabecalho(fig, "Até 5 usuários simultâneos, as buscas ficam dentro da meta",
              f"Tempo em que 95 % das buscas terminam (com cache). Em {total:,} buscas, {erros} erros. "
              "↑ = passa do topo do gráfico.".replace(",", "."))
    return salvar_figura(fig, "fig-exp5-concorrencia.png")


def exp6(alvo: str, queda: int, volta: int) -> str:
    """Faixa de estado do serviço e dos outros três, com os três momentos marcados."""
    linhas = ler_csv("exp6-recuperacao.csv")
    t = [float(l["t_s"]) for l in linhas]
    fim = t[-1] + 1
    detectado = next(float(l["t_s"]) for l in linhas if float(l["t_s"]) >= queda and l["status"] != "sucesso")
    voltou = next(float(l["t_s"]) for l in linhas if float(l["t_s"]) >= volta and l["status"] == "sucesso")
    todos_ok = all(int(l["responderam"]) >= 3 for l in linhas)
    fig, eixo = plt.subplots(figsize=(LARGURA, 2.9))
    linha_atacadao, linha_outros = 1.0, 0.0
    trechos = [(0, detectado, OK, "respondendo"), (detectado, voltou, FALHA, "fora das buscas"), (voltou, fim, OK, "respondendo")]
    for a, b, cor, rot in trechos:
        eixo.broken_barh([(a, b - a)], (linha_atacadao - 0.32, 0.64), color=cor)
        if b - a > 9:
            eixo.text((a + b) / 2, linha_atacadao, rot, ha="center", va="center", fontsize=10, color="white",
                      fontweight="bold")
    eixo.broken_barh([(0, fim)], (linha_outros - 0.32, 0.64), color=OK if todos_ok else CINZA)
    eixo.text(fim / 2, linha_outros, "responderam em todas as buscas" if todos_ok else "falharam em parte",
              ha="center", va="center", fontsize=10, color="white", fontweight="bold")
    for x, rot, ha in ((queda, f"processo encerrado\n({queda} s)", "center"),
                       (volta, f"processo reiniciado\n({volta} s)", "right"),
                       (voltou, f"de volta às buscas\n({dec(voltou)} s)", "left")):
        eixo.plot([x, x], [linha_atacadao + 0.36, linha_atacadao + 0.55], color=TINTA, lw=1)
        dx = {"center": 0, "right": 0.4, "left": -0.4}[ha]
        eixo.text(x + dx, linha_atacadao + 0.6, rot, ha=ha, va="bottom", fontsize=9, color=TINTA)
    eixo.set_yticks([linha_atacadao, linha_outros], ["Atacadão", "Outros 3 mercados"], fontsize=10.5)
    eixo.tick_params(axis="y", length=0, colors=TINTA)
    eixo.set_ylim(-0.5, 2.0)
    eixo.set_xlim(0, fim)
    eixo.set_xticks(range(0, int(fim) + 1, 10), [f"{x} s" for x in range(0, int(fim) + 1, 10)])
    eixo.grid(False)
    eixo.spines["left"].set_visible(False)
    cabecalho(fig, "O Atacadão voltou sozinho, sem reiniciar o backend",
              f"Uma busca por segundo durante {int(fim)} s. A volta veio {dec(voltou - volta)} s depois do "
              "reinício, no teste do circuit breaker.")
    return salvar_figura(fig, "fig-exp6-recuperacao.png")

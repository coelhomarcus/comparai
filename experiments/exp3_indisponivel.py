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

from . import graficos
from .saida import (CINZA, DESTAQUE, DESTAQUE_CLARO, FALHA, TINTA, TINTA_2, cabecalho, ler_csv,
                    linhas_por_servico, media, ms, salvar_csv, salvar_figura, tabela)
from .sistema import TERMOS, Sistema

CSV = "exp3-indisponivel.csv"
ALVO = "paodeacucar"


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


FASES = {
    "normal": "Normal",
    "processo_derrubado": "Processo encerrado",
    "com_fallback": "Encerrado, com preço salvo",
    "http_503": "Respondendo HTTP 503",
}
STATUS = {"sucesso": "respondeu", "indisponivel": "indisponível", "circuito_aberto": "bloqueado pelo circuito",
          "timeout": "timeout", "erro": "erro"}


def _por_busca(linhas: list[dict]) -> dict[str, dict]:
    buscas: dict[str, dict] = {}
    for l in linhas:
        b = buscas.setdefault(l["id_requisicao"], {"fase": l["fase"], "indice": int(l["indice"]), "outros": 0,
                                                   "total": int(l["produtos_consolidados"]),
                                                   "tempo": float(l["tempo_total_ms"])})
        if l["servico"] == ALVO:
            b["status"], b["fallback"] = l["status"], l["fallback"] == "True"
        elif l["status"] == "sucesso":
            b["outros"] += int(l["produtos"])
    return buscas


def analisar() -> str:
    principal = graficos.exp3()
    linhas = ler_csv(CSV)
    buscas = _por_busca(linhas)
    fases = list(dict.fromkeys(l["fase"] for l in linhas))
    tab = []
    for fase in fases:
        ls = [l for l in linhas if l["fase"] == fase]
        bs = [b for b in buscas.values() if b["fase"] == fase]
        status = Counter(b["status"] for b in bs)
        outros_ok = sum(l["status"] == "sucesso" for l in ls if l["servico"] != ALVO)
        outros_n = sum(1 for l in ls if l["servico"] != ALVO)
        tab.append([
            FASES.get(fase, fase), media(b["tempo"] for b in bs),
            "; ".join(f"{STATUS.get(k, k)} em {v}" for k, v in status.items()),
            f"{outros_ok} de {outros_n}", media(b["total"] for b in bs), sum(b["fallback"] for b in bs),
            max(int(l["falhas_registradas"]) for l in ls),
        ])

    from matplotlib.patches import Patch
    fig, (esq, dir_) = plt.subplots(1, 2, figsize=(8.3, 4.1), gridspec_kw={"width_ratios": [1.25, 1]})
    for y, fase in enumerate(fases[::-1]):
        bs = [b for b in buscas.values() if b["fase"] == fase]
        outros = media(b["outros"] for b in bs)
        pa = media(b["total"] - b["outros"] for b in bs)
        salvo = all(b["fallback"] for b in bs if b["status"] != "sucesso") and any(b["fallback"] for b in bs)
        esq.barh(y, outros, height=0.6, color=CINZA)
        if pa > 0.5:
            esq.barh(y, pa, left=outros + 0.4, height=0.6, color=DESTAQUE_CLARO if salvo else DESTAQUE,
                     hatch="////" if salvo else None, edgecolor="white", linewidth=0)
        esq.text(outros + pa + 1, y, f"{outros + pa:.0f}", va="center", fontsize=9, fontweight="bold")
    esq.set_yticks(range(len(fases)), [FASES.get(f, f) for f in fases[::-1]])
    esq.set_xlim(0, 48)
    esq.grid(axis="x")
    esq.grid(axis="y", visible=False)
    esq.set_xlabel("produtos por busca (média de 8 buscas)")
    esq.set_title("O que o usuário recebe")
    esq.legend(handles=[Patch(color=CINZA, label="3 outros mercados"),
                        Patch(color=DESTAQUE, label="Pão de Açúcar, ao vivo"),
                        Patch(facecolor=DESTAQUE_CLARO, hatch="////", edgecolor="white", label="Pão de Açúcar, preço salvo")],
               loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=3, fontsize=7.5)

    fase = "processo_derrubado"
    bs = sorted((b for b in buscas.values() if b["fase"] == fase), key=lambda b: b["indice"])
    xs = range(1, len(bs) + 1)
    cores = [FALHA if b["status"] == "indisponivel" else TINTA for b in bs]
    dir_.bar(xs, [b["tempo"] for b in bs], color=cores, width=0.62)
    rapidas = [b["tempo"] for b in bs if b["status"] != "indisponivel"]
    dir_.set_xticks(list(xs))
    dir_.set_xlabel("busca (processo do Pão de Açúcar encerrado)")
    dir_.set_ylabel("tempo da busca (ms)")
    dir_.set_title("Tempo de cada busca")
    lentas = [b["tempo"] for b in bs if b["status"] == "indisponivel"]
    dir_.set_ylim(0, max(lentas) * 1.35)
    dir_.text(2, max(lentas) * 1.06, "3 tentativas\n(retry)", ha="center", fontsize=8, color=TINTA_2)
    if rapidas:
        dir_.text(6, max(lentas) * 0.18, f"circuito aberto:\nnem tenta a rede\n(~{media(rapidas):.0f} ms)", ha="center",
                  fontsize=8, color=TINTA_2)
    cabecalho(fig, "Com um mercado fora, o usuário continua recebendo os outros três",
              "Pão de Açúcar encerrado ou respondendo 503. Com o fallback, o backend completa a resposta com o preço salvo.")
    figura = salvar_figura(fig, "fig-exp3-detalhe.png")
    return (
        "### Experimento 3 – Serviço indisponível\n\n"
        + tabela(["Fase", "Tempo médio da busca (ms)", "Pão de Açúcar (8 buscas)", "Outros 3 responderam",
                  "Produtos por busca", "Buscas com preço salvo", "Falhas registradas"], tab)
        + f"\n\n![Experimento 3]({principal})\n\nDetalhe:\n\n![Experimento 3, detalhe]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

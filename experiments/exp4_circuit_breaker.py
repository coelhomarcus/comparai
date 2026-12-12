"""Experimento 4 – Falhas recorrentes e Circuit Breaker.

Uma busca por segundo durante 45 s. O Mateus fica fora do ar (HTTP 503) de
t=5 s a t=25 s. Esperado:

1. 3 buscas falham (cada uma com 3 tentativas) e o circuito ABRE;
2. enquanto aberto, as buscas não chegam ao Mateus (bloqueio imediato);
3. após 15 s, uma chamada de teste (meio-aberto) — se o serviço ainda estiver
   fora, o circuito reabre; quando ele voltar, o teste passa e o circuito FECHA.
"""

from __future__ import annotations

from common import settings

from . import graficos, linha_do_tempo
from .saida import salvar_csv, tabela
from .sistema import Sistema

CSV = "exp4-circuit-breaker.csv"
ALVO = "mateus"
FALHA = (5, 25)


def executar(sis: Sistema, rapido: bool = False) -> None:
    sis.normalizar()
    sis.aquecer()
    duracao = 45
    linhas = linha_do_tempo.executar(
        sis, ALVO, duracao,
        {FALHA[0]: lambda: sis.falha(ALVO, modo="indisponivel"),
         FALHA[1]: lambda: sis.falha(ALVO, modo="normal")},
        "exp4",
    )
    sis.normalizar()
    salvar_csv(CSV, linhas)


def analisar() -> str:
    principal = graficos.exp4(ALVO, FALHA)
    figura = linha_do_tempo.grafico(
        CSV, ALVO, FALHA, "Mateus respondendo HTTP 503",
        "Com o circuito aberto, o backend para de chamar o Mateus",
        f"Abre depois de {settings.CB_FAILURE_THRESHOLD} buscas com falha e testa a volta a cada "
        f"{settings.CB_OPEN_SECONDS:.0f} s. O Mateus ficou fora de {FALHA[0]} s a {FALHA[1]} s.",
        "fig-exp4-detalhe.png",
    )
    tab = linha_do_tempo.resumo_transicoes(CSV)
    return (
        "### Experimento 4 – Falhas recorrentes e Circuit Breaker\n\n"
        + tabela(["Tempo (s)", "O que aconteceu com o Mateus", "Tentativas", "Duração da chamada (ms)",
                  "Chamadas ao Mateus até aqui"], tab)
        + f"\n\n![Experimento 4]({principal})\n\nDetalhe:\n\n![Experimento 4, detalhe]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

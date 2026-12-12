"""Experimento 6 – Recuperação do serviço.

O processo do Atacadão é encerrado em t=5 s e iniciado de novo em t=20 s, com
o backend rodando o tempo todo. Uma busca por segundo até t=45 s. Medimos em
quanto tempo a falha é detectada e quanto tempo depois do restart o backend
volta a consultar o serviço — sem reiniciar nada.
"""

from __future__ import annotations

from . import graficos, linha_do_tempo
from .saida import dec, ler_csv, salvar_csv, tabela
from .sistema import Sistema

CSV = "exp6-recuperacao.csv"
ALVO = "atacadao"
QUEDA, VOLTA = 5, 20


def executar(sis: Sistema, rapido: bool = False) -> None:
    sis.normalizar()
    sis.aquecer()
    linhas = linha_do_tempo.executar(
        sis, ALVO, 45,
        {QUEDA: lambda: sis.derrubar_servico(ALVO), VOLTA: lambda: sis.iniciar_servico(ALVO)},
        "exp6",
    )
    salvar_csv(CSV, linhas)


def analisar() -> str:
    principal = graficos.exp6(ALVO, QUEDA, VOLTA)
    linhas = ler_csv(CSV)
    figura = linha_do_tempo.grafico(
        CSV, ALVO, (QUEDA, VOLTA), "processo do Atacadão encerrado",
        "O Atacadão volta às buscas sem reiniciar o backend",
        f"Processo encerrado em {QUEDA} s e iniciado de novo em {VOLTA} s; "
        "a primeira chamada de teste depois disso o reincorpora.",
        "fig-exp6-detalhe.png",
    )
    def primeiro(cond):
        return next((float(l["t_s"]) for l in linhas if cond(l)), None)

    detectado = primeiro(lambda l: float(l["t_s"]) >= QUEDA and l["status"] != "sucesso")
    aberto = primeiro(lambda l: l["circuito"] == "aberto")
    voltou = primeiro(lambda l: float(l["t_s"]) >= VOLTA and l["status"] == "sucesso")
    indisponivel = sum(1 for l in linhas if l["status"] != "sucesso")
    metricas = [
        ["Processo encerrado em", f"{QUEDA} s"],
        ["Primeira falha detectada em", f"{dec(detectado)} s" if detectado is not None else "–"],
        ["Circuito aberto em", f"{dec(aberto)} s" if aberto is not None else "–"],
        ["Processo reiniciado em", f"{VOLTA} s"],
        ["Primeira resposta com sucesso após o restart", f"{dec(voltou)} s" if voltou is not None else "–"],
        ["Tempo entre restart e recuperação", f"{dec(voltou - VOLTA)} s" if voltou is not None else "–"],
        ["Buscas sem o Atacadão", f"{indisponivel} de {len(linhas)}"],
        ["Buscas em que os outros 3 responderam", f"{sum(int(l['responderam']) >= 3 for l in linhas)} de {len(linhas)}"],
    ]
    return (
        "### Experimento 6 – Recuperação do serviço\n\n"
        + tabela(["Medida", "Valor"], metricas)
        + "\n\n"
        + tabela(["Tempo (s)", "O que aconteceu com o Atacadão", "Tentativas", "Duração da chamada (ms)"],
                 linha_do_tempo.resumo_transicoes(CSV, chamadas=False))
        + f"\n\n![Experimento 6]({principal})\n\nDetalhe:\n\n![Experimento 6, detalhe]({figura})\n"
    )


if __name__ == "__main__":
    print(analisar())

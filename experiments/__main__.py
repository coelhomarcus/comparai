"""``python -m experiments`` – executa os 6 experimentos obrigatórios.

Sobe o próprio sistema (4 serviços + backend), roda os experimentos, grava os
CSV em ``docs/relatorio/dados/``, os gráficos em ``docs/relatorio/figuras/`` e
as tabelas em ``docs/relatorio/resultados-experimentos.md``.

    python -m experiments              # tudo (~5 min)
    python -m experiments --only 2 4   # só alguns
    python -m experiments --analisar   # refaz tabelas/gráficos a partir dos CSV
    python -m experiments --rapido     # poucas repetições, para testar o script
"""

from __future__ import annotations

import argparse
import time

from . import (
    exp1_normal,
    exp2_latencia,
    exp3_indisponivel,
    exp4_circuit_breaker,
    exp5_concorrencia,
    exp6_recuperacao,
)
from .sistema import RELATORIO, Sistema

EXPERIMENTOS = {
    1: exp1_normal,
    2: exp2_latencia,
    3: exp3_indisponivel,
    4: exp4_circuit_breaker,
    5: exp5_concorrencia,
    6: exp6_recuperacao,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="+", type=int, choices=list(EXPERIMENTOS), default=list(EXPERIMENTOS))
    parser.add_argument("--analisar", action="store_true", help="não mede nada, só refaz tabelas e gráficos")
    parser.add_argument("--rapido", action="store_true")
    parser.add_argument("--fonte", choices=["auto", "ao_vivo", "snapshot"], default="auto")
    args = parser.parse_args()

    if not args.analisar:
        with Sistema(args.fonte) as sis:
            for n in args.only:
                inicio = time.time()
                print(f"\n== {EXPERIMENTOS[n].__doc__.splitlines()[0]}")
                EXPERIMENTOS[n].executar(sis, args.rapido)
                print(f"   concluído em {time.time() - inicio:.0f} s")

    secoes = []
    for n in EXPERIMENTOS:
        try:
            secoes.append(EXPERIMENTOS[n].analisar())
        except FileNotFoundError:
            secoes.append(f"### Experimento {n}\n\n(sem dados: rode `python -m experiments --only {n}`)\n")
    saida = RELATORIO / "resultados-experimentos.md"
    saida.write_text(
        "# Resultados dos experimentos\n\nGerado por `python -m experiments`.\n\n" + "\n".join(secoes),
        encoding="utf-8",
    )
    print(f"\nTabelas em {saida}")


if __name__ == "__main__":
    main()

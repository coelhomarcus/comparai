"""Ponto de entrada comum: ``python -m services.<mercado> [opções]``."""

from __future__ import annotations

import argparse
import logging

import uvicorn

from common import settings

from .adapter import MarketAdapter
from .app import create_service_app
from .models import ConfigFalha


def run(adapter: MarketAdapter) -> None:
    info = settings.SERVICES[adapter.id]
    parser = argparse.ArgumentParser(description=f"Serviço independente do {adapter.nome}")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--porta", type=int, default=info.porta)
    parser.add_argument(
        "--fonte",
        choices=["auto", "ao_vivo", "snapshot"],
        default="auto",
        help="auto: API real com snapshot de reserva | ao_vivo: só API real | snapshot: offline",
    )
    parser.add_argument("--atraso", type=int, default=0, help="atraso artificial inicial (ms)")
    parser.add_argument(
        "--modo",
        choices=["normal", "indisponivel", "sem_resposta", "intermitente"],
        default="normal",
        help="modo de falha inicial",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format=f"%(asctime)s [{adapter.id}] %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    app = create_service_app(
        adapter,
        fonte=args.fonte,
        falha_inicial=ConfigFalha(modo=args.modo, atraso_ms=args.atraso),
    )
    print(f"{adapter.nome} escutando em http://{args.host}:{args.porta} (fonte={args.fonte})", flush=True)
    uvicorn.run(app, host=args.host, port=args.porta, log_level="warning")

"""``python -m backend`` – sobe o servidor da aplicação."""

from __future__ import annotations

import argparse
import logging

import uvicorn

from common import settings

from .app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Backend do agregador de supermercados")
    parser.add_argument("--host", default=settings.BACKEND_HOST)
    parser.add_argument("--porta", type=int, default=settings.BACKEND_PORT)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [backend] %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    print(f"Backend escutando em http://{args.host}:{args.porta} (docs em /docs)", flush=True)
    uvicorn.run(create_app(), host=args.host, port=args.porta, log_level="warning")


if __name__ == "__main__":
    main()
